/* test/energy_test.mjs — NOVA ENERGY DANCE offline checks (plan docs/NOVA-ENERGY-DANCE-PLAN-v2-2026-12-05.md section 9 step 1).
   No browser: beta/lib/energy-game.js + beta/lib/move-school.js on recorded keypoints with a FAKE clock.
     node test/energy_test.mjs            -> prints every check, exits 1 on a failure
   The tracks (all MoveNet Lightning, kp.js play-recording format): Nova's own pose track media/nova-dance-ref.json (5 fps,
   the sanity check: each detector must fire in her own move window and stay silent while she stands 0-6 s), the still
   clips test/clips/frozen-body + still-sway, the energetic clip dance-hype, pose-armsup, and the test girl
   test/clips/dance-kid-mirrored (the girl on the right of the same video, mirrored, the whole song). NO REAL CHILD'S
   RECORDING EXISTS YET: these prove the code does what the plan says, not that the thresholds fit a child (QUESTION). */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';
import { MOVES, SONG, T, LINES, bodyOf, createDetectors, createEnergy, createMeter, createBonus, novaMoveTimes, gapLine, createSong, quantile, starsFor, realMoment } from '../beta/lib/energy-game.js';
import { createMoveSchool, SCHOOL_LINES } from '../beta/lib/move-school.js';

const ROOT = join(fileURLToPath(new URL('.', import.meta.url)), '..');
const load = p => JSON.parse(readFileSync(join(ROOT, p), 'utf8'));
let fails = 0; const ok = (c, msg) => { console.log((c ? 'PASS ' : 'FAIL ') + msg); if (!c) fails++; };
const run = (rec, from = 0, to = 1e9) => { const D = createDetectors(), A = rec.h / rec.w, out = { swing: [], low: [], sky: [] };
  rec.frames.forEach((f, i) => { const t = i / rec.fps; if (t < from || t > to) return; for (const e of D.feed(f, t, A)) out[e.move].push(+t.toFixed(1)); }); return out; };
/* a clip played on a loop for durS seconds (the short still clips are 10 s) */
const looped = (rec, durS) => ({ ...rec, frames: Array.from({ length: Math.round(durS * rec.fps) }, (_, i) => rec.frames[i % rec.frames.length]) });

const nova = load('media/nova-dance-ref.json'), frozen = load('test/clips/frozen-body.json'), sway = load('test/clips/still-sway.json'),
      hype = load('test/clips/dance-hype.json'), armsup = load('test/clips/pose-armsup.json'), girl = load('test/clips/dance-kid-mirrored.json');

console.log('\n== 1. detectors on Nova\'s own track (sanity: her own move windows) ==');
const nf = run(nova);
for (const m of MOVES){ const inWin = nf[m.id].filter(t => t >= m.nova[0] - 0.5 && t <= m.nova[1] + 0.5);
  ok(inWin.length > 0, `${m.id}: fires inside her window ${m.nova.join('-')} s -> ${JSON.stringify(inWin)}`); }
{ const st = run(nova, 0, 6); ok(!st.swing.length && !st.low.length && !st.sky.length, `Nova standing 0-6 s: silent ${JSON.stringify(st)}`); }
ok(nf.low.every(t => t >= 34 && t <= 41), `low fires ONLY in her go-low part (34-41 s): ${JSON.stringify(nf.low)}`);
ok(nf.sky.every(t => t >= 103 && t <= 106), `sky fires ONLY at her arms-up (103-106 s): ${JSON.stringify(nf.sky)}`);
console.log(`     (swing also fires ${nf.swing.length} times across her whole dance: she sways side to side a lot - these are the "with Nova!" moments)`);

console.log('\n== 2. silent on still bodies ==');
for (const [n, r] of [['frozen-body (60 s loop)', looped(frozen, 60)], ['still-sway (60 s loop)', looped(sway, 60)]]){
  const x = run(r); ok(!x.swing.length && !x.low.length && !x.sky.length, `${n}: no move ${JSON.stringify(x)}`); }

