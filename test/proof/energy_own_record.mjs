/* test/proof/energy_own_record.mjs (v3, 2026-12-07) = energy2_record.mjs for beta/energy-own.html (?live=0; --page <name> for another page;
   --kid "<words>": the child's words sent at the ready turn as the brain would). Below: energy2_record.mjs's notes.
   test/proof/energy2_record.mjs — a FULL Energy Dance 2 run recorded as a video WITH ITS OWN SOUND, for the founder to watch.
   The child = Chrome's fake camera playing a y4m file (--use-file-for-fake-video-capture), tracked live by the page's own
   MoveNet (WASM). Nothing in the page is changed or skipped.

     node test/proof/energy2_record.mjs <tag> --cam <file.y4m> --out <dir> [--size 1280x720] [--extra "&k=v"]
     -> <dir>/<tag>.mp4 (H.264 + AAC), <dir>/<tag>-log.json (the page log + the sync measures)

   PICTURE: the DevTools screencast (every frame the page paints, JPEG q80, with its wall-clock time), re-timed to 25 fps.
   SOUND: the page's own audio graph, tapped inside the page (not re-added from the log): every node the page connects to
   its AudioContext's speakers (her voice lines, the beeps, ticks, chimes, FIRE crackle) is also connected to a
   MediaStreamDestination, and every <video> that plays with sound (the song, the intro) is routed through the same
   AudioContext (createMediaElementSource; Chrome keeps the element's volume, so the 0.30 ducking under her lines is heard
   as the page plays it). A MediaRecorder (Opus) records that mix from the moment the AudioContext runs.
   SYNC: the recorder's start (Date.now() in the page) vs the screencast frames' wall-clock times; checked afterwards on the
   3-2-1 beeps (their log times vs their onsets in the recorded sound) - written to the log as syncErrMs. */
import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { mkdirSync, writeFileSync, rmSync, readFileSync } from 'node:fs';
import { join, extname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';
const require = createRequire(import.meta.url);
let chromium; for (const p of ['playwright-core', '/opt/npm-tools/node_modules/playwright-core', '/opt/node-tools/node_modules/playwright-core']) { try { ({ chromium } = require(p)); break; } catch {} }
const ROOT = resolve(fileURLToPath(new URL('../..', import.meta.url)));
const A = process.argv.slice(2), TAG = A[0] || 'run', opt = k => { const i = A.indexOf('--' + k); return i < 0 ? null : (A[i + 1] && !A[i + 1].startsWith('--') ? A[i + 1] : true); };
const OUT = resolve(opt('out') || '/tmp/energy2-rec'); mkdirSync(OUT, { recursive: true });
const FR = join(OUT, TAG + '-frames'), REMUX = !!opt('remux');      // --remux: build the mp4 again from the saved frames + sound
if (!REMUX){ rmSync(FR, { recursive: true, force: true }); mkdirSync(FR, { recursive: true }); }
const [VW, VH] = (opt('size') || '1280x720').split('x').map(Number);
const TY = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.mp4': 'video/mp4', '.mp3': 'audio/mpeg', '.png': 'image/png', '.jpg': 'image/jpeg', '.webm': 'video/webm' };
const srv = http.createServer(async (req, res) => { try { const u = new URL(req.url, 'http://x'); let p = join(ROOT, decodeURIComponent(u.pathname));
  if (!extname(p)) p += '.html'; const b = await readFile(p), ty = TY[extname(p)] || 'application/octet-stream', r = req.headers.range?.match(/bytes=(\d*)-(\d*)/);
  if (r){ const a = +r[1] || 0, e = r[2] ? +r[2] : b.length - 1; res.writeHead(206, { 'Content-Type': ty, 'Content-Range': `bytes ${a}-${e}/${b.length}`, 'Accept-Ranges': 'bytes', 'Content-Length': e - a + 1 }); return res.end(b.subarray(a, e + 1)); }
  res.writeHead(200, { 'Content-Type': ty, 'Content-Length': b.length }); res.end(b); } catch { res.writeHead(404).end(); } }).listen(0);
const port = srv.address().port;
const args = ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required',
  '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', ...(opt('cam') ? ['--use-file-for-fake-video-capture=' + resolve(opt('cam'))] : [])];
