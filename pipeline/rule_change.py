"""Which stored answers to re-check after an edition change. Writes data/rule_change.json.

An answer depends on more than what it cites. It is flagged if any section that changed between OAP 1
editions (data/edition_diff.json) was:
  cited     cited in the answer
  read      supplied in full or in part: a design A chunk, or a design B read_section / follow_reference
            result (with the sibling paragraphs on runs of the change)
  snippet   shown only as a design B search snippet
  linked    linked in the index to a section the answer cites ("changed by", "refers to", "explains")
Answers flagged by none of these saw nothing that changed.

  python -I pipeline/rule_change.py
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from retrieval import Corpus

DATA = Path(__file__).resolve().parent.parent / "data"
REASONS = ["cited", "read", "snippet", "linked"]


def seen(rec, trace, corpus):
    read, snippet = set(), set()
    for r in rec.get("retrieved") or []:
        read.add(r["section_id"])
    for st in rec.get("steps") or []:
        got = st.get("returned") or []
        if st.get("error"):
            continue
        if st["tool"] == "search":
            snippet.update(got)
        else:
            read.update(got)
            if st["tool"] == "read_section" and trace.get("siblings"):
                for g in got:
                    read.update(o["section_id"] for o in corpus.siblings(corpus.by_id[g]))
    return read, snippet


def build():
    corpus = Corpus(DATA / "index.json")
    diff = json.loads((DATA / "edition_diff.json").read_text(encoding="utf-8"))
    changed = {c["section_id"] for c in diff["changed"]}
    results = json.loads((DATA / "results.json").read_text(encoding="utf-8"))
    cited = {(lab, c["case_id"]): {x["resolved"] for x in c["checks"]["citations"] if x["resolved"]}
             for lab, r in results.items() for c in r["cases"]}
    flagged, total = [], 0
    for t in sorted((DATA / "traces").glob("*.json")):
        d = json.loads(t.read_text(encoding="utf-8"))
        for rec in d["cases"]:
            if not rec.get("output"):
                continue
            total += 1
            cit = cited.get((d["label"], rec["case_id"]), set())
            read, snippet = seen(rec, d, corpus)
            linked = {l["to"] if l["from"] == s else l["from"] for s in cit if s in corpus.by_id for l in corpus.by_id[s]["links"]}
            why = {"cited": cit & changed, "read": (read & changed) - cit, "snippet": (snippet & changed) - read - cit,
                   "linked": (linked & changed) - read - cit - snippet}
            if any(why.values()):
                flagged.append({"label": d["label"], "case_id": rec["case_id"], **{k: sorted(v) for k, v in why.items()}})
    counts = {"answers": total, "flagged": len(flagged), "cited_only": sum(1 for f in flagged if f["cited"]),
              "questions": len({f["case_id"] for f in flagged}),
              "by_first_reason": {k: sum(1 for f in flagged if next(r for r in REASONS if f[r]) == k) for k in REASONS}}
    return {"changed_sections": sorted(changed), "counts": counts, "flagged": flagged}


def main():
    out = build()
    json.dump(out, open(DATA / "rule_change.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(out["counts"])


if __name__ == "__main__":
    main()
