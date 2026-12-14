// The visitor's own question, answered in the browser with no model: BM25 over every sentence of the six
// FSRA forms and FSRA's Q&A, then decline rules that look at what was asked and what the best clause says.
// It points at a clause. It does not write an answer.

export type Rect = [page: number, x: number, y: number, w: number, h: number]
export interface Sentence { t: string; a: number; b: number; r?: Rect[]; x?: 1 }
export interface SectionS { id: string; doc: string; title: string; sentences: Sentence[] }
export interface Corpus { docs: Record<string, { pages: { n: number; ratio: number }[] }>; sections: SectionS[] }

export interface Hit { section: SectionS; sentence: Sentence; score: number }
export interface Verdict {
  kind: 'cite' | 'decline'
  rule: string // which rule decided, in plain words
  why: string // one line for the visitor
  hit: Hit | null // the clause to draw: the answer, or the clause that sends you elsewhere
  others: Hit[] // next best clauses
  also?: Hit[] // more sentences from the cited section that match nearly as well, drawn with it
}

const STOP = new Set(('a an and are as at be been but by can could do does did for from has have how i if in into is it its ' +
  'me my of on or our so than that the their them then there these they this to under up was we were what when where which ' +
  'who whom why will with would you your client clients client\'s s get got any about after before does doesn should much ' +
  'just also there here still some all no not yes').split(' '))

const SYN: Record<string, string[]> = {
  car: ['automobile'], cars: ['automobile'], vehicle: ['automobile'], vehicles: ['automobile'], auto: ['automobile'],
  rental: ['rent', 'rented', 'renting', 'substitute'], rent: ['rental', 'rented', 'renting'], renting: ['rent', 'rented'],
  stolen: ['theft'], theft: ['stolen'], steal: ['theft', 'stolen'],
  quit: ['cancel'], cancelling: ['cancel'], canceling: ['cancel'], refund: ['refunded', 'refund'],
  insurer: ['insurance', 'company'], carrier: ['insurer'], kid: ['dependant'], son: ['dependant'], daughter: ['dependant'],
  injured: ['injury', 'injuries'], hurt: ['injured', 'injuries'], wage: ['income'], wages: ['income'], salary: ['income'],
  buy: ['purchase'], bought: ['purchase', 'purchased', 'acquire', 'newly'], truck: ['automobile', 'gvwr'], van: ['automobile'],
  refuse: ['decline', 'deny'], refuses: ['decline', 'deny'], deny: ['decline'], sell: ['offer', 'purchase'], record: ['underwriting'],
  history: ['underwriting'], ticket: ['underwriting'], tickets: ['underwriting'], drop: ['decline', 'opt'], remove: ['decline', 'opt'],
  collision: ['accident'], crash: ['accident'], notify: ['tell', 'inform', 'notice'], report: ['notify', 'tell'],
  repaired: ['repair'], taxi: ['taxicab', 'taxicabs'], taxis: ['taxicab', 'taxicabs'], reimbursed: ['reimburse'], cover: ['coverage', 'covered', 'covers'], new: ['newly', 'acquired'], second: ['additional'],
  cap: ['most', 'limit'], daily: ['day'], tell: ['inform', 'notify'], drunk: ['impaired', 'alcohol', 'influence'],
  drinking: ['impaired', 'alcohol'], dui: ['impaired', 'alcohol'], impaired: ['influence', 'alcohol'],
  eligible: ['entitled', 'qualify'], reimburse: ['reimburse', 'pay'], costs: ['expenses'],
  sue: ['sues', 'lawsuit'], sued: ['sues', 'lawsuit'], judgment: ['judgment', 'court'],
}

