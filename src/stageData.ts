// Data for the first screen, built by pipeline/pages.py and pipeline/key.py into public/data/.
import { useEffect, useState } from 'react'
import { buildIndex, type Corpus, type Index, type Rect } from './engine'

export interface Pin { section: string; doc: string; quote: string; rects?: Rect[]; not_found?: boolean }
export interface Run {
  label: string; status: 'answer' | 'decline' | null; outcome: string | null
  pointer_cited?: boolean; names_source?: boolean; answer: string | null; missing: string | null; cites: Pin[]
}
export interface StageCase {
  id: string; set: 'answer' | 'carrier' | 'nearmiss' | 'hard'; q: string; expect: 'answer' | 'decline'
  key?: string; mock?: boolean; trap?: string; lives_in?: string; pins: Pin[]; runs: Run[]
}
export interface StageData {
  docs: Record<string, { title: string; page: string; file: string | null; edition: string }>
  cases: StageCase[]
  hard_totals: { declined: number; pointer_cited: number; names_source: number; quotes_ok: number; right: number; n: number }
}
export interface Loaded { stage: StageData; corpus: Corpus; index: Index; byId: Record<string, StageCase> }

let p: Promise<Loaded> | null = null
function load() {
  p ??= Promise.all([
    fetch('/data/stage.json').then((r) => r.json() as Promise<StageData>),
    fetch('/data/sentences.json').then((r) => r.json() as Promise<Corpus>),
  ]).then(([stage, corpus]) => ({ stage, corpus, index: buildIndex(corpus), byId: Object.fromEntries(stage.cases.map((c) => [c.id, c])) }))
  return p
}
export function useStage() {
  const [v, setV] = useState<Loaded | null>(null)
  const [err, setErr] = useState(false)
  useEffect(() => { let live = true; load().then((x) => live && setV(x), () => live && setErr(true)); return () => { live = false } }, [])
  return { data: v, err }
}

export const RUN_NAME: Record<string, string> = {
  'sonnet-A-r1': 'A1', 'sonnet-A-r2': 'A2', 'sonnet-A-r3': 'A3', 'sonnet-B-r1': 'B1', 'sonnet-B-r2': 'B2', 'sonnet-B-r3': 'B3', 'opus-B-r1': 'Opus',
}
export const runLong = (label: string) =>
  label.startsWith('opus') ? 'Opus 5.5, design B (tools and links)' :
    `Sonnet 5.5, design ${label.includes('-A-') ? 'A (top-k chunks)' : 'B (tools and links)'}, run ${label.slice(-1)}`

export const DOC_NAME: Record<string, string> = {
  OAP1: 'OAP 1', OPCF20: 'OPCF 20', OPCF27: 'OPCF 27', OPCF28A: 'OPCF 28A', OPCF44R: 'OPCF 44R', OPCF47R: 'OPCF 47R', QA: 'FSRA Q&A',
}
export const sectionName = (id: string) => {
  const [doc, num] = id.split(' ')
  return doc === 'QA' ? `FSRA Q&A, ${num}` : `${DOC_NAME[doc] ?? doc} §${num}`
}
export const pageOf = (rects?: Rect[]) => rects?.[0]?.[0]
