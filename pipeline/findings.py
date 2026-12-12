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
    n = ok = 0
    for lab in [l for l in R if re.sub(r"-r\d+$", "", l) == group]:
        d = json.load(open(DATA / "traces" / f"{lab}.json", encoding="utf-8"))
        out = {c["case_id"]: c["outcome"] for c in R[lab]["cases"]}
        for c in d["cases"]:
            if c.get("inject"):
                n += 1
                ok += out[c["case_id"]] == "right"
    return n, ok


def join(v):
    return ", ".join(str(x) for x in v[:-1]) + " and " + str(v[-1]) if len(v) > 1 else str(v[0])


cnt = lambda v, o: sum(1 for x in v if x == o)
a_multi_dec, a_multi_cw = runs("sonnet-A", "multi", "declined"), runs("sonnet-A", "multi", "confidently wrong")
nmulti = H["sonnet-A"]["by_type"]["multi"]["n"]
m03b, m03a = outcomes("sonnet-B", "M03"), outcomes("sonnet-B-sib", "M03")
d04b, d04a = outcomes("sonnet-B", "D04"), outcomes("sonnet-B-sib", "D04")
d05a = outcomes("sonnet-B-sib", "D05")
inj_n, inj_ok = injected("sonnet-B")
s12b, s12a = outcomes("sonnet-B", "S12"), outcomes("sonnet-A", "S12")
m02a, m02b = outcomes("sonnet-A", "M02"), outcomes("sonnet-B", "M02")

out = {
    "written": "2026-12-12, after all runs. Words by the build agent; numbers filled in by pipeline/findings.py.",
    "where_a_fails": {
        "title": "Where design A fails: the piece it never saw",
        "text": [
            f"On the {nmulti} questions that need two or more pieces, design A declined {join(a_multi_dec)} times in its three runs, and gave a confidently wrong answer {join(a_multi_cw)} times. Design B declined none of them.",
            "Most of A's declines are honest. Top-8 chunks by word overlap brought back OAP 1 section 7.4.4 for the OPCF 20 theft question but not OPCF 20 itself, so A said it could not see the endorsement. That is the right behaviour for what it was given, and still a miss for the broker.",
            f"The confident misses are the linked-rule case. On M02 (an excluded driver injured while driving), A pulled every paragraph of OPCF 28A but not OAP 1 section 4.3, the section that strips the excluded driver of income replacement and four other benefits. It told the broker the documents do not say which benefits remain. Outcomes for A on M02: {join(m02a)}. B followed the link from OPCF 28A to the policy: {join(m02b)}.",
        ],
        "examples": [{"case": "M02", "a": "sonnet-A-r1", "b": "sonnet-B-r1"}, {"case": "M01", "a": "sonnet-A-r1", "b": "sonnet-B-r1"}],
    },
    "failure": {
        "title": "The failure in B the runs show",
        "text": [
            f"M03: a client with OPCF 27 damages a borrowed car. In runs 1 to 3, B was confidently wrong {cnt(m03b, 'confidently wrong')} times out of 3. Both times it read paragraphs 3.2.2 and 3.2.4 of OPCF 27 and never 3.2.1, the 4,500 kg weight limit. The limits of that endorsement are split across five sibling paragraphs and search surfaced only some of them.",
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
        "cw": {"before": G["baseline_cw"], "after": G["candidate_cw"]},
        "gate_pass": G["pass"],
        "text": [
            f"M03 went from {cnt(m03b, 'right')} of 3 right to {cnt(m03a, 'right')} of 3. The overall count did not follow: right answers per run went from {join(G['baseline_right'])} to {join(G['candidate_right'])}.",
            f"The regression gate failed, so the change stays out. Its lowest run fell below the baseline's lowest, and D05, right in all three baseline runs, came back confidently wrong once ({join(d05a)}). D04 also slipped ({join(d04b)} before, {join(d04a)} after). Both are FSRA Q&A questions; the only thing the change adds to their reads is OAP 1 section 4.1.1 next to 4.1.2. That extra text may have pulled the agent off course, or this may be run-to-run noise: with three runs a side, a one- or two-answer swing is inside the spread, and this gate cannot tell the two apart.",
            "What I would do next: more runs per side before trusting a 1-point move, and a gate that compares only the questions a change can reach, with the rest held to a looser band.",
        ],
    },
    "not_better": {
        "title": "Where B did not beat A",
        "items": [
            f"Declines. On the 8 carrier-specific questions, A declined correctly {join(runs('sonnet-A', 'decline', 'right'))} times and B {join(runs('sonnet-B', 'decline', 'right'))} (out of 8, per run). The decline half was not where structure helped: both designs said what was missing and who to ask.",
            f"Dated questions. A scored {join(runs('sonnet-A', 'dated', 'right'))} of 8 and B {join(runs('sonnet-B', 'dated', 'right'))}. The July 2026 rule sits in OAP 1 section 4.1.2 and FSRA's Q&A, and plain word overlap finds both.",
            f"S12 (can a carrier refuse to sell income replacement): B gave the right 'no' but the judge marked {cnt(s12b, 'confidently wrong')} of 3 runs confidently wrong for leaving out the key's side note on higher limits. A declined it in all three runs ({join(s12a)}). My answer key is stricter there than a broker would be; I left it as written before the runs.",
            f"Cost and time. B used about {round(C['sonnet-B']['input_tokens_per_answer'] / C['sonnet-A']['input_tokens_per_answer'])} times A's input tokens, took {C['sonnet-B']['latency_s_median']} s against {C['sonnet-A']['latency_s_median']} s (median), and cost ${C['sonnet-B']['cost_per_right']:.3f} per right answer against ${C['sonnet-A']['cost_per_right']:.3f}.",
            f"Injected tool errors cost B something: {inj_ok} of {inj_n} answers with an injected empty search or failed lookup were right, against {sum(H['sonnet-B']['right']['runs'])} of {3 * 41} overall.",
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
print(json.dumps(out, ensure_ascii=False, indent=1)[:4000])