const stem = (w: string) => w.replace(/'s$/, '').replace(/(ies)$/, 'y').replace(/(sses)$/, 'ss').replace(/([^s])s$/, '$1')
export function words(text: string) {
  return text.toLowerCase().replace(/\b(opcf|oap)\s*(\d+[a-z]?)\b/g, '$1$2').normalize('NFKD').match(/[a-z0-9]+(?:'[a-z]+)?/g) ?? []
}
function terms(text: string, expand = false) {
  const out: string[] = []
  for (const w of words(text)) {
    if (STOP.has(w)) continue
    out.push(stem(w))
    if (expand) for (const s of SYN[w] ?? []) out.push(stem(s))
  }
  return out
}

interface Doc { hit: Omit<Hit, 'score'>; tf: Map<string, number>; len: number; title: Set<string> }
export interface Index { docs: Doc[]; df: Map<string, number>; avg: number; corpus: Corpus }

export function buildIndex(corpus: Corpus): Index {
  const docs: Doc[] = []
  const df = new Map<string, number>()
  for (const section of corpus.sections) {
    const title = [...terms(section.title), section.doc.toLowerCase()]
    for (const sentence of section.sentences) {
      if (/King's Printer/i.test(sentence.t)) continue // page footers
      const own = terms(sentence.t)
      if (own.length < 5) continue // headings and table fragments are not citable on their own
      const tf = new Map<string, number>()
      own.forEach((t) => tf.set(t, (tf.get(t) ?? 0) + 1))
      new Set([...own, ...title]).forEach((t) => df.set(t, (df.get(t) ?? 0) + 1))
      docs.push({ hit: { section, sentence }, tf, len: own.length, title: new Set(title) })
    }
  }
  return { docs, df, avg: docs.reduce((a, d) => a + d.len, 0) / docs.length, corpus }
}

export function search(ix: Index, q: string, k = 5, filter?: (h: Omit<Hit, 'score'>) => boolean): Hit[] {
  // the visitor's own words count fully; synonyms added for them count half
  const qw = new Map<string, number>()
  for (const t of terms(q, true)) qw.set(t, 0.5)
  for (const t of terms(q)) qw.set(t, 1)
  const named = new Set(words(q).filter((w) => /^(opcf\d+[a-z]?|oap1)$/.test(w)).map((w) => w.toUpperCase()))
  const N = ix.docs.length
  const scored: Hit[] = []
  for (const d of ix.docs) {
    if (filter && !filter(d.hit)) continue
    let s = 0
    for (const [t, wt] of qw) {
      const f = d.tf.get(t), inTitle = d.title.has(t)
      if (!f && !inTitle) continue
      const n = ix.df.get(t) ?? 0
      const idf = Math.log(1 + (N - n + 0.5) / (n + 0.5))
      if (f) s += wt * idf * (f * 2.2) / (f + 1.2 * (0.25 + 0.75 * d.len / ix.avg))
      if (inTitle) s += wt * 0.4 * idf // the section's title and form count a little for every sentence in it
    }
    if (named.size && named.has(d.hit.section.doc)) s *= 1.5 // the visitor named this form
    if (d.hit.sentence.x) s *= 0.6 // a worked example only wins when nothing in the rules matches as well
    if (s > 0) scored.push({ ...d.hit, score: s })
  }
  return scored.sort((a, b) => b.score - a.score).slice(0, k)
}

const BLANK = /\$\s*(_{3,}|\.{3,}|or as|\$|$)|\$\s+\$/
const has = (re: RegExp, t: string) => re.test(t)

// Decline rules, checked in order. Each names the clause that sends the reader elsewhere when the forms have one.
interface Rule { name: string; asks: RegExp; pointer?: { must: RegExp; query: string }; why: string }
const RULES: Rule[] = [
  { name: 'A carrier’s own rules', asks: /\b(carrier|underwrit\w*|appetite|surcharg\w*|accept|discount\w*|aviva|intact|desjardins|economical|definity|wawanesa|co-?operators|belair\w*|allstate|rsa|travelers|gore mutual|pembridge|td insurance|will (they|this|the insurer|my insurer) (write|insure|cover me))\b/i,
    why: 'The forms are the same for every insurer. A carrier’s rules and prices are in its own filed manual, not here.' },
  { name: 'A price', asks: /\b(price|cheaper|save (money|on)|how much (extra|more)|(how much|what) (does|will|would) (it|this|that|(the )?(endorsement|coverage|policy|opcf ?\w+)) cost|cost (of|for) (the |this )?(coverage|endorsement|policy|insurance)|(what|how much) (is|are|would be) the premium|premium (for|on) (this|the|an?|my|opcf))\b/i,
    pointer: { must: /additional premium for this change is \$|shows a premium/i, query: 'premium certificate' },
    why: 'The form has a blank for the premium. The price is the insurer’s, on the Certificate.' },
  { name: 'How the car is used for work', asks: /\b(delivering|deliver(y|ies)? (driver|job|work|app|gig|food|packages?|parcels?|pizzas?|groceries)|(food|pizza|package|parcel|grocery) deliver(y|ies|ing)|uber|lyft|ride-?share|ride-?sharing|doordash|instacart|taxi|for work|business use|commercial use|gig)\b/i,
    pointer: { must: /paying passengers|commercial deliveries/i, query: 'used taxicab carry paying passengers exclusion' },
    why: 'The forms name only some excluded uses, such as a taxicab or carrying paying passengers. Whether delivery or rideshare work is covered depends on the use the client declared and the insurer’s rules.' },
  { name: 'A place the forms do not name', asks: /\b(mexico|europe|cuba|caribbean|overseas|abroad|outside (of )?(canada|north america)|another country)\b/i,
    pointer: { must: /jurisdiction designated in the Statutory Accident Benefits Schedule/i, query: 'where you are covered canada united states' },
    why: 'The policy covers Canada, the US and places designated in the Statutory Accident Benefits Schedule. That list is in the regulation, not here.' },
  { name: 'Fault percentage', asks: /\b(fault|who is to blame|rear[- ]ended|hit from behind|responsib\w* for (the|an|my) (accident|collision|crash))\b/i,
    pointer: { must: /Fault Determination Rules/i, query: 'responsibility determined fault determination rules' },
    why: 'Fault is set by the Fault Determination Rules, a regulation that is not in these forms.' },
  { name: 'An accident benefit amount or definition', asks: /\b(how much|maximum|max|most|per week|weekly|amount|limit|define|definition|what counts|counts as|mean[st]?)\b[\s\S]*\b(benefits?|income|medical|rehab\w*|attendant|caregiver|non-earner|housekeeping|catastrophic|impairment|death|funeral)\b|\b(death|funeral|caregiver|non-earner|housekeeping) benefits?\b|\b(benefits?|income|medical|rehab\w*|attendant|caregiver|non-earner|housekeeping|catastrophic|impairment|death|funeral)\b[\s\S]*\b(how much|maximum|max|per week|weekly|amount|limit|define|definition|what counts|counts as|mean[st]?)\b/i,
    pointer: { must: /Statutory Accident Benefits Schedule|SABS|O\. Reg\. 34\/10/i, query: 'details set out statutory accident benefits schedule prevails' },
    why: 'Benefit amounts and definitions are in the Statutory Accident Benefits Schedule (O. Reg. 34/10). The policy points there.' },
  { name: 'The client’s own amount', asks: /\b(my|their|his|her|client'?s?)\b[\s\S]{0,40}\b(deductible|limit|coverage amount)\b|\b(standard|usual|normal|typical|default|what|which)\b[\s\S]{0,30}\b(deductible|limit)\b/i,
    pointer: { must: /Certificate of Automobile Insurance/i, query: 'shown on the certificate' },
    why: 'Deductibles and limits are chosen per policy and shown on the client’s Certificate, not in the wording.' },
]

// the rules above, plus: a blank on the form, a worked example, nothing close, no clause clearly matching
export const DECLINE_RULES = RULES.length + 4

// a form's heading block mixes field labels with the warning text, so it is never cited as an answer;
// it can still be the clause a decline points to (OPCF 20's premium blank sits there)
const notHeading = (h: Omit<Hit, 'score'>) => h.section.title !== 'Form heading'

export function decide(ix: Index, q: string): Verdict {
  let hits = search(ix, q, 6, notHeading)
  // the visitor named a form: its best sentence wins unless another form scores nearly three times higher
  const named = words(q).filter((w) => /^(opcf\d+[a-z]?|oap1)$/.test(w)).map((w) => w.toUpperCase())
  if (named.length && hits[0] && !named.includes(hits[0].section.doc)) {
    const own = search(ix, q, 1, (h) => notHeading(h) && named.includes(h.section.doc))[0]
    if (own && own.score >= 0.35 * hits[0].score) hits = [own, ...hits.filter((h) => h.sentence !== own.sentence)]
  }
  const best = hits[0] ?? null
  const qTerms = new Set(terms(q))
  const bestTerms = best ? new Set(terms(best.sentence.t + ' ' + best.section.title + ' ' + best.section.doc)) : new Set<string>()
  const covered = [...new Set(terms(q, true))].filter((t) => bestTerms.has(t)).length

  // 1. the clause that would answer is a blank on the form: the best one, or one of the next two when the question asks for an amount
  // a question that brings its own figure ("$50 a day for 10 days") is not asking for the blank
  const ownFigure = /\$\s?\d|\d+\s?(dollars|per day|a day)\b/i.test(q)
  const carrierAsked = has(RULES[0].asks, q) // a named insurer's price or rule is the carrier's, even when a blank also matches
  const blank = ownFigure || carrierAsked ? undefined : best && BLANK.test(best.sentence.t) && /\b(how much|most|maximum|limit|amount|what|cost|deductible|premium)\b/i.test(q) ? best
    : /\b(how much|most|max(imum)?|limit|cap|amount|per day|daily)\b/i.test(q) ? hits.slice(1, 3).find((h) => BLANK.test(h.sentence.t)) : undefined
  if (blank)
    return { kind: 'decline', rule: 'A blank on the form', hit: blank, others: hits.filter((h) => h !== blank).slice(0, 3),
      why: 'The clause that would answer this is a blank. The amount is filled in on each policy, so the form cannot say.' }

  for (const r of RULES) {
    if (!has(r.asks, q)) continue
    if (ownFigure && r.name === 'The client’s own amount') continue // they told us the amount
    // an amount rule stands down when the best clause states a figure outside a worked example
    if (best && r.name === 'The client’s own amount' && !best.sentence.x && /\$\s?\d/.test(best.sentence.t) && !BLANK.test(best.sentence.t)) continue
    let pointer: Hit | null = null
    if (r.pointer) {
      // what was asked, plus the words of the rule, so a sentence that only shares the rule's words still ranks
      const asked = q.match(/deductible|limit|premium|income|medical|caregiver|catastrophic|impairment/gi)?.join(' ') ?? ''
      const pq = `${q} ${asked} ${asked} ${r.pointer.query}`
      const near = [...(named.length ? search(ix, pq, 1, (h) => named.includes(h.section.doc) && r.pointer!.must.test(h.sentence.t)) : []),
        ...search(ix, pq, 1, (h) => r.pointer!.must.test(h.sentence.t))]
      pointer = near[0] ?? null
    }
    return { kind: 'decline', rule: r.name, hit: pointer, others: hits.slice(0, 3), why: r.why }
  }

  // a place the policy does name: Canada and the United States (after the rules, so an amount or another place still declines)
  if (/\b(cover(ed|age)?|insured|driv(e|ing)|travel\w*|trip|vacation|visit\w*|road trip)\b/i.test(q) && /\b(united states|u\.?s\.?a?|america|florida|new york|michigan|california|texas|vermont|maine|ohio|arizona|the states)\b/i.test(q)) {
    const rest = q.replace(/\b(in|to|into|from|through)?\s*(the )?(united states|u\.?s\.?a?|america|florida|new york|michigan|california|texas|vermont|maine|ohio|arizona|the states)\b/gi, ' ')
    const elsewhere = search(ix, rest, 1, notHeading)[0] // the question is about something else that happens to be in the US
    const where = elsewhere && elsewhere.score >= 9 && elsewhere.section.title !== 'Where You Are Covered' ? undefined : search(ix, `${q} where you are covered canada united states`, 1, (h) => /Canada, the United States of America/i.test(h.sentence.t) && h.section.title === 'Where You Are Covered')[0]
    if (where) return { kind: 'cite', rule: 'Where you are covered', hit: where, others: hits.slice(0, 3),
      why: 'The policy covers incidents in Canada and the United States. Limits are in Canadian dollars.' }
  }

  if (best?.sentence.x && /\b(how much|what is|what's|standard|usual|amount|most)\b/i.test(q))
    return { kind: 'decline', rule: 'A worked example', hit: best, others: hits.slice(1, 4),
      why: 'The closest figure is from a worked example in the policy. It shows how the rule works, not what this client has.' }

  const inNamed = !!best && named.includes(best.section.doc) // a short question about a form the visitor named scores low
  if (!best || best.score < (inNamed ? 2.5 : 4.5) || covered < Math.min(2, qTerms.size))
    return { kind: 'decline', rule: 'Nothing close', hit: null, others: hits.slice(0, 3),
      why: 'No sentence in these forms is close enough to cite. The answer is somewhere else, or the question is outside auto insurance wording.' }
  // the best sentence shares too few of the question's words to stand as an answer: show it, but decline
  const own = new Set(terms(q))
  const ownCovered = [...own].filter((t) => bestTerms.has(t) || (SYN[t] ?? []).some((s) => bestTerms.has(stem(s)))).length
  if (own.size >= 4 && ownCovered / own.size < 0.4)
    return { kind: 'decline', rule: 'No clause clearly matches', hit: best, others: hits.slice(1, 4),
      why: 'The closest sentence shares only a few words with the question. It is drawn on the page, but it is not an answer.' }

  // a list item ("for mechanical breakdown") means little without the sentence that opens the list
  const list = best.section.sentences, at = list.indexOf(best.sentence)
  const leadAt = /^[\s\u2022\uf0a7\ufffd*-]*[a-z]/.test(best.sentence.t)
    ? list.slice(Math.max(0, at - 8), at).map((t, i) => ({ t, i })).reverse().find(({ t }) => /:\s*$/.test(t.t)) : undefined
  const lead: Hit[] = leadAt ? [{ section: best.section, sentence: leadAt.t, score: best.score }] : []
  const also = [...lead, ...search(ix, q, 12, (h) => notHeading(h) && h.section.id === best.section.id && h.sentence !== best.sentence).filter((h) => h.score >= 0.55 * best.score && h.sentence !== lead[0]?.sentence)].slice(0, 2)
  if (best.sentence.x)
    return { kind: 'cite', rule: 'Closest is a worked example', hit: best, also, others: hits.filter((h) => h.section.id !== best.section.id).slice(0, 3),
      why: 'The closest sentence is from a worked example. It shows how the rule above it on the page works; read that rule before relying on it.' }
  return { kind: 'cite', rule: 'Closest clause', hit: best, also, others: hits.filter((h) => h.section.id !== best.section.id).slice(0, 3),
    why: 'The closest sentence in the forms. Read it on the page before relying on it: this search matches words, it does not reason.' }
}
