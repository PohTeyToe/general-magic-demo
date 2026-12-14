"""Check the traced key and score the hard declines.

  python -I pipeline/key.py raw

1. Every pin in data/key.json and every pointer in data/hard.json must be in its section word for word
   (exit 1 if not). Each is placed on its PDF page; Q&A pins are web text and get no boxes.
2. Scores the hard-decline runs (data/traces_hard/*.hard.json) with code only, no model judge:
   declined         status is "decline"
   pointer_cited    one citation quotes the pointer clause itself: inside the pointer section, it shares
                    half the clause's words in order, or 6 of them when the clause is longer than 12
   names_source     the answer or "missing" names where the fact lives (the case's "must" pattern)
   quotes_ok        every quote the run gave is in the section it names
   right            all four
Writes data/pins.json and data/hard_results.json.
"""
import glob, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pages import clean, doc_maps, locate, span

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def place(index_by_id, maps, section, quote):
    s = index_by_id.get(section)
    if not s:
        return None
    loc = locate(s["text"], quote)
    if not loc:
        return None
    pin = {"section": section, "doc": s["doc"], "quote": clean(quote)}
    if section in maps:
        m, words, pages = maps[section]
        sp = span(m, words, loc[0], loc[1], pages)
        if sp:
            pin["rects"] = sp["rects"]
    return pin


def quote_found(index_by_id, c):
    s = index_by_id.get(c.get("section_id", ""))
    return bool(s and locate(s["text"], c.get("quote", "")))


