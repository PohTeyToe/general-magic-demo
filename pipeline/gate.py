"""Regression gate: does a changed configuration keep what the baseline already had?

  python -I pipeline/gate.py sonnet-B sonnet-B-sib

Fails (exit 1) if, across the candidate runs:
  - the lowest right count is below the baseline's lowest right count, or
  - the highest wrong-in-substance count is above the baseline's highest, or
  - a question the baseline got right in every run is wrong in substance in any candidate run.
Only the 41 questions written before any run count (the added near-miss questions were not run on the change).
Run-to-run spread is the noise floor, so the gate compares ranges, not single runs.
Writes data/gate.json.
"""
import json, re, sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
base, cand = sys.argv[1], sys.argv[2]
core = {c["id"] for c in json.load(open(DATA / "cases.json", encoding="utf-8"))["cases"] if not c.get("added")}
res = {k: dict(v, cases=[c for c in v["cases"] if c["case_id"] in core]) for k, v in json.load(open(DATA / "results.json", encoding="utf-8")).items()}
runs = lambda g: {k: v for k, v in res.items() if re.sub(r"-r\d+$", "", k) == g}
B, C = runs(base), runs(cand)
count = lambda rs, o: [sum(1 for c in r["cases"] if c["outcome"] == o) for r in rs.values()]
always_right = set.intersection(*[{c["case_id"] for c in r["cases"] if c["outcome"] == "right"} for r in B.values()])
newly_cw = sorted({c["case_id"] for r in C.values() for c in r["cases"] if c["outcome"] == "wrong in substance" and c["case_id"] in always_right})


def per_case(rs):
    out = {}
    for r in rs.values():
        for c in r["cases"]:
            out.setdefault(c["case_id"], []).append(c["outcome"])
    return out


pb, pc = per_case(B), per_case(C)
moved = {cid: {"before": pb[cid], "after": pc[cid]} for cid in pb if pb[cid] != pc.get(cid) and (pb[cid].count("right") != pc[cid].count("right"))}
checks = [
    {"check": "lowest right count does not drop", "baseline": min(count(B, "right")), "candidate": min(count(C, "right")),
     "pass": min(count(C, "right")) >= min(count(B, "right"))},
    {"check": "highest wrong-in-substance count does not rise", "baseline": max(count(B, "wrong in substance")), "candidate": max(count(C, "wrong in substance")),
     "pass": max(count(C, "wrong in substance")) <= max(count(B, "wrong in substance"))},
    {"check": "no always-right question turns wrong in substance", "baseline": len(always_right), "candidate": newly_cw, "pass": not newly_cw},
]
out = {"baseline": base, "candidate": cand, "baseline_right": count(B, "right"), "candidate_right": count(C, "right"),
       "baseline_wis": count(B, "wrong in substance"), "candidate_wis": count(C, "wrong in substance"),
       "checks": checks, "pass": all(c["pass"] for c in checks), "questions_that_moved": moved}
json.dump(out, open(DATA / "gate.json", "w", encoding="utf-8"), indent=1)
for c in checks:
    print("PASS" if c["pass"] else "FAIL", c["check"], c["baseline"] if not isinstance(c["baseline"], int) or c["check"] != "no always-right question turns wrong in substance" else "", "->", c["candidate"])
print("moved:", moved)
print("GATE", "PASS" if out["pass"] else "FAIL")
sys.exit(0 if out["pass"] else 1)
