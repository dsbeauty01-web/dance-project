// FAR PLAYER LOAD TEST (2026-12-15, Refael's play from Thailand: Play appeared after 45-108 s).
// A real Chrome opens the game page from a local copy of the repo through a SLOW link (default 2.5 Mbit down, 150 ms),
// and measures: seconds until the Play button is live, and seconds until the dance film is ready.
// PASS: Play within PLAY_MAX_S (25 s) on the slow link, and the film ready within FILM_MAX_S (80 s = before her intro ends).
//   node test/far_player_load_test.mjs            (the page as it is now)
//   OLD=1 node test/far_player_load_test.mjs      (the page of the commit in OLD_REF, default HEAD~1 - the baseline)
import { createRequire } from 'node:module'; const req = createRequire(import.meta.url); let chromium = null;
for (const p of ['playwright', 'playwright-core', '/home/claude/.npm-global/lib/node_modules/playwright', '/opt/npm-tools/node_modules/playwright-core', '/opt/node-tools/node_modules/playwright-core']){ try { ({ chromium } = req(p)); if (chromium) break; } catch {} }
if (!chromium){ console.log('FAIL: playwright not found (no silent skip)'); process.exit(1); }
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { execSync } from 'node:child_process';
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const DOWN = +(process.env.DOWN_MBIT || 2.5), LAT = +(process.env.LAT_MS || 150), PLAY_MAX_S = 25, FILM_MAX_S = 80   // [CLI-FILL] 25 s: the tracker (about 7 MB) alone is 22 s on 2.5 Mbit; 15 s needs Play before the tracker (not built);
const OLD = process.env.OLD === '1', OLD_REF = process.env.OLD_REF || 'HEAD~1';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.mp4': 'video/mp4', '.mp3': 'audio/mpeg', '.png': 'image/png', '.jpg': 'image/jpeg', '.css': 'text/css', '.task': 'application/octet-stream', '.wasm': 'application/wasm', '.svg': 'image/svg+xml' };
let oldPage = null; if (OLD) oldPage = execSync(`git -C ${ROOT} show ${OLD_REF}:beta/energy7.html`, { maxBuffer: 64e6 });
const srv = http.createServer((q, r) => {
  let u = decodeURIComponent(q.url.split('?')[0]); if (u === '/beta/energy7') u = '/beta/energy7.html';
  if (OLD && u === '/beta/energy7.html'){ r.writeHead(200, { 'content-type': 'text/html' }); return r.end(oldPage); }
  const f = path.join(ROOT, u); if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()){ r.writeHead(404); return r.end(); }
  const st = fs.statSync(f); r.writeHead(q.method === 'HEAD' ? 200 : 200, { 'content-type': TYPES[path.extname(f)] || 'application/octet-stream', 'content-length': st.size, 'cache-control': 'no-store' });
  if (q.method === 'HEAD') return r.end(); fs.createReadStream(f).pipe(r);
});
await new Promise(ok => srv.listen(0, '127.0.0.1', ok)); const port = srv.address().port;
const br = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'] });
const ctx = await br.newContext({ viewport: { width: 1280, height: 720 } }); const pg = await ctx.newPage();
const cdp = await ctx.newCDPSession(pg); await cdp.send('Network.enable');
await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: LAT, downloadThroughput: DOWN * 1e6 / 8, uploadThroughput: 1e6 / 8 });
const t0 = Date.now(); await pg.goto(`http://127.0.0.1:${port}/beta/energy7?square=1&introface=0`, { waitUntil: 'commit' });
let playS = null, filmS = null, refused = null;
for (;;){
  const el = (Date.now() - t0) / 1000;
  const s = await pg.evaluate(() => ({ go: !!document.querySelector('#go') && !document.querySelector('#go').disabled && /▶/.test(document.querySelector('#go').textContent), txt: document.querySelector('#go')?.textContent,
    film: document.querySelector('#dance')?.readyState >= 2, ref: (window.novaLog || []).filter(e => e.kind === 'refused').map(e => String(e.detail)).join(' | ') })).catch(() => ({}));
  if (playS === null && s.go) playS = el; if (filmS === null && s.film) filmS = el; if (s.ref) refused = s.ref;
  if ((playS !== null && filmS !== null) || refused || el > 240) break; await new Promise(ok => setTimeout(ok, 250));
}
await br.close(); srv.close();
const ok = !refused && playS !== null && playS <= PLAY_MAX_S && filmS !== null && filmS <= FILM_MAX_S;
console.log(`${OLD ? 'OLD page (' + OLD_REF + ')' : 'page now'} | link ${DOWN} Mbit, ${LAT} ms | Play live after ${playS?.toFixed(1)} s (max ${PLAY_MAX_S}) | dance film ready after ${filmS?.toFixed(1)} s (max ${FILM_MAX_S})${refused ? ' | REFUSED: ' + refused : ''}`);
console.log(OLD ? 'BASELINE (no verdict)' : ok ? 'PASS' : 'FAIL'); process.exit(OLD || ok ? 0 : 1);
