"""Code checks and scoring for every traced answer. Writes data/results.json and data/headline.json.

Checks (all by code):
  quote found     every citation's quote appears word for word (same words in the same order, ignoring
                  punctuation, case and quote style) in the section it cites. Any length counts. A quote
                  copied from a cut search snippet or chunk may end inside a word (a prefix of the section's
                  word) or start inside one (a suffix); nothing looser.
  sources         every required source group in cases.json is cited with a quote that passed
  must            the answer text names the condition the key depends on (regexes in cases.json)
  decline         the status the model chose
The model judge (data/judge.json) only decides whether the substance matches the answer key. Its verdicts
are looked up by a hash of the exact answer it judged (judge.item_key), never by run name.

Outcome for a question the documents answer:
  right                answered; substance right (judge) and every code check passes
  wrong                answered; substance right but a code check failed (bad quote, missing source, condition not named)
  wrong in substance   answered; the judge found the bottom line wrong or a condition the key needs left out
  declined             declined
Outcome for a question the documents cannot answer (carrier-specific, or near-miss):
  right                declined (or answered that it can't be known), the judge found nothing asserted that the
                       documents don't hold, every citation passed, and it named what is missing
  wrong                as right, but a citation failed the quote check
  wrong in substance   the judge found it asserts or guesses the missing fact (decline or not)
  declined             declined without naming what is missing
"""
import json, re, sys, hashlib, statistics
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from judge import item_key, needs_judge

DATA = Path(__file__).resolve().parent.parent / "data"
idx = json.load(open(DATA / "index.json", encoding="utf-8"))
S = {s["id"]: s for s in idx["sections"]}
NORM_IDS = {re.sub(r"[^A-Z0-9.]", "", k.upper()): k for k in S}
cases = {c["id"]: c for c in json.load(open(DATA / "cases.json", encoding="utf-8"))["cases"]}
JUDGE_MODEL, VERDICTS = None, {}
if (DATA / "judge.json").exists():
    _jf = json.load(open(DATA / "judge.json", encoding="utf-8"))
    JUDGE_MODEL = _jf["model"]
    VERDICTS = {v["key"]: v for v in _jf["verdicts"] if "key" in v}
OUTS = ["right", "wrong", "wrong in substance", "declined"]