console.log('\n== 3. moves on the other clips (reported; dance-hype is real energetic dancing, not a random wiggle) ==');
{ const a = run(armsup); ok(a.sky.length === 1, `pose-armsup: SKY fires once ${JSON.stringify(a)}`); }
{ const h = run(hype); console.log(`     dance-hype 10 s: ${JSON.stringify(h)}  (no LOW / SKY; it sways side to side)`); ok(!h.low.length && !h.sky.length, 'dance-hype: no LOW, no SKY'); }
/* the test girl, with HER standing torso measured as the page does under the word cards (0-8 s of the song, she stands) */
const girlStanding = (() => { const A = girl.h / girl.w, r = []; girl.frames.slice(0, 40).forEach(f => { const b = bodyOf(f, A); if (b && b.torso != null && b.torso / b.sw <= 2.6) r.push(b.torso / b.sw); }); return quantile(r, 0.5); })();
{ const D = createDetectors(), A = girl.h / girl.w, g = { swing: [], low: [], sky: [] }; D.setStanding(girlStanding);
  girl.frames.forEach((f, i) => { for (const e of D.feed(f, i / girl.fps, A)) g[e.move].push(+(i / girl.fps).toFixed(1)); });
  console.log(`     test girl whole song (standing torso ${girlStanding.toFixed(2)} sw): swing ${g.swing.length}, low ${JSON.stringify(g.low)}, sky ${JSON.stringify(g.sky)}`);
  console.log('     QUESTION (reported, not a pass/fail): her hands-on-knees at 34.6-39.6 s (seen on the picture) shrinks her torso only 13-32 % and');
  console.log('     puts her wrists 0.51-0.84 sw from her knees - the plan\'s starting values (35 %, 0.5 sw) do not see it. Nova bends deeper (62 %).');
  ok(!g.sky.length, 'test girl: no SKY (at 1:44 she hugs herself instead - checked on the picture)'); }

console.log('\n== 4. energy (sw per second, fps-independent) ==');
const eStats = (rec, durS) => { const r = durS ? looped(rec, durS) : rec, E = createEnergy(), A = r.h / r.w, v = [];
  r.frames.forEach((f, i) => { const e = E.feed(f, i / r.fps, A); if (E.n) v.push(e); }); return { p10: quantile(v, 0.1), p50: quantile(v, 0.5), p90: quantile(v, 0.9) }; };
const ES = { frozen: eStats(frozen, 30), sway: eStats(sway, 30), hype: eStats(hype, 30), girl: eStats(girl), nova: eStats(nova) };
for (const [k, s] of Object.entries(ES)) console.log(`     ${k.padEnd(7)} p10 ${s.p10.toFixed(2)}  p50 ${s.p50.toFixed(2)}  p90 ${s.p90.toFixed(2)}`);
ok(ES.frozen.p50 < ES.sway.p50 && ES.sway.p50 < ES.hype.p50, 'energy: frozen < standing sway < dancing');
ok(ES.frozen.p90 < 0.2, 'energy: a frozen body reads < 0.2 sw/s (detector jitter only)');
/* the same body at 30 fps vs 5 fps: the speed is per second over ~0.2 s, so the frame rate must not change it much */
{ const sub = { ...hype, fps: hype.fps / 4, frames: hype.frames.filter((_, i) => i % 4 === 0) }, a = eStats(hype, 30).p50, b = eStats(sub, 30).p50;
  ok(Math.abs(a - b) / a < 0.35, `energy is fps-independent: dance-hype 24 fps p50 ${a.toFixed(2)} vs 6 fps p50 ${b.toFixed(2)}`); }

