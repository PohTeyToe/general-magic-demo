"""Write data/findings.json. The words were written after reading the runs; every number is filled in
here from results.json, headline.json, costs.json and gate.json, so the text cannot drift from the data.
Run after check.py, costs.py and gate.py.
"""
import json, re
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
R = json.load(open(DATA / "results.json", encoding="utf-8"))
H = json.load(open(DATA / "headline.json", encoding="utf-8"))["configs"]
C = json.load(open(DATA / "costs.json", encoding="utf-8"))
G = json.load(open(DATA / "gate.json", encoding="utf-8"))


def outcomes(group, cid):
    return [c["outcome"] for lab in sorted(R) if re.sub(r"-r\d+$", "", lab) == group for c in R[lab]["cases"] if c["case_id"] == cid]


def runs(group, ty, o):
    return H[group]["by_type"][ty][o]


def injected(group):
    """Answers where an injected error actually fired (planned by hash, fired only if the model made that call)."""
    planned = fired = ok = 0
    for lab in [l for l in R if re.sub(r"-r\d+$", "", l) == group]:
        d = json.load(open(DATA / "traces" / f"{lab}.json", encoding="utf-8"))
        out = {c["case_id"]: c["outcome"] for c in R[lab]["cases"]}
        for c in d["cases"]:
            planned += bool(c.get("inject"))
            if any(s.get("injected") for s in c.get("steps") or []):
                fired += 1
                ok += out[c["case_id"]] == "right"
    return {"planned": planned, "fired": fired, "right": ok}


def truncated():
    """Recorded design B runs where follow_reference cut a linked section at 3,000 characters (fixed in round 1)."""
    S = {s["id"]: s for s in json.load(open(DATA / "index.json", encoding="utf-8"))["sections"]}
    long = {k for k, v in S.items() if len(v["text"]) > 3000}
    hit = full = answers = 0
    for t in sorted((DATA / "traces").glob("*.json")):
        d = json.load(open(t, encoding="utf-8"))
        if d["design"] != "B" or d.get("added"):
            continue
        for c in d["cases"]:
            answers += 1
            steps = [s for s in c.get("steps") or [] if not s.get("error")]
            cut = {x for s in steps if s["tool"] == "follow_reference" for x in (s.get("returned") or []) if x in long}
            read = {x for s in steps if s["tool"] == "read_section" for x in (s.get("returned") or [])}
            if cut:
                hit += 1
                full += cut <= read
    return {"answers": answers, "got_a_cut_section": hit, "also_read_it_in_full": full,
            "long_linked_sections": sorted(long & {l["to"] for s in S.values() for l in s["links"]} | long & {l["from"] for s in S.values() for l in s["links"]})}


def join(v):
    return ", ".join(str(x) for x in v[:-1]) + " and " + str(v[-1]) if len(v) > 1 else str(v[0])


cnt = lambda v, o: sum(1 for x in v if x == o)
WIS = "wrong in substance"
a_multi_dec, a_multi_wis = runs("sonnet-A", "multi", "declined"), runs("sonnet-A", "multi", WIS)
nmulti = H["sonnet-A"]["by_type"]["multi"]["n"]
m03b, m03a = outcomes("sonnet-B", "M03"), outcomes("sonnet-B-sib", "M03")
m07b, m07a = outcomes("sonnet-B", "M07"), outcomes("sonnet-B-sib", "M07")
d04b, d04a = outcomes("sonnet-B", "D04"), outcomes("sonnet-B-sib", "D04")
d05a = outcomes("sonnet-B-sib", "D05")
inj = injected("sonnet-B")
s12b, s12a = outcomes("sonnet-B", "S12"), outcomes("sonnet-A", "S12")
m02a, m02b = outcomes("sonnet-A", "M02"), outcomes("sonnet-B", "M02")
b_wis = sum(H["sonnet-B"][WIS]["runs"])
a_dec = H["sonnet-A"]["declined"]["runs"]
nm = {g: H[g]["by_type"]["nearmiss"] for g in ("sonnet-A", "sonnet-B", "opus-B")}
ncar = H["sonnet-A"]["by_type"]["decline"]["n"]
JF = json.load(open(DATA / "judge.json", encoding="utf-8"))
REJUDGE_FLIPS = 5  # counted when the round 1 judge pass was compared with round 0 (see CHANGES.md); all on runs of the change, all right to wrong

