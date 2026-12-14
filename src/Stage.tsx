// The first screen: a question, the real form page, and the clause that answers it or sends you elsewhere.
import { useEffect, useMemo, useRef, useState } from 'react'
import { decide, type Hit, type Verdict } from './engine'
import { Sheet, type Focus, type Mark } from './Sheet'
import { pageOf, runLong, sectionName, type Loaded, type Pin, type StageCase } from './stageData'
import blog from '../data/blog_quotes.json'

export const TOUR = ['H01', 'M01', 'H04', 'H10']
export type Sel = { kind: 'case'; id: string; run?: string; tour?: true } | { kind: 'own'; q: string; v: Verdict; alt: number }

const reducedMotion = () => typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches

export function Stage({ data, sel, setSel }: { data: Loaded; sel: Sel; setSel: (s: Sel) => void }) {
  const [playing, setPlaying] = useState(() => !reducedMotion())
  const [phase, setPhase] = useState(0) // 0 typing, 1 seeking, 2 marked, 3 verdict
  const [typed, setTyped] = useState(0)
  const [draft, setDraft] = useState<string | null>(null) // the visitor's own text once they take over the question box
  const lastQ = useRef('')
  const [sameQ, setSameQ] = useState(false) // a run or another clause picked for the same question: keep the verdict up
  const q = sel.kind === 'case' ? data.byId[sel.id].q : sel.q
  const selKey = sel.kind === 'case' ? `${sel.id}|${sel.run ?? ''}` : `own|${sel.q}|${sel.alt}`

  useEffect(() => {
    const same = lastQ.current === q
    lastQ.current = q
    setSameQ(same)
    const touring = playing && sel.kind === 'case' && !!sel.tour
    const next = () => setSel({ kind: 'case', id: TOUR[(TOUR.indexOf(sel.kind === 'case' ? sel.id : '') + 1) % TOUR.length], tour: true })
    if (reducedMotion()) { // no typing or drawing; Play still steps through the tour
      setTyped(q.length); setPhase(3)
      if (!touring) return
      const id = setTimeout(next, 6500)
      return () => clearTimeout(id)
    }
    const typeMs = touring && !same ? Math.min(1800, q.length * 26) : 0
    const stop: (() => void)[] = []
    const at = (ms: number, f: () => void) => { const id = setTimeout(f, ms); stop.push(() => clearTimeout(id)) }
    setPhase(0)
    setTyped(touring ? 0 : q.length)
    if (touring) {
      const t0 = performance.now()
      const iv = setInterval(() => {
        const k = Math.min(q.length, Math.ceil(((performance.now() - t0) / typeMs) * q.length))
        setTyped(k)
        if (k >= q.length) clearInterval(iv)
      }, 30)
      stop.push(() => clearInterval(iv))
    }
    at(typeMs + 120, () => setPhase(1))
    at(typeMs + (touring ? 950 : 650), () => setPhase(2))
    at(typeMs + (touring ? 1750 : 1150), () => setPhase(3))
    if (touring) at(typeMs + 1750 + 6500, next)
    return () => stop.forEach((f) => f())
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selKey, playing])

  // a new question replaces the visitor's draft; pausing (which reruns the effect above) must not
  useEffect(() => setDraft(null), [selKey])

  // anything not started by the tour (a trap picked further down, a link) pauses it
  useEffect(() => { if (!(sel.kind === 'case' && sel.tour)) setPlaying(false) }, [sel])

  const focus = useMemo(() => focusFor(data, sel), [data, sel])
  const user = (s: Sel) => { setPlaying(false); setSel(s) }
  const submit = (text: string) => {
    const t = text.trim()
    if (!t) return
    setDraft(null)
    user({ kind: 'own', q: t, v: decide(data.index, t), alt: -1 })
    // phones: the verdict sits under the question box; bring it into view once it is drawn
    if (window.innerWidth < 760) setTimeout(() => document.querySelector('.verdict-wrap')?.scrollIntoView({ block: 'nearest', behavior: reducedMotion() ? 'auto' : 'smooth' }), 1250)
  }
  const t = data.stage.hard_totals

  return (
    <section className="stage" aria-labelledby="headline">
      <div className="stage-left">
        <h1 id="headline">A right “no” still needs its clause. {t.n - t.pointer_cited} of {t.n} lacked&nbsp;it.</h1>
        <p className="src">
          {t.n} Claude answers to 10 traps, scored by code. Why: <a href={blog.source}>General Magic’s benchmark</a>.
        </p>

        <div className="controls">
          <button type="button" className="play" onClick={() => {
            if (playing) { setPlaying(false); return }
            setPlaying(true)
            setSel({ kind: 'case', id: sel.kind === 'case' && TOUR.includes(sel.id) && !sel.run ? sel.id : TOUR[0], tour: true })
          }} aria-pressed={!playing}>{playing ? '❚❚ Pause' : '▶ Play'}</button>
          <div className="chips" role="group" aria-label="Questions to try">
            {TOUR.map((id) => (
              <button key={id} type="button" aria-pressed={sel.kind === 'case' && sel.id === id}
                onClick={() => user({ kind: 'case', id })}>{chipName(data.byId[id])}</button>
            ))}
          </div>
        </div>

        <form className={`ask-line phase-${phase}`} onSubmit={(e) => { e.preventDefault(); submit(draft ?? q) }}>
          <label htmlFor="own-q" className="who">{sel.kind === 'own' ? 'You asked' : 'Ask your own'}</label>
          <textarea id="own-q" rows={2} maxLength={240} spellCheck={false} value={draft ?? q.slice(0, typed)}
            placeholder="Type a question about an Ontario auto form"
            onFocus={() => { if (draft === null) { setPlaying(false); setDraft('') } }}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submit(e.currentTarget.value) } }} />
          <div className="ask-foot">
            <button type="submit" title="Runs in your browser: a word search and decline rules, no model">Cite or decline</button>
          </div>
        </form>

        <div className="verdict-wrap" aria-live="polite"><Verdict data={data} sel={sel} phase={sameQ ? 3 : phase} setSel={user} /></div>

      </div>

      <div className="stage-right">
        <Sheet data={data} focus={focus} drawn={phase >= 2} label={`The form page for: ${q}`} />
        {focus?.keyElsewhere && sel.kind === 'case' && <p className="fine under elsewhere">This run cited a different page. The key’s clause is on {sectionName(data.byId[sel.id].pins[0]?.section ?? '')}. <button type="button" className="linkish" onClick={() => user({ kind: 'case', id: sel.id })}>Show the key’s clause</button></p>}
        <p className="fine under">{sel.kind === 'case'
          ? <>Key {data.byId[sel.id].set === 'hard' ? 'drafted with Claude before the runs' : 'picked with Claude after the runs'}, not checked by an underwriter.{sel.run ? ' Blue: that run’s citation.' : ''}</>
          : <>Picked in your browser by word search and decline rules. No model; it does not reason.</>}</p>
      </div>
    </section>
  )
}

