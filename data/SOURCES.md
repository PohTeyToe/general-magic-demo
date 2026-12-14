# Sources

Everything was retrieved on 2026-12-12. FSRA's site sits behind a bot check, so pages and PDFs were fetched
with curl and a normal browser user agent. The PDFs are not kept in this repository, but each page is, as an image (`public/pages/`, rendered by
`pipeline/pages.py`, 2026-12-13); the section text the site
shows was extracted from them with `pdftotext` (`pipeline/build_index.py`) and each document links to its source.

## Collected (public)

| Document | Edition | Page | File |
| --- | --- | --- | --- |
| OAP 1: Ontario Automobile Policy, Owner's Policy | OAP 1-EN.5 (07-2026), updated 2026-07-30 | https://www.fsrao.ca/oap-1-ontario-automobile-policy-owners-policy | https://www.fsrao.ca/media/28946/download |
| OPCF 47R: Optional accident benefits coverage & priority of payment | AF-162E (2026), updated 2026-07-01 | https://www.fsrao.ca/opcf-47r-optional-accident-benefits-coverage-priority-payment | https://www.fsrao.ca/media/28276/download |
| OPCF 44R: Family Protection Coverage | AF-097E (2026), updated 2026-07-01 | https://www.fsrao.ca/opcf-44r-family-protection-coverage | https://www.fsrao.ca/media/28621/download |
| OPCF 20: Coverage for Transportation Replacement | AF-142E, 1994-02-21 | https://www.fsrao.ca/opcf-20-coverage-transportation-replacement | https://www.fsrao.ca/media/6431/download |
| OPCF 27: Liability for Damage to Non-Owned Automobile(s) ... | AF-137E, 2010-09-01 | https://www.fsrao.ca/opcf-27-liability-damage-non-owned-automobiles-and-other-coverages-when-insured-persons-drive-rent-or-lease-other-automobiles | https://www.fsrao.ca/media/6411/download |
| OPCF 28A: Excluded Driver | June 1/2005 | https://www.fsrao.ca/opcf-28a-excluded-driver | https://www.fsrao.ca/media/6261/download |
| FSRA auto reform accident benefits optionality Q&A for Insurers | updated October 14, 2026 | https://www.fsrao.ca/industry/auto-insurance/changes-statutory-accident-benefits-coverage-ontario-july-1-2026/fsra-auto-reform-accident-benefits-optionality-qa-insurers | (web page) |
| OAP 1, previous edition (approved for use on or after July 1, 2025) | used only for the edition diff | found via the Wayback Machine copy of the OAP 1 page from 2026-01-26 | https://www.fsrao.ca/media/14931/download |
| FSRA forms list for the July 1, 2026 changes | used to find the forms above | https://www.fsrao.ca/industry/auto-insurance/changes-statutory-accident-benefits-coverage-ontario-july-1-2026 | |
| General Magic, "Our insurance-specific AI beats the market on accuracy and speed" (Oct 29, 2026) | quoted on the first screen | https://generalmagic.inc/blog/insurance-specific-ai | quotes checked by code: `data/blog_quotes.json` |

Not collected: the SABS regulation (O. Reg. 34/10) on Ontario e-Laws, which serves the text through a script.

## Built by code from the collected material

- `index.json`: 226 sections with coverage tags, text hashes and links (`pipeline/build_index.py`, `pipeline/links.py`).
  Links are either found in the text ("section 7.4.4 of your policy") or added by hand after reading both sections;
  each says which. The link notes are our wording and are never shown to the model.
- `edition_diff.json`: OAP 1 July 2025 edition against the current edition, section by section, word order kept (`pipeline/diff_editions.py`).
- `rule_change.json`: which stored answers cited, read, saw in a snippet, or cite a link to a changed section (`pipeline/rule_change.py`).
- `results.json`, `results/*.json`, `outcomes.json`, `headline.json`: every code check and score (`pipeline/check.py`).
- `costs.json`: tokens, time and cost from the CLI's usage report (`pipeline/costs.py`).
- `gate.json`: the regression gate on the one change (`pipeline/gate.py`).
- `findings.json`: words written after the runs; numbers filled in from the files above (`pipeline/findings.py`).

## Written for the demo

- `hard.json`: 10 trap questions, drafted with Claude on 2026-12-13, before their runs. Each names the clause that sends
  the reader elsewhere and where the fact really lives. Run on 7 configurations into `traces_hard/`.
- `key.json`: the clause pins for 38 of the 45 earlier questions (the 7 carrier questions without one have no clause), chosen after the runs by reading each question's
  required sections. `pipeline/key.py` checks each is in its section word for word.

- `cases.json`: 41 questions, answer keys, required sources and conditions, written with Claude from the documents
  before any run (first commit). Not real broker questions; not checked by an underwriter or a licensed broker.
  The 8 `decline` cases are made up on purpose (`mock: true`): no carrier is named and the right answer is to decline.
  The 4 `nearmiss` cases (N01 to N04) were added after the first runs, in review round 1, and committed before their
  own runs. They are real questions about these documents whose answer sits outside them.
- `reference_labels.json`: 20 answers labelled with Claude before the model judge first ran. A model checking a
  model, not an underwriter.

## Model output (real, Claude standing in)

- `traces/*.json`: every run's prompts, tool calls, answers, timings, tokens and cost. Claude Code CLI 2.1.346,
  `claude-sonnet-5-5` and `claude-opus-5-5`, run 2026-12-12. `<label>.added.json` holds the near-miss runs.
- `judge.json`: substance verdicts from `claude-opus-5-5`, each stored under a hash of the answer it judged, with
  the agreement against the reference labels.
