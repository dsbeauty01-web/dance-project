/* test/proof/dance_along.mjs — offline page check of beta/dance.html?nopod=1 (NO Nova: the game alone). Real: the page,
   the camera path (Chrome's fake camera plays a video file), MoveNet, the dance judge, the lights, the video + its music.
     node test/proof/dance_along.mjs <camera.mjpeg> <tag> [lead_s]
   Writes docs/evidence/dance-along/<tag>-*.png and <tag>-log.json. */
import http from 'node:http';
import { readFile, stat } from 'node:fs/promises';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, extname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
let chromium; for (const p of ['playwright-core', '/opt/npm-tools/node_modules/playwright-core', '/opt/node-tools/node_modules/playwright-core']) { try { ({ chromium } = require(p)); break; } catch {} }
const ROOT = resolve(fileURLToPath(new URL('../..', import.meta.url))), OUT = join(ROOT, 'docs/evidence/dance-along'); mkdirSync(OUT, { recursive: true });
const [, , CAM, TAG, REPLAY] = process.argv;   // REPLAY = a test/clips name: the recorded child instead of the camera, restarted with the song
const T = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.mp4': 'video/mp4', '.mp3': 'audio/mpeg', '.png': 'image/png', '.task': 'application/octet-stream' };
const srv = http.createServer(async (req, res) => { try { const u = new URL(req.url, 'http://x'); let p = join(ROOT, decodeURIComponent(u.pathname));
  if (!extname(p)) p += '.html'; const b = await readFile(p), ty = T[extname(p)] || 'application/octet-stream', r = req.headers.range?.match(/bytes=(\d*)-(\d*)/);
  if (req.method === 'HEAD'){ res.writeHead(200, { 'Content-Type': ty, 'Content-Length': b.length }); return res.end(); }
  if (r){ const a = +r[1] || 0, e = r[2] ? +r[2] : b.length - 1; res.writeHead(206, { 'Content-Type': ty, 'Content-Range': `bytes ${a}-${e}/${b.length}`, 'Accept-Ranges': 'bytes', 'Content-Length': e - a + 1 }); return res.end(b.subarray(a, e + 1)); }
  res.writeHead(200, { 'Content-Type': ty, 'Accept-Ranges': 'bytes', 'Content-Length': b.length }); res.end(b); } catch { res.writeHead(404).end(); } }).listen(0);
const port = srv.address().port;
const br = await chromium.launch({ executablePath: '/usr/bin/google-chrome', headless: true, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader',
  '--autoplay-policy=no-user-gesture-required', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', `--use-file-for-fake-video-capture=${resolve(CAM)}`] });
const ctx = await br.newContext({ viewport: { width: 1280, height: 720 }, permissions: ['camera', 'microphone'] }); const pg = await ctx.newPage();
const con = []; pg.on('console', m => con.push(m.text())); pg.on('pageerror', e => con.push('PAGEERROR ' + e.message));
await pg.goto(`http://127.0.0.1:${port}/beta/dance.html?nopod=1&checked=1&lang=en&autostart=1${REPLAY ? '&replay=' + REPLAY : ''}`);
const t0 = Date.now(), shots = [];
const shotAt = new Set([25, 45, 70, 95, 120]);
while (Date.now() - t0 < 200000){
  await pg.waitForTimeout(1000);
  const s = await pg.evaluate(() => ({ vt: document.getElementById('nova').currentTime, end: document.getElementById('end').classList.contains('on'), banner: !document.getElementById('banner').classList.contains('hidden'), fire: false }));
  for (const k of [...shotAt]) if (s.vt >= k){ shotAt.delete(k); const f = `${TAG}-t${k}.png`; await pg.screenshot({ path: join(OUT, f) }); shots.push(f); }
  if (s.banner){ await pg.screenshot({ path: join(OUT, `${TAG}-banner.png`) }); break; }
  if (s.end){ await pg.waitForTimeout(1500); await pg.screenshot({ path: join(OUT, `${TAG}-end.png`) }); break; }
}
const log = await pg.evaluate(() => window.danceLogs || []);
writeFileSync(join(OUT, `${TAG}-log.json`), JSON.stringify(log, null, 0));
writeFileSync(join(OUT, `${TAG}-kidtrack.json`), JSON.stringify(await pg.evaluate(() => window.__kidTrack || [])));
writeFileSync(join(OUT, `${TAG}-console.txt`), con.join('\n'));
const sum = log.filter(e => e.kind === 'dance'); console.log(JSON.stringify(sum.map(e => e.detail)));
console.log('camera', JSON.stringify(log.find(e => e.kind === 'own-camera')), 'shots', shots.join(' '), 'errors', con.filter(c => /PAGEERROR|Error/.test(c)).slice(0, 5));
await br.close(); srv.close();
