/* beta/lib/low-beat.js — the LEVEL-DROP beat of Nova Energy Dance v4 (beta/energy4.html). Modelled on beta/lib/shoulder-beat.js
   (the Freeze v4 intro's shoulder light): pure (no DOM), the page feeds it the camera frames, it says when the child really went
   low and when the ladder speaks. Node tests: test/low_beat_test.mjs.

   WHAT IT IS (plan /home/claude/work/NOVA-ENERGY-DANCE-v4-PLAN.md screen 4, approved by Refael 2026-12-07):
   a GOLD BAR across the child's camera, a little below the head. The child's NOSE stays under the bar for HOLD_MS = a real drop
   (the page: flash + pop + chime, then her live cheer with the name). Nothing seen: "Lower, lower!" once at 8 s, "Woo! Let's
   dance!" at 16 s - the pass, which claims nothing (truth gate; never stuck, never negative).

   THE BAR (every number cited or [CLI-FILL]):
   · bar = the STANDING nose height minus K_TORSO x the standing torso (shoulder centre -> hip centre), both measured on the
     body check's own frames (the medians), in width units (y x H/W, the same units as beta/lib/energy2-game.js).
     K_TORSO 0.25 [CLI-FILL - the brief's number; it equals energy2-game.js MV.lowShrink 0.25, the torso shrink of a real GO LOW].
   · no hips seen (energy2 close mode): torso = MV.torsoPerSw 1.6 x the shoulder width (energy2-game.js, measured).
   · the bar never leaves the picture: at most BAR_MAX_Y 0.94 of its height [CLI-FILL: it must be drawable and reachable].
   · HOLD_MS 200 (brief "0.2 s"); the nose must be seen (confidence >= BC.min 0.30, energy2-game.js / kp.js Law 7) on every frame
     of the hold - a lost nose restarts it (a child who leaves the picture did not "go under").
   · LOWER_MS 8000 / PASS_MS 16000 (brief), counted from start() = when her invitation has played out (as Freeze v4's LIGHT
     ladder counts from her invitation played out). */

export const LOW = { kTorso: 0.25, torsoPerSw: 1.6, barMaxY: 0.94, holdMs: 200, lowerMs: 8000, passMs: 16000, minConf: 0.30 };

const median = a => { const s = a.filter(Number.isFinite).sort((x, y) => x - y); return s.length ? s[s.length >> 1] : null; };
const pt = (f, n, c = LOW.minConf) => f && f[n] && f[n][2] >= c ? f[n] : null;

/* standing(frames, A): the body check's frames (beta/lib/kp.js frame format: f[name] = [x, y, conf], normalised) and
   A = camera height / width. -> { noseY, torso, barY (normalised picture y, down = larger), from: 'hips' | 'shoulders' } or null */
export function standingBar(frames, A = 0.75, P = LOW){
  const nose = [], tor = [], sw = [];
  for (const f of frames || []){
    const n = pt(f, 'nose'), ls = pt(f, 'lShoulder'), rs = pt(f, 'rShoulder'), lh = pt(f, 'lHip'), rh = pt(f, 'rHip');
    if (n) nose.push(n[1] * A);
    if (ls && rs){ sw.push(Math.hypot(ls[0] - rs[0], (ls[1] - rs[1]) * A));
      if (lh && rh) tor.push(((lh[1] + rh[1]) - (ls[1] + rs[1])) / 2 * A); }
  }
  const noseU = median(nose); if (noseU == null) return null;
  let torso = tor.length >= 3 ? median(tor) : null, from = 'hips';
  if (!(torso > 0)){ const s = median(sw); if (!(s > 0)) return null; torso = P.torsoPerSw * s; from = 'shoulders'; }
  const barU = Math.min(P.barMaxY * A, noseU + P.kTorso * torso);
  return { noseY: +(noseU / A).toFixed(4), torso: +(torso / A).toFixed(4), barY: +(barU / A).toFixed(4), from, n: nose.length };
}

/* createLowBeat({ bar }) - bar = standingBar(...). start(tMs) · feed(frame, tMs) -> null | 'win' · tick(tMs) -> null | 'lower' |
   'pass' · progress() 0..1 = how far the nose has come from standing to the bar (the bar's glow) · state() for the log */
export function createLowBeat({ bar, P = LOW } = {}){
  let t0 = null, under = null, done = null, lowered = false, last = 0, best = 0;
  return {
    bar,
    start(tMs){ t0 = tMs; under = null; done = null; lowered = false; last = 0; best = 0; },
    get done(){ return done; },
    progress(){ return last; },
    state(){ return { barY: bar?.barY ?? null, best: +best.toFixed(2), done, lowered }; },
    feed(f, tMs){
      if (t0 === null || done || !bar) return null;
      const n = pt(f, 'nose');
      if (!n){ under = null; return null; }
      const span = Math.max(1e-3, bar.barY - bar.noseY);
      last = Math.max(0, Math.min(1, (n[1] - bar.noseY) / span)); best = Math.max(best, last);
      if (n[1] >= bar.barY){ if (under === null) under = tMs; if (tMs - under >= P.holdMs){ done = 'win'; return 'win'; } }
      else under = null;
      return null;
    },
    tick(tMs){
      if (t0 === null || done) return null;
      const age = tMs - t0;
      if (age >= P.passMs){ done = 'pass'; return 'pass'; }
      if (!lowered && age >= P.lowerMs){ lowered = true; return 'lower'; }
      return null;
    },
  };
}
