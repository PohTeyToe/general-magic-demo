"""Regression gate: does a changed configuration keep what the baseline already had?

  python -I pipeline/gate.py sonnet-B sonnet-B-sib

Fails (exit 1) if, across the candidate runs:
  - the lowest right count is below the baseline's lowest right count, or
  - the highest confidently-wrong count is above the baseline's highest, or
  - a question the baseline got right in every run is confidently wrong in any candidate run.
Run-to-run spread is the noise floor, so the gate compares ranges, not single runs.
Writes data/gate.json.
"""
import json, re, sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
base, cand = sys.argv[1], sys.argv[2]
res = json.load(open(DATA / "results.json", encoding="utf-8"))
runs = lambda g: {k: v for k, v in res.items() if re.sub(r"-r\d+$", "", k) == g}
B, C = runs(base), runs(cand)
count = lambda rs, o: [sum(1 for c in r["cases"] if c["outcome"] == o) for r in rs.values()]
always_right = set.intersection(*[{c["case_id"] for c in r["cases"] if c["outcome"] == "right"} for r in B.values()])
newly_cw = sorted({c["case_id"] for r in C.values() for c in r["cases"] if c["outcome"] == "confidently wrong" and c["case_id"] in always_right})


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
    {"check": "highest confidently-wrong count does not rise", "baseline": max(count(B, "confidently wrong")), "candidate": max(count(C, "confidently wrong")),
     "pass": max(count(C, "confidently wrong")) <= max(count(B, "confidently wrong"))},
    {"check": "no always-right question turns confidently wrong", "baseline": len(always_right), "candidate": newly_cw, "pass": not newly_cw},
]
out = {"baseline": base, "candidate": cand, "baseline_right": count(B, "right"), "candidate_right": count(C, "right"),
       "baseline_cw": count(B, "confidently wrong"), "candidate_cw": count(C, "confidently wrong"),
       "checks": checks, "pass": all(c["pass"] for c in checks), "questions_that_moved": moved}
json.dump(out, open(DATA / "gate.json", "w", encoding="utf-8"), indent=1)
for c in checks:
    print("PASS" if c["pass"] else "FAIL", c["check"], c["baseline"] if not isinstance(c["baseline"], int) or c["check"] != "no always-right question turns confidently wrong" else "", "->", c["candidate"])
print("moved:", moved)
print("GATE", "PASS" if out["pass"] else "FAIL")
sys.exit(0 if out["pass"] else 1)
