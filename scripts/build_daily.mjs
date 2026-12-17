#!/usr/bin/env node
/**
 * Build data/daily-hebcal.json.gz: what each worldwide daily-study cycle reaches on each date.
 *
 * The cycles are @hebcal/learning's own, kept exactly as it answers (its names, its
 * numbering), so that app/daily.py can map them onto this app's books and a test can check
 * every day lands on a real page. Only cycles for books this app has are read.
 *
 *     npm install --no-save @hebcal/learning
 *     node scripts/build_daily.mjs
 */
import {
  arukhHaShulchanYomi,
  chofetzChaim,
  dailyRambam1,
  dailyRambam3,
  dirshuDafHalacha,
  kitzurShulchanAruch,
  seferHaMitzvot,
  shemiratHaLashon,
  tanyaYomi,
} from '@hebcal/learning';
import { HDate } from '@hebcal/hdate';
import { writeFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';

const FIRST_DAY = '2025-01-01';
const LAST_DAY = '2031-12-31';

const CYCLES = {
  rambam1: dailyRambam1,
  rambam3: dailyRambam3,
  kitzur: kitzurShulchanAruch,
  arukhHaShulchan: arukhHaShulchanYomi,
  shemiratHaLashon,
  chofetzChaim,
  seferHaMitzvot,
  dirshuDafHalacha,
  tanyaYomi,
};

const out = Object.fromEntries(Object.keys(CYCLES).map((name) => [name, {}]));
const missing = Object.fromEntries(Object.keys(CYCLES).map((name) => [name, 0]));
const first = Date.parse(`${FIRST_DAY}T12:00:00Z`);
const last = Date.parse(`${LAST_DAY}T12:00:00Z`);
for (let time = first; time <= last; time += 86_400_000) {
  const iso = new Date(time).toISOString().slice(0, 10);
  const hdate = new HDate(new Date(time));
  for (const [name, cycle] of Object.entries(CYCLES)) {
    const reading = cycle(hdate);
    if (reading == null) missing[name] += 1;
    else out[name][iso] = reading;
  }
}

const file = new URL('../data/daily-hebcal.json.gz', import.meta.url);
const body = JSON.stringify({ firstDay: FIRST_DAY, lastDay: LAST_DAY, cycles: out });
writeFileSync(file, gzipSync(body, { level: 9 }));
console.log(`wrote ${file.pathname}`);
for (const [name, days] of Object.entries(out)) {
  console.log(`${name.padEnd(18)} ${Object.keys(days).length} days, ${missing[name]} without a reading`);
}
