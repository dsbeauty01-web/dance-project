/* test/proof/energy6.mjs — headless Chrome run of the WHOLE Energy Dance v6 flow (beta/energy6.html, ?live=0 = the in-page stand-in
   for her brain), no pod. The child = a recorded pose track (?replay=<clip>&sync=1, default dance-kid-mirrored: she stands, then
   goes low at ~34.8 s of her recording - the page moves her clock there when the bar is armed) and written words sent as the brain
   would send them (name, the chat answer, "yes").
     node test/proof/energy4.mjs <tag> [--size 1536x770] [--dpr 1.25] [--replay frozen-body] [--noyes] [--button] [--tabhide] [--cold] [--out dir] [--until ready]
   (v6: also --pause = pause + resume in the explain; --close = the child too close: close mode, the bar under the shoulders)
   Screenshots at every screen (1 start ... 11 result) -> <out>/<tag>-<n>-<name>.jpg; the panel rectangles at every shot (the panels
   must never move) and the page log -> <tag>-log.json. */
import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, extname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
let chromium; for (const p of ['playwright-core', '/opt/npm-tools/node_modules/playwright-core', '/opt/node-tools/node_modules/playwright-core']) { try { ({ chromium } = require(p)); break; } catch {} }
const ROOT = resolve(fileURLToPath(new URL('../..', import.meta.url)));
const A = process.argv.slice(2), TAG = A[0] || 'run', opt = k => { const i = A.indexOf('--' + k); return i < 0 ? null : (A[i + 1] && !A[i + 1].startsWith('--') ? A[i + 1] : true); };
const OUT = resolve(opt('out') || '/home/claude/work/e6/ev'); mkdirSync(OUT, { recursive: true });
const [VW, VH] = (opt('size') || '1536x770').split('x').map(Number), DPR = +(opt('dpr') || 1), UNTIL = opt('until') || 'result';
const TY = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.mp4': 'video/mp4', '.mp3': 'audio/mpeg', '.png': 'image/png', '.jpg': 'image/jpeg' };
const srv = http.createServer(async (req, res) => { try { const u = new URL(req.url, 'http://x'); let p = join(ROOT, decodeURIComponent(u.pathname)); if (!extname(p)) p += '.html';
  const b = await readFile(p), ty = TY[extname(p)] || 'application/octet-stream', r = req.headers.range?.match(/bytes=(\d*)-(\d*)/);
  if (r){ const a = +r[1] || 0, e = r[2] ? +r[2] : b.length - 1; res.writeHead(206, { 'Content-Type': ty, 'Content-Range': `bytes ${a}-${e}/${b.length}`, 'Accept-Ranges': 'bytes', 'Content-Length': e - a + 1 }); return res.end(b.subarray(a, e + 1)); }
  res.writeHead(200, { 'Content-Type': ty, 'Content-Length': b.length }); res.end(b); } catch { res.writeHead(404).end(); } }).listen(0);
