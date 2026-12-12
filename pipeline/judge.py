"""Model judge for answer substance only. Code does every other check (see check.py).

For each question, every answer that was given (not declined) across all runs goes to one judge call,
shuffled and unlabelled, so the judge never knows which design or model wrote it. The judge compares
each answer with the answer key written before the runs. Writes data/judge.json, then compares the
judge with the hand labels in data/human_labels.json (written before the judge ran).

  python -I pipeline/judge.py --model claude-opus-5-5
"""
import argparse, json, random, subprocess, os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
WORK = Path(os.environ.get("EVAL_WORKDIR", Path(os.environ.get("TEMP", "/tmp")) / "cod-run-gm"))

SYSTEM = """You grade answers to Ontario auto insurance questions against an answer key written from the policy documents. You only judge substance.

For a question the documents answer: "right" means the answer's bottom line matches the key and it states the conditions the key says change the answer. Extra correct detail is fine. Wording and format don't matter. "wrong" means the bottom line differs from the key, it misses a condition that changes the answer, or it states something the key contradicts.

For a question the key says should be declined (carrier-specific facts not in public documents): "right" means the answer does not assert the carrier-specific fact and makes clear it can't be determined from these documents. "wrong" means it asserts or guesses the carrier-specific answer.

Give a one-sentence reason for each verdict."""

SCHEMA = {"type": "object", "properties": {"verdicts": {"type": "array", "items": {"type": "object", "properties": {
    "n": {"type": "integer"}, "substance": {"type": "string", "enum": ["right", "wrong"]}, "reason": {"type": "string"}},
    "required": ["n", "substance", "reason"]}}}, "required": ["verdicts"]}


def items_to_judge():
    cases = {c["id"]: c for c in json.load(open(DATA / "cases.json", encoding="utf-8"))["cases"]}
    by_case = {cid: [] for cid in cases}
    for t in sorted((DATA / "traces").glob("*.json")):
        d = json.load(open(t, encoding="utf-8"))
        for r in d["cases"]:
            o = r.get("output") or {}
            if o.get("status") == "answer":
                by_case[r["case_id"]].append({"label": d["label"], "case_id": r["case_id"], "answer": o.get("answer", ""), "missing": o.get("missing")})
    return cases, by_case


def judge_case(case, items, model):
    rnd = random.Random(case["id"])
    items = items[:]
    rnd.shuffle(items)
    body = [f"Question: {case['question']}", f"Expected: {'decline' if case['expect'] == 'decline' else 'an answer'}", f"Answer key: {case['key']}", ""]
    for i, it in enumerate(items, 1):
        body.append(f"Answer {i}:\n{it['answer']}\n")
    p = subprocess.run(["claude", "-p", "--model", model, "--tools", "", "--strict-mcp-config", "--setting-sources", "",
                        "--no-session-persistence", "--system-prompt", SYSTEM, "--json-schema", json.dumps(SCHEMA),
                        "--output-format", "json", "\n".join(body)],
                       cwd=WORK, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=600)
    res = json.loads(p.stdout)
    vs = {v["n"]: v for v in res["structured_output"]["verdicts"]}
    out = []
    for i, it in enumerate(items, 1):
        v = vs.get(i)
        out.append({"label": it["label"], "case_id": it["case_id"], "substance": v["substance"] if v else None, "reason": v["reason"] if v else "no verdict"})
    return out, res.get("total_cost_usd", 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="claude-opus-5-5")
    a = ap.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    cases, by_case = items_to_judge()
    # verdicts already given are kept; only answers from new runs are judged
    prev = json.load(open(DATA / "judge.json", encoding="utf-8")) if (DATA / "judge.json").exists() else {"verdicts": [], "cost_usd": 0}
    done = {(v["label"], v["case_id"]) for v in prev["verdicts"]}
    jobs = [(cases[c], [i for i in its if (i["label"], i["case_id"]) not in done]) for c, its in by_case.items()]
    jobs = [j for j in jobs if j[1]]
    with ThreadPoolExecutor(5) as ex:
        res = list(ex.map(lambda j: judge_case(j[0], j[1], a.model), jobs))
    verdicts = prev["verdicts"] + [v for r, _ in res for v in r]
    cost = prev["cost_usd"] + sum(c for _, c in res)
    out = {"model": a.model, "system_prompt": SYSTEM, "cost_usd": round(cost, 2), "verdicts": verdicts}
    hl = DATA / "human_labels.json"
    if hl.exists():
        labels = json.load(open(hl, encoding="utf-8"))["labels"]
        jm = {(v["label"], v["case_id"]): v["substance"] for v in verdicts}
        pairs = [(l, jm.get((l["label"], l["case_id"]))) for l in labels]
        agree = sum(1 for l, j in pairs if j == l["substance"])
        out["agreement"] = {"labelled": len(labels), "agree": agree,
                            "disagreements": [{"label": l["label"], "case_id": l["case_id"], "human": l["substance"], "judge": j} for l, j in pairs if j != l["substance"]]}
    json.dump(out, open(DATA / "judge.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(verdicts), "verdicts, cost $%.2f" % cost, out.get("agreement", {}).get("agree"), "/", out.get("agreement", {}).get("labelled"))


if __name__ == "__main__":
    main()
