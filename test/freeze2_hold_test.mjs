/* test/freeze2_hold_test.mjs — node test/freeze2_hold_test.mjs */
import { readFileSync } from 'fs';
import { createJudges } from '../beta/freeze2/judges.js';
import { Hold } from '../beta/freeze2/hold.js';
const S = JSON.parse(readFileSync(new URL('../beta/freeze2/script.json', import.meta.url))); const T = S.tune;
let seed = 11; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const gauss = s => { let u = 0, v = 0; while (!u) u = rnd(); while (!v) v = rnd(); return Math.sqrt(-2*Math.log(u))*Math.cos(2*Math.PI*v)*s; };
const SW = 0.2, CX = 0.5, SY = 0.4;
// pose(t): arms swinging while dancing, still otherwise
/* [2026-11-30] jitter 0.002 (was 0.004): with the gold line (script.json moveTight 0.45) the synthetic still body must read like a
   REAL still body. Measured (judges.js energy, headJoint on, 15 fps): jitter 0.004 -> still p50 0.53 / p90 0.61 - five times the
   real detector on a motionless body (test/clips frozen-body: p50 0.06, p90 0.11) and above Refael's real pauses (0.30 / 0.41,
   cafe 2026-10-17; his still holds 2026-11-30: 0.10-0.34). Jitter 0.002 -> p50 0.26 / p90 0.31 = a real still human. */
function frame(dancing, t, jitter = 0.002, flip = 0.02, visible = true){
  const amp = dancing === 'fidget' ? 0.12 : dancing === 'gentle' ? 0.3 : 1;   // [2026-11-30] gentle = arms drifting, ~0.6-0.9 sw/s (between the gold line and thr.move)
  const a = dancing ? Math.sin(t * 7) * 0.12 * amp : 0, b = dancing ? Math.cos(t * 5) * 0.06 * amp : 0; const j = () => gauss(jitter);
  const v = visible ? 0.85 : 0.1;
  const k = { lShoulder:{x:CX+SW/2+j()+b*0.3,y:SY+j(),vis:v}, rShoulder:{x:CX-SW/2+j()+b*0.3,y:SY+j(),vis:v},
    lElbow:{x:CX+0.12+j()+b,y:SY+0.15-a+j(),vis:v}, rElbow:{x:CX-0.12+j()+b,y:SY+0.15+a+j(),vis:v},
    lWrist:{x:CX+0.13+j()+b,y:SY+0.3-2*a+j(),vis:v}, rWrist:{x:CX-0.13+j()+b,y:SY+0.3+2*a+j(),vis:v}, nose:{x:CX+j(),y:SY-0.14+j(),vis:v} };
  if (rnd() < flip) k.lWrist.x += (rnd() < .5 ? -1 : 1) * 0.25;
  return k;
}
// a scenario: dance until the stop, then behave per `after(tRel)` → {dancing, visible}
function run(after, hold = 2.5, fps = 15){
  const J = createJudges(T); let t = 0;
  J.startSample('still'); for (let f = 0; f < 30; f++){ t += 1/fps; J.update(frame(false, t), t); } J.stopSample(); J.finishCalibration();
  for (let f = 0; f < 45; f++){ t += 1/fps; J.update(frame(true, t), t); }                 // 3s of dancing before the stop
  const t0 = t, H = new Hold(J, t0, hold, T);
  for (let f = 0; f <= Math.ceil((hold + 0.3) * fps); f++){ t += 1/fps; const s = after(t - t0); const k = frame(s.dancing, t, 0.002, 0.02, s.visible !== false); /* [2026-11-30] 0.002: see frame() */ J.update(k, t); const r = H.feed(k, t); if (r) return r; }
  return H.finish();
}
let pass = 0, fail = 0; const out = [];
function check(name, n, fn, want, minPct = 95){ let ok = 0; for (let i = 0; i < n; i++) if (fn() === want) ok++;
  const p = ok/n*100, good = p >= minPct; good ? pass++ : fail++; out.push(`${good?'PASS':'FAIL'}  ${name.padEnd(52)} ${ok}/${n} (${p.toFixed(0)}%) want ${want}`); }