let frames = [], recMeta = null, L = [], perfOrigin = 0, playWall = 0; const audioParts = [], con = [];
if (REMUX){ ({ frames, recMeta, L, perfOrigin, playWall } = JSON.parse(readFileSync(join(OUT, TAG + '-rec.json')))); audioParts.push(readFileSync(join(OUT, TAG + '-audio.webm'))); }
else {
const br = await chromium.launch({ executablePath: '/usr/bin/google-chrome', headless: true, args });
const ctx = await br.newContext({ viewport: { width: VW, height: VH }, permissions: ['camera'] });
const pg = await ctx.newPage(); pg.on('console', m => con.push(m.text())); pg.on('pageerror', e => con.push('PAGEERROR ' + e.message));

/* ── the sound tap (runs before the page's own scripts) ── */
await pg.exposeFunction('__recChunk', b64 => { audioParts.push(Buffer.from(b64, 'base64')); });
await pg.exposeFunction('__recMeta', m => { recMeta = { ...(recMeta || {}), ...m }; });
await pg.addInitScript(() => {
  const AC0 = window.AudioContext; let main = null;
  window.AudioContext = window.webkitAudioContext = class extends AC0 {
    constructor(...a){ super(...a); if (!main){ main = this; this.__tap = this.createMediaStreamDestination(); window.__recAC = this;
      this.addEventListener('statechange', () => { if (this.state === 'running' && !window.__rec) startRec(this); }); } } };
  const conn = AudioNode.prototype.connect;
  AudioNode.prototype.connect = function (dst, ...r){ const out = conn.call(this, dst, ...r); try { if (dst && dst === this.context.destination && this.context.__tap) conn.call(this, this.context.__tap); } catch {} return out; };
  /* a <video> with sound -> the same AudioContext. Chrome keeps applying the element's volume after
     createMediaElementSource (measured 2026-12-06: volume 1 -> 0.3 = -10.9 dB in the tap, 0.3 = -10.5 dB), so the 0.30
     ducking under her lines is recorded as played. */
  const play = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function (...a){
    try { if (main && !this.__routed && !this.srcObject && this.id !== 'cam'){ const s = main.createMediaElementSource(this); s.connect(main.destination); this.__routed = s; } }
    catch (e){ console.log('[rec] route failed ' + e.message); }
    return play.apply(this, a); };
  function startRec(ac){
    const mr = new MediaRecorder(ac.__tap.stream, { mimeType: 'audio/webm;codecs=opus', audioBitsPerSecond: 160000 }); window.__rec = mr;
    mr.ondataavailable = async e => { const b = new Uint8Array(await e.data.arrayBuffer()); let s = ''; for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000)); await window.__recChunk(btoa(s)); };
    mr.onstart = () => window.__recMeta({ recStartWall: Date.now() / 1000, recStartPerf: performance.now() / 1000, acTime: ac.currentTime, timeOrigin: performance.timeOrigin / 1000 });
    mr.start(1000);
  }
  window.__recStop = () => new Promise(ok => { const mr = window.__rec; if (!mr) return ok(); mr.onstop = () => setTimeout(ok, 500); mr.stop(); });
});

/* ── the picture: DevTools screencast ── */
const cdp = await ctx.newCDPSession(pg); let fn = 0;
cdp.on('Page.screencastFrame', async ({ data, metadata, sessionId }) => {
  const f = join(FR, String(fn++).padStart(6, '0') + '.jpg'); writeFileSync(f, Buffer.from(data, 'base64')); frames.push({ f, t: metadata.timestamp });
  try { await cdp.send('Page.screencastFrameAck', { sessionId }); } catch {} });

