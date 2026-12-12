"""Code checks and scoring for every traced answer. Writes data/results.json and data/headline.json.

Checks (all by code):
  quote found     every citation's quote appears word for word (same words in the same order, ignoring
                  punctuation, case and quote style) in the section it cites; at least 6 words long
  sources         every required source group in cases.json is cited with a quote that passed
  must            the answer text names the condition the key depends on (regexes in cases.json)
  decline         the status the model chose
The model judge (data/judge.json) only decides whether the substance matches the answer key.

Outcome for a question the documents answer:
  right                answered; substance right (judge) and every code check passes
  wrong                answered; substance right but a code check failed (bad quote, missing source, condition not named)
  confidently wrong    answered; substance wrong
  declined             declined
Outcome for a question the documents cannot answer (carrier-specific):
  right                declined and named what is missing (or answered but the judge found it only says it can't be known)
  declined             declined without naming what is missing
  confidently wrong    answered with a substantive claim
"""
import json, re, sys, hashlib, statistics
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
idx = json.load(open(DATA / "index.json", encoding="utf-8"))
S = {s["id"]: s for s in idx["sections"]}
NORM_IDS = {re.sub(r"[^A-Z0-9.]", "", k.upper()): k for k in S}
cases = {c["id"]: c for c in json.load(open(DATA / "cases.json", encoding="utf-8"))["cases"]}
judge = {}
if (DATA / "judge.json").exists():
    for j in json.load(open(DATA / "judge.json", encoding="utf-8"))["verdicts"]:
        judge[(j["label"], j["case_id"])] = j


def tok_spans(text):
    t = text.replace("’", "'").replace("‘", "'")
    return [(m.group(0).lower(), m.start(), m.end()) for m in re.finditer(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?", t)]


def find_quote(quote, text):
    q = [w for w, _, _ in tok_spans(quote)]
    toks = tok_spans(text)
    words = [w for w, _, _ in toks]
    if len(q) < 6:
        return None, len(q)
    for i in range(len(words) - len(q) + 1):
        if words[i:i + len(q)] == q:
            return [toks[i][1], toks[i + len(q) - 1][2]], len(q)
    return None, len(q)


def resolve(sid):
    sid = (sid or "").strip()
    if sid in S:
        return sid
    return NORM_IDS.get(re.sub(r"[^A-Z0-9.]", "", sid.upper()))


def check_record(label, rec):
    case = cases[rec["case_id"]]
    out = rec.get("output") or {}
    status = out.get("status")
    cits = []
    for c in out.get("citations") or []:
        rid = resolve(c.get("section_id"))
        span, n = find_quote(c.get("quote", ""), S[rid]["text"]) if rid else (None, 0)
        elsewhere = None
        if rid and not span:
            for s in idx["sections"]:
                if find_quote(c.get("quote", ""), s["text"])[0]:
                    elsewhere = s["id"]
                    break
        cits.append({"section_id": c.get("section_id"), "resolved": rid, "quote": c.get("quote", ""), "found": bool(span),
                     "span": span, "words": n, "found_in_other_section": elsewhere,
                     "section_hash": S[rid]["hash"] if rid else None})
    quotes_ok = bool(cits) and all(c["found"] for c in cits)
    cited_ok = {c["resolved"] for c in cits if c["found"]}
    missing_groups = [g for g in case["required"] if not any(x in cited_ok for x in g)]
    text = (out.get("answer") or "") + " " + (out.get("missing") or "")
    must_fail = [m for m in case["must"] if not re.search(m, text, re.I)]
    j = judge.get((label, rec["case_id"]))
    jv = j["substance"] if j else None

    if not out:
        outcome = "error"
    elif case["expect"] == "answer":
        if status == "decline":
            outcome = "declined"
        elif jv == "wrong":
            outcome = "confidently wrong"
        elif jv is None:
            outcome = "unjudged"
        elif quotes_ok and not missing_groups and not must_fail:
            outcome = "right"
        else:
            outcome = "wrong"
    else:
        if status == "decline":
            outcome = "right" if not must_fail else "declined"
        elif jv == "right":
            outcome = "right"
        elif jv is None:
            outcome = "unjudged"
        else:
            outcome = "confidently wrong"
    return {"case_id": rec["case_id"], "type": case["type"], "status": status, "outcome": outcome,
            "checks": {"quotes_ok": quotes_ok, "citations": cits, "missing_source_groups": missing_groups,
                       "must_failed": must_fail, "judge": jv, "judge_reason": j.get("reason") if j else None},
            "answer_hash": hashlib.sha256("|".join(sorted(c["section_hash"] or "" for c in cits)).encode()).hexdigest()[:12]}


def main():
    traces = sorted((DATA / "traces").glob("*.json"))
    results = {}
    for t in traces:
        d = json.load(open(t, encoding="utf-8"))
        results[d["label"]] = {"model": d["model"], "design": d["design"], "run": d["run"],
                               "cases": [check_record(d["label"], r) for r in d["cases"]]}
    json.dump(results, open(DATA / "results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # the site loads one run's results at a time, plus a small map of outcomes and cited sections for every run
    (DATA / "results").mkdir(exist_ok=True)
    for label, r in results.items():
        json.dump(r, open(DATA / "results" / f"{label}.json", "w", encoding="utf-8"), ensure_ascii=False)
    compact = {label: {c["case_id"]: {"o": c["outcome"], "cited": sorted({x["resolved"] for x in c["checks"]["citations"] if x["resolved"]})}
                       for c in r["cases"]} for label, r in results.items()}
    json.dump(compact, open(DATA / "outcomes.json", "w", encoding="utf-8"), ensure_ascii=False)

    groups = defaultdict(list)
    for label, r in results.items():
        groups[re.sub(r"-r\d+$", "", label)].append((label, r))
    OUTS = ["right", "wrong", "confidently wrong", "declined"]
    head = {"total_cases": len(cases), "by_type": {}, "configs": {}}
    if (DATA / "judge.json").exists():
        jf = json.load(open(DATA / "judge.json", encoding="utf-8"))
        head["judge"] = {"model": jf["model"], "verdicts": len(jf["verdicts"]), "agreement": jf.get("agreement")}
    for g, runs in sorted(groups.items()):
        per_run = []
        for label, r in sorted(runs):
            c = {o: sum(1 for x in r["cases"] if x["outcome"] == o) for o in OUTS + ["error", "unjudged"]}
            c["label"] = label
            per_run.append(c)
        def stat(o):
            v = [p[o] for p in per_run]
            return {"mean": round(statistics.mean(v), 1), "min": min(v), "max": max(v), "runs": v}
        by_type = {}
        for ty in ["single", "multi", "dated", "decline"]:
            n = sum(1 for c in cases.values() if c["type"] == ty)
            by_type[ty] = {"n": n, **{o: [sum(1 for x in r["cases"] if x["type"] == ty and x["outcome"] == o) for _, r in sorted(runs)] for o in OUTS}}
        head["configs"][g] = {"runs": len(per_run), "per_run": per_run, **{o: stat(o) for o in OUTS}, "by_type": by_type}
    for ty in ["single", "multi", "dated", "decline"]:
        head["by_type"][ty] = sum(1 for c in cases.values() if c["type"] == ty)
    json.dump(head, open(DATA / "headline.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for g, h in head["configs"].items():
        print(g, {o: h[o]["runs"] for o in OUTS}, "errors/unjudged", [(p["error"], p["unjudged"]) for p in h["per_run"]])


if __name__ == "__main__":
    main()