function chipName(c: StageCase) {
  return ({ H01: 'Daily limit', M01: 'Theft rental', H04: 'Rear-ended', H10: 'Deductible' } as Record<string, string>)[c.id] ?? c.id
}

function marks(pins: Pin[], tone: Mark['tone']): Mark[] {
  return pins.filter((p) => p.rects?.length).map((p) => ({ rects: p.rects!, tone }))
}

export function focusFor(data: Loaded, sel: Sel): Focus | null {
  const qa = (section: string, quotes: string[]): Focus | null => {
    const s = data.corpus.sections.find((x) => x.id === section)
    return s ? { doc: 'QA', page: 1, marks: [], qaSection: s, qaQuotes: quotes } : null
  }
  if (sel.kind === 'own') {
    const h: Hit | null = sel.alt >= 0 ? sel.v.others[sel.alt] : sel.v.hit
    if (!h) return null
    if (h.section.doc === 'QA') return qa(h.section.id, [h.sentence.t])
    const page = pageOf(h.sentence.r)
    const extra = sel.alt < 0 ? (sel.v.also ?? []).filter((a) => a.sentence.r).map((a) => ({ rects: a.sentence.r!, tone: sel.v.kind })) : []
    return page ? { doc: h.section.doc, page, marks: [{ rects: h.sentence.r!, tone: sel.alt >= 0 ? 'run' : sel.v.kind }, ...extra] } : null
  }
  const c = data.byId[sel.id]
  const tone: Mark['tone'] = c.expect === 'answer' ? 'cite' : 'decline'
  const pin = c.pins.find((p) => p.rects?.length) ?? c.pins[0]
  const run = sel.run ? c.runs.find((r) => r.label === sel.run) : undefined
  if (run) {
    const placed = run.cites.filter((x) => x.rects?.length)
    const pinPage = pageOf(pin?.rects)
    const same = placed.filter((x) => x.doc === pin?.doc && pageOf(x.rects) === pinPage)
    if (pin && pinPage && (same.length || !placed.length)) return { doc: pin.doc, page: pinPage, marks: [...marks(c.pins, tone), ...marks(same, 'run')] }
    if (placed.length) {
      const first = placed[0]
      const pg = pageOf(first.rects)!
      const onPg = (p: Pin) => p.doc === first.doc && p.rects?.some((r) => r[0] === pg)
      return { doc: first.doc, page: pg, marks: [...marks(c.pins.filter(onPg), tone), ...marks(placed.filter(onPg), 'run')], keyElsewhere: !c.pins.some(onPg) && c.pins.length > 0 }
    }
    const qaCite = run.cites.find((x) => x.doc === 'QA' && !x.not_found)
    if (qaCite) { const f = qa(qaCite.section, [qaCite.quote]); return f && { ...f, keyElsewhere: c.pins.length > 0 && !c.pins.some((p) => p.section === qaCite.section) } }
  }
  if (!pin) return null
  if (pin.doc === 'QA') return qa(pin.section, c.pins.filter((p) => p.section === pin.section).map((p) => p.quote))
  return { doc: pin.doc, page: pageOf(pin.rects)!, marks: marks(c.pins, tone) }
}

