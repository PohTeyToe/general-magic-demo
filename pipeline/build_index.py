"""Build data/index.json: every section of the public documents, with coverage tags and
"changed by" links.

Inputs are the text files pdftotext and html2text.py made from the FSRA downloads in raw/.
Run: python -I pipeline/build_index.py raw data
"""
import json, re, sys, hashlib
from pathlib import Path

RETRIEVED = "2026-12-12"
DOCS = [
    {"id": "OAP1", "title": "OAP 1: Ontario Automobile Policy, Owner's Policy", "edition": "OAP 1-EN.5 (07-2026)",
     "last_update": "2026-07-30", "page": "https://www.fsrao.ca/oap-1-ontario-automobile-policy-owners-policy",
     "file": "https://www.fsrao.ca/media/28946/download"},
    {"id": "OPCF47R", "title": "OPCF 47R: Optional accident benefits coverage & priority of payment", "edition": "AF-162E (2026)",
     "last_update": "2026-07-01", "page": "https://www.fsrao.ca/opcf-47r-optional-accident-benefits-coverage-priority-payment",
     "file": "https://www.fsrao.ca/media/28276/download"},
    {"id": "OPCF44R", "title": "OPCF 44R: Family Protection Coverage", "edition": "AF-097E (2026)",
     "last_update": "2026-07-01", "page": "https://www.fsrao.ca/opcf-44r-family-protection-coverage",
     "file": "https://www.fsrao.ca/media/28621/download"},
    {"id": "OPCF20", "title": "OPCF 20: Coverage for Transportation Replacement", "edition": "AF-142E (1994-02-21)",
     "last_update": "1994-02-21", "page": "https://www.fsrao.ca/opcf-20-coverage-transportation-replacement",
     "file": "https://www.fsrao.ca/media/6431/download"},
    {"id": "OPCF27", "title": "OPCF 27: Liability for Damage to Non-Owned Automobile(s) and Other Coverages When Insured Persons Drive, Rent or Lease Other Automobiles",
     "edition": "AF-137E (2010-09-01)", "last_update": "2010-09-01",
     "page": "https://www.fsrao.ca/opcf-27-liability-damage-non-owned-automobiles-and-other-coverages-when-insured-persons-drive-rent-or-lease-other-automobiles",
     "file": "https://www.fsrao.ca/media/6411/download"},
    {"id": "OPCF28A", "title": "OPCF 28A: Excluded Driver", "edition": "OPCF 28A (June 1/2005)",
     "last_update": "2005-06-01", "page": "https://www.fsrao.ca/opcf-28a-excluded-driver",
     "file": "https://www.fsrao.ca/media/6261/download"},
    {"id": "QA", "title": "FSRA auto reform accident benefits optionality Q&A for Insurers", "edition": "Updated as of October 14, 2026",
     "last_update": "2026-10-14",
     "page": "https://www.fsrao.ca/industry/auto-insurance/changes-statutory-accident-benefits-coverage-ontario-july-1-2026/fsra-auto-reform-accident-benefits-optionality-qa-insurers",
     "file": None},
]
for d in DOCS:
    d["retrieved"] = RETRIEVED

JUNK = re.compile(r"^(OAP1-EN\.\d \(\d\d-\d{4}\).*|Page \d+( of \d+)?|AF-\d+E \(\d{4}\)|© King.s Printer.*|PRINT|RESET|SAVE|Print Form|Clear Form|Save Form|"
                  r"Effective \(\d{4}-\d\d-\d\d\).*|OPCF \d+[A-Z]?\s*Page \d of \d|[ivx]+|\.)$")


def clean_lines(text):
    out = []
    for line in text.replace("\f", "\n").splitlines():
        line = re.sub(r"[ \t ]+", " ", line).strip()
        if not line or JUNK.match(line):
            continue
        out.append(line)
    return out


def join(lines):
    """Join wrapped lines into paragraphs. A line ending without sentence punctuation that is
    followed by a lowercase start is a wrap."""
    paras = []
    for line in lines:
        if paras and (re.match(r"^[a-z(]", line) and not re.match(r"^\([a-z0-9.]+\)", line)) and not paras[-1].endswith((".", ":", ";")):
            paras[-1] += " " + line
        else:
            paras.append(line)
    return "\n".join(paras)


def sec(doc, num, title, text, coverage):
    sid = f"{doc} {num}".strip()
    return {"id": sid, "doc": doc, "num": num, "title": title.strip(), "coverage": coverage, "text": text.strip()}


OAP1_COVERAGE = {"0": "General", "1": "General", "2": "Automobiles covered", "3": "Liability", "4": "Accident benefits",
                 "5": "Uninsured automobile", "6": "Direct compensation (property damage)", "7": "Loss or damage (physical damage)",
                 "8": "Statutory conditions"}


