"""Compare OAP 1 section by section: the July 2025 edition against the current 07-2026 edition.

The earlier 07-2026 printing (before FSRA's July 30, 2026 edit to 4.2.1) could not be found, so this diff
spans both 2026 changes: the July 1 accident benefits change and the July 30 edit.
Run: python -I pipeline/diff_editions.py raw data
"""
import difflib, hashlib, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_index import parse_oap1

FOOTER = re.compile(r"\n?OAP1 \(2025\) © King’s Printer for Ontario")  # the 2025 edition's page footer


def normalize(t):
    """Layout noise is removed explicitly (the old page footer; line breaks and spacing). Word order is kept,
    so reordered policy language counts as a change."""
    return FOOTER.sub("", t)


def words(t):
    return re.findall(r"\S+", normalize(t))


def same_text(a, b):
    return words(a) == words(b)


def h(t):
    return hashlib.sha256(t.encode("utf-8")).hexdigest()[:12]


def key(n):
    return [int(x) if x.isdigit() else x for x in re.split(r"[.]", n.replace("SC", "8."))]


def diff(old, new):
    # sections renumbered between editions (same title, different number) are compared with each other
    moved = {}
    for on, o in old.items():
        if on not in new or new[on]["title"] != o["title"]:
            for nn, n in new.items():
                if n["title"] == o["title"] and nn != on and (nn not in old or old[nn]["title"] != n["title"]):
                    moved[nn] = on
    pairs = [(moved.get(nn, nn if nn in old and old[nn]["title"] == new[nn]["title"] else None), nn) for nn in new]
    paired_old = {o for o, _ in pairs if o}
    pairs += [(on, None) for on in old if on not in paired_old]
    changed = []
    for on, nn in sorted(pairs, key=lambda p: key(p[1] or p[0])):
        o, n = old.get(on) if on else None, new.get(nn) if nn else None
        num = nn or on
        if o and n and same_text(o["text"], n["text"]):
            continue
        ops = []
        if o and n:
            sm = difflib.SequenceMatcher(a=words(o["text"]), b=words(n["text"]), autojunk=False)
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag != "equal":
                    ops.append({"op": tag, "old": " ".join(sm.a[i1:i2]), "new": " ".join(sm.b[j1:j2])})
        changed.append({"section_id": f"OAP1 {num}", "old_number": on, "title": (n or o)["title"],
                        "old_hash": h(normalize(o["text"])) if o else None, "new_hash": h(n["text"]) if n else None,
                        "status": ("renumbered and changed" if on != nn else "changed") if o and n else ("added" if n else "removed"),
                        "words_changed": sum(len(x["old"].split()) + len(x["new"].split()) for x in ops), "edits": ops[:40]})
    return changed, len(set(old) | set(new))


def main():
    raw, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    old = {s["num"]: s for s in parse_oap1(raw / "oap1_prev_plain.txt")}
    # in the 2026 file 1.8.4 and 1.8.5 print on one line and parse into 1.8.3; compare like with like
    if all(k in old for k in ("1.8.3", "1.8.4", "1.8.5")):
        o4, o5 = old.pop("1.8.4"), old.pop("1.8.5")
        old["1.8.3"]["text"] += f" 1.8.4 1.8.5 {o4['title']} {o4['text']} {o5['title']} {o5['text']}"
    new = {s["num"]: s for s in parse_oap1(raw / "oap1_plain.txt")}
    changed, compared = diff(old, new)
    out = {"from": {"edition": "OAP 1, approved for use on or after July 1, 2025", "file": "https://www.fsrao.ca/media/14931/download",
                    "found_via": "FSRA page as archived by the Wayback Machine on 2026-01-26; PDF still served by FSRA"},
           "to": {"edition": "OAP 1-EN.5 (07-2026), last updated 2026-07-30", "file": "https://www.fsrao.ca/media/28946/download"},
           "note": "The July 2026 printing before FSRA's July 30 edit to section 4.2.1 was not found, so this diff covers the July 1, 2026 accident benefits change and the July 30 edit together.",
           "sections_compared": compared, "changed": changed}
    json.dump(out, open(out_dir / "edition_diff.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(changed), "of", compared, "sections differ")
    for c in changed:
        print(c["section_id"], c["status"], c["words_changed"], c["title"][:50])


if __name__ == "__main__":
    main()
