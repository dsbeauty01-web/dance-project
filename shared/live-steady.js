// shared/live-steady.js — 2026-12-13 NO FLICKER ON A WEAK NETWORK (Refael: a real girl tried Nova in a cafe and "her picture FLICKERED").
// Watches her LIVE picture (a <video> fed by LiveKit): new pictures a second (requestVideoFrameCallback) and freezes (no new picture
// for FREEZE_MS). On bad video the page crossfades to her LOCAL clip of the same room (her voice keeps playing - it is a separate
// track); it returns to the live picture only after the live picture has been steady for BACK_MS. Every switch is logged.
// The page owns the look: onSwitch('fallback' | 'live', why) sets its own classes (a 300 ms crossfade in its CSS).
// Numbers [CLI-FILL]: bad = under BAD_FPS (10) new pictures in the last second, or none for FREEZE_MS (450 ms) (her stream is 25 a second; the
// pages' own "flowing" bar is 10 a second - beta/freeze4.html REVEAL.fps; a held frame longer than ~0.3 s reads as frozen);
// steady = >= OK_FPS (14: the pod's own Chrome shows a healthy stream at 15-22, beta/freeze4.html WARM_FAIR) for BACK_MS = 3 s (Refael's brief: "return once it is steady for 3 s"). QUESTION for a real cafe.
export const STEADY = { badFps: 10, freezeMs: 450, okFps: 14, backMs: 3000, everyMs: 100, graceMs: 1500 };
/* 2026-12-14 ANTI-FLIP (Refael's live session 074537: her live picture ran 8-23 fps on cafe wifi and the page flipped live <->
   backup 11 times in 80 s - every flip a jump). STEADY_CALM: a choppy-but-moving picture stays (fallback only after a real
   1.2 s freeze or < 6 fps), coming back needs 5 s steady, and after maxSwitches flips she STAYS on the backup for the rest
   of the phase (logged). Pages opt in. */
export const STEADY_CALM = { badFps: 6, freezeMs: 1200, okFps: 12, backMs: 5000, everyMs: 100, graceMs: 2500, maxSwitches: 4 };

export function createSteady({ video, log = () => {}, onSwitch = () => {}, active = () => true, P = STEADY } = {}) {
  const times = []; let mode = 'live', okSince = 0, since = performance.now(), switches = 0, lastWhy = '', grace = performance.now() + P.graceMs;
  if (video && video.requestVideoFrameCallback) { const cb = () => { times.push(performance.now()); if (times.length > 300) times.splice(0, 150); video.requestVideoFrameCallback(cb); }; video.requestVideoFrameCallback(cb); }
  else { let last = -1; setInterval(() => { if (video && video.currentTime !== last){ last = video.currentTime; times.push(performance.now()); if (times.length > 300) times.splice(0, 150); } }, 20); }
  const fps = (ms = 1000) => { const now = performance.now(); let n = 0; for (let i = times.length - 1; i >= 0 && now - times[i] <= ms; i--) n++; return Math.round(n * 1000 / ms); };
  const gap = () => times.length ? performance.now() - times[times.length - 1] : Infinity;
  function set(m, why) {
    if (m === mode) return; const held = Math.round(performance.now() - since); mode = m; since = performance.now(); switches++; lastWhy = why;
    log('steady', JSON.stringify({ to: m, why, fps: fps(), gapMs: Math.round(Math.min(gap(), 99999)), heldMs: held, n: switches }));
    onSwitch(m, why);
  }
  const iv = setInterval(() => {
    if (!active()) { okSince = 0; if (mode !== 'live') set('live', 'not a live-picture phase'); grace = performance.now() + P.graceMs; return; }
    if (performance.now() < grace) return;                                  // a phase just started: the live track may restart
    const f = fps(), g = gap();
    if (mode === 'live') { if (g > P.freezeMs) set('fallback', 'frozen ' + Math.round(Math.min(g, 99999)) + ' ms'); else if (f < P.badFps) set('fallback', 'low ' + f + ' fps'); return; }
    if (P.maxSwitches && switches >= P.maxSwitches) return;                   // ANTI-FLIP: too many flips - stay on the backup
    if (f >= P.okFps && g <= P.freezeMs) { okSince ||= performance.now(); if (performance.now() - okSince >= P.backMs) { okSince = 0; set('live', 'steady ' + P.backMs / 1000 + ' s at ' + f + ' fps'); } }
    else okSince = 0;
  }, P.everyMs);
  return { get mode() { return mode; }, fps, gap, get switches() { return switches; }, get lastWhy() { return lastWhy; }, rearm(ms = P.graceMs) { grace = performance.now() + ms; }, stop() { clearInterval(iv); } };
}