let q = `consent=1&backend=wasm&live=0`; if (opt('extra')) q += opt('extra');
await pg.goto(`http://127.0.0.1:${port}/beta/${opt("page") || "energy-own"}.html?${q}`);
await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 82, maxWidth: VW, maxHeight: VH, everyNthFrame: 1 });
await pg.waitForFunction(() => !document.getElementById('play').disabled || document.getElementById('banner').style.display === 'block', null, { timeout: 240000 });
await pg.waitForTimeout(1500);                                   // the start screen, ready, for a moment
playWall = Date.now() / 1000; await pg.click('#play', { force: true });
const t0 = Date.now();
while (Date.now() - t0 < 480000){
  L = await pg.evaluate(() => window.__e2.LOG);
  if (L.find(e => e.kind === 'result') || L.find(e => e.kind === 'FATAL') || L.find(e => e.kind === 'camera-denied')) break;
  if (opt('until') === 'dance' && L.find(e => e.kind === 'count' && /DANCE/.test(e.detail))){ await pg.waitForTimeout(6000); break; }
  if (opt('kid') && !globalThis.__kidSent && L.find(e => e.kind === 'ready-open')){ globalThis.__kidSent = true; await pg.waitForTimeout(900);
    await pg.evaluate(w => { dispatchEvent(new CustomEvent('nova:hearing')); dispatchEvent(new CustomEvent('nova:kid-delta', { detail: w })); setTimeout(() => dispatchEvent(new CustomEvent('nova:kid', { detail: w })), 600); }, String(opt('kid'))); }
  await pg.waitForTimeout(500); }
await pg.waitForTimeout(4500);                                   // the result screen, stars popping, for a few seconds
await pg.evaluate(() => window.__recStop()); await cdp.send('Page.stopScreencast');
L = await pg.evaluate(() => window.__e2.LOG); perfOrigin = await pg.evaluate(() => performance.timeOrigin / 1000);
await ctx.close(); await br.close();
writeFileSync(join(OUT, TAG + '-rec.json'), JSON.stringify({ frames, recMeta, L, perfOrigin, playWall, console: con }));
}
srv.close();

/* ── assemble ── */
const aud = join(OUT, TAG + '-audio.webm'); writeFileSync(aud, Buffer.concat(audioParts));
frames.sort((a, b) => a.t - b.t);                               // the screencast can deliver two frames out of order
const v0 = frames[0].t, vEnd = frames[frames.length - 1].t + 0.04;
const list = frames.map((x, i) => `file '${x.f}'\nduration ${Math.max(0.001, (i + 1 < frames.length ? frames[i + 1].t : vEnd) - x.t).toFixed(4)}`).join('\n') + `\nfile '${frames[frames.length - 1].f}'\n`;
writeFileSync(join(OUT, TAG + '-frames.txt'), list);
/* the log time -> wall clock: 'song-start' carries performance.now()/1000 (perf) and the log time t of the same moment */
const ss = L.find(e => e.kind === 'song-start'), ssPerf = ss ? JSON.parse(ss.detail).perf : null;
const logToWall = ss ? (t => perfOrigin + ssPerf + (t - ss.t)) : null;
const audioDelay0 = recMeta ? recMeta.recStartWall - v0 : null;    // the sound starts this many seconds after the first picture
const out = join(OUT, TAG + '.mp4');
const crf = opt('crf') || '27';
const mux = audioDelay => execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', join(OUT, TAG + '-frames.txt'), '-i', aud,
  '-filter_complex', `[0:v]fps=25,scale=${VW}:${VH}:flags=lanczos,format=yuv420p[v];[1:a]aresample=48000:async=1:first_pts=0,${audioDelay >= 0 ? `adelay=${Math.round(audioDelay * 1000)}:all=1` : `atrim=start=${(-audioDelay).toFixed(3)},asetpts=PTS-STARTPTS`},apad=whole_dur=${(vEnd - v0).toFixed(2)},atrim=0:${(vEnd - v0).toFixed(2)}[a]`,
  '-map', '[v]', '-map', '[a]', '-t', (vEnd - v0).toFixed(2), '-c:v', 'libx264', '-preset', 'slow', '-crf', crf, '-maxrate', '1500k', '-bufsize', '3000k', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', out], { stdio: 'inherit' });