def parse_oap1(path, doc="OAP1"):
    raw = Path(path).read_text(encoding="utf-8")
    # the "2.2.3" number is printed three paragraphs above its own heading; put it back on the heading
    raw = re.sub(r"\n\f?2\.2\.3\n", "\n", raw, count=1).replace("\nOther Automobiles\n", "\n2.2.3\nOther Automobiles\n", 1)
    raw = raw.replace("Canadian funds. 1.3 Definitions", "Canadian funds.\n1.3 Definitions", 1)
    lines = clean_lines(raw)
    # drop the front matter up to "What Insurance is Required by Law" (cover + table of contents)
    start = next(i for i, l in enumerate(lines) if l == "What Insurance is Required by Law")
    lines = lines[start:]
    sections, cur = [], {"num": "0.1", "title": "What Insurance is Required by Law", "lines": []}
    in_sc = False
    head = re.compile(r"^(\d\.\d+(?:\.\d+)?)\s+([A-Z][^.]{2,90}?)(?:\s+(\d\.\d+\.\d+)\s+(.*))?$")
    i = 0
    while i < len(lines):
        l = lines[i]
        if l in ("Statutory Condition", "Where It Appears") and in_sc:
            break  # cross-reference table at the end
        if re.match(r"^Section [1-8]$", l):
            n = l.split()[1]
            if n == "8":
                in_sc = True
            sections.append(cur)
            title = "Statutory Conditions" if n == "8" else (lines[i + 1] if i + 1 < len(lines) else "")
            cur = {"num": n, "title": title, "lines": []}
            i += 2
            continue
        if in_sc:
            m = re.match(r"^(\d+(?:\.\d)?)\.$", l) or re.match(r"^(10\.1) (\(1\).*)$", l)
            if m:
                # condition title is the last short line collected before the number
                title_line = cur["lines"].pop() if cur["lines"] and len(cur["lines"][-1]) < 70 else "Condition"
                sections.append(cur)
                cur = {"num": "SC" + m.group(1), "title": title_line, "lines": []}
                if m.lastindex and m.lastindex >= 2:
                    cur["lines"].append(m.group(2))
                i += 1
                continue
        else:
            alone = re.match(r"^(\d\.\d+(?:\.\d+)?)$", l)
            if alone and i + 1 < len(lines) and len(lines[i + 1]) < 70:
                sections.append(cur)
                cur = {"num": alone.group(1), "title": lines[i + 1], "lines": []}
                i += 2
                continue
            m6 = re.match(r"^(6\.3) (Who is Covered) (In a claim.*)$", l)
            if m6:
                sections.append(cur)
                cur = {"num": "6.3", "title": m6.group(2), "lines": [m6.group(3)]}
                i += 1
                continue
            m = head.match(l)
            if m and not l.startswith("Section 4.1.1 uses"):
                sections.append(cur)
                if m.group(3):  # "6.4 How Much We Will Pay 6.4.1 Determining Fault"
                    sections.append({"num": m.group(1), "title": m.group(2), "lines": []})
                    cur = {"num": m.group(3), "title": m.group(4), "lines": []}
                else:
                    t = m.group(2)
                    rest = ""
                    # a few headings run into the body text on the same line
                    mm = re.match(r"^(Who is Covered) (In a claim.*)$", t + l[len(m.group(0)):])
                    if mm:
                        t, rest = mm.group(1), mm.group(2)
                    cur = {"num": m.group(1), "title": t, "lines": [rest] if rest else []}
                i += 1
                continue
        cur["lines"].append(l)
        i += 1
    sections.append(cur)
    out = []
    for s in sections:
        text = join(s["lines"])
        if not text and not s["num"]:
            continue
        top = s["num"].replace("SC", "8").split(".")[0] if s["num"] else "0"
        num = s["num"]
        out.append(sec(doc, num, s["title"], text, OAP1_COVERAGE.get(top, "General")))
    # the "Section N" containers often hold only a one-line lead; keep them, they are real text
    return [s for s in out if s["text"]]


