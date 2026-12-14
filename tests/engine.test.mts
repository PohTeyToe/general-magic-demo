// Behaviour of the in-browser cite-or-decline engine on the real sentence data. Run: npm test
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { buildIndex, decide } from '../src/engine.ts'

const ix = buildIndex(JSON.parse(readFileSync(new URL('../public/data/sentences.json', import.meta.url), 'utf8')))
const cases: [string, 'cite' | 'decline', string | null, string][] = [
  ["My client's car was stolen. Do they get a rental, and from when?", 'cite', 'OAP1 7.4.4', 'Closest clause'],
  ['How long does my client have to tell the insurer about a newly bought second car?', 'cite', 'OAP1 2.2.1', 'Closest clause'],
  ["My client has OPCF 20. What's the most it pays per day for a rental?", 'decline', 'OPCF20 2.2', 'A blank on the form'],
  ["What is the standard Collision deductible on an Ontario owner's policy?", 'decline', 'OAP1 7.3', 'The client’s own amount'],
  ['My client was rear-ended at a light. How much does DC-PD pay on a $10,000 repair?', 'decline', 'OAP1 6.4.1', 'Fault percentage'],
  ["What's the maximum weekly income replacement benefit?", 'decline', 'OAP1 4.1', 'An accident benefit amount or definition'],
  ['How much extra premium does OPCF 20 cost?', 'decline', 'OPCF20 0', 'A price'],
  ['Will this carrier write a 19-year-old with two claims?', 'decline', null, 'A carrier’s own rules'],
  ['Does my policy cover driving in Mexico?', 'decline', 'OAP1 1.2', 'A place the forms do not name'],
  ["Under OPCF 44R, what is my client's family protection limit?", 'decline', 'OPCF44R 1.7', 'The client’s own amount'],
  ['What is the capital of France?', 'decline', null, 'Nothing close'],
  ['Does OPCF 28A stop an excluded driver from getting accident benefits?', 'cite', 'OPCF28A 1', 'Closest clause'],
  ['Is a pizza delivery driver using their own car covered?', 'decline', 'OAP1 1.8.1', 'How the car is used for work'],
  ['Does the policy cover my client if they drive in Florida?', 'cite', 'OAP1 1.2', 'Where you are covered'],
  ['How quickly must the insurer pay income replacement after a complete application?', 'cite', 'OAP1 4.2.1', 'Closest clause'],
  // misroutes a review found: a US place, "costs", "delivery", "percentage" and plural benefits each fired the wrong rule
  ['What is the income replacement benefit in the United States?', 'cite', 'OAP1 4.1.2', 'Closest clause'],
  ['Am I covered driving to Mexico from the US?', 'decline', 'OAP1 1.2', 'A place the forms do not name'],
  ['What costs does OPCF 20 reimburse?', 'cite', 'OPCF20 2.1', 'Closest clause'],
  ['How long do I have to report delivery of my new car?', 'cite', 'OAP1 2.2.1', 'Closest clause'],
  ['What death benefits are payable?', 'decline', 'OAP1 4.1', 'An accident benefit amount or definition'],
  ['Can I rent a moving truck under OPCF 20?', 'cite', 'OPCF20 2.1', 'Closest clause'],
  // a broker's paraphrase, and a rule that follows a worked example
  ["Under OPCF 20 what's the daily cap for a rental?", 'decline', 'OPCF20 2.2', 'A blank on the form'],
  ['My client bought a second car last week. How long do they have to tell the insurer?', 'cite', 'OAP1 2.2.1', 'Closest clause'],
  ['How much is the deductible for fire and lightning losses?', 'cite', 'OAP1 7.3', 'Closest clause'],
  ['Does OAP 1 cover mechanical breakdown in the United States?', 'cite', 'OAP1 7.2.1', 'Closest clause'],
  ['Does OPCF 20 cover taxis?', 'cite', 'OPCF20 2.1', 'Closest clause'],
  ["What is Aviva's price for OPCF 44R?", 'decline', null, 'A carrier’s own rules'],
  ['My client cancels their auto policy halfway through the year. What percentage of the premium does the insurer keep under the short rate basis?', 'decline', 'OAP1 1.7.1', 'No clause clearly matches'],
]
for (const [q, kind, section, rule] of cases) {
  test(q, () => {
    const v = decide(ix, q)
    assert.equal(v.kind, kind)
    assert.equal(v.rule, rule)
    assert.equal(v.hit?.section.id ?? null, section)
  })
}

test('a notice deadline question cites a seven-day notice clause', () => {
  const v = decide(ix, 'How many days to notify the insurer in writing after a collision?')
  assert.equal(v.kind, 'cite')
  assert.match(v.hit!.sentence.t, /notify us in writing within seven days/)
})

test('every drawn clause has boxes on a real page, except FSRA Q&A web text', () => {
  for (const q of cases.map((c) => c[0])) {
    const v = decide(ix, q)
    if (v.hit && v.hit.section.doc !== 'QA') assert.ok(v.hit.sentence.r?.length, q)
  }
})

// the first screen's data: the headline counts and every pinned clause come from the files, not from typing
const stage = JSON.parse(readFileSync(new URL('../public/data/stage.json', import.meta.url), 'utf8'))
const corpus = JSON.parse(readFileSync(new URL('../public/data/sentences.json', import.meta.url), 'utf8'))
const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()

test('headline counts match the scored rows', () => {
  const runs = stage.cases.filter((c: { set: string }) => c.set === 'hard').flatMap((c: { runs: unknown[] }) => c.runs)
  assert.equal(runs.length, stage.hard_totals.n)
  assert.equal(runs.filter((r: { status: string }) => r.status === 'decline').length, stage.hard_totals.declined)
  assert.equal(runs.filter((r: { pointer_cited: boolean }) => r.pointer_cited).length, stage.hard_totals.pointer_cited)
})

test('every pinned clause is in its section, word for word', () => {
  const text = Object.fromEntries(corpus.sections.map((s: { id: string; sentences: { t: string }[] }) => [s.id, norm(s.sentences.map((x) => x.t).join(' '))]))
  let n = 0
  for (const c of stage.cases) for (const p of c.pins) { assert.ok(text[p.section]?.includes(norm(p.quote)), `${c.id} ${p.section}`); n++ }
  assert.ok(n >= 60)
})

test('a list item is shown with the sentence that opens the list', () => {
  const v = decide(ix, 'Is mechanical breakdown covered?')
  assert.equal(v.hit?.section.id, 'OAP1 7.2.1')
  assert.match(v.also?.[0]?.sentence.t ?? '', /:\s*$/)
})

test('a question that gives its own daily figure is not declined as a blank', () => {
  const v = decide(ix, "My client's OPCF 20 limit is $50 a day. How much for 10 days?")
  assert.equal(v.kind, 'cite')
  assert.equal(v.hit?.section.doc, 'OPCF20')
})
