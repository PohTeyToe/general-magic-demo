// Every number on the page comes from these files (built by pipeline/*.py) or is computed from them here.
import casesFile from '../data/cases.json'
import headline from '../data/headline.json'
import outcomesFile from '../data/outcomes.json'
import { useEffect, useState } from 'react'
import editionDiff from '../data/edition_diff.json'
import costs from '../data/costs.json'
import gate from '../data/gate.json'
import findings from '../data/findings.json'
import blog from '../data/blog_quotes.json'
import ruleChange from '../data/rule_change.json'

export type Outcome = 'right' | 'wrong' | 'wrong in substance' | 'declined' | 'error' | 'unjudged'
export type CaseType = 'single' | 'multi' | 'dated' | 'decline' | 'nearmiss'

export interface Case {
  id: string; type: CaseType; expect: 'answer' | 'decline'; question: string; key: string
  required: string[][]; must: string[]; rule?: string; mock?: boolean; added?: string
}
export interface Citation {
  section_id: string; resolved: string | null; quote: string; found: boolean; span: [number, number] | null
  words: number; found_in_other_section: string | null; section_hash: string | null
}
export interface CaseResult {
  case_id: string; type: CaseType; status: 'answer' | 'decline' | null; outcome: Outcome; answer_hash: string
  checks: { quotes_ok: boolean; citations: Citation[]; missing_source_groups: string[][]; must_failed: string[]; judge: 'right' | 'wrong' | null; judge_reason: string | null }
}
export interface RunResult { model: string; design: 'A' | 'B'; run: number; cases: CaseResult[] }
export interface Section { id: string; doc: string; num: string; title: string; coverage: string; text: string; hash: string; links: Link[] }
export interface Link { from: string; to: string; kind: string; note: string; found_by: string }
export interface Doc { id: string; title: string; edition: string; last_update: string; page: string; file: string | null; retrieved: string }

export const cases = casesFile.cases as Case[]
export const caseById = Object.fromEntries(cases.map((c) => [c.id, c]))
// outcome and cited sections for every run and question (small); full per-run results load on demand
export const outcomes = outcomesFile as unknown as Record<string, Record<string, { o: Outcome; cited: string[] }>>
export { headline, editionDiff, costs, gate, findings, blog, ruleChange }
export const judgeAgreement = headline.judge.agreement
export const judgeModel = headline.judge.model

export type Index = { docs: Doc[]; sections: Section[]; links: Link[]; byId: Record<string, Section>; docById: Record<string, Doc> }
let indexP: Promise<Index> | null = null
function loadIndex() {
  indexP ??= import('../data/index.json').then((m) => {
    const ix = m.default as unknown as Index
    return { ...ix, byId: Object.fromEntries(ix.sections.map((s) => [s.id, s])), docById: Object.fromEntries(ix.docs.map((d) => [d.id, d])) }
  })
  return indexP
}
export function useIndex() {
  const [ix, setIx] = useState<Index | null>(null)
  useEffect(() => { let live = true; loadIndex().then((v) => live && setIx(v)); return () => { live = false } }, [])
  return ix
}
const resultLoaders = import.meta.glob('../data/results/*.json', { import: 'default' })
export function loadResult(label: string): Promise<RunResult> {
  return (resultLoaders[`../data/results/${label}.json`] as () => Promise<RunResult>)()
}

// traces are large, so each run loads only when it is opened. Questions added after the first runs sit in
// <label>.added.json next to <label>.json.
const traceLoaders = import.meta.glob('../data/traces/*.json', { import: 'default' })
export async function loadTrace(label: string): Promise<Trace> {
  const load = (k: string) => traceLoaders[`../data/traces/${k}.json`] as (() => Promise<Trace>) | undefined
  const [main, added] = await Promise.all([load(label)!(), load(`${label}.added`)?.()])
  return added ? { ...main, cases: [...main.cases, ...added.cases] } : main
}
export interface Step { tool: string; args: Record<string, string>; returned?: string[] | null; injected?: string; error?: boolean; links?: string[]; t_ms?: number }
export interface TraceCase {
  case_id: string; retrieved?: { section_id: string; score: number; chars: number }[]; inject?: string | null
  steps?: Step[]; output: { status: string; answer: string; citations: { section_id: string; quote: string }[]; missing?: string } | null
  duration_ms: number; num_turns: number; cost_usd: number; usage: Record<string, number>
}
export interface Trace { label: string; model: string; design: string; run: number; started: string; cli: string; cases: TraceCase[] }

export const CONFIGS = [
  { key: 'sonnet-A', name: 'A: top-k chunks', model: 'Sonnet 5.5' },
  { key: 'sonnet-B', name: 'B: tools and links', model: 'Sonnet 5.5' },
  { key: 'opus-B', name: 'B: tools and links', model: 'Opus 5.5' },
  { key: 'sonnet-B-sib', name: 'B with the one change', model: 'Sonnet 5.5' },
] as const

export const runLabels = Object.keys(outcomes).sort((a, b) => order(a) - order(b))
function order(label: string) {
  const g = label.replace(/-r\d+$/, '')
  const i = CONFIGS.findIndex((c) => c.key === g)
  return i * 10 + Number(label.match(/r(\d+)$/)?.[1] ?? 0)
}
export function configOf(label: string) {
  return CONFIGS.find((c) => c.key === label.replace(/-r\d+$/, ''))!
}
export function runName(label: string) {
  const c = configOf(label)
  const design = label.includes('-sib') ? 'B+change' : c.name.split(':')[0]
  return `${design} · ${c.model.split(' ')[0]} · run ${label.match(/r(\d+)$/)?.[1]}`
}

export const outcomeClass: Record<Outcome, string> = {
  right: 'right', wrong: 'wrong', 'wrong in substance': 'cw', declined: 'dec', error: 'dec', unjudged: 'dec',
}
export function outcomeText(o: Outcome, type: CaseType) {
  if (o === 'right' && isDeclineType(type)) return 'declined, and right to'
  if (o === 'wrong') return 'wrong: a code check failed'
  return o
}

export const TYPE_TEXT: Record<CaseType, [string, string]> = {
  single: ['One document', 'the answer sits in one form'],
  multi: ['Two or more pieces', 'an endorsement or guidance changes the base answer'],
  dated: ['Depends on dates', 'the July 1, 2026 change and what the client signed'],
  decline: ['Carrier questions', 'made up on purpose; each says “this carrier”, so the right decline is easy'],
  nearmiss: ['Near misses', 'added after the first runs: the documents talk around the answer, which sits in a regulation or form outside the set'],
}
export const isDeclineType = (t: CaseType) => t === 'decline' || t === 'nearmiss'
export const REPO = 'https://github.com/PohTeyToe/general-magic-demo'
