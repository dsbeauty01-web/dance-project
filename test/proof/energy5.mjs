/* test/proof/energy5.mjs (copy of energy4.mjs for v5) — headless Chrome run of the WHOLE Energy Dance v5 flow (beta/energy5.html, ?live=0 = the in-page stand-in
   for her brain), no pod. The child = a recorded pose track (?replay=<clip>&sync=1, default dance-kid-mirrored: she stands, then
   goes low at ~34.8 s of her recording - the page moves her clock there when the bar is armed) and written words sent as the brain
   would send them (name, the chat answer, "yes").
     node test/proof/energy4.mjs <tag> [--size 1536x770] [--dpr 1.25] [--replay frozen-body] [--noyes] [--button] [--tabhide] [--cold] [--out dir] [--until ready]
   Screenshots at every screen (1 start ... 9 result) -> <out>/<tag>-<n>-<name>.jpg; the panel rectangles at every shot (the panels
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
const OUT = resolve(opt('out') || '/home/claude/work/e5/ev'); mkdirSync(OUT, { recursive: true });
const [VW, VH] = (opt('size') || '1536x770').split('x').map(Number), DPR = +(opt('dpr') || 1), UNTIL = opt('until') || 'result';
const TY = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.mp4': 'video/mp4', '.mp3': 'audio/mpeg', '.png': 'image/png', '.jpg': 'image/jpeg' };
const srv = http.createServer(async (req, res) => { try { const u = new URL(req.url, 'http://x'); let p = join(ROOT, decodeURIComponent(u.pathname)); if (!extname(p)) p += '.html';
  const b = await readFile(p), ty = TY[extname(p)] || 'application/octet-stream', r = req.headers.range?.match(/bytes=(\d*)-(\d*)/);
  if (r){ const a = +r[1] || 0, e = r[2] ? +r[2] : b.length - 1; res.writeHead(206, { 'Content-Type': ty, 'Content-Range': `bytes ${a}-${e}/${b.length}`, 'Accept-Ranges': 'bytes', 'Content-Length': e - a + 1 }); return res.end(b.subarray(a, e + 1)); }
  res.writeHead(200, { 'Content-Type': ty, 'Content-Length': b.length }); res.end(b); } catch { res.writeHead(404).end(); } }).listen(0);
const port = srv.address().port;
const br = await chromium.launch({ executablePath: '/usr/bin/google-chrome', headless: true, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'] });
const ctx = await br.newContext({ viewport: { width: VW, height: VH }, deviceScaleFactor: DPR, permissions: ['camera', 'microphone'] });
const pg = await ctx.newPage(); const con = []; pg.on('console', m => con.push(m.text())); pg.on('pageerror', e => con.push('PAGEERROR ' + e.message));
const replay = opt('replay') || 'dance-kid-mirrored';
const q = `${opt('cold') ? '' : 'consent=1&'}backend=wasm&live=0&replay=${replay}&sync=1`;
const shots = [], rects = []; let n = 0;
const shot = async name => { const f = `${TAG}-${String(++n).padStart(2, '0')}-${name}.jpg`; await pg.screenshot({ path: join(OUT, f), type: 'jpeg', quality: 80 });
  const r = await pg.evaluate(() => window.__e2.layout()); rects.push({ f, ...r }); shots.push(f); console.log('shot', f, JSON.stringify({ nova: [r.nova.x, r.nova.y, r.nova.width, r.nova.height].map(Math.round), kid: [r.kid.x, r.kid.y, r.kid.width, r.kid.height].map(Math.round) })); };
await pg.goto(`http://127.0.0.1:${port}/beta/energy5.html?${q}`);
await pg.waitForFunction(() => !document.getElementById('play').disabled || document.getElementById('banner').style.display === 'block', null, { timeout: 180000 });
await pg.waitForTimeout(600); await shot('start');
const tPlay = Date.now(); await pg.click('#play', { force: true });
if (opt('cold')){ await pg.waitForSelector('#okOv.on', { timeout: 5000 }); await shot('grownup-card'); await pg.click('#okGo', { force: true }); }
const L = () => pg.evaluate(() => window.__e2.LOG);
const say = w => pg.evaluate(w => { dispatchEvent(new CustomEvent('nova:hearing')); dispatchEvent(new CustomEvent('nova:kid-delta', { detail: w })); setTimeout(() => { dispatchEvent(new CustomEvent('nova:kid-stopped', { detail: 1.2 })); dispatchEvent(new CustomEvent('nova:kid', { detail: w })); }, 700); }, w);
const has = (l, k, re) => l.find(e => e.kind === k && (!re || re.test(e.detail)));
const marks = [
  ['camwait', l => has(l, 'play'), 250], ['check', l => l.filter(e => e.kind === 'check').length >= 2, 0], ['check-done', l => has(l, 'check-done'), 300],
  ['hello', l => has(l, 'standin', /Nova! What/) || has(l, 'baked-say', /bk_hello/), 700], ['name-ok', l => has(l, 'line', /\? Hi /), 500], ['explain', l => has(l, 'line', /ENERGY bar/), 1400],
  ['demo-low', l => has(l, 'line', /go LOW/), 1500], ['drop-bar', l => has(l, 'drop', /armed/), 800], ['again', l => has(l, 'nova-clip', /"why":"again"/), 2300],
  ['drop-win', l => has(l, 'drop-win'), 120], ['drop-cheer', l => has(l, 'line', /YESSS/), 700], ['drop-pass', l => has(l, 'line', /e4_woo/), 400],
  ['ready', l => has(l, 'ready-open'), 300], ['ready-yes', l => has(l, 'line', /e4_yes/), 600],
  ['count', l => has(l, 'count', /"n":2/), 100], ['dance', l => has(l, 'count', /DANCE/), 2500], ['dance-card', l => has(l, 'card'), 500], ['dance-fire', l => has(l, 'FIRE'), 400],
  ['goodbye', l => has(l, 'goodbye'), 1500], ['result', l => has(l, 'result'), 2600],
];
const pills = new Set(); const pillPoll = setInterval(async () => { try { pills.add(await pg.evaluate(() => document.getElementById('novaState').textContent || '-')); } catch {} }, 400);
const seen = new Set(), sent = {}; let done = false, hid = false; const t0 = Date.now();
while (!done && Date.now() - t0 < 480000){
  const l = await L();
  for (const [name, f, wait] of marks){ if (seen.has(name) || !f(l)) continue; seen.add(name); if (wait) await pg.waitForTimeout(wait); await shot(name); }
  /* the child's words, as the brain would send them */
  if (!sent.name && has(l, 'lead', /greeting played/)){ sent.name = 1; await pg.waitForTimeout(700); await say(opt('name') || 'My name is Mia.'); }
  if (!sent.chat && has(l, 'drop', /armed/)){ sent.chat = 1; await pg.waitForTimeout(600); await say('Yes! I love dancing.'); }   // error 4: the child talks while trying
  if (!sent.yes && has(l, 'ready-open')){ sent.yes = 1; await pg.waitForTimeout(1000);
    if (opt('button')) await pg.click('#readyBtn', { force: true }); else if (!opt('noyes')) await say('Yes!'); }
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
clearInterval(pillPoll); const log = await L();
const moved = rects.filter(r => ['nova', 'kid'].some(k => ['x', 'y', 'width', 'height'].some(p => Math.abs(r[k][p] - rects[0][k][p]) > 0.5)));
const kidShare = rects[0].kid.width / rects[0].W;
/* the 11 v4 errors that a headless run can check */
const res = log.find(e => e.kind === 'result'), R = res ? JSON.parse(res.detail) : null, said = R?.said || [];
const gaps = said.slice(1).map((x, i) => +(x.songT - said[i].songT).toFixed(1)), texts = log.filter(e => ['standin', 'line', 'say', 'standin-air', 'live-say'].includes(e.kind)).map(e => e.detail);
const BAN = /\b(great job|amazing|awesome|perfect|good job|i love dancing)\b/i;
const herTexts = log.filter(e => ['standin', 'standin-air', 'live-say', 'line'].includes(e.kind)).map(e => e.detail).filter(t => !/love dancing\.'?$/.test(t));
const checks = {
  e2_demo_low_before_bar: (() => { const d = log.findIndex(e => (e.kind === 'nova-clip' && /"why":"demo"/.test(e.detail)) || (e.kind === 'line' && /go LOW/.test(e.detail))), b = log.findIndex(e => e.kind === 'drop' && /armed/.test(e.detail)); return d >= 0 && b > d; })(),
  half_one_picture: log.filter(e => e.kind === 'nova-clip' && log.find(x => x.kind === 'screen' && x.detail === '3-hello')?.t <= e.t && e.t < (log.find(x => x.kind === 'screen' && x.detail === '6-count')?.t ?? 1e9)).map(e => JSON.parse(e.detail).name),
  e4_no_chat_answer_in_drop: !log.some(e => e.kind === 'standin' && /"text":"(Ha!|Yay!)/.test(e.detail) && log.find(x => x.kind === 'screen' && x.detail === '4-drop')?.t < e.t && e.t < (log.find(x => x.kind === 'screen' && x.detail === '5-ready')?.t ?? 1e9)),
  e5_name_confirmed_once: log.filter(e => e.kind === 'line' && /\? Hi /.test(e.detail)).length === 1,
  e6_no_banned_words: !herTexts.some(t => BAN.test(t)) && !log.some(e => /^BANNED/.test(e.kind)),
  e9_never_talking_pill: ![...pills].some(p => /Talking|Thinking/.test(p)),
  e11_gaps_4_to_8: gaps.length > 0 && gaps.every(g => g >= 4 && g <= 8.6), e11_lines: said.length, e11_gaps: gaps,
  e11_never_same_twice: said.every((x, i) => !i || x.k !== said[i - 1].k),
};
writeFileSync(join(OUT, `${TAG}-log.json`), JSON.stringify({ size: [VW, VH, DPR], checks, pills: [...pills], shots, rects, moved: moved.map(r => r.f), kidShare, log, console: con.filter(x => !x.startsWith('[E4]')).slice(-60) }, null, 1));
for (const e of log.filter(e => !['check', 'say'].includes(e.kind))) console.log(e.t, e.kind, e.detail.slice(0, 220));
const p2d = log.find(e => e.kind === 'play-to-dance');
console.log('CHECKS', JSON.stringify(checks));
console.log('SUMMARY', JSON.stringify({ tag: TAG, size: [VW, VH, DPR], screens: [...new Set(log.filter(e => e.kind === 'screen').map(e => e.detail))], panelsMoved: moved.length, kidShare: +kidShare.toFixed(3),
  playToDance: p2d ? JSON.parse(p2d.detail) : null, pills: [...pills], drop: log.find(e => e.kind === 'drop-win') ? 'win' : log.find(e => e.kind === 'line' && /e4_woo/.test(e.detail)) ? 'pass' : '?', result: log.find(e => e.kind === 'result')?.detail?.slice(0, 200) || null,
  errors: con.filter(x => /PAGEERROR|Uncaught/i.test(x)).slice(0, 5), wallS: +((Date.now() - tPlay) / 1000).toFixed(1) }));
await ctx.close(); await br.close(); srv.close();