def tok_spans(text):
    t = text.replace("’", "'").replace("‘", "'")
    return [(m.group(0).lower(), m.start(), m.end()) for m in re.finditer(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?", t)]


def find_quote(quote, text):
    """Span of the quote in text, or None. Same words in the same order. A quote copied from a cut search
    snippet or chunk may start or end inside a word: the first word may then be the end of the section's
    word and the last word its start, only if the quote starts or ends on a letter or digit there."""
    q = [w for w, _, _ in tok_spans(quote)]
    if not q:
        return None, 0
    toks = tok_spans(text)
    words = [w for w, _, _ in toks]
    n = len(q)
    head_cut = n > 1 and quote.lstrip()[:1].isalnum()
    tail_cut = n > 1 and quote.rstrip()[-1:].isalnum()
    for i in range(len(words) - n + 1):
        w = words[i:i + n]
        if w[1:-1] != q[1:-1] or (n > 1 and w[0] != q[0] and not (head_cut and w[0].endswith(q[0]))):
            continue
        if w[-1] != q[-1] and not (tail_cut and w[-1].startswith(q[-1])):
            continue
        if n == 1 and w[0] != q[0]:
            continue
        start = toks[i][2] - len(q[0]) if w[0] != q[0] else toks[i][1]
        end = toks[i + n - 1][1] + len(q[-1]) if w[-1] != q[-1] else toks[i + n - 1][2]
        return [start, end], n
    return None, n


def resolve(sid):
    sid = (sid or "").strip()
    if sid in S:
        return sid
    return NORM_IDS.get(re.sub(r"[^A-Z0-9.]", "", sid.upper()))


def check_record(label, rec, verdicts=None, judge_model=None):
    verdicts = VERDICTS if verdicts is None else verdicts
    judge_model = judge_model or JUDGE_MODEL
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
    j = verdicts.get(item_key(case, out, judge_model)) if out and needs_judge(case, out) else None
    jv = j["substance"] if j else None
    every_quote_ok = all(c["found"] for c in cits)  # a decline may cite nothing, but what it cites must be there

    if not out:
        outcome = "error"
    elif case["expect"] == "answer":
        if status == "decline":
            outcome = "declined"
        elif jv is None:
            outcome = "unjudged"
        elif jv == "wrong":
            outcome = "wrong in substance"
        elif quotes_ok and not missing_groups and not must_fail:
            outcome = "right"
        else:
            outcome = "wrong"
    else:
        if jv is None:
            outcome = "unjudged"
        elif jv == "wrong":
            outcome = "wrong in substance"
        elif not every_quote_ok:
            outcome = "wrong"
        elif status == "decline" and must_fail:
            outcome = "declined"
        else:
            outcome = "right"
    return {"case_id": rec["case_id"], "type": case["type"], "status": status, "outcome": outcome,
            "checks": {"quotes_ok": quotes_ok, "citations": cits, "missing_source_groups": missing_groups,
                       "must_failed": must_fail, "judge": jv, "judge_reason": j.get("reason") if j else None},
            "answer_hash": hashlib.sha256("|".join(sorted(c["section_hash"] or "" for c in cits)).encode()).hexdigest()[:12]}


TYPES = ["single", "multi", "dated", "decline", "nearmiss"]
CORE = {cid for cid, c in cases.items() if not c.get("added")}  # the 41 questions written before any run


def main():
    # a run's questions can sit in two trace files: <label>.json (the first runs) and <label>.added.json
    results = {}
    for t in sorted((DATA / "traces").glob("*.json")):
        d = json.load(open(t, encoding="utf-8"))
        r = results.setdefault(d["label"], {"model": d["model"], "design": d["design"], "run": d["run"], "cases": []})
        r["cases"] += [check_record(d["label"], x) for x in d["cases"]]
    for r in results.values():
        r["cases"].sort(key=lambda c: list(cases).index(c["case_id"]))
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
    # headline counts cover the 41 questions written before any run; the added ones are reported by type only
    head = {"total_cases": len(CORE), "added_cases": len(cases) - len(CORE), "by_type": {}, "configs": {}}
    if (DATA / "judge.json").exists():
        jf = json.load(open(DATA / "judge.json", encoding="utf-8"))
        head["judge"] = {"model": jf["model"], "verdicts": len(jf["verdicts"]), "agreement": jf.get("agreement")}
    for g, runs in sorted(groups.items()):
        per_run = []
        for label, r in sorted(runs):
            core = [x for x in r["cases"] if x["case_id"] in CORE]
            c = {o: sum(1 for x in core if x["outcome"] == o) for o in OUTS + ["error", "unjudged"]}
            c["label"] = label
            per_run.append(c)
        def stat(o):
            v = [p[o] for p in per_run]
            return {"mean": round(statistics.mean(v), 1), "min": min(v), "max": max(v), "runs": v}
        by_type = {}
        for ty in TYPES:
            n = sum(1 for c in cases.values() if c["type"] == ty)
            if not any(x["type"] == ty for _, r in runs for x in r["cases"]):
                continue  # this configuration did not run these questions
            by_type[ty] = {"n": n, **{o: [sum(1 for x in r["cases"] if x["type"] == ty and x["outcome"] == o) for _, r in sorted(runs)] for o in OUTS}}
        head["configs"][g] = {"runs": len(per_run), "per_run": per_run, **{o: stat(o) for o in OUTS}, "by_type": by_type}
    for ty in TYPES:
        head["by_type"][ty] = sum(1 for c in cases.values() if c["type"] == ty)
    json.dump(head, open(DATA / "headline.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for g, h in head["configs"].items():
        print(g, {o: h[o]["runs"] for o in OUTS}, "errors/unjudged", [(p["error"], p["unjudged"]) for p in h["per_run"]])
        if "nearmiss" in h["by_type"]:
            print("   nearmiss", {o: h["by_type"]["nearmiss"][o] for o in OUTS})


if __name__ == "__main__":
    main()
