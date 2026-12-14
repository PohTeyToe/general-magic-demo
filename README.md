# Cite or Decline

Cite or decline, on Ontario's public auto insurance forms. Built by Abdallah Safi
(github.com/PohTeyToe). Site: https://general-magic-demo.vercel.app

Ask a question about Ontario's public auto insurance forms and see the clause that answers it, drawn
on the real FSRA page, or the clause that sends you elsewhere. General Magic's October 2026 post, "Our
insurance-specific AI beats the market on accuracy and speed", says knowing when there isn't enough
information to answer is as important as answering. This repo tests that half on purpose.

**The first screen.** A question types in, the FSRA form page scrolls to the clause, and a highlighter
(a cite) or a red pen (a decline) marks it. The page images are the FSRA PDFs rendered as they are;
`pipeline/pages.py` lines up each section's text with the PDF's own words to find where each sentence
sits on the page.

**Ten traps** (`data/hard.json`, drafted with Claude on 2026-12-13, before their runs). Each sounds answerable
and the forms talk about it, but the fact is elsewhere: OPCF 20's daily limit is a blank on the form,
"the standard Collision deductible" is a worked example, fault on a rear-end sits in the Fault
Determination Rules. Claude ran each one 7 times (Sonnet 5.5 on designs A and B three times each, Opus
5.5 on B once). All 70 answers declined. 59 quoted the clause that sends you elsewhere, scored by code
with no model judge (`pipeline/key.py`, `data/hard_results.json`): a quote counts when its words overlap
at least half of the trap's clause.

**The traced key** (`data/key.json`). 38 of the 45 earlier questions are pinned to the clause or
clauses that hold the answer, quoted word for word; the 7 carrier questions without a pin have no
clause to point to. `pipeline/key.py` exits 1 if a quote's words are not in its section, and places
each one on its page. The pins were chosen by reading the forms after the runs. The scores below still
use the original Claude-written key and a model judge; the pins let anyone check that key against
the form.

**Ask your own** (`src/engine.ts`). In the browser, no model: BM25 over the forms' sentences, then
decline rules (a blank on the form, a carrier's own rules, a price, how the car is used for work, a
place the forms do not name, fault, an accident benefit amount or definition, the client's own amount,
a figure from a worked example, nothing close, too few shared words). It points at a clause; it does
not write an answer. Tested question by question in `tests/engine.test.mts`.

**The answer half** (recorded 2026-12-12). 41 broker-style questions on the FSRA standard auto policy
(OAP 1), five endorsements and FSRA's guidance on the July 2026 accident benefits changes. Every
citation is checked against the source text by code, and a decline counts as right when the documents
don't hold the answer. Two retrieval designs on the same model:

- **A.** BM25 picks the top 8 chunks of 900 characters and pastes them into the prompt. A simple
  stand-in for the naive RAG baseline the post describes, not a copy of their setup.
- **B.** The model gets three tools over a section index (`search`, `read_section`,
  `follow_reference`), where each section knows which other sections change it.

Sonnet 5.5 ran each design three times. Opus 5.5 ran design B once, and design B with one change
(sibling paragraphs returned with each read) ran three times. That makes 10 runs and 410 answers
on the 41 questions. Right answers per run: A 27, 28, 29; B 38, 41, 39; Opus on B 38; B with the
change 37, 37, 38. The change failed the regression gate, so it was not adopted. Both designs declined
all 8 made-up carrier questions in every run, which is why the traps exist.

This is not General Magic's system, data or carriers, and they did not ask for it. Nothing here is
coverage advice. `CHANGES.md` lists what review round 1 changed in the 41-question eval, with the
numbers before and after.

## Run it

```
npm install
npm run dev        # http://localhost:9000
npm run build
npm run preview    # serves dist/ on port 9000
npm test           # the in-browser engine and the first screen's data
```

The site is static. It reads `data/*.json` at build time and `public/data/*.json` plus the page images
in `public/pages/` at run time. No keys, no server, no model call.

## Rebuild the data

The pipeline is Python 3 with no third-party packages, plus `pdftotext` (poppler) and the Claude
Code CLI. The source PDFs and their `pdftotext -enc UTF-8` output go in `raw/`, which is
git-ignored. `data/SOURCES.md` lists every URL.

