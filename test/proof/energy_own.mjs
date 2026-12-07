/* test/proof/energy_own.mjs — headless Chrome run of the WHOLE Energy Dance OWN flow (beta/energy-own.html, ?live=0), no pod.
   (a copy of test/proof/energy2.mjs with this page's screens; the live ready turn and the live ending need the pod: tools/pod/own_proof.py)
   The child = Chrome's FAKE CAMERA playing a video file (--use-file-for-fake-video-capture=<y4m>), tracked live by the page's
   own MoveNet (?backend=wasm: headless has no GPU) - or a recorded track (?replay=<clip>&sync=1).
     node test/proof/energy2.mjs <tag> --cam <file.y4m> [--size 1280x720] [--extra "&k=v"] [--out dir] [--until result|check|intro]
     node test/proof/energy2.mjs <tag> --replay dance-kid-mirrored
     node test/proof/energy2.mjs <tag> --denied          (camera blocked -> the camera-denied screen)
   --video <dir>: also a screen recording (webm, no sound) of the whole run.
   Screenshots at every screen change + the key moments -> <out>/<tag>-*.jpg, the page log -> <tag>-log.json. */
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
const OUT = resolve(opt('out') || '/home/claude/work/energy-own/ev'); mkdirSync(OUT, { recursive: true });
const [VW, VH] = (opt('size') || '1280x720').split('x').map(Number), UNTIL = opt('until') || 'result';
const TY = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.mp4': 'video/mp4', '.mp3': 'audio/mpeg', '.png': 'image/png', '.jpg': 'image/jpeg', '.webm': 'video/webm' };
const srv = http.createServer(async (req, res) => { try { const u = new URL(req.url, 'http://x'); let p = join(ROOT, decodeURIComponent(u.pathname));
  if (!extname(p)) p += '.html'; const b = await readFile(p), ty = TY[extname(p)] || 'application/octet-stream', r = req.headers.range?.match(/bytes=(\d*)-(\d*)/);
  if (r){ const a = +r[1] || 0, e = r[2] ? +r[2] : b.length - 1; res.writeHead(206, { 'Content-Type': ty, 'Content-Range': `bytes ${a}-${e}/${b.length}`, 'Accept-Ranges': 'bytes', 'Content-Length': e - a + 1 }); return res.end(b.subarray(a, e + 1)); }
  res.writeHead(200, { 'Content-Type': ty, 'Content-Length': b.length }); res.end(b); } catch { res.writeHead(404).end(); } }).listen(0);
