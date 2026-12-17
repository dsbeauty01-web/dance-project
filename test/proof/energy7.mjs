/* test/proof/energy7.mjs — 2026-12-13 Energy v7 fix 5: headless Chrome run of beta/energy7.html with ?live=0 (the in-page stand-in for
   her brain, pod-measured delays - see the STAND-IN block in the page), no pod. The child = a recorded pose track (?replay=dance-kid-mirrored
   &sync=1: she stands, then goes low; the page moves the clock to her GO LOW when the bar is armed) + spoken turns sent the way the brain
   and the page's microphone would send them, on the pod proof's timing (tools/pod/e7_proof.py): the name 0.8 s after her greeting played
   out, the chat answer 0.7 s after her question, "yes" 0.8 s after her ready question; voice lengths of the pod's kid lines (name 2.2 s,
   chat 2.6 s, ready 2.6 s); the page's own end-of-voice 0.34 s after the last word (nova:kid-quiet), the brain's kid_stopped 0.55 s after
   it (VAD 350 ms + the trip), the words 0.5 s after that.
     node test/proof/energy7.mjs [tag] [--out dir] [--shots]      -> prints the Play -> dance time and writes <out>/<tag>-log.json
   Flags = the pod build's (tools/pod/nova_final_pod.sh GO2 + GO4 + LIVE2 + LEAD), rec off. */
import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, extname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
let chromium; for (const p of ['playwright-core', 'playwright', '/opt/npm-tools/node_modules/playwright-core', '/opt/node-tools/node_modules/playwright-core']) { try { ({ chromium } = require(p)); break; } catch {} }
const ROOT = resolve(fileURLToPath(new URL('../..', import.meta.url)));
const A = process.argv.slice(2), TAG = (A[0] && !A[0].startsWith('--')) ? A[0] : 'e7', opt = k => { const i = A.indexOf('--' + k); return i < 0 ? null : (A[i + 1] && !A[i + 1].startsWith('--') ? A[i + 1] : true); };
const OUT = resolve(opt('out') || '/home/claude/work/e7/offline'); mkdirSync(OUT, { recursive: true });
const TY = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.mp4': 'video/mp4', '.mp3': 'audio/mpeg', '.png': 'image/png', '.jpg': 'image/jpeg', '.wasm': 'application/wasm', '.task': 'application/octet-stream' };
const srv = http.createServer(async (req, res) => { try { const u = new URL(req.url, 'http://x'); let p = join(ROOT, decodeURIComponent(u.pathname)); if (!extname(p)) p += '.html';
  const b = await readFile(p), ty = TY[extname(p)] || 'application/octet-stream', r = req.headers.range?.match(/bytes=(\d*)-(\d*)/);
  if (r){ const a = +r[1] || 0, e = r[2] ? +r[2] : b.length - 1; res.writeHead(206, { 'Content-Type': ty, 'Content-Range': `bytes ${a}-${e}/${b.length}`, 'Accept-Ranges': 'bytes', 'Content-Length': e - a + 1 }); return res.end(b.subarray(a, e + 1)); }
  res.writeHead(200, { 'Content-Type': ty, 'Content-Length': b.length }); res.end(b); } catch { res.writeHead(404).end(); } }).listen(0);
