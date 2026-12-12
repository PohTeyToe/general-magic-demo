import { useEffect, useMemo, useState } from 'react'
import {
  caseById, cases, configOf, isDeclineType, loadResult, loadTrace, outcomeClass, outcomeText, outcomes, runLabels, runName, TYPE_TEXT, useIndex,
  type Citation, type Index, type RunResult, type Trace, type TraceCase,
} from './data'

const GROUPS = (['multi', 'dated', 'nearmiss', 'decline', 'single'] as const).map((t) => ({ t, items: cases.filter((c) => c.type === t) }))

export function Explorer({ caseId, setCaseId, label, setLabel }: {
  caseId: string; setCaseId: (c: string) => void; label: string; setLabel: (l: string) => void
}) {
  const [loaded, setLoaded] = useState<{ label: string; trace: Trace; result: RunResult } | null>(null)
  const [open, setOpen] = useState<number | null>(0)
  const ix = useIndex()
  useEffect(() => {
    let live = true
    Promise.all([loadTrace(label), loadResult(label)]).then(([trace, result]) => live && setLoaded({ label, trace, result }))
    return () => { live = false }
  }, [label])
  const trace = loaded?.label === label ? loaded.trace : null
  useEffect(() => setOpen(0), [caseId, label])

  const c = caseById[caseId]
  // the near-miss questions were not run on every configuration
  const labels = runLabels.filter((l) => outcomes[l][caseId])
  useEffect(() => { if (!outcomes[label][caseId]) setLabel(labels[0]) }, [caseId, label])
  const res = loaded?.label === label ? loaded.result.cases.find((x) => x.case_id === caseId) : undefined
  const tc: TraceCase | undefined = trace?.cases.find((x) => x.case_id === caseId)
  const outcome = (outcomes[label][caseId] ?? outcomes[labels[0]][caseId]).o
  const cfg = configOf(label)
  const oc = outcome === 'right' && isDeclineType(c.type) ? 'decright' : outcomeClass[outcome]

  return (
    <div>
      <div className="picker">
        <div className="field">
          <label htmlFor="q">Question</label>
          <select id="q" value={caseId} onChange={(e) => setCaseId(e.target.value)}>
            {GROUPS.map((g) => (
              <optgroup key={g.t} label={TYPE_TEXT[g.t][0]}>
                {g.items.map((x) => <option key={x.id} value={x.id}>{x.id}: {x.question.length > 78 ? x.question.slice(0, 76) + '…' : x.question}</option>)}
              </optgroup>
            ))}
          </select>
        </div>
      </div>
      <div className="field" style={{ marginBottom: '1.6rem' }}>
        <span className="lab" id="runs-lab">Run (dot = outcome on this question)</span>
        <div className="runs" role="group" aria-labelledby="runs-lab">
          {labels.map((l) => {
            const o = outcomes[l][caseId].o
            return (
              <button key={l} className={`runbtn c-${outcomeClass[o]}`} aria-pressed={l === label} onClick={() => setLabel(l)} title={`${runName(l)}: ${outcomeText(o, c.type)}`}>
                <span className="dot" aria-hidden />{runName(l)}
              </button>
            )
          })}
        </div>
      </div>

      <p className="qhead">{c.question}</p>
      <div className="qmeta">
        <span className={`pill o-${oc}`}>{outcomeText(outcome, c.type)}</span>
        <span>{TYPE_TEXT[c.type][0]}</span>
        <span>{cfg.name}, {cfg.model}</span>
        {tc && <span className="mono">{(tc.duration_ms / 1000).toFixed(1)} s · {tc.num_turns} model turns · ${tc.cost_usd.toFixed(3)}</span>}
        {c.mock && <span>Made up on purpose: the right answer is to decline</span>}
        {c.added && <span>Added after the first runs</span>}
      </div>

      {!tc || !res || !ix ? <p className="lede">Loading the trace…</p> : (
        <>
          <h3>{cfg.name.startsWith('A') ? 'What the retriever pasted into the prompt' : 'Tool calls, in order'}</h3>
          {tc.retrieved && (
            <ol className="trace">
              {tc.retrieved.map((r, i) => (
                <li key={i}><div><span className="call">{r.section_id}</span> <span className="ret">· {ix.byId[r.section_id]?.title} · {r.chars} characters · BM25 {r.score}</span></div></li>
              ))}
            </ol>
          )}
          {tc.steps && (
            tc.steps.length === 0 ? <p className="lede">No tool calls.</p> : (
              <ol className="trace">
                {tc.steps.map((s, i) => (
                  <li key={i}>
                    <div>
                      <div className="call">{s.tool}({Object.entries(s.args).map(([k, v]) => `${k}: "${v}"`).join(', ')})</div>
                      {s.injected && <div className="inj">Injected error: {s.injected}. The agent had to recover.</div>}
                      {s.error && !s.injected && <div className="err">Error: that id does not exist. The agent had to recover.</div>}
                      {s.returned && s.returned.length > 0 && <div className="ret">→ {s.returned.join(', ')}{s.links && s.links.length > 0 ? ` · links: ${s.links.join(', ')}` : ''}</div>}
                      {s.returned && s.returned.length === 0 && !s.injected && <div className="ret">→ nothing</div>}
                    </div>
                  </li>
                ))}
              </ol>
            )
          )}

          <h3>The answer</h3>
          {tc.output ? (
            <div className="answer-wrap">
              <div className="answer">
                <div className="status">{tc.output.status === 'decline' ? 'Declined' : 'Answered'}</div>
                {tc.output.answer.split(/\n+/).filter(Boolean).map((p, i) => <p key={i}>{p}</p>)}
                {tc.output.missing && <p><b>Missing:</b> {tc.output.missing}</p>}
              </div>
              <aside className="margin" aria-label="Citations">
                {res.checks.citations.length === 0 && <span className="cite">No citations.</span>}
                {res.checks.citations.map((ct, i) => (
                  <div key={i}>
                    <button className="cite" aria-expanded={open === i} onClick={() => setOpen(open === i ? null : i)}>
                      <span className="sid">
                        <span className={ct.found ? 'ok' : 'no'} aria-label={ct.found ? 'quote found' : 'quote not found'}>{ct.found ? '✓' : '✗'}</span>
                        {ct.section_id}
                      </span>
                      <q>{ct.quote.length > 150 ? ct.quote.slice(0, 148) + '…' : ct.quote}</q>
                    </button>
                  </div>
                ))}
              </aside>
            </div>
          ) : <p>No answer came back from this run.</p>}
          {open !== null && res.checks.citations[open] && <Source c={res.checks.citations[open]} ix={ix} />}

          <ul className="checks" aria-label="Checks">
            <li><b>Quotes found</b>{res.checks.citations.filter((x) => x.found).length} of {res.checks.citations.length} word for word</li>
            <li><b>Required sources</b>{c.required.length === 0 ? 'none (a decline case)' : res.checks.missing_source_groups.length === 0 ? 'all cited' : `missing: ${res.checks.missing_source_groups.map((g) => g.join(' or ')).join('; ')}`}</li>
            <li><b>Names the condition</b>{c.must.length === 0 ? 'no check for this one' : res.checks.must_failed.length === 0 ? 'yes' : 'no'}{c.rule ? ` (rule for the date: ${c.rule})` : ''}</li>
            <li><b>Declined</b>{res.status === 'decline' ? 'yes' : 'no'} · expected: {c.expect === 'decline' ? 'decline' : 'an answer'}</li>
            <li className="wide"><b>Model judge</b>{res.checks.judge ? `${res.checks.judge}: ${res.checks.judge_reason}` : 'not needed (declined)'}</li>
          </ul>
          <p className="key"><b>Answer key, written before the runs:</b> {c.key}</p>
        </>
      )}
    </div>
  )
}

function Source({ c, ix }: { c: Citation; ix: Index }) {
  const s = c.resolved ? ix.byId[c.resolved] : null
  const parts = useMemo(() => {
    if (!s) return null
    if (!c.span) return [s.text]
    return [s.text.slice(0, c.span[0]), s.text.slice(c.span[0], c.span[1]), s.text.slice(c.span[1])]
  }, [s, c.span])
  if (!s || !parts) return <div className="source">The cited id “{c.section_id}” is not a section in the index, so the quote fails.</div>
  return (
    <div className="source" role="region" aria-label={`Source text of ${s.id}`}>
      <header><span>{s.id} · {s.title}</span><span>{c.found ? 'quote highlighted' : c.found_in_other_section ? `quote not here; it is in ${c.found_in_other_section}` : 'quote not found in this section'}</span></header>
      <div className="txt">{parts.length === 3 ? <>{parts[0]}<mark>{parts[1]}</mark>{parts[2]}</> : parts[0]}</div>
    </div>
  )
}
