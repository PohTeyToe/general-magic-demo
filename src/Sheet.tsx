// One page of a real FSRA form, scrolled and zoomed so the marked clause sits in view.
import { useEffect, useLayoutEffect, useState } from 'react'
import type { Rect, SectionS } from './engine'
import { DOC_NAME, type Loaded } from './stageData'

export interface Mark { rects: Rect[]; tone: 'cite' | 'decline' | 'run' }
export interface Focus { doc: string; page: number; marks: Mark[]; qaSection?: SectionS; qaQuotes?: string[]; keyElsewhere?: boolean }

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()

export function Sheet({ data, focus, drawn, label }: { data: Loaded; focus: Focus | null; drawn: boolean; label: string }) {
  // a callback ref: the empty, web and page views are different elements, and the observer follows each one
  const [el, view] = useState<HTMLDivElement | null>(null)
  const [size, setSize] = useState({ w: 0, h: 0 })
  const [fit, setFit] = useState(false) // phones: zoomed on the clause unless the visitor asks for the whole width
  useLayoutEffect(() => {
    if (!el) return
    const read = () => setSize({ w: el.clientWidth, h: el.clientHeight })
    read()
    const ro = new ResizeObserver(read)
    ro.observe(el)
    return () => ro.disconnect()
  }, [el])

  if (!focus) return <div className="sheet-view empty" ref={view}><p>Pick a question.</p></div>
  const docMeta = data.stage.docs[focus.doc]

  if (focus.doc === 'QA' && focus.qaSection) {
    const quotes = (focus.qaQuotes ?? []).map(norm)
    return (
      <figure className="sheet-wrap" aria-label={label}>
        <figcaption className="sheet-cap">
          <span title="Web page, updated October 14, 2026"><b>FSRA Q&amp;A</b> · web page</span>
          <a href={docMeta.page} target="_blank" rel="noreferrer">fsrao.ca ↗</a>
        </figcaption>
        <div className="sheet-view web" ref={view}>
          <article className="webcard">
            <p className="wq">{focus.qaSection.title}</p>
            {focus.qaSection.sentences.map((s, i) => {
              const t = norm(s.t)
              const hit = quotes.some((q) => q && (t.includes(q) || q.includes(t)))
              return <p key={i} className={hit ? `wl ${drawn ? 'on' : ''}` : 'wl-plain'}>{s.t}</p>
            })}
          </article>
        </div>
      </figure>
    )
  }

  const pages = data.corpus.docs[focus.doc]?.pages ?? []
  const ratio = pages[focus.page - 1]?.ratio ?? 1.294
  // phones zoom in so the form's small print stays readable; wider screens show the full page width on the folder
  const narrow = size.w > 0 && size.w < 560
  const zoom = narrow && !fit ? 1.7 : 1
  const pad = zoom === 1 ? 18 : 0
  const W = (size.w - 2 * pad) * zoom, H = W * ratio
  const onPage = focus.marks.flatMap((m) => m.rects.filter((r) => r[0] === focus.page))
  let tx = 0, ty = 0
  if (onPage.length && size.w) {
    const y0 = Math.min(...onPage.map((r) => r[2])), y1 = Math.max(...onPage.map((r) => r[2] + r[4]))
    const x0 = Math.min(...onPage.map((r) => r[1])), x1 = Math.max(...onPage.map((r) => r[1] + r[3]))
    const cy = ((y0 + y1) / 2 / 1000) * H, cx = ((x0 + x1) / 2 / 1000) * W
    ty = Math.max(-pad, Math.min(H + pad - size.h, cy + pad - size.h * 0.45))
    tx = Math.max(-pad, Math.min(W + pad - size.w, cx + pad - size.w / 2))
    if ((x1 - x0) / 1000 * W > size.w) tx = Math.max(-pad, Math.min(W + pad - size.w, (x0 / 1000) * W - 12))
  }
  return (
    <figure className="sheet-wrap" aria-label={label}>
      <ScrollX el={el} left={zoom > 1 ? tx : 0} />
      <figcaption className="sheet-cap">
        <span title={docMeta.edition}><b>{DOC_NAME[focus.doc]}</b> · p. {focus.page}/{pages.length}</span>
        <span className="cap-actions">
          {narrow && <button type="button" className="linkish" onClick={() => setFit(!fit)}>{fit ? 'Zoom in' : 'Whole width'}</button>}
          <a href={docMeta.file ?? docMeta.page} target="_blank" rel="noreferrer" title={`FSRA PDF, ${docMeta.edition}`}>PDF ↗</a>
        </span>
      </figcaption>
      <div className={`sheet-view${zoom > 1 ? ' pan' : ''}`} ref={view}>
        <div className="sheet" style={{ width: W, height: H, transform: `translate3d(${zoom > 1 ? 0 : -tx}px, ${-ty}px, 0)` }}>
          <PageImg doc={focus.doc} page={focus.page} />
          {focus.marks.map((m, mi) => m.rects.filter((r) => r[0] === focus.page).map((r, i) => (
            <span key={`${mi}-${i}`} className={`mark ${m.tone} ${drawn ? 'on' : ''}`}
              style={{ left: `${r[1] / 10}%`, top: `${r[2] / 10}%`, width: `${r[3] / 10}%`, height: `${r[4] / 10}%`, transitionDelay: drawn ? `${i * 110}ms` : '0ms' }} />
          )))}
        </div>
      </div>
    </figure>
  )
}

// zoomed in on a phone, the page pans sideways by touch; this puts the clause's left edge in view
function ScrollX({ el, left }: { el: HTMLDivElement | null; left: number }) {
  useLayoutEffect(() => { if (el) el.scrollTo({ left: Math.max(0, left), behavior: 'auto' }) }, [el, left])
  return null
}

function PageImg({ doc, page }: { doc: string; page: number }) {
  const src = `/pages/${doc.toLowerCase()}-${page}.webp`
  const [ok, setOk] = useState(true)
  useEffect(() => setOk(true), [src])
  return ok
    ? <img src={src} alt={`${DOC_NAME[doc]} page ${page}, as published by FSRA`} onError={() => setOk(false)} draggable={false} />
    : <div className="img-missing">Page image did not load.</div>
}
