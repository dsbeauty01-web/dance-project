/* (PLAY is clicked with force: its breathe animation never lets Playwright call it "stable"; the button is checked to be inside the window first)
   test/proof/energy_own_cold.mjs (v3, 2026-12-07, PLAN step 0 "make it START" + step 1 contact sheet): N COLD starts of
   beta/energy-own.html (?live=0) at one window size - a fresh browser each time (no cache), the fake camera playing a child
   (--cam <y4m>), PLAY tapped, the child's "Yes!" sent at the ready turn. A run PASSES when the 3-2-1 reaches DANCE! with no page error.
   --shots: a screenshot at every stage of the first run (hello / explain / demo / turn / ready / dance / her tile talking / bye).
     node test/proof/energy_own_cold.mjs <tag> --cam kid.y4m --size 1366x768 --runs 5 --out dir [--shots] */
import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, extname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
let chromium; for (const p of ['playwright-core', '/opt/npm-tools/node_modules/playwright-core', '/opt/node-tools/node_modules/playwright-core']) { try { ({ chromium } = require(p)); break; } catch {} }
const ROOT = resolve(fileURLToPath(new URL('../..', import.meta.url)));
const A = process.argv.slice(2), TAG = A[0] || 'cold', opt = k => { const i = A.indexOf('--' + k); return i < 0 ? null : (A[i + 1] && !A[i + 1].startsWith('--') ? A[i + 1] : true); };
const OUT = resolve(opt('out') || '/tmp/energy-own-cold'); mkdirSync(OUT, { recursive: true });
const [VW, VH] = (opt('size') || '1366x768').split('x').map(Number), RUNS = +(opt('runs') || 5);
const TY = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.mp4': 'video/mp4', '.mp3': 'audio/mpeg', '.png': 'image/png', '.jpg': 'image/jpeg' };
const srv = http.createServer(async (req, res) => { try { const u = new URL(req.url, 'http://x'); let p = join(ROOT, decodeURIComponent(u.pathname));
  if (!extname(p)) p += '.html'; const b = await readFile(p), ty = TY[extname(p)] || 'application/octet-stream', r = req.headers.range?.match(/bytes=(\d*)-(\d*)/);
  if (r){ const a = +r[1] || 0, e = r[2] ? +r[2] : b.length - 1; res.writeHead(206, { 'Content-Type': ty, 'Content-Range': `bytes ${a}-${e}/${b.length}`, 'Accept-Ranges': 'bytes', 'Content-Length': e - a + 1 }); return res.end(b.subarray(a, e + 1)); }
  res.writeHead(200, { 'Content-Type': ty, 'Content-Length': b.length }); res.end(b); } catch { res.writeHead(404).end(); } }).listen(0);
const port = srv.address().port;
const args = ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'];
if (opt('cam')) args.push('--use-file-for-fake-video-capture=' + resolve(opt('cam')));
const results = [];
for (let run = 1; run <= RUNS; run++){
  const br = await chromium.launch({ executablePath: '/usr/bin/google-chrome', headless: true, args });
  const ctx = await br.newContext({ viewport: { width: VW, height: VH }, permissions: ['camera', 'microphone'], isMobile: VW < VH && VW < 600, hasTouch: VW < 900 });
  const pg = await ctx.newPage(); const con = []; pg.on('console', m => con.push(m.text())); pg.on('pageerror', e => con.push('PAGEERROR ' + e.message));
  const shot = async n => { if (opt('shots') && run === 1) await pg.screenshot({ path: join(OUT, `${TAG}-${n}.jpg`), type: 'jpeg', quality: 80 }); };
  const t0 = Date.now(); let ok = false, why = '', L = [];
  try {
    await pg.goto(`http://127.0.0.1:${port}/beta/energy-own.html?consent=1&backend=wasm&live=0${opt('extra') || ''}`);
    await pg.waitForFunction(() => !document.getElementById('play').disabled || document.getElementById('banner').style.display === 'block', null, { timeout: 120000 });
    await shot('0-start'); const loadS = (Date.now() - t0) / 1000;
    /* the PLAY button must be inside the window (v2: below the fold at 1366x768) */
    const pb = await pg.evaluate(() => { const r = document.getElementById('play').getBoundingClientRect(); return { top: r.top, bottom: r.bottom, h: innerHeight }; });
    if (pb.bottom > pb.h || pb.top < 0) why = 'PLAY outside the window ' + JSON.stringify(pb);
    await pg.click('#play', { force: true }); const seen = new Set(); let kid = false;
    while (Date.now() - t0 < 150000){
      L = await pg.evaluate(() => window.__e2.LOG);
      for (const e of L){ if (e.kind === 'stage'){ const ph = JSON.parse(e.detail).phase; if (!seen.has(ph)){ seen.add(ph); await pg.waitForTimeout(ph === 'hello' ? 900 : 450); await shot('1-' + ph); } } }
      if (!seen.has('tile-talk') && L.find(e => e.kind === 'tile-talk')){ seen.add('tile-talk'); await pg.waitForTimeout(400); await shot('2-dance-tile-talk'); }
      if (!kid && L.find(e => e.kind === 'ready-open')){ kid = true; await pg.waitForTimeout(700);
        await pg.evaluate(() => { dispatchEvent(new CustomEvent('nova:hearing')); dispatchEvent(new CustomEvent('nova:kid-delta', { detail: 'Yes!' })); setTimeout(() => dispatchEvent(new CustomEvent('nova:kid', { detail: 'Yes!' })), 600); }); }
      if (L.find(e => e.kind === 'FATAL')){ why = 'FATAL ' + L.find(e => e.kind === 'FATAL').detail; break; }
      if (L.find(e => e.kind === 'count' && /DANCE/.test(e.detail))){ ok = !why; break; }
      await pg.waitForTimeout(200);
    }
    if (ok && opt('shots') && run === 1){ await pg.waitForTimeout(5000); await shot('3-dance');
      await pg.evaluate(() => { window.__e2.G_end = true; document.getElementById('ctl').classList.remove('on'); window.__e2.stage('bye'); }); await pg.waitForTimeout(500); await shot('4-bye'); }
    if (!ok && !why) why = 'no DANCE! in 150 s';
    const it = L.find(e => e.kind === 'intro-time'), errs = con.filter(x => /PAGEERROR|Uncaught|TypeError|ReferenceError/.test(x));
    if (errs.length){ ok = false; why = (why ? why + '; ' : '') + errs.slice(0, 3).join(' | '); }
    results.push({ run, ok, why, loadS, introTime: it ? JSON.parse(it.detail) : null, stages: [...seen], uiFps: L.filter(e => e.kind === 'ui-fps').map(e => JSON.parse(e.detail).ui) });
  } catch (e){ results.push({ run, ok: false, why: String(e.message || e).slice(0, 200) }); }
  writeFileSync(join(OUT, `${TAG}-run${run}-log.json`), JSON.stringify({ log: L, console: con.filter(x => !x.startsWith('[E2]')) }, null, 1));
  console.log(JSON.stringify(results[results.length - 1]));
  await ctx.close(); await br.close();
}
srv.close();
const pass = results.filter(r => r.ok).length; console.log(`${TAG} ${VW}x${VH}: ${pass}/${RUNS} cold starts reached DANCE!`);
writeFileSync(join(OUT, `${TAG}-summary.json`), JSON.stringify({ size: `${VW}x${VH}`, pass, runs: RUNS, results }, null, 1));
