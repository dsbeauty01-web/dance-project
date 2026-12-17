/* test/dance_along_test.mjs — the Dance Along judge (beta/lib/dance-game.js) on real pose tracks, no browser.
     node test/dance_along_test.mjs <nova_ref.json> <kid_mirrored.json>
   kid_mirrored = the girl on the right of Refael's video, cropped and flipped left-right (= what a camera sees of a child
   copying Nova face-to-face), extracted with tools/dance_extract.mjs. Three children are judged:
     MATCH  the mirrored kid in time with the song (should be mostly gold/silver)
     STILL  her first frame held for the whole song (should be nothing)
     NOVA   Nova's own track mirrored (the ceiling: should be all gold)                                                  */
import { readFileSync } from 'node:fs';
import { createDanceJudge, mirror } from '../beta/lib/dance-game.js';
const [ref, kid] = process.argv.slice(2).map(f => JSON.parse(readFileSync(f, 'utf8')));
function run(name, frameAt, aspect){
  const J = createDanceJudge({ ref });
  for (let t = 0; t < 150; t += 1 / 25){ J.feed(frameAt(t), t, aspect); J.tick(t); }
  const s = J.results.filter(r => !r.skip), g = s.filter(r => r.grade === 'gold').length, sv = s.filter(r => r.grade === 'silver').length;
  console.log(name.padEnd(6), JSON.stringify({ scored: s.length, gold: g, silver: sv, none: s.length - g - sv, goldPct: Math.round(100 * g / s.length), goldOrSilverPct: Math.round(100 * (g + sv) / s.length), bestStreak: J.best, notScored: J.results.length - s.length }));
  return { g, sv, n: s.length };
}
const at = (rec, t) => rec.frames[Math.max(0, Math.min(rec.frames.length - 1, Math.round(t * rec.fps)))];
const m = run('MATCH', t => at(kid, t), kid.h / kid.w);
const st = run('STILL', () => kid.frames[5], kid.h / kid.w);
const nv = run('NOVA', t => mirror(at(ref, t)), ref.h / ref.w);
const fail = [];
if ((m.g + m.sv) / m.n < 0.4 || m.g <= 3 * st.g + 5) fail.push('MATCH under 40 % gold+silver, or not clearly above STILL');   // the girls in the video do NOT copy Nova move for move (75 s: Nova points, the girls rest hands on knees), so this clip is a PARTIAL match
if (st.g > 0 || (st.g + st.sv) / st.n > 0.1) fail.push('STILL got gold, or over 10 % silver');
if (nv.g / nv.n < 0.95) fail.push('NOVA under 95 % gold');
console.log(fail.length ? 'FAIL: ' + fail.join('; ') : 'PASS');
process.exit(fail.length ? 1 : 0);
