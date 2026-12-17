/* test/low_beat_test.mjs — beta/lib/low-beat.js (Energy Dance v4 level-drop beat). node test/low_beat_test.mjs */
import { readFileSync } from 'node:fs';
import { LOW, standingBar, closeBar, createLowBeat } from '../beta/lib/low-beat.js';
let fail = 0; const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fail++; };
const clip = n => JSON.parse(readFileSync(new URL(`./clips/${n}.json`, import.meta.url)));
const run = (name, fromS, toS, standS = [0, 12]) => {
  const c = clip(name), A = c.h / c.w, fr = i => c.frames[Math.min(c.frames.length - 1, i)];
  const st = []; for (let i = Math.round(standS[0] * c.fps); i < standS[1] * c.fps; i++) st.push(fr(i));
  const bar = standingBar(st, A); const B = createLowBeat({ bar }); B.start(fromS * 1000); const ev = [];
  for (let i = Math.round(fromS * c.fps); i <= toS * c.fps; i++){ const t = i / c.fps * 1000;
    const r = B.feed(fr(i), t) || B.tick(t); if (r) ev.push([r, +(t / 1000).toFixed(1)]); if (B.done) break; }
  return { bar, ev, state: B.state() };
};
// 1. the test girl (dance-kid-mirrored, 5 fps): standing at the start, her GO LOW in the song at ~36.2 s (energy-own build doc)
{ const r = run('dance-kid-mirrored', 30, 46);
  console.log('  girl bar', JSON.stringify(r.bar), JSON.stringify(r.ev), JSON.stringify(r.state));
  ok(r.bar && r.bar.from === 'hips', 'girl: bar from her standing torso (hips seen)');
  ok(r.bar && r.bar.barY > r.bar.noseY && r.bar.barY <= LOW.barMaxY, 'girl: the bar is below her standing nose, inside the picture');
  const w = r.ev.find(e => e[0] === 'win'); ok(!!w && w[1] >= 33 && w[1] <= 40, 'girl: WIN on her real drop (33-40 s), got ' + JSON.stringify(r.ev)); }
// 2. a body that never drops: lower at 8 s once, pass at 16 s, never a win (truth gate)
for (const n of ['frozen-body', 'still-sway']){ const c = clip(n), dur = c.frames.length / c.fps;
  const r = run(n, 0, 17, [0, Math.min(6, dur)]);
  const wrap = { ...r }; console.log('  ' + n, JSON.stringify(r.bar), JSON.stringify(r.ev));
  ok(!r.ev.some(e => e[0] === 'win'), n + ': no win');
  ok(JSON.stringify(r.ev.map(e => e[0])) === '["lower","pass"]', n + ': exactly lower then pass');
  ok(r.ev[0] && Math.abs(r.ev[0][1] - 8) < 0.3 && r.ev[1] && Math.abs(r.ev[1][1] - 16) < 0.3, n + ': lower at 8 s, pass at 16 s'); }
// 3. synthetic: hold must last 200 ms, a lost nose restarts it
{ const bar = { noseY: 0.3, barY: 0.4, torso: 0.4 }, B = createLowBeat({ bar }); B.start(0);
  const f = y => ({ nose: [0.5, y, 0.9] });
  ok(B.feed(f(0.45), 0) === null && B.feed(f(0.45), 150) === null, 'synthetic: 150 ms under the bar is not yet a win');
  ok(B.feed(null, 180) === null && B.feed(f(0.45), 200) === null && B.feed(f(0.45), 350) === null, 'synthetic: lost nose restarts the hold');
  ok(B.feed(f(0.45), 400) === 'win', 'synthetic: 200 ms held = win');
  const B2 = createLowBeat({ bar }); B2.start(0); B2.feed(f(0.35), 10); ok(Math.abs(B2.progress() - 0.5) < 1e-6, 'synthetic: progress halfway'); }
// 4. close mode (no hips): torso = 1.6 x shoulder width
{ const f = { nose: [0.5, 0.3, 0.9], lShoulder: [0.6, 0.5, 0.9], rShoulder: [0.4, 0.5, 0.9] }, b = standingBar([f, f, f], 1);
  ok(b.from === 'shoulders' && Math.abs(b.barY - (0.3 + 0.25 * 1.6 * 0.2)) < 1e-3, 'close mode: bar = nose + 0.25 x 1.6 sw (' + b.barY + ')');
  const g = { nose: [0.5, 0.9, 0.9], lShoulder: [0.6, 1.2, 0.9], rShoulder: [0.4, 1.2, 0.9] }; ok(standingBar([g, g, g], 1).barY <= LOW.barMaxY, 'bar clamped inside the picture'); }
// 5. v6: close mode with NO head - the bar sits under the shoulders and follows the shoulder centre ("Duck under it!")
{ const f = y => ({ lShoulder: [0.62, y, 0.9], rShoulder: [0.38, y, 0.9] }), b = closeBar([f(0.5), f(0.5), f(0.52)], 1);
  ok(b && b.point === 'shoulders' && Math.abs(b.barY - (0.5 + LOW.kDuck * 0.24)) < 1e-3, 'v6 close: bar = shoulders + kDuck x sw (' + (b && b.barY) + ')');
  const B = createLowBeat({ bar: b }); B.start(0);
  ok(B.feed({ nose: [0.5, 0.9, 0.9], ...f(0.5) }, 0) === null && B.feed({ ...f(0.5) }, 300) === null, 'v6 close: standing shoulders (even a low nose) = no win');
  ok(B.feed(f(0.62), 400) === null && B.feed(f(0.62), 610) === 'win', 'v6 close: shoulders under the bar 200 ms = win');
  ok(closeBar([{ nose: [0.5, 0.3, 0.9] }], 1) === null, 'v6 close: no shoulders = no bar (the page says it, nothing claimed)'); }
// 6. v6: at 8 s the bar slides up a little (easier) - RAISE_FRAC of the way back to the standing point; a dip that missed now wins
{ const bar = { noseY: 0.3, barY: 0.5, torso: 0.4 }, B = createLowBeat({ bar }); B.start(0); const n = y => ({ nose: [0.5, y, 0.9] });
  B.feed(n(0.46), 0); ok(B.feed(n(0.46), 300) === null, 'v6 raise: 0.46 is above the first bar 0.50');
  const y = B.raise(); ok(Math.abs(y - (0.5 - LOW.raiseFrac * 0.2)) < 1e-6 && B.state().raised, 'v6 raise: bar 0.50 -> ' + y);
  B.feed(n(0.46), 400); ok(B.feed(n(0.46), 620) === 'win', 'v6 raise: the same dip wins under the raised bar'); }
console.log(fail ? `\n${fail} FAILED` : '\nALL PASS'); process.exit(fail ? 1 : 0);
