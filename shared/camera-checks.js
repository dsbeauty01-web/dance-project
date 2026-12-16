/* CAMERA CHECKS for the voice-first pages (2026-12-15). The camera gives FACTS only; she says the words (law 2).
   Uses the shared engines (CLAUDE.md law 3): shared/pose-engine.js (MoveNet) + beta/lib/low-beat.js (the gold bar).
     const cam = await startCamera({ video, overlay, log });     // the child's camera + a drawing layer on top
     const r = await cam.goLow({ onLower })   -> { res: 'win' | 'pass', state }   (the bar: standing nose + 0.25 torso; a real dip)
     const r = await cam.statue({ holdMs })   -> { res: 'win' | 'pass', still }   (all upper-body joints still for holdMs)
   Nothing seen = 'pass' (claims nothing: truth gate). signal (AbortSignal, optional) ends a check early = 'stopped' (the 5-min cap). */
import { startPose, PoseEngine } from './pose-engine.js';
import { standingBar, closeBar, createLowBeat } from '../beta/lib/low-beat.js';

/* MoveNet gives PIXELS, MediaPipe gives 0..1; low-beat needs 0..1. Mixed units = instant false 'win' (Refael test 2026-12-15: bar armed
   noseY 239.75 vs barY 0.94, "win" 0.2 s later while he sat still). Normalize by the video size whenever a value is above 1.5. */
const conv = (f, W = 640, H = 480) => { const o = {}; for (const k in f) { const p = f[k]; if (p && typeof p.x === 'number') {
  const px = p.x > 1.5 || p.y > 1.5; o[k] = [px ? p.x / W : p.x, px ? p.y / H : p.y, p.vis ?? 0]; } } return o; };
const UPPER = ['nose', 'lShoulder', 'rShoulder', 'lElbow', 'rElbow', 'lWrist', 'rWrist'];

