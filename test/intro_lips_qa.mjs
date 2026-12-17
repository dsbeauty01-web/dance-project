// LIPS QA (mode 3, light mouth v2): plays HER OWN voice (media/light/her_voice_intro.wav, OpenAI marin) into her voice tap and measures what the
// mouth does: does it open with the voice, close in silence, how often it jumps (flicker), and grabs frames to look at.
import { createRequire } from 'module'; const { chromium } = createRequire(import.meta.url)(process.env.PW || 'playwright');
const BASE = process.argv[2] || 'http://localhost:8766/dance-project/beta/nova-intro.html';
const OUT = process.argv[3] || '.';
let fail = 0; const check = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fail++; };
const b = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'] });
const p = await b.newPage({ viewport: { width: 1280, height: 900 } }); const errs = []; p.on('pageerror', e => errs.push(e.message));
await p.goto(BASE + '?mode=lips&vfmock=1&camfake=1&api=http://127.0.0.1:9');
await p.waitForFunction(() => !document.getElementById('go').disabled, null, { timeout: 60000 }); await p.click('#go');
await p.waitForFunction(() => window.lightState && window.vf, null, { timeout: 20000 });
// 2 s silence, then the voice, then 2 s silence; sample the mouth 30x a second
const res = await p.evaluate(async () => {
  const ac = window.vf.voiceNode.context; await ac.resume();
  const a = new Audio('../media/light/her_voice_intro.wav'); a.crossOrigin = 'anonymous'; await new Promise(r => { a.oncanplaythrough = r; a.load(); });
  const src = ac.createMediaElementSource(a); src.connect(window.vf.voiceNode);
  const S = []; const t0 = performance.now(); let playing = false, voiceFrom = 0, voiceTo = 0;
  const tk = setInterval(() => S.push({ t: performance.now() - t0, lv: window.lightState.level, db: window.lightState.db, drawn: window.lightState.drawn, on: playing }), 33);
  await new Promise(r => setTimeout(r, 2000)); voiceFrom = performance.now() - t0; playing = true; await a.play();
  await new Promise(r => { a.onended = r; }); playing = false; voiceTo = performance.now() - t0; await new Promise(r => setTimeout(r, 2000)); clearInterval(tk);
  return { S, voiceFrom, voiceTo, dur: a.duration };
});
const sil = res.S.filter(x => !x.on), voc = res.S.filter(x => x.on);
const avg = a => a.reduce((s, x) => s + x.lv, 0) / Math.max(a.length, 1);
const changes = voc.reduce((n, x, i) => n + (i && x.lv !== voc[i - 1].lv ? 1 : 0), 0) / (voc.length / 30);
const hist = Array.from({ length: 8 }, (_, k) => voc.filter(x => x.lv === k).length);
console.log(`voice ${res.dur.toFixed(1)} s | mouth level silence avg ${avg(sil).toFixed(2)} | voice avg ${avg(voc).toFixed(2)} | changes/s ${changes.toFixed(1)} | levels used ${JSON.stringify(hist)}`);
check(avg(sil) < 0.3, 'mouth stays closed in silence');
check(avg(voc) >= 1.5, 'mouth opens with her voice');
check(hist.filter(n => n > 0).length >= 4, 'mouth uses several opening sizes (not just open/shut)');
check(changes <= 12, 'mouth changes at most ~12 times a second (more reads as flicker): ' + changes.toFixed(1));
const sd = Math.sqrt(voc.reduce((q, x) => q + Math.pow(x.lv - avg(voc), 2), 0) / voc.length); console.log('level spread (sd) ' + sd.toFixed(2));
check(sd >= 2.2, 'mouth MOVES: level spread >= 2.2 (v1 on her voice was flat-open)');
check(hist[7] + hist[6] > 0 && hist[0] > 0, 'reaches both closed and wide open while she talks');
check(res.S[res.S.length - 1].drawn > 0, 'mouth sprites were drawn');
// frames to look at: closed, medium, wide
for (const [name, want] of [['closed', 0], ['mid', 3], ['wide', 6]]) {
  await p.evaluate(async (w) => { const ac = window.vf.voiceNode.context; const o = ac.createOscillator(), g = ac.createGain(); g.gain.value = [0, 0.03, 0.06, 0.09, 0.12, 0.18, 0.3, 0.6][w]; o.connect(g); g.connect(window.vf.voiceNode); o.start(); window.__o = o; await new Promise(r => setTimeout(r, 600)); }, want);
  const lv = await p.evaluate(() => window.lightState.level);
  await p.locator('#nova').screenshot({ path: `${OUT}/lips_${name}_lv${lv}.png` }); await p.evaluate(() => { try { window.__o.stop(); } catch (_) {} });
  await p.waitForTimeout(300);
}
check(errs.length === 0, 'no page errors ' + errs.join('|').slice(0, 150));
await b.close(); console.log(fail ? '\nFAILED ' + fail : '\nALL PASS'); process.exit(fail ? 1 : 0);