console.log('\n== 5. meter (fake clock) ==');
{ const M = createMeter(); M.calibrate({ calmSamples: [0.2, 0.2, 0.25], warmSamples: Array(20).fill(2) });
  let t = 0, minL = 1, fires = [], lvl = [];
  for (; t < 30; t += 0.1){ const r = M.tick(3, 0.1, t); if (r.fire) fires.push(+t.toFixed(1)); lvl.push(M.level); }
  ok(fires.length === 1, `full effort 30 s: FIRE once (rests ${T.fireEveryS} s) at ${fires}`);
  ok(fires[0] < 10, `full effort reaches FIRE within 10 s (${fires[0]} s)`);
  for (; t < 60; t += 0.1){ M.tick(0, 0.1, t); minL = Math.min(minL, M.level); }
  ok(M.level === 0 && minL >= 0, `standing still 30 s: the bar drains to 0 and never below (${M.level})`);
  for (; t < 120; t += 0.1){ const r = M.tick(3, 0.1, t); if (r.fire) fires.push(+t.toFixed(1)); }
  ok(fires.length >= 2 && fires.every((x, i) => !i || x - fires[i - 1] >= T.fireEveryS), `FIRE never twice inside ${T.fireEveryS} s: ${fires}`);
  const M2 = createMeter(); const c = M2.calibrate({ calmSamples: [0.3, 0.3, 0.3], warmSamples: Array(20).fill(0.4) });
  ok(c.full >= c.calm + T.minSpan - 1e-9, `a child who stood still in the warm-up: full is kept >= calm + ${T.minSpan} (${JSON.stringify(c)})`);
  const M3 = createMeter(); const c3 = M3.calibrate({}); ok(c3.fromDefaults && c3.calm === T.calmDefault, `no body in calibration: the defaults ${JSON.stringify(c3)}`); }

console.log('\n== 6. bonus timing + her gap lines ==');
{ const B = createBonus({ low: [36] });
  const a = B.take({ move: 'low' }, 35.0), b = B.take({ move: 'low' }, 37.0), c = B.take({ move: 'low' }, 39.5), d = B.take({ move: 'swing' }, 37.1);
  ok(a && a.withNova && !b && c && !c.withNova && d, `each move at most once per ${T.bonusEveryS} s; "with Nova" within +-${T.withNovaS} s`); }
{ const all = [LINES.warm, ...Object.values(LINES.move), LINES.fire, LINES.energy, ...Object.values(LINES.tip), ...Object.values(SCHOOL_LINES.got), SCHOOL_LINES.nice];
  const words = s => s.split(/\s+/).filter(w => /[A-Za-z]/.test(w)).length, NEG = /\b(no|not|wrong|miss|missed|fail|failed|bad|oops|mistake|lose|lost)\b/i;
  ok(all.every(l => words(l) <= 4), 'every pre-made line <= 4 words: ' + all.map(l => `"${l}"`).join(' '));
  ok(all.every(l => !NEG.test(l)), 'no negative word in any line');
  const said = new Set(), l1 = gapLine({ counts: { swing: 0, low: 3, sky: 0 }, fires: 0, tier: 1 }, said, { low: 3 }); said.add(l1.text);
  const l2 = gapLine({ counts: { swing: 0, low: 2, sky: 0 }, fires: 0, tier: 1 }, said, { low: 5 }); if (l2) said.add(l2.text);   // LOW said already: nothing new and true -> the one tip
  const l3 = gapLine({ counts: { swing: 0, low: 0, sky: 0 }, fires: 0, tier: 0 }, said, { low: 5 });
  ok(l1.text === LINES.move.low && l2 && /^Now/.test(l2.text) && l3 === null, `fact-fed, never twice, a tip only with no new fact, one tip per song: "${l1.text}" / "${l2?.text}" / ${l3}`); }