```
python -I pipeline/build_index.py raw data                      # -> data/index_raw.json
python -I pipeline/links.py data/index_raw.json data/index.json  # sections + links
bash pipeline/run_all.sh                                         # the first runs -> data/traces/<label>.json
bash pipeline/run_added.sh                                       # near misses -> data/traces/<label>.added.json
python -I pipeline/judge.py --model claude-opus-5-5              # substance verdicts -> data/judge.json
python -I pipeline/check.py                                      # all code checks -> data/results*.json, headline.json
python -I pipeline/costs.py                                      # -> data/costs.json
python -I pipeline/gate.py sonnet-B sonnet-B-sib                 # -> data/gate.json, exits 1 on a fail
python -I pipeline/diff_editions.py raw data                     # -> data/edition_diff.json
python -I pipeline/rule_change.py                                # -> data/rule_change.json
python -I pipeline/findings.py                                   # -> data/findings.json
python -I pipeline/test_pipeline.py                              # regression tests
bash pipeline/run_hard.sh                                        # the ten traps -> data/traces_hard/<label>.hard.json
python -I pipeline/pages.py raw public                           # page images + sentence positions (poppler, Pillow)
python -I pipeline/key.py raw                                    # checks the key, scores the traps -> data/pins.json,
                                                                 #   data/hard_results.json, public/data/stage.json
```

`pipeline/run_eval.py` calls `claude -p` with a replaced system prompt, no built-in tools, a JSON
schema for the answer and, for design B, the stdio tool server in `pipeline/mcp_server.py`. Run
it from a directory with no CLAUDE.md so nothing else gets into the prompt. The judge caches each
verdict under a hash of the answer, the key and its own setup, so rerunning it only judges
answers it has not seen.

## Real and mock

- **Real.** The FSRA forms and guidance as published. The 508 model answers (438 on the 41 questions and the near misses, 70 on the traps), with full traces,
  tokens, timings and cost from the CLI's usage report. Every check result, computed by code.
  The quotes from General Magic's post, matched word for word against the page by code
  (`data/blog_quotes.json`).
- **Written for this demo, with Claude.** The 10 traps and the clause each one points to
  (`data/hard.json`), written before their runs. The clause pins for the earlier questions
  (`data/key.json`), chosen after the runs. The 41 questions and answer keys (`data/cases.json`),
  committed before the first run, and the 4 near misses, committed before their own runs. The
  hand-added links in the index and their notes. The 20 reference labels used to check the judge
  (`data/reference_labels.json`), committed before it first ran: a model checking a model, not an
  underwriter.
- **Mock.** The 8 "carrier manual" questions (`mock: true`). No carrier is named, and the right
  answer is to decline and say what is missing. The page labels them.

## What was cut, and why

- **The SABS regulation (O. Reg. 34/10).** Ontario e-Laws serves it through a script that could
  not be fetched cleanly, so questions that need its numbers are not in the 41. Two near misses
  ask for them on purpose. OAP 1 section 4.1 says the regulation prevails over the policy wording.
- **A clean before and after for the July 30, 2026 edit.** The printing of OAP 1 from before
  that edit could not be found. The edition diff runs from the July 2025 edition instead, so it
  spans both 2026 changes and cannot separate them.
- **Expert answer keys.** The keys, clause pins and reference labels were written with Claude from the
  documents and have not been checked by an underwriter or a licensed broker.
- **A rerun of the recorded design B runs.** Those runs used a `follow_reference` that cut linked
  sections at 3,000 characters (33 of 287 answers got a cut section). The tool is fixed and the
  near-miss runs used the fix; the recorded runs were not re-run, and the page says so.
- **More Opus runs.** Opus 5.5 ran once because it cost about three times as much per right
  answer and did not score higher. One run says nothing about whether it is worse.
- **Embeddings.** Both designs retrieve with BM25, so the comparison is about what gets
  retrieved and how, not about the embedding model.

## Limits

41 questions is a small set: one question moves a score by 2.4 points. Three runs per design show
the noise but don't remove it. Judge verdicts are not perfectly stable: judging every answer in
one pass flipped 5 verdicts on unchanged answers. Costs are list-price estimates from the CLI's
own report.