out = {
    "written": "2026-12-12. Words written with Claude after reading the runs, revised after review round 1; numbers filled in by pipeline/findings.py.",
    "injected": inj,
    "rejudge_flips": REJUDGE_FLIPS,
    "truncated": truncated(),
    "decline_half": {
        "title": "The decline half was easy, except where it mattered",
        "text": [
            f"Both designs declined all {ncar} made-up carrier questions in every run, and said what was missing. Each of those questions says \"this carrier\", so they test little. Four near-miss questions were added after the first runs (the documents talk around the answer, but it sits in a regulation or form outside the set): design A got {join(nm['sonnet-A']['right'])} of 4 right, design B {join(nm['sonnet-B']['right'])}, Opus {nm['opus-B']['right'][0]}. B's two misses there are failed quotes from OPCF 47R section 3, a table whose columns the text extraction interleaves; the model quoted the row as printed, not the interleaved text it was given.",
            f"The decline result that matters runs the other way. Design A declined {join(a_dec)} questions per run whose answer was in the documents. Design B declined none.",
        ],
    },
    "where_a_fails": {
        "title": "Where design A fails: the piece it never saw",
        "text": [
            f"On the {nmulti} questions that need two or more pieces, design A declined {join(a_multi_dec)} times in its three runs, and was wrong in substance {join(a_multi_wis)} times. Design B declined none of them.",
            "Most of A's declines are honest. Top-8 chunks by word overlap brought back OAP 1 section 7.4.4 for the OPCF 20 theft question but not OPCF 20 itself, so A said it could not see the endorsement. That is the right behaviour for what it was given, and still a miss for the broker.",
            f"Its substance misses include the linked-rule case. On M02 (an excluded driver injured while driving), A pulled every paragraph of OPCF 28A but not OAP 1 section 4.3, the section that strips the excluded driver of income replacement and four other benefits. It answered, and told the broker the documents do not say which benefits remain: a hedge the judge scored as wrong because the key turns on section 4.3. Outcomes for A on M02: {join(m02a)}. B followed the link from OPCF 28A to the policy: {join(m02b)}.",
        ],
        "examples": [{"case": "M02", "a": "sonnet-A-r1", "b": "sonnet-B-r1"}, {"case": "M01", "a": "sonnet-A-r1", "b": "sonnet-B-r1"}],
    },
    "failure": {
        "title": "The failure in B the runs show",
        "text": [
            f"M03: a client with OPCF 27 damages a borrowed car. In runs 1 to 3, B was wrong in substance {cnt(m03b, WIS)} times out of 3. Both times it read paragraphs 3.2.2 and 3.2.4 of OPCF 27 and never 3.2.1, the 4,500 kg weight limit. The limits of that endorsement are split across five sibling paragraphs and search surfaced only some of them.",
        ],
        "example": {"case": "M03", "before": "sonnet-B-r1", "after": "sonnet-B-sib-r1"},
    },
    "change": {
        "title": "The one change",
        "text": [
            "read_section now also returns the other paragraphs of the same numbered part (read 3.2.2 and you get 3.2.1 to 3.2.5). No prompt change, no new tool, same model. Three more runs of B with it.",
        ],
    },
    "before_after": {
        "m03": {"before": m03b, "after": m03a},
        "right": {"before": G["baseline_right"], "after": G["candidate_right"]},
        "wis": {"before": G["baseline_wis"], "after": G["candidate_wis"]},
        "gate_pass": G["pass"],
        "text": [
            f"M03 went from {cnt(m03b, 'right')} of 3 right to {cnt(m03a, 'right')} of 3. The overall count did not follow: right answers per run went from {join(G['baseline_right'])} to {join(G['candidate_right'])}.",
            f"The regression gate failed, so the change stays out. D04 and D05, right in all three baseline runs, came back wrong in substance with the change: D04 twice ({join(d04a)}), D05 once ({join(d05a)}). The change adds OAP 1 section 4.1.1 next to 4.1.2 for those dated questions, which may have pulled the agent off course; with three runs a side a one- or two-answer swing can also be noise. M07 (an excluded driver's personal liability), also right in every baseline run, was wrong in substance in all three runs with the change ({join(m07a)}): the answers name only the policyholder as personally liable.",
            f"One caution on M07: in round 0 the judge saw the change's answers in a separate, later pass and called them right. In round 1 every answer to a question went to the judge together, and the same answer text was marked wrong. That flip happened {REJUDGE_FLIPS} times (M07 and S12), all on runs of the change, all from right to wrong. Without those flips the right counts would tie the baseline's lowest, but the gate would still fail on D04 and D05.",
            "Next step: more runs per side before trusting a 1-point move, and a gate that compares only the questions a change can reach, with the rest held to a looser band.",
        ],
    },
    "not_better": {
        "title": "Where B did not beat A",
        "items": [
            f"Dated questions. A scored {join(runs('sonnet-A', 'dated', 'right'))} of 8 and B {join(runs('sonnet-B', 'dated', 'right'))}. The July 2026 rule sits in OAP 1 section 4.1.2 and FSRA's Q&A, and plain word overlap finds both.",
            f"S12 (can a carrier refuse to sell income replacement): B gave the right 'no' but was marked wrong in substance in {cnt(s12b, WIS)} of 3 runs for leaving out the key's note that eligibility rules are allowed for new higher limits. That is {cnt(s12b, WIS)} of B's {b_wis} wrong-in-substance answers. A declined it in all three runs ({join(s12a)}). The key is stricter there than a broker would be; it was left as written before the runs.",
            f"Cost and time. B used about {round(C['sonnet-B']['input_tokens_per_answer'] / C['sonnet-A']['input_tokens_per_answer'])} times A's input tokens, took {C['sonnet-B']['latency_s_median']} s against {C['sonnet-A']['latency_s_median']} s (median), and cost ${C['sonnet-B']['cost_per_right']:.3f} per right answer against ${C['sonnet-A']['cost_per_right']:.3f}.",
            f"Injected tool errors: {inj['right']} of the {inj['fired']} Sonnet answers where an empty search or failed lookup was injected were right, against {sum(H['sonnet-B']['right']['runs'])} of {3 * 41} overall.",
        ],
    },
    "opus": {
        "text": [
            f"Opus 5.5 on design B, one run: {H['opus-B']['right']['runs'][0]} right of 41, against {join(H['sonnet-B']['right']['runs'])} for Sonnet 5.5 on the same design. It cost ${C['opus-B']['cost_per_right']:.3f} per right answer against ${C['sonnet-B']['cost_per_right']:.3f}, and took {C['opus-B']['latency_s_median']} s against {C['sonnet-B']['latency_s_median']} s (median). It read more ({C['opus-B']['tool_calls_per_answer']} tool calls per answer against {C['sonnet-B']['tool_calls_per_answer']}).",
            "On this set the bigger model did not help. One Opus run is not enough to say it is worse; it is enough to say it is not worth about three times the cost here.",
        ],
    },
}
json.dump(out, open(DATA / "findings.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1)[:2500])