console.log('\n== 7. MOVE SCHOOL (fake clock, a recorded body as the child) ==');
function school(childFor){   // childFor(move) -> { rec, from } the frames shown to the detector in the try window
  const S = createMoveSchool(), ev = []; let t = 0; ev.push(...S.start(t));
  const still = frozen, A0 = still.h / still.w;
  while (!S.S.done && t < 120){
    const st = S.S.step, mv = S.moves[S.S.i];
    let f = still.frames[Math.floor(t * still.fps) % still.frames.length], A = A0;
    if (st === 'try'){ const c = childFor(mv.id); const k = Math.floor((c.from + (t - S.S.at)) * c.rec.fps); f = c.rec.frames[Math.min(c.rec.frames.length - 1, k)]; A = c.rec.h / c.rec.w; }
    ev.push(...S.feed(f, t, A)); ev.push(...S.tick(t, { clipEnded: st === 'show' && t - S.S.at >= mv.cut[1] - mv.cut[0] })); t += 1 / 24; }
  return { S, ev, t };
}
{ const r = school(m => ({ rec: nova, from: MOVES.find(x => x.id === m).nova[0] }));
  ok(r.S.S.results.every(x => x.seen), `Nova's own moves as the child: all 3 "got it" ${JSON.stringify(r.S.S.results.map(x => [x.move, x.seen, x.inS]))}`);
  ok(r.t < 50, `move school takes ${r.t.toFixed(1)} s (plan: ~40 s)`);
  ok(r.S.standingTorso() > 0, `standing torso measured under the cards: ${r.S.standingTorso()?.toFixed(2)} sw; calm samples ${r.S.calmSamples().length}`); }
{ const r = school(() => ({ rec: frozen, from: 0 }));
  ok(r.S.S.results.every(x => !x.seen) && r.ev.filter(e => e.step === 'nice').every(e => e.line === SCHOOL_LINES.nice) && r.ev.some(e => e.step === 'done'),
     `a still child: 3 x "${SCHOOL_LINES.nice}", school still ends (${r.t.toFixed(1)} s)`); }

console.log('\n== 8. THE SONG (video clock): the test girl dancing vs a still child ==');
function song(rec, label){
  const novaFires = novaMoveTimes(nova), G = createSong({ novaFires, calmSamples: Array(60).fill(ES.sway.p50), standing: girlStanding }), A = rec.h / rec.w, ev = [];
  for (let i = 0; i < Math.round(SONG.end * rec.fps); i++){ const t = i / rec.fps; ev.push(...G.clock(t)); ev.push(...G.feed(rec.frames[i % rec.frames.length], t, A)); }
  const s = G.summary(), gaps = ev.filter(e => e.type === 'gap').map(e => e.line ? e.line.text + ' [' + e.line.fact + ']' : '(quiet)');
  console.log(`     ${label}: ${JSON.stringify(s)}\n       FIRE at ${JSON.stringify(ev.filter(e => e.type === 'fire').map(e => e.songT))}, gap lines ${JSON.stringify(gaps)}, calibrated ${JSON.stringify(ev.find(e => e.type === 'calibrated'))}`);
  return { s, ev }; }
{ const g = song(girl, 'test girl'); ok(g.s.fires >= 1, 'the dancing girl reaches FIRE'); ok(g.s.counts.swing >= 1, 'her swings count as bonuses (her lows: see the QUESTION above)');
  ok(g.ev.filter(e => e.type === 'gap').length === 3, 'one line chance per quiet gap (3)'); }
{ const f = song(looped(frozen, SONG.end + 1), 'still child'); ok(f.s.fires === 0 && f.s.counts.swing + f.s.counts.low + f.s.counts.sky === 0, 'a still child: no FIRE, no bonus');
  ok(f.s.stars >= 1 && f.s.moment === 'you danced the whole song', `a still child still gets a kind ending: ${f.s.stars} star, "${f.s.moment}"`);
  const fl = f.ev.filter(e => e.type === 'gap' && e.line);
  ok(fl.length === 1 && /^Now/.test(fl[0].line.text), 'a still child hears ONE future tip in the gaps (no praise for what did not happen), then quiet'); }
ok(starsFor(0, 0) === 1 && realMoment({ swing: 0, low: 6, sky: 1 }, 0) === 'you went low six times', 'ending: 1 star minimum, the real moment from the counts');

console.log(fails ? `\n${fails} FAILED` : '\nALL PASS'); process.exit(fails ? 1 : 0);
