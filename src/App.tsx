import { useState } from 'react'
import { Explorer } from './Explorer'
import {
  blog, CONFIGS, costs, editionDiff, findings, gate, headline, judgeAgreement, judgeModel,
  outcomes, REPO, ruleChange, runLabels, runName, TYPE_TEXT, useIndex, type CaseType,
} from './data'

type Head = typeof headline
type Cfg = Head['configs'][keyof Head['configs']]
const H = headline.configs as Record<string, Cfg>
const C = costs as Record<string, (typeof costs)['sonnet-A']>
const N = headline.total_cases

function range(v: number[]) {
  const lo = Math.min(...v), hi = Math.max(...v)
  return lo === hi ? `${lo}` : `${lo}–${hi}`
}
const sum = (v: number[]) => v.reduce((a, b) => a + b, 0)
const WIS = 'wrong in substance'
const NM = headline.added_cases

export default function App() {
  const [caseId, setCaseId] = useState('M02')
  const [label, setLabel] = useState('sonnet-A-r1')
  const open = (c: string, l: string) => {
    setCaseId(c); setLabel(l)
    document.getElementById('open')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
  const nRuns = runLabels.length
  const nAnswers = nRuns * N
  const nAdded = runLabels.reduce((a, l) => a + Object.keys(outcomes[l]).length, 0) - nAnswers
  const sB = H['sonnet-B'], sA = H['sonnet-A']
  const s12 = runLabels.filter((l) => l.startsWith('sonnet-B-r') && outcomes[l].S12?.o === WIS).length

  return (
    <div className="page">
      <header className="mast">
        <span className="name">Cite or Decline</span>
        <span className="meta">Built by Abdallah Safi · <a href="https://github.com/PohTeyToe">github.com/PohTeyToe</a> · December 12, 2026</span>
      </header>

      <section className="hero" aria-labelledby="title">
        <div className="hero-main">
        <h1 id="title">Cite or Decline</h1>
        <p className="sub">An eval of sourced answers on Ontario’s public auto insurance forms, where saying “the documents don’t hold this” can score as right.</p>
        <p className="result-line"><b>Result:</b> an agent that follows the links between forms got {range(sB.right.runs)} of {N} right per run against a key written with Claude; top-k chunks in the prompt got {range(sA.right.runs)}, mostly because it declined {range(sA.declined.runs)} questions per run whose answer was in the documents. <a href="#scoreboard">Scoreboard</a></p>
        <div className="prose">
          <p>Insurance answers are spread across a policy, the endorsements that change it and the rules that change both. General Magic’s October benchmark makes the case that finding every one of those pieces is the hard part, and that knowing when the documents don’t hold the answer matters just as much. Their published scoring counted a decline as a miss, which is fair when the answer is in the documents. I wanted to measure the other half too.</p>
          <p>So I built a small test on documents anyone can read: Ontario’s standard auto policy (OAP 1, July 2026 edition), five of its endorsements, and FSRA’s guidance on the July 2026 accident benefits changes. {N} broker-style questions, some needing two or more documents, some that only a carrier’s own manual could answer. Two retrieval designs, the same model, three runs each, and every citation checked by code against the source text.</p>
          <p>The decline half turned out easy. Both designs declined all {headline.by_type.decline} carrier questions in every run; each says “this carrier”, so they test little. {NM} near-miss questions added after the first runs, where the documents talk around the answer, were declined in every run too. The decline result that matters runs the other way: design A declined questions whose answer was there.</p>
          <p>Start with the scoreboard, then open a question and follow its citations. This is not General Magic’s system, data or carriers, and they did not ask for it. Claude stands in for the model. The questions and answer key were written with Claude from the public documents before any run and have not been checked by an underwriter, so nothing here is coverage advice.</p>
          <p className="quote-src">From their post (<a href={blog.source}>“{blog.title}”</a>, {blog.authors}, October 29, 2026): “{blog.quotes.decline_matters}” and, on scoring, “{blog.quotes.declines_marked_wrong}”</p>
        </div>
        </div>

        <aside className="hero-side" aria-label="Results at a glance">
        <div className="headline" role="table" aria-label="Headline results">
          {(['sonnet-A', 'sonnet-B', 'opus-B'] as const).map((k) => {
            const h = H[k], cfg = CONFIGS.find((c) => c.key === k)!
            return (
              <div className="headline-row" role="row" key={k}>
                <div className="who" role="rowheader">{cfg.name}<small>{cfg.model} · {h.runs} run{h.runs > 1 ? 's' : ''} × {N} questions{h.runs > 1 ? ` · right per run: ${h.right.runs.join(', ')}` : ''}</small></div>
                <div className="stat right" role="cell"><b>{range(h.right.runs)}</b><span>right of {N}</span></div>
                <div className="stat" role="cell"><b>{range(h.wrong.runs)}</b><span>wrong on a code check</span></div>
                <div className="stat dec" role="cell"><b>{range(h.declined.runs)}</b><span>declined when the answer was there</span></div>
                <div className="stat cw" role="cell"><b>{range(h[WIS].runs)}</b><span>wrong in substance{k === 'sonnet-B' ? ' *' : ''}</span>{h.runs > 1 && <em>{sum(h[WIS].runs)} in {h.runs * N}</em>}</div>
              </div>
            )
          })}
        </div>
        <p className="headline-note">Ranges are the spread across runs. “Right” on the {headline.by_type.decline} carrier questions means it declined, said what was missing and asserted nothing the documents don’t hold. “Wrong in substance”: the judge found the bottom line wrong or a condition from the key left out. * {s12} of design B’s {sum(sB[WIS].runs)} are S12, where the “no” is right and the answer leaves out the key’s note on eligibility rules for higher limits. Scored by <code>pipeline/check.py</code> into <code>data/results.json</code>.</p>

        <div className="ledger">
          <div>
            <h4>Real</h4>
            <ul>
              <li>The FSRA forms and guidance, as published, linked below</li>
              <li>{nAnswers + nAdded} model answers from {nRuns} runs on Claude Sonnet 5.5 and Opus 5.5, Claude Code CLI, December 12, 2026</li>
              <li>Every check result, computed by code from those runs</li>
            </ul>
          </div>
          <div>
            <h4>Written for this demo</h4>
            <ul>
              <li>The {N} questions and answer key, written with Claude before any run; {NM} near misses added after</li>
              <li>The 8 carrier questions: made up on purpose, no carrier named</li>
              <li>The section index and its “changed by” links</li>
            </ul>
          </div>
          <div>
            <h4>Does not claim</h4>
            <ul>
              <li>Anything about how General Magic’s system works or scores</li>
              <li>A comparison with their published numbers</li>
              <li>Coverage advice, or an underwriter’s sign-off</li>
            </ul>
          </div>
        </div>
        <nav className="cta" aria-label="Where to start">
          <a href="#scoreboard">Scoreboard</a>
          <a href="#open" onClick={(e) => { e.preventDefault(); open('M02', 'sonnet-A-r1') }}>A linked rule A misses</a>
          <a href="#open" onClick={(e) => { e.preventDefault(); open('D01', 'sonnet-B-r1') }}>The dated question</a>
          <a href="#open" onClick={(e) => { e.preventDefault(); open('N01', 'sonnet-A-r1') }}>A near-miss decline</a>
        </nav>
        </aside>
      </section>

      <Sec n="1" id="documents" title="The documents">
        <Documents />
      </Sec>

      <Sec n="2" id="setup" title="Two designs, one model">
        <div className="designs">
          <div>
            <span className="letter">Design A</span>
            <h3>Top-k chunks in the prompt</h3>
            <p>Every section cut into 900-character chunks. For each question, the 8 best chunks by word overlap (BM25) are pasted into the prompt, each labelled with its section id. One model call, no tools. A simple stand-in for the naive RAG baseline their post describes.</p>
          </div>
          <div>
            <span className="letter">Design B</span>
            <h3>An agent with three tools</h3>
            <p>The model calls <code>search</code> (whole sections, with an optional coverage filter), <code>read_section</code> and <code>follow_reference</code> (every section linked to this one) until it decides it has what it needs. On {findings.injected.fired} of the 123 Sonnet answers the first search came back empty or the first lookup failed on purpose ({findings.injected.planned} were planned by a hash of question and run; in one the model never made that call), so recovery is tested too.</p>
          </div>
        </div>
        <div className="owns">
          <div><b>The model</b>reads, decides what to fetch, writes the answer, picks each quote, and chooses to answer or decline. Same instruction for both designs: cite every claim, decline when the documents don’t hold it.</div>
          <div><b>Code</b>checks that each quote appears word for word in the section it cites, that the required sources are cited, that the answer names the condition the key turns on (for dated questions, the right rule for the date), and whether it declined. A model judge only rules on substance.</div>
        </div>
      </Sec>

      <Sec n="3" id="scoreboard" title="The scoreboard">
        <p className="lede">Sonnet 5.5, three runs per design. Each cell gives the count in run 1 · run 2 · run 3.</p>
        <Scoreboard />
        <div className="legend">
          <span><i style={{ background: 'var(--right)' }} />right (for carrier and near-miss questions: declined, and right to)</span>
          <span><i style={{ background: 'var(--soft-wrong)' }} />wrong: substance fine, a code check failed</span>
          <span><i style={{ background: 'var(--wrong)' }} />wrong in substance: the judge found the bottom line wrong or a needed condition left out</span>
          <span><i style={{ background: 'var(--ink-3)' }} />declined though the documents held the answer</span>
        </div>
      </Sec>

      <Sec n="4" id="open" title="Open a question">
        <p className="lede">Pick a question and a run. Click a citation to see the source with the quoted words marked.</p>
        <Explorer caseId={caseId} setCaseId={setCaseId} label={label} setLabel={setLabel} />
      </Sec>

      <Sec n="5" id="findings" title="What failed and what changed">
        <Finding title={findings.decline_half.title} text={findings.decline_half.text}>
          <p className="cta" style={{ marginTop: 0 }}>
            <a href="#open" onClick={(e) => { e.preventDefault(); open('N02', 'sonnet-B-r1') }}>N02, a failed table quote</a>
            <a href="#open" onClick={(e) => { e.preventDefault(); open('S09', 'sonnet-A-r1') }}>S09, A declines what is there</a>
          </p>
        </Finding>
        <Finding title={findings.where_a_fails.title} text={findings.where_a_fails.text}>
          <p className="cta" style={{ marginTop: 0 }}>
            {findings.where_a_fails.examples.map((e) => (
              <span key={e.case}>
                {e.case}: <a href="#open" onClick={(ev) => { ev.preventDefault(); open(e.case, e.a) }}>design A</a> · <a href="#open" onClick={(ev) => { ev.preventDefault(); open(e.case, e.b) }}>design B</a>
              </span>
            ))}
          </p>
        </Finding>
        <Finding title={findings.failure.title} text={findings.failure.text}>
          <p className="cta" style={{ marginTop: 0 }}>
            <a href="#open" onClick={(e) => { e.preventDefault(); open('M03', findings.failure.example.before) }}>M03 before the change</a>
            <a href="#open" onClick={(e) => { e.preventDefault(); open('M03', findings.failure.example.after) }}>M03 after</a>
          </p>
        </Finding>
        <Finding title={findings.change.title} text={findings.change.text} />
        <div className="finding">
          <div className="label">Before and after, three runs each</div>
          <div className="ba">
            <div><div className="n">{findings.before_after.m03.before.filter((o) => o === 'right').length} → {findings.before_after.m03.after.filter((o) => o === 'right').length}</div><span>of 3 runs right on M03</span></div>
            <div><div className="n">{findings.before_after.right.before.join(' · ')} → {findings.before_after.right.after.join(' · ')}</div><span>right of {N}, per run</span></div>
          </div>
          {findings.before_after.text.map((t, i) => <p key={i}>{t}</p>)}
          <table className="costs" style={{ marginTop: '0.6rem' }}>
            <thead><tr><th>Gate check (<code>pipeline/gate.py</code>)</th><th>Result</th></tr></thead>
            <tbody>
              {gate.checks.map((c) => (
                <tr key={c.check}><td>{c.check}</td><td data-k="result" style={{ color: c.pass ? 'var(--right)' : 'var(--wrong)' }}>{c.pass ? 'pass' : 'fail'}{Array.isArray(c.candidate) && c.candidate.length ? ` (${c.candidate.join(', ')})` : typeof c.candidate === 'number' ? ` (${c.baseline} → ${c.candidate})` : ''}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="finding">
          <h3>{findings.not_better.title}</h3>
          <ul>{findings.not_better.items.map((t, i) => <li key={i} style={{ marginBottom: '0.5rem' }}>{t}</li>)}</ul>
        </div>
      </Sec>

      <Sec n="6" id="cost" title="Cost and model choice">
        <p className="lede">Per answer, from the CLI’s own usage report. Cost is at list price for the tokens it reports.</p>
        <table className="costs">
          <thead><tr><th>Configuration</th><th>Right / answers</th><th>Cost per right answer</th><th>Median time</th><th>Input tokens</th><th>Output tokens</th><th>Tool calls</th><th>Input from cache</th></tr></thead>
          <tbody>
            {CONFIGS.map((cfg) => {
              const c = C[cfg.key]
              return (
                <tr key={cfg.key}>
                  <td>{cfg.name} · {cfg.model}</td>
                  <td data-k="right">{c.right} / {c.answers}</td>
                  <td data-k="per right">${c.cost_per_right?.toFixed(3)}</td>
                  <td data-k="median time">{c.latency_s_median} s</td>
                  <td data-k="input tokens">{c.input_tokens_per_answer.toLocaleString('en-CA')}</td>
                  <td data-k="output tokens">{c.output_tokens_per_answer.toLocaleString('en-CA')}</td>
                  <td data-k="tool calls">{c.tool_calls_per_answer}</td>
                  <td data-k="from cache">{Math.round(c.cache_read_share * 100)}%</td>
                </tr>
              )
            })}
          </tbody>
        </table>
        <div className="prose" style={{ marginTop: '1.4rem' }}>
          {findings.opus.text.map((t, i) => <p key={i}>{t}</p>)}
          <p>What can be cached: the fixed instructions and the three tool definitions never change between questions, and in design B every turn re-sends the turns before it. The CLI already caches those, which is why {Math.round(C['sonnet-B'].cache_read_share * 100)}% of design B’s input tokens were cache reads, and the costs above already include that discount. The section index itself lives in the tool server, not the prompt, so it costs nothing per question. The next saving is reading less: design B sends about {Math.round(C['sonnet-B'].input_tokens_per_answer / C['sonnet-A'].input_tokens_per_answer)} times design A’s input per answer, mostly whole sections it read and did not cite.</p>
        </div>
      </Sec>

      <Sec n="7" id="rule-change" title="When a rule changes">
        <RuleChange />
      </Sec>

      <Sec n="8" id="method" title="Method and limits">
        <div className="method">
          <dl>
            <dt>Questions</dt><dd>{N}: {(Object.keys(TYPE_TEXT) as CaseType[]).filter((t) => t !== 'nearmiss').map((t) => `${headline.by_type[t]} ${TYPE_TEXT[t][0].toLowerCase()}`).join(', ')}. Written with Claude from the documents on December 12, 2026 and committed before the first run (<code>data/cases.json</code>). Each has an answer key, the sources it must cite and, where it matters, the condition it must name. {NM} near-miss questions (N01 to N04) were added after the first runs and committed before their own runs; they are reported on their own and not in the headline counts.</dd>
            <dt>Runs</dt><dd>Sonnet 5.5 (<code>claude-sonnet-5-5</code>): design A three times, design B three times, design B with the change three times. Opus 5.5 (<code>claude-opus-5-5</code>): design B once. Claude Code CLI 2.1.346 in print mode with a replaced system prompt, no built-in tools, structured JSON output. {nRuns} runs, {nAnswers} answers on the {N} questions, plus {nAdded} on the near misses (not run on the change).</dd>
            <dt>Quote check</dt><dd>Same words in the same order as the cited section, ignoring case, punctuation and quote style, any length. A quote copied from a cut search snippet or chunk may start or end inside a word, and only there. A quote that is not in the section it cites fails the answer whatever the judge says, declines included.</dd>
            <dt>Judge</dt><dd>{judgeModel}, shown every answer to a question at once, shuffled, without the design or model, with the answer key; declines too where declining is the expected output. It rules on substance only. Each verdict is stored under a hash of the answer text, the key and the judge setup, so a changed answer is judged again. Before it first ran, {judgeAgreement.labelled} random answers were given reference labels, written with Claude and not by an underwriter: a model checking a model, not a human check. The judge agreed on {judgeAgreement.agree}. {judgeAgreement.disagreements.map((d) => `The one split (${d.case_id}, ${runName(d.label)}): the reference label says ${d.reference}, the judge ${d.judge}, for a missing condition.`).join(' ')}</dd>
            <dt>Not in the set</dt><dd>The SABS regulation itself (O. Reg. 34/10). Ontario e-Laws serves it through a script the build could not fetch cleanly in a day, so questions that need its numbers were left out of the {N}; two of the near misses ask for them on purpose. OAP 1 section 4.1 says the SABS prevails over the policy wording.</dd>
            <dt>Limits</dt><dd>An answer key written with Claude, not checked by an underwriter or a licensed broker. A small set: one question moving is 2.4 points. Three runs per design (one for Opus), so small differences are noise. Retrieval is BM25 for both designs, no embeddings. Costs are list-price estimates from the CLI. In the recorded design B runs, <code>follow_reference</code> cut linked sections at 3,000 characters ({findings.truncated.long_linked_sections.length} linked sections are longer; OPCF 47R section 3 lost more than half). {findings.truncated.got_a_cut_section} of {findings.truncated.answers} design B answers got at least one cut section, and {findings.truncated.also_read_it_in_full} of those also read it in full with <code>read_section</code>. The tool now returns whole sections; only the near-miss runs used the fix, and the recorded runs were not re-run.</dd>
            <dt>Changed after the first results</dt><dd>After review round 1 (December 12, 2026), with the answers already seen: the quote check stopped failing short quotes and quotes cut at a snippet’s edge; declines are now judged and quote-checked; every answer was judged again in one pass under the hash key ({findings.rejudge_flips} verdicts on unchanged answers flipped, all on runs of the change, all right to wrong); “confidently wrong” became “wrong in substance”; the rule-change check counts what each answer read, not only what it cited; the {NM} near misses were added. No question, key or model answer was edited. Old and new numbers: <a href={`${REPO}/blob/main/REVIEW.md`}>REVIEW.md</a>.</dd>
            <dt>Code</dt><dd>Everything is in <a href={REPO}>{REPO.replace('https://', '')}</a>: <code>pipeline/</code> builds the index, runs the evals, checks quotes, judges, scores and gates, with regression tests in <code>pipeline/test_pipeline.py</code>; <code>data/</code> holds every trace. <a href={`${REPO}/actions`}>GitHub Actions</a> runs the tests, checks that the scored data matches what the pipeline writes, and builds the site on every push. Sources and retrieval dates: <a href={`${REPO}/blob/main/data/SOURCES.md`}>data/SOURCES.md</a>.</dd>
          </dl>
        </div>
      </Sec>

      <footer className="foot">
        <span>Built by Abdallah Safi · <a href="https://github.com/PohTeyToe">github.com/PohTeyToe</a></span>
        <span>Public FSRA forms © King’s Printer for Ontario, linked to their source.</span>
      </footer>
    </div>
  )
}

function Sec({ n, id, title, children }: { n: string; id: string; title: string; children: React.ReactNode }) {
  return (
    <section className="sec" id={id} aria-labelledby={`${id}-h`}>
      <div className="num">§{n}</div>
      <div className="body"><h2 id={`${id}-h`}>{title}</h2>{children}</div>
    </section>
  )
}

function Documents() {
  const ix = useIndex()
  if (!ix) return <p className="lede">Loading the index…</p>
  return (
    <>
      <p className="lede">The public set, as FSRA publishes it today. Each answer may cite only these.</p>
      <ul className="docs">
        {ix.docs.map((d) => (
          <li key={d.id}>
            <span className="id">{d.id}</span>
            <span><a href={d.page}>{d.title}</a></span>
            <span className="ed">{d.edition.includes(d.last_update) || d.edition.startsWith('Updated') ? d.edition : `${d.edition} · updated ${d.last_update}`}</span>
          </li>
        ))}
      </ul>
      <h3>What changes what</h3>
      <p className="prose">The index splits every form into its numbered sections ({ix.sections.length} in all) and links them. {ix.links.filter((l) => l.found_by.startsWith('code')).length} links come from the text itself (“replaces section 7.4.4 of your policy”); {ix.links.filter((l) => l.found_by.startsWith('hand')).length} were added by hand after reading both sections. The model sees only that two sections are linked and how, never the notes below, which were written for this demo.</p>
      <ul className="links">
        {ix.links.filter((l) => l.kind === 'changes').map((l, i) => (
          <li key={i}><span className="mono">{l.from}</span><span className="rel">changes</span><span className="mono">{l.to}</span><span className="note">{l.note} <span className="tag">{l.found_by.startsWith('code') ? 'found by code' : 'by hand'}</span></span></li>
        ))}
      </ul>
    </>
  )
}

function Finding({ title, text, children }: { title: string; text: string[]; children?: React.ReactNode }) {
  return (
    <div className="finding">
      <h3>{title}</h3>
      {text.map((t, i) => <p key={i}>{t}</p>)}
      {children}
    </div>
  )
}

const COLS = [['right', 'right'], ['wrong', 'wrong'], ['declined', 'dec'], ['wrong in substance', 'cw']] as const

function Scoreboard() {
  const types = Object.keys(TYPE_TEXT) as CaseType[]
  const groups = ['sonnet-A', 'sonnet-B'] as const
  return (
    <table className="board">
      <thead>
        <tr><th /><th colSpan={4} className="grp">Design A: top-k chunks</th><th colSpan={4} className="grp">Design B: tools and links</th></tr>
        <tr><th>Question type</th>{groups.map((g) => COLS.map(([o], i) => <th key={g + o} className={i === 0 ? 'grp' : ''}>{o}</th>))}</tr>
      </thead>
      <tbody>
        {types.map((t) => (
          <tr key={t}>
            <td className="ty">{TYPE_TEXT[t][0]} ({headline.by_type[t]})<small>{TYPE_TEXT[t][1]}</small></td>
            {groups.map((g) => COLS.map(([o, cls], i) => {
              const v = (H[g].by_type as unknown as Record<string, Record<string, number[]>>)[t][o]
              return (
                <td key={g + o} className={i === 0 ? 'grp' : ''} data-k={`${g === 'sonnet-A' ? 'A' : 'B'} ${o}`}>
                  <div className={`cell c-${cls}`}>
                    <span className="n">{v.join(' · ')}</span>
                    <span className="dots" aria-hidden>{v.map((x, j) => <span key={j} className="dot" style={{ opacity: x === 0 ? 0.18 : 1 }} />)}</span>
                  </div>
                </td>
              )
            }))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function RuleChange() {
  const changed = editionDiff.changed
  const rc = ruleChange.counts
  const byCase = new Map<string, number>()
  ruleChange.flagged.forEach((f) => byCase.set(f.case_id, (byCase.get(f.case_id) ?? 0) + 1))
  const show = changed.filter((c) => ['OAP1 4.2.1', 'OAP1 4.3', 'OAP1 4.2.2'].includes(c.section_id))
  const why = (f: (typeof ruleChange.flagged)[number]) =>
    (['cited', 'read', 'snippet', 'linked'] as const).filter((k) => f[k].length).map((k) => `${k} ${f[k].join(', ')}`).join('; ')
  return (
    <>
      <div className="prose">
        <p>Each stored answer keeps the sections it cited and the sections it was shown. When FSRA edits a form, the sections whose text changed tell you which stored answers to re-check, and the rest can stay.</p>
        <p>The real test case: FSRA’s page for OAP 1 says the current edition, {editionDiff.to.edition.split(',')[0]}, was updated on July 30, 2026 with “edits made to section 4.2.1 to align with language of the regulation”. The build could not find the July 1 printing from before that edit. It did find the previous edition ({editionDiff.from.edition}), still served by FSRA. So the diff below spans both 2026 changes, the July 1 accident benefits change and the July 30 edit, and cannot separate them.</p>
        <p>Of {editionDiff.sections_compared} OAP 1 sections, {changed.length} changed in text (word order kept; the old page footer and line breaks ignored, by <code>pipeline/diff_editions.py</code>). Of the {rc.answers} stored answers, {rc.cited_only} cite a changed section. {rc.flagged - rc.cited_only} more did not cite one but read one ({rc.by_first_reason.read}), saw one in a search snippet ({rc.by_first_reason.snippet}), or cite a section linked to one ({rc.by_first_reason.linked}). All {rc.flagged}, across {rc.questions} questions, are the ones to re-run; the other {rc.answers - rc.flagged} saw nothing that changed. Matching citations alone would have missed {Math.round(100 * (rc.flagged - rc.cited_only) / rc.flagged)}% of them (<code>pipeline/rule_change.py</code>).</p>
      </div>
      <ul className="diff">
        {show.map((c) => (
          <li key={c.section_id}>
            <div className="sid">{c.section_id} · {c.title} <span className="tag">({c.old_number ? `was ${c.old_number}` : 'new'}, {c.words_changed} words changed)</span></div>
            <p style={{ margin: '0.4rem 0 0', maxWidth: '68ch', fontSize: '0.92rem' }}>
              {c.edits.slice(0, 4).map((e, i) => (
                <span key={i}>{e.old && <span className="del">{e.old}</span>} {e.new && <span className="ins">{e.new}</span>}{' '}</span>
              ))}
            </p>
          </li>
        ))}
      </ul>
      <p className="recheck">Questions to re-check, with how many stored answers depend on a changed section: {[...byCase.entries()].sort().map(([k, v]) => `${k} (${v})`).join(', ')}. The full list of {changed.length} changed sections is in <code>data/edition_diff.json</code>.</p>
      <details style={{ marginTop: '0.8rem' }}>
        <summary>Which answers, by run, and why</summary>
        <div className="raw">{ruleChange.flagged.map((f) => `${runName(f.label).padEnd(18)} ${f.case_id}  ${why(f)}`).join('\n')}</div>
      </details>
    </>
  )
}