const port = srv.address().port;
const br = await chromium.launch({ executablePath: '/usr/bin/google-chrome', headless: true, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'] });
const ctx = await br.newContext({ viewport: { width: 1536, height: 770 }, permissions: ['camera', 'microphone'] });
const pg = await ctx.newPage(); const con = []; pg.on('console', m => { if (m.type() === 'error') con.push(m.text()); }); pg.on('pageerror', e => con.push('PAGEERROR ' + e.message));
const FLAGS = 'shoulder=1&fpsprobe=1&pipfresh=1&warmgate=1&matchcut=1&ambstill=1&noblink=1&split=1&hear=1&rec=0&react=1&live2=1&barge=1&lead=1';
await pg.goto(`http://127.0.0.1:${port}/beta/energy7.html?live=0&backend=wasm&replay=dance-kid-mirrored&sync=1&${FLAGS}`);
await pg.waitForFunction(() => (document.getElementById('go') && !document.getElementById('go').disabled && /Play|▶/.test(document.getElementById('go').textContent)) || !document.getElementById('banner').classList.contains('hidden'), null, { timeout: 240000 });
const shot = async n => { if (opt('shots')) await pg.screenshot({ path: join(OUT, `${TAG}-${n}.jpg`), type: 'jpeg', quality: 60 }); };
await shot('start');
await pg.click('#go', { force: true });
const L = () => pg.evaluate(() => window.novaLog || []);
const txt = e => typeof e.detail === 'string' ? e.detail : JSON.stringify(e.detail);
const has = (l, k, s = '') => l.some(e => e.kind === k && txt(e).includes(s));
const lastT = (l, k, s = '') => Math.max(-1, ...l.filter(e => e.kind === k && txt(e).includes(s)).map(e => e.t));
const speak = (words, voiceS) => pg.evaluate(([w, v]) => { dispatchEvent(new CustomEvent('nova:hearing')); dispatchEvent(new CustomEvent('nova:kid-delta', { detail: w.split(' ')[0] }));
  setTimeout(() => { const last = performance.now(); dispatchEvent(new CustomEvent('nova:kid-quiet', { detail: { voiceS: v, lastVoiceAt: last - 340, quietMs: 340 } }));
    setTimeout(() => { dispatchEvent(new CustomEvent('nova:kid-stopped', { detail: v })); setTimeout(() => dispatchEvent(new CustomEvent('nova:kid', { detail: w })), 500); }, 550); }, v * 1000 + 340); }, [words, voiceS]);
const said = {}; const t0 = Date.now(); let l = [];
while (Date.now() - t0 < 300000){
  l = await L();
  const now = await pg.evaluate(() => (performance.now() - window.freeze4T0) / 1000);
  const herQuietSince = (() => { const v = l.filter(e => e.kind === 'her-voice').slice(-1)[0]; return !v ? 0 : v.detail === 'end' ? v.t : -1; })();
  if (!said.name && has(l, 'lead', 'greeting played')){ said.name = now; await pg.waitForTimeout(800); await speak('My name is Shuki.', 2.2); await shot('name'); }
  const ct = lastT(l, 'lead', 'step CHAT');
  if (said.name && !said.chat && ct > 0 && herQuietSince > ct && now - herQuietSince > 0.7 && has(l, 'lead-her', 'CHAT')){ said.chat = now; await speak('Yes, I love dancing.', 2.6); }
  const rt = lastT(l, 'ready-open');
  if (!said.ready && rt > 0 && has(l, 'ready', 'played out') && herQuietSince !== -1 && now - Math.max(herQuietSince, lastT(l, 'ready', 'played out')) > 0.8){ said.ready = now; await shot('ready'); await speak('Yes, I am ready.', 2.6); }
  if (has(l, 'play-to-dance')) { await pg.waitForTimeout(1500); await shot('dance'); break; }
  if (l.some(e => e.kind === 'refused' || e.kind === 'FATAL') || await pg.evaluate(() => !document.getElementById('banner').classList.contains('hidden'))) { await shot('refused'); break; }
  await pg.waitForTimeout(150);
}
l = await L();
const P2D = l.find(e => e.kind === 'play-to-dance');
const pick = ['attach', 'own-camera', 'gate', 'warm', 'magic', 'greeting', 'play-to-speak', 'check', 'check-body', 'lead', 'standin', 'react', 'drop-win', 'screen', 'ready', 'ready-yes', 'ready-done', 'count', 'play-to-dance', 'refused'];
for (const e of l) if (pick.includes(e.kind)) console.log(String(e.t).padStart(6), e.kind, txt(e).slice(0, 130));
writeFileSync(join(OUT, `${TAG}-log.json`), JSON.stringify({ log: l, console: con.slice(-80) }));
const tPlay = (l.find(e => e.kind === 'screen' && /1-start/.test(txt(e))) || { t: 0 }).t, rd = l.find(e => e.kind === 'ready-done'), cnt = l.find(e => e.kind === 'count' && /"n":3/.test(txt(e))), rv = l.find(e => e.kind === 'magic' && /entrance done/.test(txt(e)));
/* the 3-2-1 lead-in on the song: 2.9 s on the pod (ready-done 54.01 -> DANCE 56.91, pod 347hbacwsjde0j run 1); a headless software-GL Chrome
   plays the dance video slower than real time, so the offline Play -> dance = Play -> ready-done (page clock) + that pod lead-in */
const LEADIN_POD_S = 2.9;
if (rd) console.log('\nPLAY->REVEAL', rv ? (rv.t - tPlay).toFixed(1) + ' s' : '?', '| PLAY->READY-DONE', (rd.t - tPlay).toFixed(1), 's | + pod lead-in', LEADIN_POD_S, 's = PLAY->DANCE (offline, pod lead-in)', (rd.t - tPlay + LEADIN_POD_S).toFixed(1), 's | this machine\'s own lead-in', cnt && P2D ? (P2D.t - rd.t).toFixed(1) + ' s' : '?');
console.log('\nPLAY->DANCE', P2D ? JSON.stringify(P2D.detail) : 'NOT REACHED', '| page errors', con.filter(c => /PAGEERROR/.test(c)).length, con.filter(c => /PAGEERROR/.test(c)).slice(0, 3));
/* 2026-12-13 camera check after the intro: the order must be  her first sound -> gold bar -> camera check -> Ready -> 3-2-1, with no check before her */
const at = (k, s = '') => { const e = l.find(x => x.kind === k && txt(x).includes(s)); return e ? e.t : null; };
const tSpeak = at('play-to-speak'), tBar = at('lead', 'done: greeting'), tChk = at('check', '"start":true'), tChkDone = at('check', '"done"'), tReady = at('ready-open'), tCount = at('count');
const order = [tSpeak, tBar, tChk, tChkDone, tReady, tCount];
const orderOk = order.every(x => x != null) && order.every((x, i) => !i || x >= order[i - 1]) && !l.some(e => e.kind === 'check' && e.t < tSpeak);
console.log('ORDER Play -> Nova speaks', tSpeak != null ? (tSpeak - tPlay).toFixed(1) + ' s' : '?', '-> bar done', tBar, '-> check', tChk, '->', tChkDone, '-> ready', tReady, '-> 3-2-1', tCount, orderOk ? 'OK' : 'WRONG ORDER');
await br.close(); srv.close(); process.exit(P2D && orderOk ? 0 : 1);