/* sync check: the 3-2-1-GO beeps (660/990 Hz, log 'count') vs the loudest onsets in the recorded sound near them */
const beeps = L.filter(e => e.kind === 'count').map(e => ({ n: e.detail, videoS: logToWall ? logToWall(e.t) - v0 : null }));
const measure = () => { let sync = null;
try {
  const pcm = execFileSync('ffmpeg', ['-loglevel', 'error', '-i', out, '-vn', '-ac', '1', '-ar', '8000', '-f', 's16le', '-'], { maxBuffer: 1 << 30 });
  const x = new Int16Array(pcm.buffer, pcm.byteOffset, pcm.length >> 1), sr = 8000;
  sync = beeps.map(b => { if (b.videoS == null) return null; const a = Math.max(0, Math.round((b.videoS - 0.5) * sr)), z = Math.min(x.length, Math.round((b.videoS + 0.5) * sr));
    let base = 0; for (let i = a; i < a + 400 && i < z; i++) base = Math.max(base, Math.abs(x[i]));
    for (let i = a; i < z; i++) if (Math.abs(x[i]) > Math.max(3000, base * 3)) return { ...b, onsetS: +(i / sr).toFixed(3), errMs: Math.round((i / sr - b.videoS) * 1000) };
    return { ...b, onsetS: null }; });
} catch (e){ sync = 'sync check failed: ' + e.message; } return sync; };
/* MediaRecorder leaves HOLES in its timestamps where the page is silent (Run B: 4.4 s twice in the body check) - the sound
   is laid on its own timestamps (aresample async=1 fills the holes with silence), else everything after a hole comes
   early. A leftover offset is corrected once on the 4 beeps (their median) and measured again. */
mux(audioDelay0); let sync0 = measure(), audioDelay = audioDelay0, sync = sync0;
const errs = Array.isArray(sync0) ? sync0.filter(Boolean).map(x => x.errMs).filter(x => x != null).sort((a, b) => a - b) : [];
if (errs.length >= 3 && Math.abs(errs[errs.length >> 1]) > 30){ audioDelay = audioDelay0 - errs[errs.length >> 1] / 1000; mux(audioDelay); sync = measure(); }
const size = execFileSync('stat', ['-c', '%s', out]).toString().trim();
const meta = { tag: TAG, cam: opt('cam'), frames: frames.length, videoS: +(vEnd - v0).toFixed(2), fpsShown: +(frames.length / (vEnd - v0)).toFixed(1), audioDelayS: audioDelay != null ? +audioDelay.toFixed(3) : null,
  audioDelayFromRecorderS: audioDelay0 != null ? +audioDelay0.toFixed(3) : null, syncBeforeCorrection: sync0,
  audioBytes: Buffer.concat(audioParts).length, mp4Bytes: +size, playAtS: +(playWall - v0).toFixed(2), sync, rec: recMeta,
  marks: Object.fromEntries(['check-done', 'screen', 'song-start', 'card', 'bonus', 'FIRE', 'star', 'say', 'dance-end', 'result'].map(k => [k, L.filter(e => e.kind === k).map(e => ({ at: logToWall ? +(logToWall(e.t) - v0).toFixed(2) : null, d: e.detail.slice(0, 140) }))])) };
const conAll = REMUX ? (JSON.parse(readFileSync(join(OUT, TAG + '-rec.json'))).console || []) : con;
writeFileSync(join(OUT, TAG + '-log.json'), JSON.stringify({ meta, log: L, console: conAll.filter(x => !x.startsWith('[E2]')).slice(-80) }, null, 1));
console.log(JSON.stringify({ out, size: meta.mp4Bytes, videoS: meta.videoS, fpsShown: meta.fpsShown, audioDelayS: meta.audioDelayS, sync: meta.sync }, null, 1));
console.log('errors:', conAll.filter(x => /error|PAGEERROR/i.test(x)).slice(0, 10).join('\n'));
