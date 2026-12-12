# Cite or Decline

An eval of sourced answers on Ontario's public auto insurance forms. Built by Abdallah Safi
(github.com/PohTeyToe).

General Magic's October 2026 post, "Our insurance-specific AI beats the market on accuracy and
speed", says that knowing when there isn't enough information to answer is as important as
answering, and that its scoring marked a decline as wrong. This repo measures the other half. It
asks 41 broker-style questions of the FSRA standard auto policy (OAP 1), five endorsements and
FSRA's guidance on the July 2026 accident benefits changes. Every citation is checked against the
source text by code, and a decline counts as right when the documents don't hold the answer.

It compares two retrieval designs on the same model:

- **A.** BM25 picks the top 8 chunks of 900 characters and pastes them into the prompt.
- **B.** The model gets three tools over a section index (`search`, `read_section`,
  `follow_reference`), where each section knows which other sections change it.

Sonnet 5.5 ran each design three times. Opus 5.5 ran design B once, and design B with one change
(sibling paragraphs returned with each read) ran three times. That makes 10 runs and 410 answers.
The change failed the regression gate, so it was not adopted.

This is not General Magic's system, data or carriers, and they did not ask for it. Nothing here is
coverage advice.

## Run it

```
npm install
npm run dev        # http://localhost:9000
npm run build
npm run preview    # serves dist/ on port 9000
```

The site is static. It reads `data/*.json` at build time and needs no keys or server.

## Rebuild the data

The pipeline is Python 3 with no third-party packages, plus `pdftotext` (poppler) and the Claude
Code CLI. The source PDFs and their `pdftotext -enc UTF-8` output go in `raw/`, which is git-ignored. `data/SOURCES.md` lists every URL.

```
python -I pipeline/build_index.py raw data                      # -> data/index_raw.json
python -I pipeline/links.py data/index_raw.json data/index.json  # sections + links
bash pipeline/run_all.sh           # every run -> data/traces/<label>.json
python pipeline/judge.py           # Opus substance verdicts -> data/judge.json
python pipeline/check.py           # quote, source, condition and decline checks -> data/results*.json
python pipeline/costs.py           # -> data/costs.json
python pipeline/gate.py            # -> data/gate.json, exits 1 on a fail
python pipeline/diff_editions.py   # -> data/edition_diff.json
python pipeline/findings.py        # -> data/findings.json
```

`pipeline/run_eval.py` calls `claude -p` with a replaced system prompt, no built-in tools, a JSON
schema for the answer and, for design B, the stdio tool server in `pipeline/mcp_server.py`. Run
it from a directory with no CLAUDE.md so nothing else gets into the prompt.

## Real and mock

- **Real.** The FSRA forms and guidance as published. The 410 model answers, with full traces,
  tokens, timings and cost from the CLI's usage report. Every check result, computed by code.
  The quotes from General Magic's post, matched word for word against the page by code
  (`data/blog_quotes.json`).
- **Written for this demo.** The 41 questions and answer keys (`data/cases.json`), committed
  before the first run. The hand links in the index and their notes. The 20 hand labels used to
  check the judge, committed before it ran.
- **Mock.** The 8 "carrier manual" questions (`mock: true`). No carrier is named, and the right
  answer is to decline and say what is missing. The page labels them.

## What was cut, and why

- **The SABS regulation (O. Reg. 34/10).** Ontario e-Laws serves it through a script that could
  not be fetched cleanly, so questions that need its numbers are not in the set. OAP 1 section
  4.1 says the regulation prevails over the policy wording.
- **A clean before and after for the July 30, 2026 edit.** The printing of OAP 1 from before
  that edit could not be found. The edition diff runs from the July 2025 edition instead, so it
  spans both 2026 changes and cannot separate them.
- **Expert answer keys.** The keys and hand labels were written by the build agent from the
  documents and have not been checked by an underwriter or a licensed broker.
- **More Opus runs.** Opus 5.5 ran once because it cost about three times as much per right
  answer and did not score higher. One run says nothing about whether it is worse.
- **Embeddings.** Both designs retrieve with BM25, so the comparison is about what gets
  retrieved and how, not about the embedding model.

## Limits

41 questions is a small set: one question moves a score by 2.4 points. Three runs per design show
the noise but don't remove it. Costs are list-price estimates from the CLI's own report.
