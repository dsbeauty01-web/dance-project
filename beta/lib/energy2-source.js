/* beta/lib/energy2-source.js — Energy Dance 2: the child's camera through MoveNet, all in the browser (no GPU machine).
   Same detector as every beta game (beta/lib/play.js createSource: MoveNet SINGLEPOSE_LIGHTNING, tfjs 4.20.0,
   pose-detection 2.1.3, enableSmoothing) and the same frame format (beta/lib/kp.js fromMoveNet), so test/clips replays and
   the offline test judge exactly what the camera would. Split in two so the page can preload the model with progress
   BEFORE the child presses Play (plan 10 #9 "preload with progress"), and open the camera only after the grown-up's OK.

   URL switches (tests only): ?replay=<clip>   a recorded child (test/clips/<clip>.json) instead of the camera;
                              ?sync=1          the replay follows the song clock (the recorded dancer stays in time);
                              ?backend=wasm    MoveNet on the CPU (headless test browsers have no GPU).
   fps check (plan 10 #9 "drop pose to 15 fps if slow"): when one detection takes > slowMs (EMA) the page asks for at
   most capFps detections a second. [CLI-FILL] slowMs 45 ms (= the frame budget at ~22 fps), capFps 15 (the plan). */
import { fromMoveNet } from './kp.js';

const TF = 'https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@4.20.0/dist/tf.min.js';
const PD = 'https://cdn.jsdelivr.net/npm/@tensorflow-models/pose-detection@2.1.3/dist/pose-detection.min.js';
const WASM = 'https://cdn.jsdelivr.net/npm/@tensorflow/tfjs-backend-wasm@4.20.0/dist/';
const script = src => new Promise((ok, no) => { if ([...document.scripts].some(s => s.src === src)) return ok(); const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = () => no(new Error('could not load ' + src)); document.head.appendChild(s); });
export const FPS = { slowMs: 45, capFps: 15 };

export function createPose({ base = '../', q = new URLSearchParams(location.search), songClock = () => null } = {}){
  const replay = q.get('replay'), S = { kind: replay ? 'replay' : 'camera', det: null, rec: null, backend: null, detMs: 0, slow: false, running: false,
    fedFps: 0, frames: 0, w: 0, h: 0, error: null };
  let video = null, onFrame = () => {}, lastVF = -1, lastDet = 0, busy = false, fpsWin = [], t0 = null, lastRep = null;

  return { S,
    /* load the model (or the recording). progress(stepText, 0..1) */
    async load(progress = () => {}, opts = {}){
      if (S.kind === 'replay'){ progress('recording', 0.5); S.rec = await (await fetch(`${base}test/clips/${replay}.json`)).json(); S.w = S.rec.w; S.h = S.rec.h; progress('recording', 1); return; }
      progress('tracker code', 0.1); await script(TF); progress('tracker code', 0.4); await script(PD);
      if (q.get('backend') === 'wasm'){ await script(WASM + 'tf-backend-wasm.min.js'); tf.wasm.setWasmPaths(WASM); await tf.setBackend('wasm'); }
      await tf.ready(); S.backend = tf.getBackend(); progress('body tracker', 0.6);
      S.det = await poseDetection.createDetector(poseDetection.SupportedModels.MoveNet, { modelType: poseDetection.movenet.modelType.SINGLEPOSE_LIGHTNING, enableSmoothing: true });
      progress('body tracker', 0.7);
      /* PREWARM (Energy OWN v3, 2026-12-07): Refael's laptop (Windows Chrome, WebGL) took 21.5 s for its FIRST detection (shader
         compile) and nothing said so - the child stood in front of a frozen check. The first runs now happen here, on a blank
         640x480 canvas (the camera's own size), before Play, inside the progress bar. S.warmMs = what it cost. */
      if (opts.warm){ const c = document.createElement('canvas'); c.width = 640; c.height = 480; const g = c.getContext('2d'); g.fillStyle = '#888'; g.fillRect(0, 0, 640, 480);
        const w0 = performance.now();
        for (let i = 0; i < 3; i++){ try { await S.det.estimatePoses(c, { flipHorizontal: false }); } catch {} progress('warming up', 0.7 + 0.1 * (i + 1)); }
        S.warmMs = Math.round(performance.now() - w0); S.det.reset?.(); }
      progress('body tracker', 1);
    },
    /* open the camera into <video>; throws { name } on denial (NotAllowedError / NotFoundError / ...) */
    async open(v){
      video = v;
      if (S.kind === 'replay'){ v.muted = true; v.loop = true; if (S.rec.src){ v.src = `${base}${S.rec.src}`; await v.play().catch(() => {}); } return; }
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } }, audio: false });
      v.srcObject = stream; v.muted = true; v.playsInline = true; await v.play();
      S.w = v.videoWidth; S.h = v.videoHeight;
    },
    start(cb){ onFrame = cb; S.running = true; requestAnimationFrame(step); },
    stop(){ S.running = false; },
    close(){ S.running = false; const st = video?.srcObject; if (st) st.getTracks().forEach(t => t.stop()); },
  };

  async function step(){
    if (!S.running) return;
    requestAnimationFrame(step);
    const now = performance.now() / 1000;
    if (busy) return;
    if (S.slow && now - lastDet < 1 / FPS.capFps) return;
    let frame = null, t = now;
    if (S.kind === 'replay'){
      const sc = q.get('sync') === '1' ? songClock() : null, fps = S.rec.fps || 30, F = S.rec.frames, dur = F.length / fps;
      if (t0 == null) t0 = now; const ct = sc != null ? sc : now - t0, u = ((ct % dur) + dur) % dur;
      frame = F[Math.min(F.length - 1, Math.floor(u * fps))];
      if (frame === lastRep) return; lastRep = frame;
    } else {
      if (!video || !video.videoWidth || !S.det) return;
      if (video.currentTime === lastVF) return; lastVF = video.currentTime;          // one detection per NEW camera frame (play.js 2026-10-18)
      busy = true; const d0 = performance.now();
      try { const poses = await S.det.estimatePoses(video, { flipHorizontal: false }); frame = fromMoveNet(poses?.[0]?.keypoints, video.videoWidth, video.videoHeight); }
      catch (e){ S.error = String(e?.message || e); frame = null; }
      busy = false; const ms = performance.now() - d0; S.detMs = S.detMs ? S.detMs * 0.8 + ms * 0.2 : ms;
      if (!S.slow && S.frames > 20 && S.detMs > FPS.slowMs){ S.slow = true; console.log('[energy2] slow device: detection ' + S.detMs.toFixed(0) + ' ms -> pose capped at ' + FPS.capFps + ' fps'); }
      S.w = video.videoWidth; S.h = video.videoHeight;
    }
    lastDet = now; S.frames++;
    fpsWin.push(now); while (fpsWin.length && fpsWin[0] < now - 2) fpsWin.shift(); S.fedFps = fpsWin.length / 2;
    onFrame(frame, t);
  }
}