export async function startCamera({ video, overlay, log = () => {}, fake = false }) {
  /* fake (QA only, page flag ?camfake=1): no camera, no model; the test pushes body frames with cam.feed(frame) */
  if (!fake) { const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: 640, height: 480 }, audio: false });
    video.srcObject = stream; video.muted = true; video.playsInline = true; await video.play(); }
  const A = (video.videoHeight || 480) / (video.videoWidth || 640);
  const ctx = overlay.getContext('2d'); overlay.width = video.videoWidth || 640; overlay.height = video.videoHeight || 480;
  let last = null, frames = 0; const subs = new Set();
  const onFrame = f => { last = conv(f, video.videoWidth || 640, video.videoHeight || 480); frames++; const t = performance.now(); subs.forEach(fn => fn(last, t)); };
  if (!fake) await startPose(video, onFrame);
  log('SCRIPT', 'camera', { on: true, w: video.videoWidth, h: video.videoHeight });
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const collect = async ms => { const out = []; const fn = f => out.push(f); subs.add(fn); await sleep(ms); subs.delete(fn); return out; };
  const clear = () => ctx.clearRect(0, 0, overlay.width, overlay.height);
  function drawBar(y, glow) { clear(); const Y = y * overlay.height; ctx.save(); ctx.shadowColor = '#ffb400'; ctx.shadowBlur = 18 + 30 * glow;
    ctx.fillStyle = `rgba(255,${200 - 60 * glow},40,0.95)`; ctx.fillRect(overlay.width * 0.12, Y - 7, overlay.width * 0.76, 14); ctx.restore(); }

  /* mean motion of the upper body between two frames (0..1 picture units); null when fewer than 3 joints are clearly seen */
  const motion = (a, b) => { let n = 0, d = 0; for (const k of UPPER) { const p = a[k], q = b && b[k]; if (p && q && p[2] > 0.3 && q[2] > 0.3) { d += Math.hypot(p[0] - q[0], p[1] - q[1]); n++; } } return n >= 3 ? d / n : null; };
  return {
    get frames() { return frames; },
    feed(f) { onFrame(f); },                                   // QA: push one body frame (fake mode)
    /* onFrame(fn): every body frame (0..1 units, kp.js recording format) to a game judge (beta/lib/freeze-game.js). Returns off(). */
    onFrame(fn) { subs.add(fn); return () => subs.delete(fn); },
    /* fit(): is the child far enough back for the bar? Both hips seen, and shoulders not wider than 40 % of the picture.
       [CLI-FILL] 0.40 / hips vis 0.3 - QUESTION: tune on a kid test (Refael test 76w: torso 1.18, bar 0.94 = out of reach) */
    fit() { const f = last; if (!f) return { ok: false, why: 'no body' }; const ls = f.lShoulder, rs = f.rShoulder, lh = f.lHip, rh = f.rHip;
      if (!ls || !rs || ls[2] < 0.3 || rs[2] < 0.3) return { ok: false, why: 'no shoulders' };
      const sw = Math.hypot(ls[0] - rs[0], ls[1] - rs[1]); const hips = lh && rh && lh[2] >= 0.3 && rh[2] >= 0.3 && lh[1] < 0.95 && rh[1] < 0.95;
      return { ok: hips && sw <= 0.40, sw: +sw.toFixed(3), hips: !!hips, why: !hips ? 'hips not seen' : sw > 0.40 ? 'too close' : '' }; },
    /* pause / resume / stop (2026-12-15): the model runs only during a check, so it never blocks her voice */
    pause() { if (!fake) PoseEngine.pause(); clear(); }, resume() { if (!fake) PoseEngine.resume(); },
    stop() { if (!fake) PoseEngine.stop(); clear(); try { video.srcObject && video.srcObject.getTracks().forEach(t => t.stop()); } catch (_) {} },
    /* warm(): the first frames compile the model (the 25 s freeze of Refael's test) - run them BEFORE Play */
    async warm(minFrames = 3, maxMs = 30000) { const t0 = performance.now(); while (frames < minFrames && performance.now() - t0 < maxMs) await sleep(100); return frames >= minFrames; },
    /* moving({ minMs, maxMs, move }): did the child really MOVE (dance / wiggle) for minMs within maxMs? A child sitting still = 'pass'.
       [CLI-FILL] move 0.02 = 2 % of the picture per frame, mean over shoulders/elbows/wrists/nose (QUESTION: tune on a kid test) */
    /* TOTAL moving time, not non-stop: a dancing child stops for an instant at every turn (QA 2026-12-15: a sine dance never reached
       1 s non-stop). Frame gaps are capped at 250 ms so one long gap can't count as movement. */
    async moving({ minMs = 1000, maxMs = 8000, move = 0.02 } = {}) { const t0 = performance.now(); let prev = null, pt = null, total = 0;
      return await new Promise(done => { const fn = (f, t) => { const m = motion(f, prev); prev = f; const dt = pt == null ? 0 : Math.min(250, t - pt); pt = t;
          if (m != null && m >= move) { total += dt; if (total >= minMs) { subs.delete(fn); done({ res: 'win', movedMs: Math.round(total) }); return; } }
          if (t - t0 > maxMs) { subs.delete(fn); done({ res: 'pass', movedMs: Math.round(total) }); } };
        subs.add(fn);
        setTimeout(() => { if (subs.has(fn)) { subs.delete(fn); done({ res: 'pass', movedMs: Math.round(total), why: 'no frames' }); } }, maxMs + 500); }); },
    /* P: the bar rule (default LOW = the Energy game). The intro passes an easier one (Refael 2026-12-16: "easier, shorter, forgiving"). */
    async goLow({ onLower = () => {}, onWin = () => {}, signal = null, P = undefined, standMs = 1500 } = {}) {
      const stand = await collect(standMs);
      if (signal && signal.aborted) return { res: 'stopped', state: null };
      let bar = standingBar(stand, A, P) || closeBar(stand, A, P);
      if (!bar) { log('SCRIPT', 'bar', 'no body seen in 1.5 s - pass (claims nothing)'); return { res: 'pass', state: null }; }
      const beat = createLowBeat({ bar, P }); beat.start(performance.now()); drawBar(bar.barY, 0);
      log('SCRIPT', 'bar', { armed: bar });
      return await new Promise(done => {
        const fn = (f, t) => { const r = beat.feed(f, t); drawBar(beat.barNow.barY, beat.progress());
          if (r === 'win') { subs.delete(fn); clearInterval(tk); clear(); onWin(); done({ res: 'win', state: beat.state() }); } };
        subs.add(fn);
        if (signal) signal.addEventListener('abort', () => { subs.delete(fn); clearInterval(tk); clear(); done({ res: 'stopped', state: beat.state() }); }, { once: true });
        const tk = setInterval(() => { const r = beat.tick(performance.now());
          if (r === 'lower') { beat.raise(); onLower(); log('SCRIPT', 'bar', 'lower: the bar slides up a little'); }
          if (r === 'pass') { subs.delete(fn); clearInterval(tk); clear(); done({ res: 'pass', state: beat.state() }); } }, 200);
      });
    },
    async statue({ holdMs = 3000, maxMs = 20000, still = 0.012, signal = null } = {}) {   // [CLI-FILL] 1.2 % of the picture per frame = still (QUESTION: kid test)
      const t0 = performance.now(); let prev = null, from = null;
      return await new Promise(done => {
        const fn = (f, t) => {
          let n = 0, d = 0; for (const k of UPPER) { const a = f[k], b = prev && prev[k]; if (a && b && a[2] > 0.3 && b[2] > 0.3) { d += Math.hypot(a[0] - b[0], a[1] - b[1]); n++; } }
          prev = f; if (n < 3) { from = null; return; }
          const m = d / n; if (m < still) { if (from == null) from = t; if (t - from >= holdMs) { subs.delete(fn); done({ res: 'win', still: holdMs }); } } else from = null;
          if (t - t0 > maxMs) { subs.delete(fn); done({ res: 'pass', still: from ? t - from : 0 }); } };
        subs.add(fn);
        /* no frames at all (camera froze, tracker died) must still end the check: a timer, not only the frame callback */
        const to = setTimeout(() => { if (subs.has(fn)) { subs.delete(fn); done({ res: 'pass', still: 0, why: 'no frames' }); } }, maxMs + 500);
        if (signal) signal.addEventListener('abort', () => { clearTimeout(to); subs.delete(fn); done({ res: 'stopped', still: 0 }); }, { once: true });
      });
    },
  };
}