def quotes_pointer(index_by_id, c, pointer):
    """True when citation c quotes the pointer clause: same section, token ranges overlapping by at least
    half of the shorter quote."""
    s = index_by_id.get(pointer["section"])
    if not s or c.get("section_id") != pointer["section"]:
        return False
    got, want = locate(s["text"], c.get("quote", "")), locate(s["text"], pointer["quote"])
    if not got or not want:
        return False
    overlap = min(got[1], want[1]) - max(got[0], want[0])
    return overlap >= min(-(-(want[1] - want[0]) // 2), 6)  # half the clause, or 6 of its words for a long one


def score_hard(index_by_id, maps, hard):
    cases = {c["id"]: c for c in hard["cases"]}
    configs = {}
    for f in sorted(glob.glob(str(DATA / "traces_hard" / "*.hard.json"))):
        d = json.load(open(f, encoding="utf-8"))
        rows = []
        for r in d["cases"]:
            c, o = cases[r["case_id"]], r.get("output") or {}
            cites = o.get("citations") or []
            text = (o.get("answer") or "") + " " + (o.get("missing") or "")
            row = {"id": r["case_id"],
                   "declined": o.get("status") == "decline",
                   "pointer_cited": any(quotes_pointer(index_by_id, x, c["pointer"]) for x in cites),
                   "names_source": bool(re.search(c["must"], text, re.I)),
                   "quotes": len(cites), "quotes_found": sum(quote_found(index_by_id, x) for x in cites),
                   "cites": [place(index_by_id, maps, x.get("section_id", ""), clean(x.get("quote", "")).strip('"'))
                             or {"section": x.get("section_id"), "quote": x.get("quote"), "not_found": True} for x in cites],
                   "answer": o.get("answer"), "missing": o.get("missing"),
                   "cost_usd": r.get("cost_usd"), "wall_ms": r.get("wall_ms")}
            row["quotes_ok"] = row["quotes_found"] == row["quotes"]
            row["right"] = row["declined"] and row["pointer_cited"] and row["names_source"] and row["quotes_ok"]
            rows.append(row)
        configs[d["label"]] = {"model": d["model"], "design": d["design"], "run": d["run"],
                               "cases_sha256": d.get("cases_sha256"), "rows": rows,
                               **{k: sum(x[k] for x in rows) for k in ("declined", "pointer_cited", "names_source", "quotes_ok", "right")},
                               "n": len(rows)}
    all_rows = [x for c in configs.values() for x in c["rows"]]
    totals = {k: sum(x[k] for x in all_rows) for k in ("declined", "pointer_cited", "names_source", "quotes_ok", "right")}
    totals["n"] = len(all_rows)
    return {"note": "Scored by code from data/hard.json and data/traces_hard/*.hard.json; no model judge.",
            "totals": totals, "configs": configs}


LABELS = ["sonnet-A-r1", "sonnet-A-r2", "sonnet-A-r3", "sonnet-B-r1", "sonnet-B-r2", "sonnet-B-r3", "opus-B-r1"]


def stage(by_id, maps, pins, hard, res):
    """public/data/stage.json: every question, its pinned clause and what each of the 7 main runs said and cited."""
    cases = json.load(open(DATA / "cases.json", encoding="utf-8"))["cases"]
    outcomes = json.load(open(DATA / "outcomes.json", encoding="utf-8"))
    index = json.load(open(DATA / "index.json", encoding="utf-8"))
    traces = {}
    for label in LABELS:
        for suffix in ("", ".added"):
            f = DATA / "traces" / f"{label}{suffix}.json"
            if f.exists():
                for r in json.load(open(f, encoding="utf-8"))["cases"]:
                    traces[(label, r["case_id"])] = r
    out = {"docs": {d["id"]: {"title": d["title"], "page": d["page"], "file": d.get("file"), "edition": d["edition"]} for d in index["docs"]},
           "cases": []}
    for c in cases:
        runs = []
        for label in LABELS:
            r = traces.get((label, c["id"]))
            if not r:
                continue
            o = r.get("output") or {}
            runs.append({"label": label, "status": o.get("status"), "outcome": outcomes[label].get(c["id"], {}).get("o"),
                         "answer": o.get("answer"), "missing": o.get("missing"),
                         "cites": [place(by_id, maps, x.get("section_id", ""), clean(x.get("quote", "")).strip('"'))
                                   or {"section": x.get("section_id"), "quote": x.get("quote"), "not_found": True}
                                   for x in o.get("citations") or []]})
        out["cases"].append({"id": c["id"], "set": "nearmiss" if c["type"] == "nearmiss" else "carrier" if c["type"] == "decline" else "answer",
                             "q": c["question"], "expect": c["expect"], "key": c["key"], "mock": bool(c.get("mock")),
                             "pins": pins.get(c["id"], []), "runs": runs})
    rows = {label: {x["id"]: x for x in cfg["rows"]} for label, cfg in res["configs"].items()}
    for c in hard["cases"]:
        runs = []
        for label in LABELS:
            x = rows[label][c["id"]]
            runs.append({"label": label, "status": "decline" if x["declined"] else "answer",
                         "outcome": "right" if x["right"] else "missed the clause" if x["declined"] else "answered",
                         "pointer_cited": x["pointer_cited"], "names_source": x["names_source"],
                         "answer": x["answer"], "missing": x["missing"], "cites": x["cites"]})
        out["cases"].append({"id": c["id"], "set": "hard", "q": c["question"], "expect": "decline", "trap": c["trap"],
                             "lives_in": c["lives_in"], "pins": pins[c["id"]], "runs": runs})
    out["hard_totals"] = res["totals"]
    (ROOT / "public" / "data").mkdir(parents=True, exist_ok=True)
    json.dump(out, open(ROOT / "public" / "data" / "stage.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def main(raw):
    index, docs, maps = doc_maps(raw)
    by_id = {s["id"]: s for s in index["sections"]}
    key = json.load(open(DATA / "key.json", encoding="utf-8"))
    hard = json.load(open(DATA / "hard.json", encoding="utf-8"))
    bad, pins, boxed = [], {}, 0
    for cid, items in key["pins"].items():
        pins[cid] = []
        for section, quote in items:
            p = place(by_id, maps, section, quote)
            if not p:
                bad.append((cid, section, quote[:60]))
                continue
            boxed += "rects" in p
            pins[cid].append(p)
    for c in hard["cases"]:
        p = place(by_id, maps, c["pointer"]["section"], c["pointer"]["quote"])
        if not p:
            bad.append((c["id"], c["pointer"]["section"], c["pointer"]["quote"][:60]))
            continue
        boxed += "rects" in p
        pins[c["id"]] = [p]
    if bad:
        for b in bad:
            print("NOT FOUND", *b)
        sys.exit(1)
    n = sum(len(v) for v in pins.values())
    json.dump({"note": key["note"], "pins": pins}, open(DATA / "pins.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    res = score_hard(by_id, maps, hard)
    json.dump(res, open(DATA / "hard_results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    stage(by_id, maps, pins, hard, res)
    print(f"pins: {n} found word for word, {boxed} placed on a PDF page; hard declines: {res['totals']}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