const port = srv.address().port;
const args = ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required'];
if (!opt('denied')) args.push('--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream');
if (opt('cam')) args.push('--use-file-for-fake-video-capture=' + resolve(opt('cam')));
const br = await chromium.launch({ executablePath: '/usr/bin/google-chrome', headless: true, args });
const DPR = +(opt('dpr') || 1);
const ctx = await br.newContext({ viewport: { width: VW, height: VH }, deviceScaleFactor: DPR, permissions: opt('denied') ? [] : ['camera'], ...(opt('video') ? { recordVideo: { dir: resolve(opt('video')), size: { width: VW, height: VH } } } : {}) });
const pg = await ctx.newPage(); const con = []; pg.on('console', m => con.push(m.text())); pg.on('pageerror', e => con.push('PAGEERROR ' + e.message));
let q = opt('cold') ? `backend=wasm&live=0` : `consent=1&backend=wasm&live=0`;   // --cold: the grown-up's card is tapped like a person would if (opt('replay')) q += `&replay=${opt('replay')}&sync=1`; if (opt('extra')) q += opt('extra');
const shots = []; const shot = async name => { const f = `${TAG}-${name}.jpg`; await pg.screenshot({ path: join(OUT, f), type: "jpeg", quality: 80 }); shots.push(f); console.log('shot', f); };
await pg.goto(`http://127.0.0.1:${port}/beta/energy-own.html?${q}`);
/* START screen: once loading shows, and once READY */
await pg.waitForTimeout(1500); await shot('0-start-loading');
await pg.waitForFunction(() => !document.getElementById('play').disabled || document.getElementById('banner').style.display === 'block', null, { timeout: 180000 });
await shot('0-start-ready');
const tPlay = Date.now(); await pg.click('#play', { force: true });
if (opt('cold')){ await pg.waitForSelector('#okOv.on', { timeout: 5000 }); await shot('0-consent-card'); await pg.click('#okGo', { force: true }); }
const t0 = Date.now(), seen = new Set(), L = () => pg.evaluate(() => window.__e2.LOG);
const marks = [
  ['camwait', l => l.find(e => e.kind === 'play'), 150], ['hello', l => l.find(e => e.kind === 'bake' && /h_hello/.test(e.detail)), 1200], ['meter', l => l.find(e => e.kind === 'bake' && /h_meter/.test(e.detail)), 2600],
  ['meter-fire', l => l.find(e => e.kind === 'intro-meter'), 200], ['check-wait', l => l.find(e => e.kind === 'check-wait'), 800], ['check-mid', l => l.filter(e => e.kind === 'check').length >= 4 && l.find(e => e.kind === 'check'), 0],
  ['check-step-back', l => l.find(e => e.kind === 'check' && /"hint":"back"/.test(e.detail) && JSON.parse(e.detail).waited > 7), 0],
  ['check-done', l => l.find(e => e.kind === 'check-done'), 250], ['camera-denied', l => l.find(e => e.kind === 'camera-denied'), 600],
  ['close-hello', l => l.find(e => e.kind === 'bake' && e.detail === 'f_hello'), 1500], ['demo-low', l => l.find(e => e.kind === 'demo' && /low/.test(e.detail)), 1500],
  ['turn-low', l => l.find(e => e.kind === 'turn' && /low/.test(e.detail)), 1200], ['got-low', l => l.find(e => e.kind === 'got-it' && /low/.test(e.detail)), 150],
  ['ready-q', l => l.find(e => e.kind === 'bake' && /f_ready/.test(e.detail)), 800], ['fast-yes', l => l.find(e => e.kind === 'fast-yes'), 300],
  ['ready-listen', l => l.find(e => e.kind === 'close-state' && e.detail === 'listen'), 600], ['countdown', l => l.find(e => e.kind === 'count' && /"n":2/.test(e.detail)), 120], ['lead-dance', l => l.find(e => e.kind === 'count' && /DANCE/.test(e.detail)), 200],
  ['dance-warmup', l => l.find(e => e.kind === 'dance-start'), 9000], ['dance-card', l => l.find(e => e.kind === 'card'), 400], ['dance-card-now', l => { const c = l.find(e => e.kind === 'card'); return c && l.find(e => e.kind === 'bonus' || (e.t > c.t + 1.3)); }, 0],
  ['dance-bonus', l => l.find(e => e.kind === 'bonus'), 250], ['dance-star', l => l.find(e => e.kind === 'star'), 300], ['dance-fire', l => l.find(e => e.kind === 'FIRE'), 500],
  ['outro', l => l.find(e => e.kind === 'screen' && e.detail === 'sOutro'), 1200], ['result', l => l.find(e => e.kind === 'result'), 2500],
];
let done = false, paused = false, kidSent = false, hid = false;
while (!done && Date.now() - t0 < 420000){
  const l = await L();
  for (const [name, f, wait] of marks){ if (seen.has(name)) continue; if (f(l)){ seen.add(name); if (wait) await pg.waitForTimeout(wait); await shot(name); } }
  /* pause + resume once, 40 s into the dance (the pause screen) */
  if (!paused && opt('pause') && l.find(e => e.kind === 'dance-start') && (await pg.evaluate(() => window.__e2.songT || 0)) > 40){ paused = true;
    await pg.evaluate(() => document.getElementById('bPause').click()); await pg.waitForTimeout(400); await shot('pause'); await pg.evaluate(() => document.getElementById('resume').click()); }
  /* --tabhide: the tab goes hidden 1 s into her demo (Refael switched to the chat) and comes back 3 s later */
  if (opt('tabhide') && !hid && l.find(e => e.kind === 'demo')){ hid = true; await pg.waitForTimeout(1000);
    await pg.evaluate(() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange')); });
    await pg.waitForTimeout(700); await shot('tab-hidden'); await pg.waitForTimeout(2300);
    await pg.evaluate(() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => false }); document.dispatchEvent(new Event('visibilitychange')); }); await pg.waitForTimeout(900); await shot('tab-back'); }
  /* --kid "<words>": the child's words as the brain would send them (offline: kid-delta at once, the full turn 0.6 s later) */
  if (opt('kid') && !kidSent && l.find(e => e.kind === 'ready-open')){ kidSent = true; await pg.waitForTimeout(900);
    await pg.evaluate(w => { dispatchEvent(new CustomEvent('nova:hearing')); dispatchEvent(new CustomEvent('nova:kid-delta', { detail: w })); setTimeout(() => dispatchEvent(new CustomEvent('nova:kid', { detail: w })), 600); }, String(opt('kid'))); }
  if (l.find(e => e.kind === 'result') && seen.has('result')) done = true;
  if (UNTIL === 'check' && l.find(e => e.kind === 'check-done')) done = true;
  if (UNTIL === 'dance' && seen.has('lead-dance')){ await pg.waitForTimeout(4000); await shot('dance-4s'); done = true; }
  if (UNTIL === 'card' && seen.has('dance-card-now')) done = true;
  if (UNTIL === 'intro' && l.find(e => e.kind === 'screen' && e.detail === 'sIntro')) { await pg.waitForTimeout(2000); done = true; }
  if (l.find(e => e.kind === 'camera-denied') && seen.has('camera-denied')) done = true;
  if (l.find(e => e.kind === 'FATAL')){ await shot('fatal'); done = true; }
  await pg.waitForTimeout(150);
}
const log = await L(); writeFileSync(join(OUT, `${TAG}-log.json`), JSON.stringify({ shots, log, console: con.filter(x => !x.startsWith('[E2]')).slice(-60) }, null, 1));
for (const e of log.filter(e => !['check'].includes(e.kind))) console.log(e.t, e.kind, e.detail);
console.log('check samples:', log.filter(e => e.kind === 'check').slice(0, 3).map(e => e.detail).join(' | '));
const it = log.find(e => e.kind === 'intro-time'); console.log('PLAY->DANCE', it ? it.detail : 'not reached', '| wall s', ((Date.now() - tPlay) / 1000).toFixed(1));
console.log('errors:', con.filter(x => /error|PAGEERROR/i.test(x)).slice(0, 10).join('\n'));
await ctx.close(); if (opt('video')) console.log('video', await pg.video().path()); await br.close(); srv.close();
