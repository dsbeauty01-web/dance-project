// shared/live-steady.js — 2026-12-13 NO FLICKER ON A WEAK NETWORK (Refael: a real girl tried Nova in a cafe and "her picture FLICKERED").
// Watches her LIVE picture (a <video> fed by LiveKit): new pictures a second (requestVideoFrameCallback) and freezes (no new picture
// for FREEZE_MS). On bad video the page crossfades to her LOCAL clip of the same room (her voice keeps playing - it is a separate
// track); it returns to the live picture only after the live picture has been steady for BACK_MS. Every switch is logged.
// The page owns the look: onSwitch('fallback' | 'live', why) sets its own classes (a 300 ms crossfade in its CSS).
// Numbers [CLI-FILL]: bad = under BAD_FPS (10) new pictures in the last second, or none for FREEZE_MS (450 ms) (her stream is 25 a second; the
// pages' own "flowing" bar is 10 a second - beta/freeze4.html REVEAL.fps; a held frame longer than ~0.3 s reads as frozen);
// steady = >= OK_FPS (14: the pod's own Chrome shows a healthy stream at 15-22, beta/freeze4.html WARM_FAIR) for BACK_MS = 3 s (Refael's brief: "return once it is steady for 3 s"). QUESTION for a real cafe.
export const STEADY = { badFps: 10, freezeMs: 450, okFps: 14, backMs: 3000, everyMs: 100, graceMs: 1500 };
/* SCRIPT16 (?script=16, Refael's pod play 2026-12-16): 7 fallbacks in 90 s, each one a short dip to 9 fps - every switch put her
   canned clip up (no lips) for 3+ s. In this build a dip must LAST: under 7 pictures a second over 2 s, or none for 1 s; she comes
   back after 1.5 s steady at 12. [CLI-FILL] all numbers. */
const S16 = typeof location !== 'undefined' && new URLSearchParams(location.search).get('script') === '16';
if (S16) Object.assign(STEADY, { badFps: 2, freezeMs: 3000, okFps: 10, backMs: 1500, fpsWin: 2000 });
/* SCRIPT16 v3 (Refael's play 2026-12-17 00:42: "she flickers, changes model"): her feed dips to 2-16 fps WHILE SHE TALKS and every dip
   swapped her for the backup clip = a visible model change. A stuttering live picture just holds its last real frame (a video
   element does that by itself); the backup clip now comes only for a real loss: under 2 pictures/s for 2 s, or none for 3 s. */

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
    const f = fps(P.fpsWin || 1000), g = gap();
    if (mode === 'live') { if (g > P.freezeMs) set('fallback', 'frozen ' + Math.round(Math.min(g, 99999)) + ' ms'); else if (f < P.badFps) set('fallback', 'low ' + f + ' fps'); return; }
    if (f >= P.okFps && g <= P.freezeMs) { okSince ||= performance.now(); if (performance.now() - okSince >= P.backMs) { okSince = 0; set('live', 'steady ' + P.backMs / 1000 + ' s at ' + f + ' fps'); } }
    else okSince = 0;
  }, P.everyMs);
  return { get mode() { return mode; }, fps, gap, get switches() { return switches; }, get lastWhy() { return lastWhy; }, rearm(ms = P.graceMs) { grace = performance.now() + ms; }, stop() { clearInterval(iv); } };
}
