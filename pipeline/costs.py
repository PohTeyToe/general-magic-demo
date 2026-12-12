"""Tokens, latency and cost per correct answer for each configuration. Writes data/costs.json.

Cost is the CLI's own total_cost_usd per call (list price for the tokens it reports, including prompt
caching). Latency is the CLI's duration_ms (model time for the whole answer, all tool turns included).
Only the 41 questions every configuration ran count; the near-miss questions added later are left out.
"""
import json, re, statistics
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
results = json.load(open(DATA / "results.json", encoding="utf-8"))
groups = defaultdict(list)
for t in sorted((DATA / "traces").glob("*.json")):
    d = json.load(open(t, encoding="utf-8"))
    if d.get("added"):
        continue  # cost and time cover the 41 questions every configuration ran
    g = re.sub(r"-r\d+$", "", d["label"])
    outcomes = {c["case_id"]: c["outcome"] for c in results[d["label"]]["cases"]}
    for r in d["cases"]:
        groups[g].append({"label": d["label"], "run": d["run"], "cost": r.get("cost_usd") or 0, "ms": r.get("duration_ms") or 0,
                          "turns": r.get("num_turns") or 0, "u": r.get("usage") or {}, "outcome": outcomes[r["case_id"]],
                          "tool_calls": len(r.get("steps", []))})
out = {}
for g, rows in sorted(groups.items()):
    runs = sorted({r["label"] for r in rows})
    tot = lambda k: sum(r["u"].get(k, 0) for r in rows)
    right = sum(1 for r in rows if r["outcome"] == "right")
    cost = sum(r["cost"] for r in rows)
    inp = tot("input_tokens") + tot("cache_creation_input_tokens") + tot("cache_read_input_tokens")
    out[g] = {"runs": len(runs), "answers": len(rows), "right": right,
              "cost_usd_total": round(cost, 2), "cost_per_answer": round(cost / len(rows), 4),
              "cost_per_right": round(cost / right, 4) if right else None,
              "latency_s_median": round(statistics.median(r["ms"] for r in rows) / 1000, 1),
              "latency_s_p90": round(sorted(r["ms"] for r in rows)[int(0.9 * len(rows)) - 1] / 1000, 1),
              "input_tokens_per_answer": round(inp / len(rows)),
              "output_tokens_per_answer": round(tot("output_tokens") / len(rows)),
              "cache_read_share": round(tot("cache_read_input_tokens") / inp, 3) if inp else 0,
              "model_turns_per_answer": round(statistics.mean(r["turns"] for r in rows), 1),
              "tool_calls_per_answer": round(statistics.mean(r["tool_calls"] for r in rows), 1)}
json.dump(out, open(DATA / "costs.json", "w", encoding="utf-8"), indent=1)
for g, v in out.items():
    print(g, v)
