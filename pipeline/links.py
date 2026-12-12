"""Add "changed by" and "refers to" links to the section index.

Two sources:
  1. Code: explicit references in the text ("section 7.4.4 of your policy", "Section 5 ... of the Policy",
     "subsection 2.2.4", "OPCF 47R").
  2. Hand: links a reader sees but the text does not spell out with a section number. Each was checked
     by reading both sections.
Run: python -I pipeline/links.py data/index_raw.json data/index.json
"""
import json, re, sys

src, dst = sys.argv[1], sys.argv[2]
idx = json.load(open(src, encoding="utf-8"))
S = {s["id"]: s for s in idx["sections"]}
links = []


def add(frm, to, kind, note, found_by):
    assert frm in S and to in S, (frm, to)
    if frm == to or any(l["from"] == frm and l["to"] == to for l in links):
        return
    links.append({"from": frm, "to": to, "kind": kind, "note": note, "found_by": found_by})


def oap1_target(num):
    """Most specific OAP 1 section id that exists for a reference like 7.4.4 or 5."""
    while num:
        if f"OAP1 {num}" in S:
            return f"OAP1 {num}"
        num = num.rsplit(".", 1)[0] if "." in num else ""
    return None


# 1. references found by code
for s in idx["sections"]:
    t = s["text"]
    if s["doc"].startswith("OPCF"):
        for m in re.finditer(r"[Ss]ections? (\d(?:\.\d+){0,2})(?:,? (?:and )?(\d\.\d+(?:\.\d+)?))*[^.]{0,60}?of (?:your|the) [Pp]olicy", t):
            for num in re.findall(r"\d(?:\.\d+){0,2}", m.group(0)):
                tgt = oap1_target(num)
                if tgt:
                    kind = "changes" if re.search(r"replaces|instead", t[max(0, m.start() - 80):m.end() + 40]) else "refers to"
                    add(s["id"], tgt, kind, f"Text says: \"{m.group(0)[:90]}\"", "code: text reference")
        for m in re.finditer(r'Section (\d), "[^"]+"(?: of the Policy| of your policy)?', t):
            tgt = oap1_target(m.group(1))
            if tgt:
                add(s["id"], tgt, "refers to", f"Text says: \"{m.group(0)}\"", "code: text reference")
    if s["doc"] == "OAP1":
        for m in re.finditer(r"(?:subsection|Section) (\d\.\d+(?:\.\d+)?)", t):
            tgt = oap1_target(m.group(1))
            if tgt and tgt != s["id"]:
                add(s["id"], tgt, "refers to", f"Text says: \"{m.group(0)}\"", "code: text reference")
    if s["doc"] == "QA" and re.search(r"OPCF ?47R", t + s["title"]):
        add(s["id"], "OPCF47R 3", "explains", "FSRA guidance on how OPCF 47R is used", "code: names OPCF 47R")

# 2. links checked by hand (both sections read)
HAND = [
    ("OPCF20 1", "OAP1 7.4.4", "changes", "OPCF 20 replaces the policy's Loss of Use Due to Theft benefit (72 hours, $900)"),
    ("OPCF20 3.2", "OAP1 7.4.4", "changes", "Theft reimbursement starts 12:01 a.m. the day after the report, not 72 hours after"),
    ("OPCF20 2.3", "OAP1 7.4.4", "changes", "For theft of the whole car, OPCF 20 replaces 7.4.4 but pays no less than its limits"),
    ("OPCF47R 3", "OAP1 4.1.2", "changes", "Records which optional accident benefits were bought or declined"),
    ("OPCF47R 2", "OAP1 4.1.2", "changes", "Lets covered persons claim purchased optional benefits despite the s. 268 priority rules"),
    ("QA Q17", "OAP1 4.1.2", "explains", "No time limit on renewing with pre-July 2026 coverage until a written change"),
    ("QA Q18", "OAP1 4.1.2", "explains", "After opting out, only post-July 2026 coverages and limits are available"),
    ("QA Q06", "OAP1 4.1.2", "explains", "Who optional benefits apply to; applies to all customers from July 1, 2026"),
    ("QA Q07", "OPCF47R 3", "explains", "When OPCF 47R is added to policies that started before July 1, 2026"),
    ("QA Q21", "OAP1 4.1.2", "explains", "Midterm optional benefit changes before renewal"),
    ("QA Q25", "OAP1 4.1.2", "explains", "How caregiver and housekeeping coverage carries over at renewal"),
    ("QA Q23", "OAP1 4.1.2", "explains", "Caregiver and housekeeping: what changed on July 1, 2026"),
    ("QA Q03", "OAP1 4.1.2", "explains", "Named insured, deemed named insured and listed driver for optional benefits"),
    ("QA Q31", "OAP1 4.1.2", "explains", "Insurers may not add underwriting decline rules for optional benefits"),
    ("OPCF28A 2", "OAP1 1.8.2", "changes", "Names the excluded driver the policy's exclusion applies to"),
    ("OPCF28A 2", "OAP1 4.3", "changes", "Excluded driver loses most optional accident benefits under 4.3"),
    ("OPCF28A 2", "OAP1 2.2.2", "changes", "Exclusion also applies to temporary substitute automobiles"),
    ("OPCF28A 2", "OAP1 2.2.1", "changes", "Exclusion also applies to newly acquired automobiles"),
    ("OPCF27 3.1", "OAP1 3.5.1", "changes", "Covers damage to a non-owned car in your care, custody or control, which 3.5.1 excludes"),
    ("OPCF27 4.1", "OAP1 2.2.3", "changes", "Extends other-automobile coverage to the persons named on the endorsement"),
    ("OPCF27 4.2", "OAP1 2.2.4", "changes", "Redefines other automobile, including heavy rentals for personal use up to 7 days"),
    ("OPCF44R 3", "OAP1 5.7.1", "changes", "Family protection pays above the uninsured automobile minimum limits"),
    ("OPCF44R 1.5", "OAP1 5.1.2", "refers to", "An uninsured automobile as defined in Section 5 counts as inadequately insured"),
    ("OPCF44R 9", "OAP1 5.6.2", "refers to", "Amount recoverable is decided by the Section 5 procedures (agreement, arbitration, court)"),
    ("OPCF44R 9", "OAP1 5.6.1", "refers to", "Section 5 settlement by agreement"),
    ("OPCF44R 9", "OAP1 5.6.3", "refers to", "Section 5 settlement in court"),
    ("OAP1 6.4.2", "OAP1 7.3", "refers to", "Fault split between DC-PD and Collision deductibles"),
    ("OAP1 7.4.3", "OAP1 2.2.2", "refers to", "Damage to a temporary substitute automobile"),
]
for frm, to, kind, note in HAND:
    add(frm, to, kind, note, "hand: both sections read")

for s in idx["sections"]:
    s["links"] = [l for l in links if l["from"] == s["id"] or l["to"] == s["id"]]
idx["links"] = links
json.dump(idx, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
from collections import Counter
print(len(links), "links", Counter(l["found_by"] for l in links), Counter(l["kind"] for l in links))
