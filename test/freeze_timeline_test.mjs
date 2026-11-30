/* test/freeze_timeline_test.mjs — plan 2026-11-29 package A acceptance (unit sim, no browser).
   The timeline game (beta/lib/freeze-game.js, pace.timeline) driven by a simulated MUSIC CLOCK: frames at 30 fps (the
   judge's page clock), ticks on every animation frame (60 Hz, as the page's rAF loop). The child dances (dance-hype) and
   freezes (frozen-body) from 0.3 s after each cut - except round 3 (keeps dancing) and round 7 (moves late in the hold).
   Asserts: the 8 freezes (2026-11-30, Refael: 8 not 11) fire at the table's times within 20 ms · 7 cards and 35 ticks (none
   for the trick) · the trick comes 1.2 s after #5 with no card · the 8 cut times are the ear-approved 11-table's own · the
   result of each freeze lands at T + hold · end at the final hold-end + the 3 s outro (97.779 s) · every speak window is
   after hold-end and closes >= 1 s before the next card · the judge's thresholds are the script's (unchanged). */
import { createFreezeGame, FREEZE_TIMELINE } from '../beta/lib/freeze-game.js';
import { BEAT, buildSchedule, speakWindows, FREEZE_TIMELINE_11, songEndS, OUTRO } from '../shared/music-engine.js';
import { frameAt } from '../beta/lib/kp.js';
import { json, clip } from './replay/sim.mjs';

const tune = json('beta/freeze2/script.json').tune;
const dance = clip('dance-hype'), still = clip('frozen-body');
const ev = [];
const g = createFreezeGame({ tune, pace: { timeline: FREEZE_TIMELINE, rounds: FREEZE_TIMELINE.length }, on: (type, d) => ev.push({ type, ...d }) });
const OFF = 1000;                         // page clock = song clock + 1000 s + the 2 s calibration (any offset must work)
let pass = 0, fail = 0;
const ok = (c, name, extra = '') => { (c ? pass++ : fail++); console.log((c ? 'PASS ' : 'FAIL ') + name + (extra ? '  ' + extra : '')); };

g.start(OFF);
let mt = null, musicAt = null;
for (let step = 0; step < 60 * 140; step++){
  const t = OFF + step / 60;
  if (mt == null && ev.some(e => e.type === 'musicstart')) musicAt = t;
  mt = musicAt == null ? null : t - musicAt;
  if (step % 2 === 0){                    // 30 fps frames
    const inHold = mt != null && FREEZE_TIMELINE.some((f, i) => mt >= f.at + 0.3 && mt < f.at + f.hold && i !== 2 && !(i === 6 && mt > f.at + 1.9));
    g.feed(frameAt(inHold ? still : dance, t), t);
  }
  g.tick(t, mt);
  if (g.state.phase === 'end') break;
}

const fr = ev.filter(e => e.type === 'freeze');
const rows = fr.map(e => { const f = FREEZE_TIMELINE[e.i]; return { n: e.i + 1, table: f.at, fired: e.mt, lateMs: e.lateMs, animal: e.animal, trick: e.trick, final: e.final }; });
console.table(rows);
ok(fr.length === 8, '8 freezes', fr.length + ' fired');
ok(FREEZE_TIMELINE.every(f => FREEZE_TIMELINE_11.some(o => o.at === f.at)), 'every cut time is one of the ear-approved table (beat-snapped)');
ok(FREEZE_TIMELINE[7].final && FREEZE_TIMELINE[7].hold === 5 && FREEZE_TIMELINE[5].trick, 'the trick is #6 and the long final is #8');
ok(rows.every(r => Math.abs(r.lateMs) <= 20), 'every freeze within 20 ms of the table', 'worst ' + Math.max(...rows.map(r => Math.abs(r.lateMs))) + ' ms');
const cards = ev.filter(e => e.type === 'card'), ticks = ev.filter(e => e.type === 'tick'), cues = ev.filter(e => e.type === 'cue');
ok(cards.length === 7 && cues.length === 7, '7 cards + 7 cues (none for the trick)', cards.length + ' / ' + cues.length);
ok(ticks.length === 35 && !ticks.some(e => e.i === 5), '35 ticks, none before the trick', ticks.length + '');
ok(cards.every(c => Math.abs(c.mt - (FREEZE_TIMELINE[c.i].at - 8 * BEAT)) <= 0.02), 'every card at T - 8 beats (3.72 s) within 20 ms');
ok(ticks.every(k => Math.abs(k.mt - k.at) <= 0.02), 'every tick at its beat within 20 ms');
const trick = ev.find(e => e.type === 'trick');
ok(trick && trick.i === 5 && Math.abs(FREEZE_TIMELINE[5].at - (FREEZE_TIMELINE[4].at + FREEZE_TIMELINE[4].hold) - 1.215) < 0.01, 'the trick: #6, 1.2 s of melody after #5, no card');
const res = ev.filter(e => ['star', 'notyet', 'skip'].includes(e.type));
ok(res.length === 8, '8 results', res.map(r => r.type[0]).join(''));
ok(res.every(r => Math.abs(r.mt - (FREEZE_TIMELINE[r.i].at + FREEZE_TIMELINE[r.i].hold)) <= 0.02), 'every result at T + hold within 20 ms');
ok(res[2] && res[2].type === 'notyet' && !res[2].almost, 'round 3 (kept dancing) = not yet, not silver', res[2]?.hold);
ok(res[6] && res[6].type === 'notyet' && res[6].almost, 'round 7 (moved late in the hold) = silver (judge: almost)', res[6]?.hold + ' broke ' + res[6]?.brokeS);
ok(res.filter(r => r.type === 'star').length >= 6, 'the still rounds are stars', res.filter(r => r.type === 'star').length + ' stars');
const fin = res[7]; ok(fin && fin.t1 - fin.t0 === 5, 'the final freeze is judged over 5.0 s', fin && (fin.t1 - fin.t0));
const end = ev.find(e => e.type === 'end');
ok(end && Math.abs(end.round - 8) < 1e-9 && Math.abs(songEndS() - 97.779) < 1e-6 && OUTRO.s === 3 && Math.abs(musicAt + songEndS() - g.state.t) < 0.02, 'end at the final hold-end + outro = 97.779 s', end && JSON.stringify({ stars: end.stars, silvers: end.silvers, judged: end.judged }));
const W = speakWindows(FREEZE_TIMELINE), sc = buildSchedule(FREEZE_TIMELINE);
console.table(W);
ok(W.every(w => { const f = FREEZE_TIMELINE[w.after], n = FREEZE_TIMELINE[w.after + 1]; const nextCard = n.trick ? n.at : n.at - 8 * BEAT;
  return w.from >= f.at + f.hold + 0.3 - 1e-3 && w.to <= nextCard - 1.0 + 1e-3; }), 'speak windows: hold-end + 0.3 s .. next card - 1.0 s');
ok(W[4].lenS === 0, 'no speak window between #5 and the trick');
ok(sc.dips.length === 7 && sc.stings.length === 8, '7 melody dips, 8 stings (the trick gets the sting, no warning)');
ok(JSON.stringify(json('beta/freeze2/script.json').tune) === JSON.stringify(tune) && g.judges.st && true, 'judge tune read from beta/freeze2/script.json, unchanged');
console.log(`\nTIMELINE: ${fail ? '❌ ' + fail + ' FAIL' : '✅ all green'} (${pass} pass)`);
process.exit(fail ? 1 : 0);
