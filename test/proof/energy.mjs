/* test/proof/energy.mjs — offline page check of beta/energy.html?nopod=1 (NO Nova: no live voice, no Ditto; the game alone).
   Real: the page, the wipe, MOVE SCHOOL (the clips, the word cards, her pre-made lines, the detectors on the child), THE DANCE
   (the video + its music, the energy meter, FIRE, bonuses, the gap lines), the medal screen. The child = a recorded track
   (?replay=, test/clips), moved to the matching moment by the page's test-only replay sync.
     node test/proof/energy.mjs <tag> <replay clip> [extra query]
   Writes docs/evidence/energy/<tag>-*.png, <tag>-log.json, <tag>-console.txt. */
import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, extname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
let chromium; for (const p of ['playwright-core', '/opt/npm-tools/node_modules/playwright-core', '/opt/node-tools/node_modules/playwright-core']) { try { ({ chromium } = require(p)); break; } catch {} }
const ROOT = resolve(fileURLToPath(new URL('../..', import.meta.url))), OUT = join(ROOT, 'docs/evidence/energy'); mkdirSync(OUT, { recursive: true });
const [, , TAG = 'run', REPLAY = 'dance-kid-mirrored', EXTRA = ''] = process.argv;
const T = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.mp4': 'video/mp4', '.mp3': 'audio/mpeg', '.png': 'image/png', '.webm': 'video/webm', '.task': 'application/octet-stream' };
const srv = http.createServer(async (req, res) => { try { const u = new URL(req.url, 'http://x'); let p = join(ROOT, decodeURIComponent(u.pathname));
  if (!extname(p)) p += '.html'; const b = await readFile(p), ty = T[extname(p)] || 'application/octet-stream', r = req.headers.range?.match(/bytes=(\d*)-(\d*)/);
  if (req.method === 'HEAD'){ res.writeHead(200, { 'Content-Type': ty, 'Content-Length': b.length }); return res.end(); }
  if (r){ const a = +r[1] || 0, e = r[2] ? +r[2] : b.length - 1; res.writeHead(206, { 'Content-Type': ty, 'Content-Range': `bytes ${a}-${e}/${b.length}`, 'Accept-Ranges': 'bytes', 'Content-Length': e - a + 1 }); return res.end(b.subarray(a, e + 1)); }
  res.writeHead(200, { 'Content-Type': ty, 'Accept-Ranges': 'bytes', 'Content-Length': b.length }); res.end(b); } catch { res.writeHead(404).end(); } }).listen(0);
const port = srv.address().port;
const br = await chromium.launch({ executablePath: '/usr/bin/google-chrome', headless: true, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader',
  '--autoplay-policy=no-user-gesture-required', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'] });
const ctx = await br.newContext({ viewport: { width: 1280, height: 720 }, permissions: ['camera', 'microphone'] }); const pg = await ctx.newPage();
const con = []; pg.on('console', m => con.push(m.text())); pg.on('pageerror', e => con.push('PAGEERROR ' + e.message));
await pg.goto(`http://127.0.0.1:${port}/beta/energy.html?nopod=1&checked=1&lang=en&autostart=1&replay=${REPLAY}${EXTRA}`);
const t0 = Date.now(), shots = [], seen = new Set();
const shot = async name => { const f = `${TAG}-${name}.png`; await pg.screenshot({ path: join(OUT, f) }); shots.push(f); };
/* a screenshot at each first moment of: the wipe, each step of each move, the warm-up, the first bonus, FIRE, each gap line, the end */
const marks = [
  [L => L.find(e => e.kind === 'wipe' && /start/.test(e.detail)), 'a-wipe', 250],
  ...[0, 1, 2].flatMap(i => ['name', 'show', 'try', 'got', 'nice'].map(st => [L => L.find(e => e.kind === 'school' && e.detail.includes(`"step":"${st}","i":${i}`)), `b-move${i + 1}-${st}`, st === 'try' ? 300 : st === 'show' ? 1200 : st === 'got' ? 150 : 500])),
  [L => L.find(e => e.kind === 'song' && /warm-up line/.test(e.detail)), 'c-warmup', 800],
  [L => L.find(e => e.kind === 'song' && /^bonus/.test(e.detail)), 'd-first-bonus', 300],
  [L => L.find(e => e.kind === 'song' && /^FIRE/.test(e.detail)), 'e-fire', 400],
  [L => L.filter(e => e.kind === 'director')[0], 'f-gap1', 300], [L => L.filter(e => e.kind === 'director')[1], 'f-gap2', 300], [L => L.filter(e => e.kind === 'director')[2], 'f-gap3', 300],
];
while (Date.now() - t0 < 330000){
  await pg.waitForTimeout(150);
  const s = await pg.evaluate(() => ({ L: (window.danceLogs || []).map(e => ({ t: e.t, kind: e.kind, detail: String(e.detail) })), end: document.getElementById('end').classList.contains('on'), banner: !document.getElementById('banner').classList.contains('hidden'), vt: document.getElementById('nova').currentTime }));
  for (const [f, name, delay] of marks){ if (seen.has(name)) continue; const hit = f(s.L); if (hit){ seen.add(name); await pg.waitForTimeout(delay); await shot(name); } }
  if (s.banner){ await shot('banner'); break; }
  if (s.end && s.L.some(e => e.kind === 'ending' && /^done/.test(e.detail))){ await pg.waitForTimeout(1200); await shot('g-end'); break; }
}
const log = await pg.evaluate(() => window.danceLogs || []);
const st = await pg.evaluate(() => window.energyState ? window.energyState() : null);
writeFileSync(join(OUT, `${TAG}-log.json`), JSON.stringify(log, null, 0));
writeFileSync(join(OUT, `${TAG}-console.txt`), con.join('\n'));
const pick = k => log.filter(e => e.kind === k).map(e => `${e.t} ${e.detail}`);
console.log('school:', pick('school').filter(x => /summary|"got"|"nice"/.test(x)).join('\n        '));
console.log('song:', pick('song').filter(x => /calibrated|FIRE|tier/.test(x)).join('\n      '));
console.log('bonus count:', pick('song').filter(x => /bonus/.test(x)).length, ' gaps:', pick('director').join(' | '));
console.log('her lines:', pick('her-line').filter(x => /start|FAIL|NO CLIP/.test(x)).join('\n           '));
console.log('energy:', pick('energy').join('\n        '));
console.log('wipes:', pick('wipe').join(' | '));
console.log('state:', JSON.stringify(st?.song?.summary));
console.log('shots', shots.join(' '), '\nerrors', con.filter(c => /PAGEERROR|Error|error/.test(c)).slice(0, 8));
await br.close(); srv.close();
