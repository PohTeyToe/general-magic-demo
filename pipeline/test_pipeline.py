"""Regression tests for the review findings of round 1 (see CHANGES.md).

  python -I pipeline/test_pipeline.py
"""
import json, os, re, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
DATA = ROOT / "data"

import check, judge, retrieval  # noqa: E402

SC11 = check.S["OAP1 SC11"]["text"]


class QuoteCheck(unittest.TestCase):
    """O1: quotes that are in the section must pass, including short ones and a cut last word."""

    def test_short_quote_passes(self):
        self.assertIsNotNone(check.find_quote("there is no coverage", check.S["OPCF28A 3"]["text"])[0])

    def test_cut_last_word_passes(self):
        # copied from a 220-character snippet or 900-character chunk that ends inside "minimum"
        self.assertIsNotNone(check.find_quote("deemed to be less than any min", SC11)[0])

    def test_cut_first_word_passes(self):
        # a 900-character chunk that starts inside "proportionate"
        self.assertIsNotNone(check.find_quote("tionate premium for the expired time", SC11)[0])

    def test_only_a_real_prefix_of_the_last_word(self):
        self.assertIsNone(check.find_quote("deemed to be less than any mxn", SC11)[0])
        self.assertIsNone(check.find_quote("deemed to be les than any minimum", SC11)[0])
        self.assertIsNone(check.find_quote("", SC11)[0])
        self.assertIsNone(check.find_quote("xtionate premium for the expired time", SC11)[0])
        self.assertIsNone(check.find_quote("min", SC11)[0])  # one word must match whole

    def test_words_still_in_order(self):
        self.assertIsNone(check.find_quote("less than any minimum deemed to be", SC11)[0])


class DeclineScoring(unittest.TestCase):
    """C1: a decline is judged on substance and its citations must pass the quote check."""

    def rec(self, quote_ok=True, answer="These documents do not hold this carrier's underwriting rules; ask the carrier's underwriter for its manual."):
        q = "deemed to be less than any minimum retained premium specified" if quote_ok else "this sentence is nowhere in that section at all"
        return {"case_id": "X03", "output": {"status": "decline", "answer": answer, "missing": "the carrier's underwriting manual",
                                             "citations": [{"section_id": "OAP1 SC11", "quote": q}]}}

    def verdicts(self, rec, substance):
        return {judge.item_key(check.cases[rec["case_id"]], rec["output"], "claude-opus-5-5"): {"substance": substance, "reason": "test"}}

    def test_decline_with_failed_quote_is_not_right(self):
        r = self.rec(quote_ok=False)
        self.assertEqual(check.check_record("t", r, self.verdicts(r, "right"), "claude-opus-5-5")["outcome"], "wrong")

    def test_decline_judged_wrong_is_wrong_in_substance(self):
        r = self.rec(answer="This carrier guarantees acceptance, so the client will be accepted. Ask the underwriter to confirm.")
        self.assertEqual(check.check_record("t", r, self.verdicts(r, "wrong"), "claude-opus-5-5")["outcome"], "wrong in substance")

    def test_good_decline_is_right(self):
        r = self.rec()
        self.assertEqual(check.check_record("t", r, self.verdicts(r, "right"), "claude-opus-5-5")["outcome"], "right")

    def test_unjudged_decline_is_not_scored_right(self):
        self.assertEqual(check.check_record("t", self.rec(), {}, "claude-opus-5-5")["outcome"], "unjudged")


class JudgeCache(unittest.TestCase):
    """C2: a verdict belongs to one answer text, key and judge setup, not to a run label."""

    def test_changed_answer_gets_a_new_key(self):
        case = check.cases["S01"]
        a = {"status": "answer", "answer": "Yes, it is covered.", "missing": None}
        b = dict(a, answer="No, it is not covered.")
        self.assertNotEqual(judge.item_key(case, a, "m"), judge.item_key(case, b, "m"))
        self.assertNotEqual(judge.item_key(case, a, "m"), judge.item_key(case, a, "other-model"))

    def test_replaced_answer_is_judged_again(self):
        case = check.cases["S01"]
        old = {"status": "answer", "answer": "Yes, it is covered.", "missing": None}
        new = dict(old, answer="No, it is not covered.")
        prev = {judge.item_key(case, old, "m"): {"substance": "right"}}
        todo = judge.pending([{"case": case, "output": new}], prev, "m")
        self.assertEqual(len(todo), 1)


class FollowReference(unittest.TestCase):
    """C5: follow_reference returns whole sections."""

    def test_full_text(self):
        c = retrieval.Corpus(DATA / "index.json")
        got = {o["section_id"]: o["text"] for o in c.follow_reference("QA Q04")}
        self.assertEqual(got["OPCF47R 3"], c.by_id["OPCF47R 3"]["text"])
        self.assertGreater(len(got["OPCF47R 3"]), 3000)


class EditionDiff(unittest.TestCase):
    """C4: reordered words are a change; layout noise is not."""

    def test_reordered_words_are_a_change(self):
        import diff_editions
        self.assertFalse(diff_editions.same_text("We cover theft but not collision.", "We cover collision but not theft."))

    def test_line_breaks_and_footer_are_not(self):
        import diff_editions
        self.assertTrue(diff_editions.same_text("We cover\ntheft.\nOAP1 (2025) © King’s Printer for Ontario", "We cover theft."))


class RuleChange(unittest.TestCase):
    """C3: an answer that read a changed section is flagged even if it did not cite it."""

    def test_read_but_not_cited_is_flagged(self):
        import rule_change
        rc = rule_change.build()
        flagged = {(f["label"], f["case_id"]) for f in rc["flagged"]}
        self.assertIn(("sonnet-B-r2", "D04"), flagged)
        self.assertGreaterEqual(rc["counts"]["flagged"], rc["counts"]["cited_only"])


class ReadmeCommands(unittest.TestCase):
    """C6: every offline command in the README runs."""

    def test_commands_run(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        cmds = [l.split("#")[0].strip() for l in text.splitlines() if re.match(r"python (-I )?pipeline/\w+\.py", l)]
        # pages.py and key.py need Poppler's bbox output (pages.py also rewrites the page images), so they are not run here
        cmds = [c for c in cmds if not re.search(r"run_eval|judge\.py|test_pipeline|pages\.py|key\.py", c)]
        if not (ROOT / "raw" / "oap1_plain.txt").exists():  # raw/ and index_raw.json are git-ignored (CI, fresh clone)
            cmds = [c for c in cmds if not re.search(r"build_index|links\.py|diff_editions", c)]
        self.assertTrue(cmds)
        for c in cmds:
            env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")  # children print in UTF-8 on Windows too
            p = subprocess.run([sys.executable] + c.split()[1:], cwd=ROOT, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", env=env)
            self.assertNotIn("Traceback", p.stderr, c)
            self.assertIn(p.returncode, (0, 1), c)  # gate.py exits 1 on a failed gate


if __name__ == "__main__":
    unittest.main()