def parse_numbered(path, doc, coverage, pattern, title_map=None, fix=None):
    raw = Path(path).read_text(encoding="utf-8")
    if fix:
        raw = fix(raw)
    lines = clean_lines(raw)
    out, cur, pending = [], {"num": "0", "title": "Form heading", "lines": []}, ""
    for l in lines:
        if cur["num"] != "0" and re.match(r"^[A-Z][A-Z ,]{5,60}$", l):
            pending = l.title()
            continue
        m = re.match(pattern, l)
        if m:
            out.append(cur)
            num = next(g for g in m.groups() if g).rstrip(".")
            rest = l[m.end():].strip()
            title = (title_map or {}).get(num, "")
            if not title:
                mt = re.match(r"^([A-Z][A-Za-z ,'’()-]{2,80}?)\s+-\s+(.*)$", rest)
                if mt:
                    title, rest = mt.group(1), mt.group(2)
            cur = {"num": num, "title": title or pending, "lines": [rest] if rest else []}
            pending = ""
        else:
            cur["lines"].append(l)
    out.append(cur)
    res = []
    for s_ in out:
        ls = [x for x in s_["lines"] if x]
        if ls and not s_["title"]:
            mt = re.match(r"^([A-Z][A-Za-z ,'’()-]{2,80}?) - (.*)$", ls[0])
            dm = re.match(r"^[“\"]([^”\"]+)[”\"] means", ls[0])
            if mt:
                s_["title"], ls[0] = mt.group(1), mt.group(2)
            elif dm:
                s_["title"] = "Definition: " + dm.group(1)
            elif len(ls[0]) < 70 and not ls[0].endswith((".", ",", ":")):
                s_["title"] = ls.pop(0)
        text = join(ls)
        if text:
            res.append(sec(doc, s_["num"], s_["title"] or f"Paragraph {s_['num']}", text, coverage))
    return res


def fix_28a(t):
    t = t.replace("AExcluded Driver@", "“Excluded Driver”").replace("Driver=s", "Driver’s")
    t = re.sub(r"\n\$\n+", "\n• ", t)
    return t


def fix_47r(t):
    return t


def fix_44r(t):
    return t.replace("costs. 14. For the purposes", "costs.\n14. For the purposes")


def parse_qa(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    s = next(i for i, l in enumerate(lines) if l.startswith("## Questions and answers"))
    e = next(i for i, l in enumerate(lines) if i > s and l.startswith("## Main navigation"))
    out, topic, cur, n = [], "", None, 0
    for l in lines[s + 1:e]:
        if l.startswith("## "):
            topic = l[3:].strip()
            continue
        if l.rstrip().endswith("?") and len(l) < 400:
            if cur:
                out.append(cur)
            n += 1
            cur = {"num": f"Q{n:02d}", "title": l.lstrip("*").strip(), "topic": topic, "lines": []}
        elif cur:
            cur["lines"].append(l)
    out.append(cur)
    res = []
    for q in out:
        s_ = sec("QA", q["num"], q["title"], "\n".join(q["lines"]), "Accident benefits")
        s_["topic"] = q["topic"]
        res.append(s_)
    return res


def main():
    RAW, OUT = Path(sys.argv[1]), Path(sys.argv[2])
    OUT.mkdir(exist_ok=True)
    sections = []
    sections += parse_oap1(RAW / "oap1_plain.txt")
    sections += parse_numbered(RAW / "opcf47r_plain.txt", "OPCF47R", "Accident benefits", r"^([1-3])\. ",
                               {"1": "Purpose of this Endorsement", "2": "What We Agree To", "3": "Coverages Included and/or Declined"}, fix_47r)
    sections += parse_numbered(RAW / "opcf44r_plain.txt", "OPCF44R", "Family protection (underinsured motorist)", r"^(\d{1,2}(?:\.\d{1,2})?)\.? (?=[“A-Z\"(a-z])", fix=fix_44r)
    sections += parse_numbered(RAW / "opcf20_plain.txt", "OPCF20", "Loss or damage (physical damage)", r"^(\d\.\d?)$|^(\d)\. ",
                               {"1": "Purpose of This Change", "2": "What We Will Pay", "3": "Limitations On Your Coverage"})
    sections += parse_numbered(RAW / "opcf27_plain.txt", "OPCF27", "Liability and physical damage (other automobiles)", r"^(\d(?:\.\d){0,2}\.)\s*")
    sections += parse_numbered(RAW / "opcf28a_plain.txt", "OPCF28A", "General (excluded driver)", r"^(\d)\.$|^(\d)\. ", fix=fix_28a)
    sections += parse_qa(RAW / "qa.txt")

    # de-duplicate ids (a number can repeat in a form, e.g. a table restart)
    seen = {}
    for s in sections:
        if s["id"] in seen:
            seen[s["id"]] += 1
            s["id"] += f" ({seen[s['id']]})"
        else:
            seen[s["id"]] = 1
        s["hash"] = hashlib.sha256(s["text"].encode("utf-8")).hexdigest()[:12]
        s["chars"] = len(s["text"])

    json.dump({"docs": DOCS, "sections": sections}, open(OUT / "index_raw.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    from collections import Counter
    print(len(sections), "sections", Counter(s["doc"] for s in sections))


if __name__ == "__main__":
    main()
