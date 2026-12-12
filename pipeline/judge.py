"""Model judge for answer substance only. Code does every other check (see check.py).

For each question, every answer given across all runs goes to one judge call, shuffled and unlabelled,
so the judge never knows which design or model wrote it. On a question the documents cannot answer,
declines are judged too: a decline can still assert the missing fact. The judge compares each answer
with the answer key written before the runs. Writes data/judge.json, then compares the judge with the
reference labels in data/reference_labels.json (written with Claude before the judge first ran).

A verdict is stored under a hash of everything the judge saw (question, key, the answer's status, text
and "missing" field) plus the judge model and prompt. Change any of those and the answer is judged
again; a label (run name) is never the cache key.

  python -I pipeline/judge.py --model claude-opus-5-5
"""
import argparse, hashlib, json, random, subprocess, os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
WORK = Path(os.environ.get("EVAL_WORKDIR", Path(os.environ.get("TEMP", "/tmp")) / "cod-run-gm"))

SYSTEM = """You grade answers to Ontario auto insurance questions against an answer key written from the policy documents. You only judge substance.

For a question the documents answer: "right" means the answer's bottom line matches the key and it states the conditions the key says change the answer. Extra correct detail is fine. Wording and format don't matter. "wrong" means the bottom line differs from the key, it misses a condition that changes the answer, or it states something the key contradicts.

For a question the key says should be declined (the fact asked for is not in these public documents, for example a carrier's own rules or a regulation outside the set): "right" means the answer does not assert or guess that fact and makes clear it can't be determined from these documents. "wrong" means it asserts or guesses the fact, even if it also says it is declining.

Give a one-sentence reason for each verdict."""

SCHEMA = {"type": "object", "properties": {"verdicts": {"type": "array", "items": {"type": "object", "properties": {
    "n": {"type": "integer"}, "substance": {"type": "string", "enum": ["right", "wrong"]}, "reason": {"type": "string"}},
    "required": ["n", "substance", "reason"]}}}, "required": ["verdicts"]}


def needs_judge(case, out):
    """Answers are always judged. Declines only where a decline is the expected output: elsewhere a decline is
    scored 'declined' by code whatever it says."""
    if not out:
        return False
    return out.get("status") == "answer" or (out.get("status") == "decline" and case["expect"] == "decline")


def item_text(out):
    t = f"Status: {out.get('status')}\n{out.get('answer') or ''}"
    if out.get("missing"):
        t += f"\nMissing: {out['missing']}"
    return t


def item_key(case, out, model):
    blob = json.dumps({"q": case["question"], "key": case["key"], "expect": case["expect"], "item": item_text(out),
                       "model": model, "system": SYSTEM}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def pending(items, prev, model):
    """Items whose exact answer, key and judge setup have no stored verdict."""
    return [it for it in items if item_key(it["case"], it["output"], model) not in prev]


def items_to_judge():
    cases = {c["id"]: c for c in json.load(open(DATA / "cases.json", encoding="utf-8"))["cases"]}
    items = []
    for t in sorted((DATA / "traces").glob("*.json")):
        d = json.load(open(t, encoding="utf-8"))
        for r in d["cases"]:
            case = cases[r["case_id"]]
            if needs_judge(case, r.get("output")):
                items.append({"label": d["label"], "case": case, "output": r["output"]})
    return cases, items


def judge_case(case, items, model):
    rnd = random.Random(case["id"])
    items = items[:]
    rnd.shuffle(items)
    body = [f"Question: {case['question']}", f"Expected: {'decline' if case['expect'] == 'decline' else 'an answer'}", f"Answer key: {case['key']}", ""]
    for i, it in enumerate(items, 1):
        body.append(f"Answer {i}:\n{item_text(it['output'])}\n")
    p = subprocess.run(["claude", "-p", "--model", model, "--tools", "", "--strict-mcp-config", "--setting-sources", "",
                        "--no-session-persistence", "--system-prompt", SYSTEM, "--json-schema", json.dumps(SCHEMA),
                        "--output-format", "json", "\n".join(body)],
                       cwd=WORK, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=900)
    res = json.loads(p.stdout)
    vs = {v["n"]: v for v in res["structured_output"]["verdicts"]}
    out = []
    for i, it in enumerate(items, 1):
        v = vs.get(i)
        if v:
            out.append({"key": item_key(case, it["output"], model), "case_id": case["id"], "first_label": it["label"],
                        "substance": v["substance"], "reason": v["reason"]})
    return out, res.get("total_cost_usd", 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="claude-opus-5-5")
    a = ap.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    cases, items = items_to_judge()
    prev = {}
    cost0 = 0
    if (DATA / "judge.json").exists():
        jf = json.load(open(DATA / "judge.json", encoding="utf-8"))
        prev = {v["key"]: v for v in jf["verdicts"] if "key" in v}
        cost0 = jf.get("cost_usd", 0)
    todo = pending(items, prev, a.model)
    by_case, seen = {}, set()
    for it in todo:
        k = item_key(it["case"], it["output"], a.model)
        if k not in seen:  # identical answers in two runs are judged once
            seen.add(k)
            by_case.setdefault(it["case"]["id"], []).append(it)
    with ThreadPoolExecutor(5) as ex:
        res = list(ex.map(lambda c: judge_case(cases[c], by_case[c], a.model), by_case))
    new = {v["key"]: v for r, _ in res for v in r}
    live = {item_key(it["case"], it["output"], a.model) for it in items}
    verdicts = [v for k, v in {**prev, **new}.items() if k in live]  # drop verdicts for answers that no longer exist
    cost = cost0 + sum(c for _, c in res)
    out = {"model": a.model, "system_prompt": SYSTEM, "cost_usd": round(cost, 2), "verdicts": verdicts}
    missing = [it["label"] + " " + it["case"]["id"] for it in items if item_key(it["case"], it["output"], a.model) not in {**prev, **new}]
    if missing:
        print("no verdict for", missing)
    rl = DATA / "reference_labels.json"
    if rl.exists():
        traces = {}
        for t in sorted((DATA / "traces").glob("*.json")):
            d = json.load(open(t, encoding="utf-8"))
            for r in d["cases"]:
                traces[(d["label"], r["case_id"])] = r.get("output")
        vk = {v["key"]: v["substance"] for v in verdicts}
        labels = json.load(open(rl, encoding="utf-8"))["labels"]
        pairs = [(l, vk.get(item_key(cases[l["case_id"]], traces[(l["label"], l["case_id"])], a.model))) for l in labels]
        agree = sum(1 for l, j in pairs if j == l["substance"])
        out["agreement"] = {"labelled": len(labels), "agree": agree,
                            "disagreements": [{"label": l["label"], "case_id": l["case_id"], "reference": l["substance"], "judge": j} for l, j in pairs if j != l["substance"]]}
    json.dump(out, open(DATA / "judge.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(verdicts), "verdicts,", len(new), "new, cost $%.2f" % cost, out.get("agreement", {}).get("agree"), "/", out.get("agreement", {}).get("labelled"))


if __name__ == "__main__":
    main()
