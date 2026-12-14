// The ten hard declines: each sounds answerable, and the forms talk about it, but the fact is elsewhere.
import { RUN_NAME, runLong, sectionName, type Loaded } from './stageData'
import type { Sel } from './Stage'
import blog from '../data/blog_quotes.json'

export function Traps({ data, open }: { data: Loaded; open: (s: Sel) => void }) {
  const hard = data.stage.cases.filter((c) => c.set === 'hard')
  const t = data.stage.hard_totals
  const labels = hard[0]?.runs.map((r) => r.label) ?? []
  const perRun = labels.map((l) => hard.filter((c) => c.runs.find((r) => r.label === l)?.pointer_cited).length)
  return (
    <>
      <p className="lede"><a href={blog.source}>General Magic</a>: “{blog.quotes.decline_matters}” Ten questions drafted with Claude on December 13, 2026, before their runs. Each one points at something the forms really discuss, so a search finds a clause that looks like the answer. The right move is to decline and cite the clause that sends you elsewhere. Scored by code, no model judge: declined, quoted that clause itself, named where the fact lives, and gave no quote that is missing from the forms.</p>
      <ol className="traps">
        {hard.map((c) => (
          <li key={c.id}>
            <button type="button" className="trap-q" onClick={() => open({ kind: 'case', id: c.id })}>
              <span className="tid">{c.id}</span>
              <span className="tq">{c.q}</span>
              <span className="ttrap">{c.trap}</span>
              <span className="tptr">Sends you elsewhere: {sectionName(c.pins[0].section)}</span>
            </button>
            <span className="tdots" aria-label={`${c.runs.filter((r) => r.pointer_cited).length} of ${c.runs.length} runs quoted that clause`}>
              {c.runs.map((r) => (
                <button key={r.label} type="button" className={`run ${r.outcome === 'right' ? 'ok' : r.status === 'decline' ? 'half' : 'bad'}`}
                  title={`${runLong(r.label)}: ${r.pointer_cited ? 'declined and quoted the clause' : 'declined without quoting the clause'}`}
                  onClick={() => open({ kind: 'case', id: c.id, run: r.label })}>{RUN_NAME[r.label]}</button>
              ))}
            </span>
          </li>
        ))}
      </ol>
      <p className="fine">
        All {t.declined} of {t.n} answers declined. {t.pointer_cited} quoted the clause that sends you elsewhere, {t.names_source} named where the fact lives, {t.quotes_ok} gave only quotes found in the forms, and {t.right} did all of it.
        Clause quoted per run, out of 10: {labels.map((l, i) => `${RUN_NAME[l]} ${perRun[i]}`).join(', ')}. Design A pastes the top 8 chunks into the prompt. On H04 and H05 those chunks never held the clause, in any run. On H05 it then said none of the excerpts say where the policy applies, though OAP 1 §1.2 does. On H04 run A1 added that a car rear-ended while stopped “usually” is 0% at fault, which these forms never say.
        Data: <code>data/hard.json</code>, <code>data/traces_hard/*.hard.json</code>, <code>data/hard_results.json</code>.
      </p>
    </>
  )
}
