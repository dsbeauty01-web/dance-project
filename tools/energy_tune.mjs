/* tools/energy_tune.mjs — RE-TUNE the Energy Dance detectors on a real recording (plan docs/NOVA-ENERGY-DANCE-PLAN-v2-2026-12-05.md
   section 9 step 0: "a 60 s laptop-camera recording at 2.5 m of a person doing swing, go low, arms up and standing still").
   Runs beta/lib/energy-game.js - the page's own code - so what it prints is what the page would do.

   1. the recording -> a pose track with the page's own detector (MoveNet Lightning):
        node tools/dance_extract.mjs rec.mp4 rec.json 15
   2. say what the person did when (seconds, any order, any number of segments):
        node tools/energy_tune.mjs rec.json "still:0-8,swing:8-18,low:20-30,sky:32-40,still:42-50"
      optional 3rd arg: mirror=1 (a selfie recording that was already flipped - the detectors do not care, energy neither)

   Prints: every fire (inside / outside its labelled segment), energy per segment (-> calm / full for the meter), then a
   sweep of each detector's main threshold: hits = labelled segments of that move with >= 1 fire, false = fires outside
   them. Pick the value with all hits and 0 false, write it into energy-game.js T with the recording's name as the source.
   Nothing is changed automatically. */
import { readFileSync } from 'node:fs';
import { createDetectors, createEnergy, T, quantile, bodyOf } from '../beta/lib/energy-game.js';

const [, , FILE, LAB = ''] = process.argv;
if (!FILE){ console.log('usage: node tools/energy_tune.mjs <track.json> "still:0-8,swing:8-18,low:20-30,sky:32-40"'); process.exit(2); }
const rec = JSON.parse(readFileSync(FILE, 'utf8')), A = rec.h / rec.w, fps = rec.fps || 30;
const labels = LAB.split(',').filter(Boolean).map(s => { const [k, r] = s.split(':'), [a, b] = r.split('-').map(Number); return { k, a, b }; });
const inLab = (m, t) => labels.some(l => l.k === m && t >= l.a - 0.5 && t <= l.b + 0.5);
const dur = rec.frames.length / fps;
console.log(`${FILE}: ${rec.frames.length} frames, ${fps} fps, ${dur.toFixed(1)} s, ${rec.w}x${rec.h}; labels ${JSON.stringify(labels)}`);

/* the standing torso, as the page measures it under the word cards: the median torso/shoulder-width of the "still"
   segments (facing the camera, <= 2.6 sw). No still segment = the detectors' rolling estimate (less reliable). */
const stillR = []; rec.frames.forEach((f, i) => { const t = i / fps; if (!labels.some(l => l.k === 'still' && t >= l.a && t <= l.b)) return;
  const b = bodyOf(f, A); if (b && b.torso != null && b.torso / b.sw <= 2.6) stillR.push(b.torso / b.sw); });
const STANDING = stillR.length >= 3 ? quantile(stillR, 0.5) : null;
console.log('standing torso (median of the still segments, as the page measures it under the cards): ' + (STANDING ? STANDING.toFixed(2) + ' sw' : 'none - rolling estimate'));
function run(opt){ const D = createDetectors(opt), E = createEnergy(opt), fires = [], en = []; if (STANDING) D.setStanding(STANDING);
  rec.frames.forEach((f, i) => { const t = i / fps; for (const e of D.feed(f, t, A)) fires.push(e); const v = E.feed(f, t, A); if (E.n) en.push([t, v]); });
  return { fires, en }; }
function score(fires, m){ const segs = labels.filter(l => l.k === m), F = fires.filter(e => e.move === m);
  return { hits: segs.filter(l => F.some(e => e.t >= l.a - 0.5 && e.t <= l.b + 0.5)).length, of: segs.length, false: F.filter(e => !inLab(m, e.t)).length }; }

const base = run({});
console.log('\n== fires with the current thresholds ==');
for (const e of base.fires) console.log(`  ${e.t.toFixed(2).padStart(7)} s  ${e.move.padEnd(5)} ${labels.length ? (inLab(e.move, e.t) ? 'inside its segment' : 'OUTSIDE (false?)') : ''}  ${JSON.stringify(e)}`);
for (const m of ['swing', 'low', 'sky']) console.log(`  ${m}: ${JSON.stringify(score(base.fires, m))}`);

console.log('\n== energy per segment (sw per second) ==');
for (const l of labels.length ? labels : [{ k: 'all', a: 0, b: dur }]){ const v = base.en.filter(([t]) => t >= l.a && t <= l.b).map(x => x[1]);
  console.log(`  ${(l.k + ' ' + l.a + '-' + l.b).padEnd(16)} p10 ${quantile(v, 0.1)?.toFixed(2)}  p50 ${quantile(v, 0.5)?.toFixed(2)}  p90 ${quantile(v, 0.9)?.toFixed(2)}`); }
console.log(`  meter now: calm default ${T.calmDefault}, full = p90 of the warm-up x ${T.fullX} (>= calm + ${T.minSpan})`);

if (labels.length){
  console.log('\n== sweeps (hits/of, false) ==');
  const SW = { swing: ['swingEach', [0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5]], low: ['lowShrink', [0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5]], lowK: ['lowKneeSw', [0.3, 0.4, 0.5, 0.6, 0.8]], sky: ['skyHoldS', [0.1, 0.2, 0.3, 0.5, 0.8]] };
  for (const [m, [k, vals]] of Object.entries(SW)){ const mv = m === 'lowK' ? 'low' : m;
    console.log(`  ${k} (now ${T[k]}): ` + vals.map(v => { const s = score(run({ [k]: v }).fires, mv); return `${v} -> ${s.hits}/${s.of}, ${s.false} false`; }).join(' | ')); }
}