check('stops within 0.4s (normal kid) → held', 80, () => run(tr => ({ dancing: tr < 0.4 })), 'held');
check('stops at 0.55s (slow to stop, inside grace) → held', 80, () => run(tr => ({ dancing: tr < 0.55 })), 'held');
check('perfectly still all hold → held', 80, () => run(() => ({ dancing: false })), 'held');
check('starts dancing again at 1.8s (late break) → almost', 80, () => run(tr => ({ dancing: tr < 0.3 || tr > 1.8 })), 'almost');
check('keeps dancing through the whole hold → missed', 80, () => run(() => ({ dancing: true })), 'missed');
check('breaks at 1.0s → missed', 80, () => run(tr => ({ dancing: tr < 0.3 || tr > 1.0 })), 'missed');
check('walks out of frame → noshow', 40, () => run(tr => ({ dancing: false, visible: false })), 'noshow');
check('star freeze 5s, still → held', 60, () => run(tr => ({ dancing: tr < 0.4 }), 5.0), 'held');
check('star freeze 5s, breaks at 3.5s → almost', 60, () => run(tr => ({ dancing: tr < 0.4 || tr > 3.5 }), 5.0), 'almost');
check('slow laptop 8fps, still → held', 60, () => run(tr => ({ dancing: tr < 0.4 }), 2.5, 8), 'held');
/* [2026-11-30] GRADED: a fidgeting kid reads p50 0.44 / p90 0.51 - on the gold line. Gold or SILVER, never a miss (never-negative). */
{ let ok = 0, gold = 0; const n = 80; for (let i = 0; i < n; i++){ const r = run(tr => ({ dancing: tr < 0.4 ? true : 'fidget' })); if (r === 'held' || r === 'almost') ok++; if (r === 'held') gold++; }
  const good = ok / n >= 0.95; good ? pass++ : fail++; out.push(`${good?'PASS':'FAIL'}  ${'fidgets a little while frozen (wobbly kid) → gold or silver'.padEnd(52)} ${ok}/${n} never missed (gold ${gold}, silver ${ok - gold})`); }
check('arms drift through the whole hold (over the gold line, under thr.move) → silver', 80, () => run(tr => ({ dancing: tr < 0.4 ? true : 'gentle' })), 'almost');
/* [2026-11-30] EDGE: a still child whose hand leaves the frame in the middle of the hold (Refael's holds 1-2: the hand came INTO
   the frame) = silver, never a miss; a hand that leaves while the pose is struck (inside the grace) is settling = still gold */
function runEdge(atS){ const J = createJudges(T); let t = 0;
  J.startSample('still'); for (let f = 0; f < 30; f++){ t += 1/15; J.update(frame(false, t), t); } J.stopSample(); J.finishCalibration();
  for (let f = 0; f < 45; f++){ t += 1/15; J.update(frame(true, t), t); }
  const t0 = t, H = new Hold(J, t0, 2.5, T);
  for (let f = 0; f <= 42; f++){ t += 1/15; const k = frame(t - t0 < 0.4, t); if (t - t0 >= atS){ delete k.lWrist; delete k.lElbow; } J.update(k, t); const r = H.feed(k, t); if (r) return r; }
  return H.finish(); }
check('a hand leaves the frame at 1.2 s, body still → silver', 60, () => runEdge(1.2), 'almost');
check('a hand leaves the frame at 0.2 s (striking the pose) → gold', 60, () => runEdge(0.2), 'held');
// confidence for praise specificity
{ let hi=0,n=60; for(let i=0;i<n;i++){ const J=createJudges(T); let t=0; J.startSample('still'); for(let f=0;f<30;f++){t+=1/15;J.update(frame(false,t),t);} J.stopSample(); J.finishCalibration();
    const H=new Hold(J,t,2.5,T); for(let f=0;f<=45;f++){t+=1/15;const k=frame(false,t);J.update(k,t);H.feed(k,t);} H.finish(); if(H.confidence()>=0.8) hi++; }
  const ok=hi/n>=0.9; ok?pass++:fail++; out.push(`${ok?'PASS':'FAIL'}  still child → high confidence (specific praise)          ${hi}/${n}`); }
{ const J=createJudges(T); let t=0; J.startSample('still'); for(let f=0;f<30;f++){t+=1/15;J.update(frame(false,t),t);} J.stopSample(); J.finishCalibration();
  const H=new Hold(J,t,2.5,T); for(let f=0;f<=45;f++){t+=1/15;const k=frame(false,t,0.004,0.02,false);J.update(k,t);H.feed(k,t);} H.finish();
  const ok=H.confidence()<=0.3; ok?pass++:fail++; out.push(`${ok?'PASS':'FAIL'}  out of frame → low confidence (stay quiet)`); }
console.log(out.join('\n')); console.log(`\n${pass} pass · ${fail} fail`); process.exit(fail ? 1 : 0);
