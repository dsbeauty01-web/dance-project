/* tools/dance_extract.mjs — OFFLINE pose track of a video, with the SAME detector the game pages use
   (beta/lib/play.js createSource: MoveNet SINGLEPOSE_LIGHTNING, tfjs 4.20.0, pose-detection 2.1.3, enableSmoothing).
   Output = the play-recording format of beta/lib/kp.js (fromMoveNet: x,y normalized 0..1 of the input picture, raw score),
   so a track can be read by toJudge() and replayed with ?replay=.

     node tools/dance_extract.mjs <video.mp4> <out.json> [fps=10] [wasm]
     (wasm = MoveNet on the CPU backend - headless Chrome has no GPU and WebGL on SwiftShader is ~1 s a frame; the same
      model and weights, test/clips/README.md "How they were made")

   The video must already be cropped to ONE person (the Dance Along reference = the centre third of Refael's video, Nova
   only: crop=800:1080:560:0, see docs/NOVA-DANCE-ALONG-2026-12-05.md). It is stepped frame by frame (seek, then detect). */
import http from 'node:http';
import { readFileSync, writeFileSync, statSync } from 'node:fs';
import { basename, dirname, resolve } from 'node:path';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
let chromium; for (const p of ['playwright-core', '/opt/npm-tools/node_modules/playwright-core', '/opt/node-tools/node_modules/playwright-core']) { try { ({ chromium } = require(p)); break; } catch {} }

const [, , VID, OUTF, FPS0, BK] = process.argv; const FPS = +FPS0 || 10;
const file = resolve(VID), size = statSync(file).size;
const srv = http.createServer((req, res) => {
  if (req.url.startsWith('/v.mp4')){ const b = readFileSync(file), r = req.headers.range?.match(/bytes=(\d*)-(\d*)/);
    if (r){ const a = +r[1] || 0, e = r[2] ? +r[2] : size - 1; res.writeHead(206, { 'Content-Type': 'video/mp4', 'Content-Range': `bytes ${a}-${e}/${size}`, 'Accept-Ranges': 'bytes', 'Content-Length': e - a + 1 }); return res.end(b.subarray(a, e + 1)); }
    res.writeHead(200, { 'Content-Type': 'video/mp4', 'Accept-Ranges': 'bytes', 'Content-Length': size }); return res.end(b); }
  res.writeHead(200, { 'Content-Type': 'text/html' }); res.end('<!doctype html><video id=v muted playsinline src="/v.mp4"></video>');
}).listen(0);
const port = srv.address().port;
const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', headless: true, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const pg = await b.newPage();
await pg.goto(`http://127.0.0.1:${port}/`);
await pg.addScriptTag({ url: 'https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@4.20.0/dist/tf.min.js' });
await pg.addScriptTag({ url: 'https://cdn.jsdelivr.net/npm/@tensorflow-models/pose-detection@2.1.3/dist/pose-detection.min.js' });
if (BK === 'wasm'){ await pg.addScriptTag({ url: 'https://cdn.jsdelivr.net/npm/@tensorflow/tfjs-backend-wasm@4.20.0/dist/tf-backend-wasm.min.js' });
  await pg.evaluate(async () => { tf.wasm.setWasmPaths('https://cdn.jsdelivr.net/npm/@tensorflow/tfjs-backend-wasm@4.20.0/dist/'); await tf.setBackend('wasm'); }); }
const out = await pg.evaluate(async (FPS) => {
  const MN = { nose:0, lEye:1, rEye:2, lEar:3, rEar:4, lShoulder:5, rShoulder:6, lElbow:7, rElbow:8, lWrist:9, rWrist:10, lHip:11, rHip:12, lKnee:13, rKnee:14, lAnkle:15, rAnkle:16 };
  await tf.ready(); const backend = tf.getBackend();
  const det = await poseDetection.createDetector(poseDetection.SupportedModels.MoveNet, { modelType: poseDetection.movenet.modelType.SINGLEPOSE_LIGHTNING, enableSmoothing: true });
  const v = document.getElementById('v'); if (v.readyState < 1) await new Promise(r => v.onloadedmetadata = r);
  const W = v.videoWidth, H = v.videoHeight, n = Math.floor(v.duration * FPS), frames = [];
  for (let i = 0; i < n; i++){
    v.currentTime = i / FPS + 0.001; await new Promise(r => v.onseeked = r);
    const p = await det.estimatePoses(v, { flipHorizontal: false }, i * 1000 / FPS); const k = p?.[0]?.keypoints, f = {};
    if (k) for (const [nm, j] of Object.entries(MN)){ const q = k[j]; if (q) f[nm] = [+(q.x / W).toFixed(4), +(q.y / H).toFixed(4), +(q.score ?? 0).toFixed(3)]; }
    frames.push(f);
  }
  return { w: W, h: H, fps: FPS, dur: v.duration, backend, frames };
}, FPS);
await b.close(); srv.close();
out.detector = 'movenet-lightning-tfjs4.20-smooth'; out.src = basename(file);
writeFileSync(OUTF, JSON.stringify(out));
console.log('frames', out.frames.length, 'backend', out.backend, 'w', out.w, 'h', out.h, '->', OUTF);