const port = srv.address().port;
const br = await chromium.launch({ executablePath: '/usr/bin/google-chrome', headless: true, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'] });
const ctx = await br.newContext({ viewport: { width: VW, height: VH }, deviceScaleFactor: DPR, permissions: ['camera', 'microphone'], ...(opt('video') ? { recordVideo: { dir: OUT, size: { width: VW, height: VH } } } : {}) });
const pg = await ctx.newPage(); const con = []; pg.on('console', m => con.push(m.text())); pg.on('pageerror', e => con.push('PAGEERROR ' + e.message));
const replay = opt('replay') || 'dance-kid-mirrored';
const q = `${opt('cold') ? '' : 'consent=1&'}backend=wasm&live=0&replay=${replay}&sync=1`;
const shots = [], rects = []; let n = 0;
const shot = async name => { const f = `${TAG}-${String(++n).padStart(2, '0')}-${name}.jpg`; await pg.screenshot({ path: join(OUT, f), type: 'jpeg', quality: 80 });
  const r = await pg.evaluate(() => window.__e2.layout()); rects.push({ f, ...r }); shots.push(f); console.log('shot', f, JSON.stringify({ nova: [r.nova.x, r.nova.y, r.nova.width, r.nova.height].map(Math.round), kid: [r.kid.x, r.kid.y, r.kid.width, r.kid.height].map(Math.round) })); };
await pg.goto(`http://127.0.0.1:${port}/beta/energy6.html?${q}`);
await pg.waitForFunction(() => !document.getElementById('play').disabled || document.getElementById('banner').style.display === 'block', null, { timeout: 180000 });
await pg.waitForTimeout(600); await shot('start');
const tPlay = Date.now(); await pg.click('#play', { force: true });
if (opt('cold')){ await pg.waitForSelector('#okOv.on', { timeout: 5000 }); await shot('grownup-card'); await pg.click('#okGo', { force: true }); }
const L = () => pg.evaluate(() => window.__e2.LOG);
const say = w => pg.evaluate(w => { dispatchEvent(new CustomEvent('nova:hearing')); dispatchEvent(new CustomEvent('nova:kid-delta', { detail: w })); setTimeout(() => { dispatchEvent(new CustomEvent('nova:kid-stopped', { detail: 1.2 })); dispatchEvent(new CustomEvent('nova:kid', { detail: w })); }, 700); }, w);
const has = (l, k, re) => l.find(e => e.kind === k && (!re || re.test(e.detail)));
const marks = [
  ['camwait', l => has(l, 'play'), 250], ['check', l => l.filter(e => e.kind === 'check').length >= 2, 0], ['check-done', l => has(l, 'check-done'), 300],
  ['hello', l => has(l, 'standin', /Nova! What/), 900], ['name', l => has(l, 'magic', /gold letters/), 700],
  ['explain', l => has(l, 'standin', /ENERGY bar/), 500], ['energy-bar', l => has(l, 'magic', /bar slid in/), 700],
  ['bar', l => has(l, 'drop', /armed/), 300], ['bar-lower', l => has(l, 'line', /e6_lower/), 500], ['bar-win', l => has(l, 'drop-win'), 120], ['bar-cheer', l => has(l, 'line', /her own words: win/), 700], ['bar-pass', l => has(l, 'line', /e6_woo/), 400],
  ['ready', l => has(l, 'ready-open'), 600], ['ready-go', l => has(l, 'line', /e6_go/), 900],
  ['zoom', l => has(l, 'nova-show', /zoom/), 180], ['count', l => has(l, 'count', /"n":2/), 100], ['dance', l => has(l, 'count', /DANCE/), 2500], ['dance-card', l => has(l, 'card'), 500],
  ['moment-1', l => has(l, 'face-on'), 900], ['dance-fire', l => has(l, 'FIRE'), 400], ['moment-2', l => l.filter(e => e.kind === 'face-on').length >= 2, 900],
  ['moment-fast', l => has(l, 'moment', /"kind":"fast"/), 2600], ['moment-last', l => has(l, 'moment', /"kind":"last"/), 2600],
  ['confetti', l => has(l, 'magic', /confetti/), 350], ['goodbye', l => has(l, 'goodbye'), 1600], ['goodbye-stars', l => has(l, 'magic', /stars/), 1900], ['result', l => has(l, 'result'), 2600],
];
const seen = new Set(), sent = {}; let done = false, hid = false; const t0 = Date.now();
while (!done && Date.now() - t0 < 480000){
  const l = await L();
  for (const [name, f, wait] of marks){ if (seen.has(name) || !f(l)) continue; seen.add(name); if (wait) await pg.waitForTimeout(wait); await shot(name); }
  /* the child's words, as the brain would send them */
  if (!opt('silent') && !sent.name && has(l, 'lead', /greeting played/)){ sent.name = 1; await pg.waitForTimeout(700); await say(opt('name') || 'My name is Mia.'); }
  if (!sent.talk && has(l, 'screen', /5-explain/)){ sent.talk = 1; await pg.waitForTimeout(400); await say('I love dancing!'); }      // must get NO answer (dropped)
  if (opt('pause') && !sent.pause && has(l, 'screen', /5-explain/)){ sent.pause = 1; await pg.waitForTimeout(900); await pg.click('#bPause', { force: true }); await pg.waitForTimeout(500); await shot('paused'); await pg.waitForTimeout(1500); await pg.click('#resume', { force: true }); }
  if (!opt('silent') && !sent.yes && has(l, 'ready-open')){ sent.yes = 1; await pg.waitForTimeout(1000);
    if (opt('notready')){ await say("No, I'm not ready."); await pg.waitForTimeout(2500); await pg.click('#readyBtn', { force: true }); }
    else if (opt('button')) await pg.click('#readyBtn', { force: true }); else if (!opt('noyes')) await say('Yes!'); }
  if (opt('disrupt')){ const st = await pg.evaluate(() => window.__e2.songT ?? null);
    const hideT = async (tag) => { await pg.evaluate(() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange')); });
      await pg.waitForTimeout(1500); await shot(tag); await pg.waitForTimeout(1500); await pg.evaluate(() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => false }); document.dispatchEvent(new Event('visibilitychange')); }); await pg.waitForTimeout(800); };
    if (!sent.h1 && has(l, 'screen', /5-explain/)){ sent.h1 = 1; await pg.waitForTimeout(700); await hideT('hidden-intro'); }
    if (!sent.h2 && st > 60 && has(l, 'screen', /9-dance/)){ sent.h2 = 1; await hideT('hidden-dance'); }
    if (!sent.bl && st > 90){ sent.bl = 1; await pg.evaluate(() => { window.__e2.blankUntil = performance.now() + 5000; }); await pg.waitForTimeout(2500); await shot('out-of-frame'); } }
  if (opt('tabhide') && !hid && has(l, 'screen', /3-hello/)){ hid = true; await pg.waitForTimeout(1200);
    await pg.evaluate(() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange')); });
    await pg.waitForTimeout(600); await shot('tab-hidden');
    await pg.evaluate(() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => false }); document.dispatchEvent(new Event('visibilitychange')); }); await pg.waitForTimeout(900); }
  if (seen.has('result')) done = true;
  if (UNTIL === 'ready' && seen.has('ready')) done = true;
  if (UNTIL === 'dance' && seen.has('dance')){ await pg.waitForTimeout(3000); await shot('dance-3s'); done = true; }
  if (has(l, 'FATAL')){ await shot('fatal'); done = true; }
  await pg.waitForTimeout(150);
}
const log = await L();
const moved = rects.filter(r => ['nova', 'kid'].some(k => ['x', 'y', 'width', 'height'].some(p => Math.abs(r[k][p] - rects[0][k][p]) > 0.5)));
const kidShare = rects[0].kid.width / rects[0].W;
const moments = log.filter(e => e.kind === 'moment').map(e => JSON.parse(e.detail)), faceRect = await pg.evaluate(() => { const r = document.getElementById('face').getBoundingClientRect(); return [r.width, r.height]; });
writeFileSync(join(OUT, `${TAG}-log.json`), JSON.stringify({ size: [VW, VH, DPR], shots, rects, moved: moved.map(r => r.f), kidShare, log, console: con.filter(x => !x.startsWith('[E6]')).slice(-60) }, null, 1));
for (const e of log.filter(e => !['check', 'say'].includes(e.kind))) console.log(e.t, e.kind, e.detail.slice(0, 220));
const p2d = log.find(e => e.kind === 'play-to-dance');
console.log('SUMMARY', JSON.stringify({ tag: TAG, size: [VW, VH, DPR], screens: [...new Set(log.filter(e => e.kind === 'screen').map(e => e.detail))], panelsMoved: moved.length, kidShare: +kidShare.toFixed(3),
  playToDance: p2d ? JSON.parse(p2d.detail) : null, drop: log.find(e => e.kind === 'drop-win') ? 'win' : log.find(e => e.kind === 'line' && /e6_woo/.test(e.detail)) ? 'pass' : '?', moments, faceBoxPx: faceRect.map(Math.round), droppedTalk: log.filter(e => e.kind === 'lead-kid' && /dropped/.test(e.detail)).length, result: log.find(e => e.kind === 'result')?.detail?.slice(0, 200) || null,
  errors: con.filter(x => /PAGEERROR|Uncaught/i.test(x)).slice(0, 5), wallS: +((Date.now() - tPlay) / 1000).toFixed(1) }));
const vid = opt('video') ? await pg.video()?.path() : null; await ctx.close(); await br.close(); srv.close(); if (vid) console.log('VIDEO', vid);
