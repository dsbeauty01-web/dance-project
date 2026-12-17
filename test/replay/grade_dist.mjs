/* test/replay/grade_dist.mjs (2026-11-30) - the GRADED freeze judge (gold / silver / miss) over every 2.5 s window of replay
   clips, after calibrating on each clip's first 2 s (as test/replay/freeze.mjs), plus the sustained energy (the max over the
   hold of the min across breakHoldS) distribution.
     node test/replay/grade_dist.mjs frozen-body,still-sway,dance-hype ['{"moveTight":0.45}']   (tune overrides, JSON) */
import { readFileSync } from 'fs';
import { fileURLToPath } from 'node:url';
const R = fileURLToPath(new URL('../../', import.meta.url));
const { createJudges } = await import(R + 'beta/freeze2/judges.js');
const { Hold } = await import(R + 'beta/freeze2/hold.js');
const { toJudge, frameAt } = await import(R + 'beta/lib/kp.js');
const base = JSON.parse(readFileSync(R + 'beta/freeze2/script.json')).tune;
const clips = process.argv[2].split(','), over = JSON.parse(process.argv[3] || '{}');
const T = { ...base, ...over, seenMin: 0.8 };
for (const c of clips){
  const rec = JSON.parse(readFileSync(R + 'test/clips/' + c + '.json')); const dt = 1 / rec.fps, dur = rec.frames.length / rec.fps;
  const J = createJudges(T); J.startSample('still'); for (let t = 0; t < 2; t += dt){ const k = toJudge(frameAt(rec, t)); if (k) J.update(k, t); } J.stopSample(); J.finishCalibration();
  const cnt = { held: 0, almost: 0, missed: 0, noshow: 0 }; const sus = [];
  for (let s = 0; s + 2.5 <= dur + 1e-9; s += 0.25){
    const W = createJudges(T); Object.assign(W.st.thr, J.st.thr);
    for (let t = s - 1; t < s; t += dt){ const k = toJudge(frameAt(rec, t)); if (k) W.update(k, t); }
    const h = new Hold(W, s, 2.5, T); const E = [];
    for (let t = s; t < s + 2.5; t += dt){ const k = toJudge(frameAt(rec, t)); if (k) W.update(k, t); h.feed(k, t); if (t >= s + 0.6) E.push(W.st.energy); }
    const r = h.result ?? h.finish(); cnt[r]++;
    const w = Math.round(0.25 / dt); let m = 0; for (let a = 0; a + w <= E.length; a++) m = Math.max(m, Math.min(...E.slice(a, a + w))); sus.push(m);
  }
  const n = Object.values(cnt).reduce((a, b) => a + b, 0) - cnt.noshow; const pc = x => n ? Math.round(100 * x / n) : '-';
  sus.sort((a, b) => a - b); const q = p => sus.length ? sus[Math.min(sus.length - 1, Math.floor(p * sus.length))].toFixed(2) : '-';
  console.log(`${c.padEnd(32)} thr ${J.st.thr.move.toFixed(2)}/${J.st.thr.tight.toFixed(2)} gold ${String(pc(cnt.held)).padStart(3)}% silver ${String(pc(cnt.almost)).padStart(3)}% miss ${String(pc(cnt.missed)).padStart(3)}%  (n ${n}, noshow ${cnt.noshow})  sustained p50 ${q(.5)} p90 ${q(.9)} max ${q(1)}`);
}