const OUTCOME_CLASS: Record<string, string> = {
  right: 'ok', 'missed the clause': 'half', declined: 'bad', wrong: 'bad', 'wrong in substance': 'bad', answered: 'bad',
}
const outcomeWords = (c: StageCase, o: string | null) =>
  o === 'right' ? (c.expect === 'decline' ? 'declined and cited the clause' : 'right') :
    o === 'declined' ? 'declined, though the answer is in the forms' :
      o === 'missed the clause' ? 'declined, but did not cite the clause that says why' :
        o === 'wrong' ? 'right in substance, failed a code check' : o ?? 'no answer'

function Verdict({ data, sel, phase, setSel }: { data: Loaded; sel: Sel; phase: number; setSel: (s: Sel) => void }) {
  if (phase < 3) return <div className="verdict pending" aria-hidden><span className="dots"><i /><i /><i /></span> Reading the forms</div>

  if (sel.kind === 'own') {
    const v = sel.v, h = sel.alt >= 0 ? v.others[sel.alt] : v.hit
    return (
      <div className={`verdict ${v.kind === 'decline' ? 'decline' : v.rule === 'Where you are covered' ? 'cite' : 'near'}`}>
        {/* a word-search match is not a citation: only a rule that knows the clause stamps Cite */}
        <div className="stamp">{v.kind === 'decline' ? 'Decline' : v.rule === 'Where you are covered' ? 'Cite' : 'Closest clause'}</div>
        <p className="rule"><b>{v.rule}.</b> {v.why}</p>
        {h && <blockquote><span className="sid">{sectionName(h.section.id)}{sel.alt >= 0 ? ', another close clause' : ''}</span>{h.sentence.t}{sel.alt < 0 && v.also?.map((a, i) => <span key={i}> {a.sentence.t}</span>)}</blockquote>}
        {!!v.others.length && (
          <p className="fine">Other close clauses: {v.others.map((o, i) => (
            <span key={i}>{i ? ' · ' : ''}<button type="button" className="linkish" aria-pressed={sel.alt === i} onClick={() => setSel({ ...sel, alt: sel.alt === i ? -1 : i })}>{sectionName(o.section.id)} “{o.sentence.t.split(' ').slice(0, 5).join(' ')}…”</button></span>
          ))}</p>
        )}
      </div>
    )
  }

  const c = data.byId[sel.id]
  const decline = c.expect === 'decline'
  const run = sel.run ? c.runs.find((r) => r.label === sel.run) : undefined
  return (
    <div className={`verdict ${decline ? 'decline' : 'cite'}`}>
      <div className="stamp">{decline ? 'Decline' : 'Cite'}</div>
      {decline
        ? <p className="rule"><b>Not in these forms.</b> {c.pins[0] ? `${sectionName(c.pins[0].section)} sends you elsewhere.` : 'A carrier’s own manual.'}</p>
        : <p className="rule"><b>The answer: {[...new Set(c.pins.map((p) => sectionName(p.section)))].join(', ')}.</b></p>}
      <details className="why">
        <summary>{c.pins.length ? 'Read the clause' : 'Why'}</summary>
        {decline && <p className="fine">{c.lives_in ? `It lives in ${c.lives_in}.` : c.set === 'carrier' ? 'It is in a carrier’s own manual. The forms never mention one.' : ''}</p>}
        {c.pins.map((p, i) => (
          <blockquote key={i}><span className="sid">{sectionName(p.section)}</span>{p.quote}</blockquote>
        ))}
        {c.trap && <p className="fine trap">Why it looks answerable: {c.trap}</p>}
      </details>

      <div className="runs" role="group" aria-label="What Claude did in each recorded run">
        <span className="runs-lab">Claude’s {c.runs.length} runs</span>
        {c.runs.map((r) => (
          <button key={r.label} type="button" className={`run ${OUTCOME_CLASS[r.outcome ?? ''] ?? 'bad'}`} title={`${runLong(r.label)}: ${outcomeWords(c, r.outcome)}`}
            aria-pressed={sel.run === r.label} aria-label={`${runLong(r.label)}: ${outcomeWords(c, r.outcome)}`}
            onClick={() => setSel({ kind: 'case', id: c.id, run: sel.run === r.label ? undefined : r.label })} />
        ))}
      </div>
      {run && (
        <div className="run-said">
          <p><b>{runLong(run.label)}:</b> {outcomeWords(c, run.outcome)}. Cited {run.cites.length ? run.cites.map((x) => sectionName(x.section)).filter((x, i, a) => a.indexOf(x) === i).join(', ') : 'nothing'}{run.cites.some((x) => x.rects) ? ', underlined in blue on the page' : ''}.</p>
          <p className="said">“{trim(run.answer ?? '', 300)}”</p>
        </div>
      )}
    </div>
  )
}

const trim = (s: string, n: number) => (s.length > n ? s.slice(0, s.lastIndexOf(' ', n)) + ' …' : s).replace(/\*\*/g, '')
