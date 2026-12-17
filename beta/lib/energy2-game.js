/* beta/lib/energy2-game.js — NOVA ENERGY DANCE 2 (the rebuild), pure logic, no DOM. The page (beta/energy2.html), the
   offline test (test/energy2_test.mjs) and the headless proof (test/proof/energy2.mjs) run THIS code.
   Plan: docs/NOVA-ENERGY-DANCE-REBUILD-PLAN-2026-12-06.md (section 10 "Review -> changes" overrides 2-8).
   Build notes, every measured number: docs/NOVA-ENERGY-DANCE-2-2026-12-06.md.

   Kept from the first build (plan 4 "kept: the meter maths, calibration, the 3 detectors"): beta/lib/energy-game.js -
   bodyOf, createDetectors (SWING / GO LOW / SKY), createEnergy (joint speed per shoulder width per second), createMeter.
   New here: the BODY CHECK gate, CLOSE MODE, the fixed full effort, stars from the share of the song at gold+, the
   move-card schedule from Nova's own pose track, the reaction bank director.

   NOTHING HERE CAN SAY NO: no miss, no fail, no score that drops; the meter never goes below 0; the fewest stars is 1. */
import { bodyOf, createDetectors, createEnergy, createMeter, quantile, SONG, T as ET } from './energy-game.js';
export { SONG };

const median = a => { if (!a.length) return null; const s = [...a].sort((x, y) => x - y), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };

/* ── BODY CHECK (plan 2 row 1 + 10 #1) ──────────────────────────────────────────────────────────────────────────────
   pass = head + both shoulders + both hips + both KNEES seen for passHoldS (ankles = a bonus, never required).
   "Seen" = confidence >= the kp.js gate (0.30; ankles 0.45) AND inside the picture: MoveNet puts hips it cannot see on the
   bottom edge with confidence 0.32-0.46 (measured: test/clips/doc-too-close hips y 0.98 c 0.46; cafe-close - built from
   Refael's café screenshot 2026-12-06 - hips y 1.05-1.07 c 0.32-0.40). [CLI-FILL] edge 0.97 / 0.01..0.99.
   Body sense: hips below the shoulders by >= 0.5 sw, knees below the hips by >= 0.3 sw [CLI-FILL: a standing child's
   torso is 1.5-2.1 sw (energy-game.js lowMaxRatio note), thigh ~1 sw; half of that still catches a squat].
   tooFar: shoulder width < 0.035 of the picture HEIGHT [CLI-FILL, QUESTION: test/clips/doc-too-far = 0.047 and it still
   tracks; edge/dance-hype.too-far 0.056]. After closeAfterS without a pass but with head+shoulders seen -> CLOSE MODE
   (plan 10 #1: arms-only scoring). */
export const BC = { passHoldS: 1.5, gapS: 0.3, closeAfterS: 15, edgeY: 0.97, edgeX: 0.01, hipBelowSw: 0.5, kneeBelowSw: 0.3, tooFarSw: 0.035, min: 0.30, ankle: 0.45 };

export function partsSeen(f, aspect, P = BC){
  const ok = n => { const p = f && f[n]; if (!p) return null; const g = n.endsWith('Ankle') ? P.ankle : P.min;
    return p[2] >= g && p[1] >= 0 && p[1] <= P.edgeY && p[0] >= P.edgeX && p[0] <= 1 - P.edgeX ? [p[0], p[1] * aspect] : null; };
  const J = {}; for (const n of ['nose', 'lEye', 'rEye', 'lShoulder', 'rShoulder', 'lHip', 'rHip', 'lKnee', 'rKnee', 'lAnkle', 'rAnkle']) J[n] = ok(n);
  const head = !!(J.nose || (J.lEye && J.rEye)), shoulders = !!(J.lShoulder && J.rShoulder);
  const sw = shoulders ? Math.hypot(J.lShoulder[0] - J.rShoulder[0], J.lShoulder[1] - J.rShoulder[1]) : null;
  const sy = shoulders ? (J.lShoulder[1] + J.rShoulder[1]) / 2 : null;
  const hipsRaw = !!(J.lHip && J.rHip), hy = hipsRaw ? (J.lHip[1] + J.rHip[1]) / 2 : null;
  const hips = hipsRaw && shoulders && sw > 0 && (hy - sy) >= P.hipBelowSw * sw;
  const kneesRaw = !!(J.lKnee && J.rKnee), ky = kneesRaw ? (J.lKnee[1] + J.rKnee[1]) / 2 : null;
  const knees = kneesRaw && hips && (ky - hy) >= P.kneeBelowSw * sw;
  const ankles = !!(J.lAnkle && J.rAnkle) && knees;
  const swH = sw != null ? sw / aspect : null;                       // shoulder width as a share of the picture height
  return { head, shoulders, hips, knees, ankles, swH, upper: head && shoulders, full: head && shoulders && hips && knees, tooFar: swH != null && swH < P.tooFarSw };
}

/* createBodyCheck(): feed(frame, t, aspect) -> { hint, holdP, pass, closeMode, seen } every frame.
   hint (what she asks for; the picture + her baked voice show it): 'none' (nobody) | 'back' (step back: upper body only)
   | 'closer' (too far) | 'hold' (all seen, keep still) | 'ok'. Energy while holding = the child's CALM (plan 10 #4). */
export function createBodyCheck(opt = {}){
  const P = { ...BC, ...opt };
  const S = { t0: null, okSince: null, lastOk: null, pass: false, closeMode: false, passAt: null, upperSeenS: 0, lastT: null, anklesSeen: false, frames: 0, hints: {} };
  return { S,
    feed(f, t, A){
      if (S.t0 == null) S.t0 = t; const dt = S.lastT == null ? 0 : Math.min(0.5, t - S.lastT); S.lastT = t; S.frames++;
      const s = partsSeen(f, A, P);
      if (s.upper) S.upperSeenS += dt;
      let hint;
      if (s.full && !s.tooFar){
        if (S.okSince == null || (S.lastOk != null && t - S.lastOk > P.gapS)) S.okSince = t;
        S.lastOk = t; if (s.ankles) S.anklesSeen = true;
        hint = 'hold';
        if (!S.pass && t - S.okSince >= P.passHoldS){ S.pass = true; S.passAt = t; }
      } else {
        if (S.lastOk != null && t - S.lastOk > P.gapS) S.okSince = null;
        hint = s.full && s.tooFar ? 'closer' : s.upper || s.shoulders ? 'back' : 'none';
      }
      if (S.pass) hint = 'ok';
      if (!S.pass && !S.closeMode && t - S.t0 >= P.closeAfterS && S.upperSeenS >= 1.0){ S.closeMode = true; S.passAt = t; hint = 'close'; }
      S.hints[hint] = (S.hints[hint] || 0) + 1;
      const holdP = S.pass ? 1 : S.okSince != null ? Math.min(1, (t - S.okSince) / P.passHoldS) : 0;
      return { hint, holdP, pass: S.pass, closeMode: S.closeMode, done: S.pass || S.closeMode, seen: s, waitedS: t - S.t0 };
    } };
}

/* ── SCORING (plan 10 #4) ───────────────────────────────────────────────────────────────────────────────────────────
   full effort = a FIXED amount of movement per shoulder width, the same for every child, raised only if a child goes
   past it; calm = the child's own energy while the body check held still.
   FULL 2.0 sw/s = energy-game.js T.fullDefault (the median of the clip test: dance-hype p50 2.31, the test girl 1.58 -
   docs/NOVA-ENERGY-DANCE-2026-12-05.md "Energy"). Raised to the child's p90 of the song so far, once 20 s of song were
   seen [CLI-FILL 20 s / p90]. calm is clamped 0.1-0.8 sw/s [CLI-FILL: frozen-body 0.01 is jitter-free; standing sway
   0.46; above 0.8 the child was not standing still] and full >= calm + 0.8 (energy-game.js minSpan). */
export const SC = { full: 2.0, raiseAfterS: 20, raiseQ: 0.9, calmMin: 0.1, calmMax: 0.8, calmDefault: 0.25,
  /* stars (plan 4 + 10): share of the meter's song time at gold+ (level >= 0.5 = tier 2): 1 star at 20 %, 2 at 40 %, 3 at
     60 % - QUESTION (plan: "tune on recordings"; the numbers on the recordings that exist are in the build doc), + 1 star
     for 2+ FIREs, max 3; the fewest is 1 (nobody can lose). */
  starAt: [0.20, 0.40, 0.60], goldLevel: 0.5, fireBonusN: 2,
  lostS: 2.0,     // plan 4: body lost > 2 s in the song -> the meter pauses + a small "Step back!" hint, no score lost
  /* STARS v2 (fix 4, 2026-12-06: "real dancing reaches 3 too easily" - the gold share above was 0.85-0.97 for MEDIUM and
     full dancing alike, so it could not tell them apart). Now: EFFORT = the song-average of how far the child's energy
     is between "standing" (effFloor) and full effort (effFull, FIXED - not raised to the child's p90), 0..1 per second,
     summed over the meter part of the song (22-144 s) / its length. Stars: 1 always (nobody can lose); 2 at effort >=
     star2; 3 at effort >= star3 AND at least one FIRE (her 3-star line says "You were on FIRE!" - truth-gate).
     Measured on the clips (test/energy2_test.mjs section 3, build doc "Stars v2"): frozen 0.00, standing sway 0.04, light
     dance (freezegame/dance-sub) 0.11, medium (dance-active) 0.35, Nova's arm routine 0.35, NOVA'S OWN DANCE 0.64, the test
     girl 0.77, energetic (dance-hype) 0.87. [CLI-FILL] effFloor 0.45 sw/s = the standing-sway median (still-sway and
     repo-idle-sway p50 0.45); effFull 2.0 = SC.full; star2 0.07 (between sway 0.04 and light 0.11), star3 0.5 (between
     medium 0.35 and Nova 0.64). QUESTION: no real child recording yet - re-check on the first one. */
  effFloor: 0.45, effFull: 2.0, star2: 0.07, star3: 0.5, starOneS: 20 };   // [CLI-FILL] star 1 fills over the first 20 s of the meter part

export function createScore(opt = {}){
  const P = { ...SC, ...(opt.closeMode ? { full: CLOSE.full, effFloor: CLOSE.effFloor, effFull: CLOSE.effFull } : {}), ...opt };
  const M = createMeter({ fullDefault: P.full, calmDefault: P.calmDefault });
  const S = { calm: P.calmDefault, full: P.full, raised: false, energies: [], songS: 0, goldS: 0, effortS: 0, fires: 0, lastSeen: null, paused: false, pausedS: 0, level: 0, tier: 0 };
  return { S, meter: M,
    setCalm(samples){ const m = samples.length >= 3 ? median(samples) : null; S.calm = m == null ? P.calmDefault : Math.max(P.calmMin, Math.min(P.calmMax, m));
      M.calm = S.calm; M.full = Math.max(S.full, S.calm + ET.minSpan); return { calm: +S.calm.toFixed(3), n: samples.length, fromDefault: m == null }; },
    /* tick(energy|null, seen, dt, songT): energy null = no body this frame */
    tick(e, seen, dt, songT){
      if (seen) S.lastSeen = songT;
      S.paused = S.lastSeen == null || songT - S.lastSeen > P.lostS;
      S.songS += dt;
      if (S.paused){ S.pausedS += dt; return { level: M.level, tier: M.tier, fire: false, tierUp: 0, paused: true }; }
      if (e != null){ S.energies.push(e); if (S.energies.length > 6000) S.energies.shift();
        if (S.songS >= P.raiseAfterS && S.energies.length >= 30){ const q = quantile(S.energies, P.raiseQ); if (q > S.full){ S.full = q; S.raised = true; M.full = Math.max(S.full, S.calm + ET.minSpan); } } }
      const r = M.tick(e ?? M.calm, dt, songT);
      if (r.fire) S.fires++;
      if (e != null) S.effortS += Math.max(0, Math.min(1, (e - P.effFloor) / (P.effFull - P.effFloor))) * dt;
      if (M.level >= P.goldLevel || r.fire) S.goldS += dt;
      S.level = M.level; S.tier = M.tier;
      return { ...r, paused: false };
    },
    share(){ const span = SONG.meterTo - SONG.meterFrom; return S.goldS / span; },
    /* effortBy 'seen' (Energy Dance OWN only, review 2026-12-06 fix 3): the effort is averaged over the time the child was SEEN
       in the meter part (song time less the paused time), never the whole song - stepping out of the picture never lowers the
       stars. Floor minSeenS so a few seconds of hard dancing cannot be 3 stars [CLI-FILL 30 s, Refael OK 2026-12-06].
       Default 'song' = Energy Dance 2 unchanged. */
    seenS(){ return Math.max(0, S.songS - S.pausedS); },
    effort(){ return P.effortBy === 'seen' ? S.effortS / Math.max(P.minSeenS ?? 30, this.seenS()) : S.effortS / (SONG.meterTo - SONG.meterFrom); },
    /* the 3 stars filling during the song, never going down: star 1 = dancing the song (fills over the first starOneS of
       the meter part, or sooner by effort - the fewest is 1), star 2 = effort 0 -> star2, star 3 = star2 -> star3 (it pops
       only with a FIRE) */
    starFill(){ const e = this.effort(), one = Math.min(1, Math.max(S.songS / P.starOneS, e / (P.star2 / 2)));
      const two = one < 1 ? 0 : Math.min(1, e / P.star2), three = two < 1 ? 0 : Math.max(0, Math.min(1, (e - P.star2) / (P.star3 - P.star2)));
      return [one, two, S.fires ? three : Math.min(three, 0.95)]; },   // in order: a star fills only after the one before it (Run A: star 2 popped before star 1)
    stars(){ return starsFor(this.effort(), S.fires, P); },
  };
}
export function starsFor(effort, fires, P = SC){ return 1 + (effort >= P.star2 ? 1 : 0) + (effort >= P.star3 && fires >= 1 ? 1 : 0); }

/* ── CLOSE MODE detectors (plan 10 #1: "arms-only scoring: SWING by shoulders, SKY, LOW = shoulder drop") ────────────
   SWING and SKY are energy-game.js's own detectors (bodyOf falls back to the shoulder centre when no hips are seen).
   LOW in close mode = the shoulder centre drops >= closeLowSw shoulder widths below where it was in the body check, held
   lowHoldS. [CLI-FILL] 0.5 sw: a seated adult leaning forward to the table drops his shoulders ~0.5-0.8 sw; breathing and
   talking move them < 0.1 sw (cafe-close: shoulder centre p5-p95 range measured in the build doc). */
export const CLOSE = { lowSw: 0.5, lowHoldS: 0.4 };
/* Energy Dance OWN review 2026-12-06 fix 9: on a slow device (< 10 fps tracked) a 0.4 s hold is only 2-3 frames and one missed
   frame loses the GO LOW - the hold relaxes to 0.3 s there (Refael's review numbers). */
export const FPS_RELAX = { belowFps: 10, lowHoldS: 0.3 };   /* 2026-12-06 fix 3: hold 0.15 -> 0.4 s like the full-body GO LOW (MV.lowHoldS) */

/* ── THE MOVES, Energy Dance 2 (fixes 2, 3, 5 of the 2026-12-06 review; numbers measured in the build doc "Moves v2") ─────
   SWING = energy-game.js unchanged. SKY, GO LOW and JUMP are new here (energy-game.js keeps the first build's rules for
   beta/energy.html). Every length is in U = the child's STANDING TORSO (shoulder centre to hip centre, picture units, the
   rolling p75 of the last 8 s or the body check's median) - unlike the shoulder width it does not shrink when the child
   turns sideways (the test girl's shoulder width swings 0.05-0.10 of the picture as she turns; her torso 0.12-0.14).
   In close mode (no hips) U = torsoPerSw x the facing shoulder width [CLI-FILL 1.6: energy-game.js lowMaxRatio note -
   a standing torso is 1.5-2.1 sw].
   SKY (fix 2): ONE wrist >= skyAboveU above the nose, held skyHoldS; both wrists over the nose = 'both' (bigger sparkle).
     [CLI-FILL 0.45 U] measured: a raised hand peaks 0.51-0.84 U (Nova 83-111 s, the girl 83 / 96 s, pose-armsup 0.57,
     own-left-up 0.73); an arm swinging past the face crosses 0.30-0.45 U for <= 0.2 s; the bear freeze (hands at the
     head) 0.35-0.43 - not a SKY. skyHoldS 0.3 = energy-game.js T.skyHoldS.
   GO LOW (fix 3): torso shrink >= lowShrink AND (both hands within lowHandsU of the knees OR the legs bend: hip-to-ankle
     height shrinks >= lowLegShrink, or hip-to-knee >= lowThighShrink when no ankles are seen), held lowHoldS (the brief:
     ">= 0.4 s"); gaps <= lowGapS do not reset the hold (MoveNet drops a wrist for a frame). [CLI-FILL 0.25 / 0.5 / 0.2 /
     0.35] measured on girl15 (the test girl at 15 fps) and nova15: in her low window (34.5-41 s) the torso is 0.07-0.10 vs
     standing 0.12-0.14 (-25..-45 %), hands at the knees 0.27-0.48 U; her ordinary bends (13 s, 132-136 s) shrink the torso
     30-37 % with the hands 1.1-1.3 U from the knees and straight legs; the frog squat (repo-freezefrog): torso -31 %, legs
     -45 %, hands 0.45 U.
   JUMP (fix 5): the hips rise >= jumpRiseU above the standing hip line within jumpUpS, the knees rise with them
     (>= jumpKneeK of the hip rise - standing up from a squat lifts the hips, not the knees), both ankles leave their floor
     line by >= jumpAnkleU when seen, and the hips are back within jumpBackU of the line inside jumpBackS -> fires on
     landing. [CLI-FILL] rise 0.3 U = the brief, back within 0.5 s (the brief: ~0.6; measured hops are back in 0.13-0.25 s); up 0.35 s, knees 0.6, ankles 0.15 U (real hops lift the feet 0.3 U: dance-hype 5.0 s, the star jump; the test girl's knee bounce at 47-49 s moves them 0.1 U), back 0.12 U. The
     standing line = the median of the hips 0.7-3.0 s ago (the jump itself is not in it). */
export const MV = { torsoWinS: 8, torsoQ: 0.75, torsoPerSw: 1.6,
  skyAboveU: 0.45, skyHoldS: 0.3,
  lowShrink: 0.25, lowHandsU: 0.5, lowLegShrink: 0.2, lowThighShrink: 0.35, lowHoldS: 0.4, lowGapS: 0.2,
  jumpRiseU: 0.3, jumpUpS: 0.35, jumpKneeK: 0.6, jumpAnkleU: 0.15, jumpBackU: 0.12, jumpBackS: 0.5, lineFromS: 3.0, lineToS: 0.7 };

export function createDetectors2(opt = {}){
  const P = { ...MV, ...opt }, base = createDetectors(opt);
  const G = (f, n) => f && f[n] && f[n][2] >= (n.endsWith('Ankle') ? BC.ankle : BC.min) ? f[n] : null;
  const S = { tor: [], leg: [], thigh: [], sw: [], hist: [], standing: null, legStanding: null, thighStanding: null,
    skySince: null, skyArmed: true, lowSince: null, lowLast: null, lowArmed: true, jump: null, U: null };
  const q = (arr, t, qq) => { while (arr.length && arr[0][0] < t - P.torsoWinS) arr.shift(); return arr.length >= 3 ? quantile(arr.map(x => x[1]), qq) : null; };
  const D = { S, P, base, progress: base.progress,
    /* the body check's frames (the child standing): the standing torso / legs, so GO LOW and JUMP work from the song's first second */
    setStanding(frames, A){ const tl = [], lg = [], th = [];
      for (const f of frames){ const m = meas(f, A); if (m && m.torso) tl.push(m.torso); if (m && m.leg) lg.push(m.leg); if (m && m.thigh) th.push(m.thigh); }
      if (tl.length >= 3) S.standing = median(tl); if (lg.length >= 3) S.legStanding = median(lg); if (th.length >= 3) S.thighStanding = median(th); },
    feed(f, t, A){
      const out = base.feed(f, t, A).filter(e => e.move === 'swing');
      const m = f ? meas(f, A) : null;
      if (!m){ S.skySince = null; if (S.lowLast != null && t - S.lowLast > P.lowGapS){ S.lowSince = null; S.lowArmed = true; } return out; }
      if (m.torso) S.tor.push([t, m.torso]); if (m.leg) S.leg.push([t, m.leg]); if (m.thigh) S.thigh.push([t, m.thigh]); S.sw.push([t, m.sw]);
      const U = (S.standing && q(S.tor, t, P.torsoQ) ? Math.max(S.standing, q(S.tor, t, P.torsoQ)) : S.standing || q(S.tor, t, P.torsoQ)) || P.torsoPerSw * (q(S.sw, t, 0.9) || m.sw);
      S.U = U;
      /* SKY: one hand clearly above the head */
      const upL = m.nose && m.lw ? (m.nose[1] - m.lw[1]) / U : -9, upR = m.nose && m.rw ? (m.nose[1] - m.rw[1]) / U : -9, up = Math.max(upL, upR);
      D.progress.sky = Math.max(0, Math.min(1, (up + 1) / (P.skyAboveU + 1)));
      if (up > 0){ if (S.upFrom == null) S.upFrom = t; } else S.upFrom = null;      // the hand passed the nose: the move's onset (cards)
      if (up >= P.skyAboveU){ if (S.skySince == null) S.skySince = t;
        if (S.skyArmed && t - S.skySince >= P.skyHoldS){ S.skyArmed = false; out.push({ move: 'sky', t, above: +up.toFixed(2), both: Math.min(upL, upR) > 0, hand: upL >= upR ? 'l' : 'r', from: S.upFrom }); } }
      else { S.skySince = null; S.skyArmed = true; }
      /* GO LOW: torso shrink + (hands at the knees or bent legs), held */
      const stT = Math.max(S.standing || 0, q(S.tor, t, P.torsoQ) || 0) || null;
      const shrink = stT && m.torso ? 1 - m.torso / stT : null;
      const hands = m.wk != null ? m.wk / U : null;
      const legSt = Math.max(S.legStanding || 0, q(S.leg, t, P.torsoQ) || 0) || null, thSt = Math.max(S.thighStanding || 0, q(S.thigh, t, P.torsoQ) || 0) || null;
      const legBend = m.leg && legSt ? 1 - m.leg / legSt >= P.lowLegShrink : m.thigh && thSt ? 1 - m.thigh / thSt >= P.lowThighShrink : false;
      const low = shrink != null && shrink >= P.lowShrink && ((hands != null && hands <= P.lowHandsU) || legBend);
      D.progress.low = Math.max(0, Math.min(1, (shrink || 0) / P.lowShrink)) * (low ? 1 : 0.6);
      /* a gap = the time the low was NOT seen: from the last low frame to this frame, less one frame (at 5 fps one missed
         frame is a 0.2 s hole that the child did not stand up in) */
      const fdt = S.prevT != null ? Math.min(0.25, t - S.prevT) : 0; S.prevT = t;
      const gap = S.lowLast != null ? t - S.lowLast - fdt - 1e-6 : 1e9;
      if (low){ if (S.lowSince == null || gap > P.lowGapS) S.lowSince = t; S.lowLast = t;
        if (S.lowArmed && t - S.lowSince >= P.lowHoldS){ S.lowArmed = false; out.push({ move: 'low', t, shrink: +shrink.toFixed(2), hands: hands != null ? +hands.toFixed(2) : null, legBend }); } }
      else if (gap > P.lowGapS){ S.lowSince = null; S.lowArmed = true; }
      /* JUMP: hips (and knees, and feet when seen) up fast from the standing line, back down quickly */
      if (m.hy != null){ S.hist.push({ t, hy: m.hy, ky: m.ky, ay: m.ay }); while (S.hist.length && S.hist[0].t < t - P.lineFromS) S.hist.shift(); }
      const line = S.hist.filter(h => h.t <= t - P.lineToS);
      if (m.hy != null && line.length >= 5){
        const hb = median(line.map(h => h.hy)), kl = line.filter(h => h.ky != null), al = line.filter(h => h.ay != null);
        const kb = kl.length >= 5 ? median(kl.map(h => h.ky)) : null, ab = al.length >= 5 ? median(al.map(h => h.ay)) : null;
        const rise = (hb - m.hy) / U;
        if (!S.jump){
          const wasDown = S.hist.some(h => h.t >= t - P.jumpUpS && h.t < t && (hb - h.hy) / U <= 0.1);
          const knees = kb != null && m.ky != null ? (kb - m.ky) / U >= P.jumpKneeK * rise : false;
          const feet = ab != null && m.ay != null ? (ab - m.ay) / U >= P.jumpAnkleU : true;   // feet out of the picture: hips + knees decide
          if (rise >= P.jumpRiseU && wasDown && knees && feet) S.jump = { t0: t, peak: rise, hb };
        } else {
          S.jump.peak = Math.max(S.jump.peak, rise);
          if (t - S.jump.t0 > P.jumpBackS + 1e-6) S.jump = null;    // not back down in time: a step closer / standing up, not a jump
          else if ((S.jump.hb - m.hy) / U <= P.jumpBackU){ out.push({ move: 'jump', t, rise: +S.jump.peak.toFixed(2), airS: +(t - S.jump.t0).toFixed(2) }); S.jump = null; }
        } }
      return out;
    } };
  return D;
  function meas(f, A){
    const ls = G(f, 'lShoulder'), rs = G(f, 'rShoulder'); if (!ls || !rs) return null;
    const P2 = p => p ? [p[0], p[1] * A] : null, mid = (a, b) => a && b ? [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2] : null;
    const sc = mid(P2(ls), P2(rs)), hc = mid(P2(G(f, 'lHip')), P2(G(f, 'rHip'))), kc = mid(P2(G(f, 'lKnee')), P2(G(f, 'rKnee'))), ac = mid(P2(G(f, 'lAnkle')), P2(G(f, 'rAnkle')));
    const sw = Math.hypot(P2(ls)[0] - P2(rs)[0], P2(ls)[1] - P2(rs)[1]);
    const nose = P2(G(f, 'nose')) || mid(P2(G(f, 'lEye')), P2(G(f, 'rEye'))), lw = P2(G(f, 'lWrist')), rw = P2(G(f, 'rWrist')), lk = P2(G(f, 'lKnee')), rk = P2(G(f, 'rKnee'));
    const d = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
    return { sw, nose, lw, rw, torso: hc ? d(sc, hc) : null, hy: hc ? hc[1] : null, ky: kc ? kc[1] : null, ay: ac ? ac[1] : null,
      leg: hc && ac ? ac[1] - hc[1] : null, thigh: hc && kc ? kc[1] - hc[1] : null, wk: lw && rw && lk && rk ? Math.max(d(lw, lk), d(rw, rk)) : null };
  }
}

export function createMoves(closeMode, opt = {}){
  const D = createDetectors2(opt), P = { ...CLOSE, ...opt };
  const S = { scY: [], baseY: null, lowSince: null, armed: true };
  return { D, S, closeMode,
    /* the GO LOW hold, changed live (Energy Dance OWN fix 9: at < FPS_RELAX.belowFps the hold relaxes to FPS_RELAX.lowHoldS) */
    setLowHold(s){ D.P.lowHoldS = s; P.lowHoldS = s; },
    setBase(frames, A){ const ys = frames.map(f => bodyOf(f, A)).filter(Boolean).map(b => b.sc[1] / b.sw); if (ys.length >= 3) S.baseY = median(ys); if (!closeMode) D.setStanding(frames, A); },
    feed(f, t, A){
      const out = D.feed(f, t, A).filter(e => !(closeMode && (e.move === 'low' || e.move === 'jump')));   // in close mode GO LOW comes from the shoulders only; no legs = no jump
      if (closeMode){ const b = f ? bodyOf(f, A) : null;
        /* the shoulders' resting line follows the player (fix 7, 2026-12-06): the median of 1-8 s ago once 3 s are seen,
           else the body check's line - a player who settles lower in the chair (refael-slow-wave: 0.75 -> 1.65 sw at 1.5 s
           and stays) gave a "GO LOW" every time the hold re-armed (8 per song). A real dip (0.4-3 s) still fires. [CLI-FILL] */
        if (b){ S.scY.push([t, b.sc[1] / b.sw]); while (S.scY.length && S.scY[0][0] < t - 8) S.scY.shift(); }
        const old = S.scY.filter(x => x[0] <= t - 1);
        const baseY = old.length && old[old.length - 1][0] - old[0][0] >= 3 ? median(old.map(x => x[1])) : S.baseY;
        if (b && baseY != null){ const drop = b.sc[1] / b.sw - baseY;
          D.progress.low = Math.max(0, Math.min(1, drop / P.lowSw));
          if (drop >= P.lowSw){ if (S.lowSince == null) S.lowSince = t; if (S.armed && t - S.lowSince >= P.lowHoldS){ S.armed = false; out.push({ move: 'low', t, drop: +drop.toFixed(2), close: true }); } }
          else { S.lowSince = null; S.armed = true; } }
        else S.lowSince = null; }
      return out;
    } };
}

/* ── MOVE CARDS (plan 10 #2): "upcoming-move cards slide in 2 beats before Nova does the move in the video (from her pose
   track: SWING ~0:28, LOW ~0:35, SKY ~1:43 and every later repeat found on the track), with a bright NOW flash".
   Onsets from the detectors run over media/nova-dance-ref.json: swing = its first counted turning point (t - inS), low =
   t - lowHoldS, sky = t - skyHoldS. Snapped to the song's beat grid (99.4 BPM, first beat 0.51 s - docs/NOVA-DANCE-ALONG-
   2026-12-05.md "Beat grid"). Cue density (skill game-cues-lights law 2): [CLI-FILL] the same move again only after
   sameGapS = 8 s, any two cards >= 3 s apart, cards only inside the meter part of the song (22-144 s). */
export const CUE = { bpm: 99.4, beat0: 0.51, leadBeats: 2, sameGapS: 8, anyGapS: 3 };
export const beatS = 60 / CUE.bpm;
const PICT_MOVES = ['swing', 'low', 'sky'];
export const snapBeat = t => CUE.beat0 + Math.round((t - CUE.beat0) / beatS) * beatS;
export function novaOnsets(ref){
  const D = createDetectors2(), A = ref.h / ref.w, out = [];   /* the SAME detectors the child is judged with (fixes 2/3/5) */
  ref.frames.forEach((f, i) => { for (const e of D.feed(f, i / ref.fps, A)){
    const on = e.move === 'swing' ? e.t - e.inS : e.move === 'low' ? e.t - MV.lowHoldS : e.move === 'jump' ? e.t - e.airS : (e.from ?? e.t - MV.skyHoldS);
    out.push({ move: e.move, on: +on.toFixed(2), fire: +e.t.toFixed(2) }); } });
  return out.sort((a, b) => a.on - b.on);
}
export function cueSchedule(ref, opt = {}){
  const P = { ...CUE, ...opt }, cards = [], lastBy = {};
  for (const o of novaOnsets(ref)){
    if (!PICT_MOVES.includes(o.move)) continue;                 // a card needs its picture: SWING / GO LOW / SKY
    const at = +snapBeat(o.on).toFixed(2);
    if (at < SONG.meterFrom || at > SONG.meterTo) continue;
    if (lastBy[o.move] != null && at - lastBy[o.move] < P.sameGapS) continue;
    if (cards.length && at - cards[cards.length - 1].at < P.anyGapS) continue;
    lastBy[o.move] = at; cards.push({ move: o.move, at, showAt: +(at - P.leadBeats * beatS).toFixed(2) });
  }
  return cards;
}
/* Nova's fire times per move (for the "together with me!" bonus) */
export function novaFires(ref){ const o = { swing: [], low: [], sky: [], jump: [] }; for (const e of novaOnsets(ref)) o[e.move].push(e.fire); return o; }

/* ── THE REACTION BANK (plan 10 #6): baked lines triggered by what the camera sees, max 1 per gapS, never the same
   line twice in a row; priority FIRE > star > together > move > tier. The words are audio/energy2/lines.json. ── */
/* keyGapS (fix 7, 2026-12-06): the same LINE again only after 20 s [CLI-FILL] - the recorded Run A said "Together with
   me!" 6 times in 2 minutes (one line for every "with Nova" bonus); now a kind whose lines are all resting stays quiet */
export const REACT = { gapS: 4, keyGapS: 20,
  bank: { swing: ['r_swing', 'r_swing2'], low: ['r_low', 'r_low2'], sky: ['r_sky', 'r_sky2'], fire: ['r_fire', 'r_fire2'],
    star: ['r_star'], together: ['r_together'], gold: ['r_gold'], energy: ['r_energy'], back: ['r_back'], firstcard: ['r_nextmove'],
    jump: ['r_jump'],        // fix 5: the baked "Whoa, big jump!" now has its detector (createDetectors2 JUMP)
    combo: ['r_combo'] },    // 2026-12-06 fix pass: the combo counter's milestones (8/16/32/64 beats moving) - "Yes! On the beat!"
  prio: { fire: 5, star: 4, back: 4, together: 3, jump: 3, combo: 3, swing: 2, low: 2, sky: 2, firstcard: 2, energy: 1, gold: 1 } };
export function createReactions(opt = {}){
  const P = { ...REACT, ...opt }, S = { last: -1e9, lastKey: null, n: {}, said: [], pending: null, keyAt: {} };
  return { S,
    /* offer(kind, t) -> the line key to play now, or null (rate-limited) */
    offer(kind, t){
      const list = P.bank[kind]; if (!list) return null;
      if (t - S.last < P.gapS){ if (!S.pending || P.prio[kind] > P.prio[S.pending.kind]) S.pending = { kind, t }; return null; }
      const i = (S.n[kind] = (S.n[kind] || 0) + 1) - 1, rested = x => x !== S.lastKey && !(t - (S.keyAt[x] ?? -1e9) < P.keyGapS);
      let k = null; for (let j = 0; j < list.length; j++){ const c = list[(i + j) % list.length]; if (rested(c)){ k = c; break; } }
      if (!k) return null;
      S.last = t; S.lastKey = k; S.keyAt[k] = t; S.pending = null; S.said.push({ t: +t.toFixed(2), kind, key: k }); return k;
    },
    /* a high-priority event that came during the rest gap (FIRE, a star) is said when the gap ends, if still fresh (< 2 s) */
    flush(t){ const p = S.pending; if (!p || t - S.last < P.gapS) return null; S.pending = null; if (t - p.t > 2 || P.prio[p.kind] < 4) return null; return this.offer(p.kind, t); },
  };
}

/* ── CLOSE-MODE ENERGY: arms only ─────────────────────────────────────────────────────────────────────────────────
   Measured 2026-12-06 (build doc "close mode energy"): with only head + shoulders + arms in the picture, the whole-body
   energy is diluted by the still head and shoulders - Refael's own FAST wave at his laptop (test/clips/refael-wave2-fast)
   reads p50 0.29 / p90 0.41 sw/s, so with full 2.0 the meter would never fill (= his "nothing works" again). Here: per
   side, the mean speed of elbow + wrist (sw/s over ~baseS), the faster side counts (one arm dancing is dancing), median
   of medN, EMA - the same filter as energy-game.js createEnergy. Measured p50 / p90: cafe-close (sitting still) 0.12 /
   0.27, refael-slow-wave 0.61 / 1.56, refael-wave2-fast 0.53 / 1.16, upperbody (Nova's arm routine) 1.44 / 3.2.
   CLOSE.full 1.5 sw/s [CLI-FILL, QUESTION]: Refael's waving p90 and Nova's arm routine p50 sit there, so arm dancing
   fills the meter and sitting still drains it. */
CLOSE.full = 1.5;
/* close-mode STARS (fix 4): the same effort rule on the arm energy. [CLI-FILL] effFloor 0.3 sw/s = above sitting still
   (cafe-close arm p90 0.24-0.27), effFull = CLOSE.full. Measured effort: sitting still (cafe-close) 0.00 -> 1 star,
   Refael's own waving at his laptop (refael-slow-wave / wave2-fast / his Oct freeze round) 0.35 / 0.32 / 0.44 -> 2,
   Nova's arm routine (upperbody) 0.77 -> 3. */
CLOSE.effFloor = 0.3; CLOSE.effFull = 1.5;
export function createArmEnergy(opt = {}){
  const P = { ...ET, ...opt }, buf = [], raw = [], ok = (f, n) => f && f[n] && f[n][2] >= BC.min;
  const E = { value: 0, raw: 0, n: 0,
    feed(f, t, A){
      if (!ok(f, 'lShoulder') || !ok(f, 'rShoulder')) return E.value;
      const sw = Math.hypot(f.lShoulder[0] - f.rShoulder[0], (f.lShoulder[1] - f.rShoulder[1]) * A); if (sw < 1e-3) return E.value;
      buf.push({ t, f, sw }); while (buf.length > 2 && buf[1].t <= t - P.baseS) buf.shift();
      const o = buf[0]; if (o.t > t - P.baseS * 0.6 || t - o.t > P.baseS * 4) return E.value;
      let best = 0, any = false;
      for (const s of ['l', 'r']){ let v = 0, k = 0;
        for (const j of ['Elbow', 'Wrist']){ const n = s + j; if (ok(f, n) && ok(o.f, n)){ v += Math.hypot(f[n][0] - o.f[n][0], (f[n][1] - o.f[n][1]) * A) / ((sw + o.sw) / 2) / (t - o.t); k++; } }
        if (k){ any = true; best = Math.max(best, v / k); } }
      if (!any) return E.value;
      raw.push(best); if (raw.length > P.medN) raw.shift();
      E.raw = median(raw); E.value = E.n++ ? P.ema * E.value + (1 - P.ema) * E.raw : E.raw;
      return E.value;
    } };
  return E;
}

export { createEnergy, bodyOf };

/* ── BIG WORDS (fix 1, 2026-12-06: "FIRE!" was drawn over the move card - docs/evidence/energy2/girl-dance-fire.jpg) ─────
   Two places on the dance screen, never shared: the MOVE CARD lives bottom-left over Nova's video; FIRE! and the bonus
   word (SWING! / SKY! ...) live in ONE lane centred on the child's picture. The lane holds one word at a time and FIRE
   wins: a bonus word that comes during FIRE is not drawn (its chip count, tick and sparks still happen), a bonus word on
   screen when FIRE comes is taken away. Times = the CSS animations (popWord 0.9 s, FIRE 2.6 s). The page's layout test
   (test/energy2_test.mjs section 7) checks the two places never overlap at 4 screen sizes. */
export const WORD = { fireS: 2.6, popS: 0.9 };
export function createWordLane(P = WORD){
  const S = { kind: null, until: -1e9, shown: [], dropped: [] };
  return { S,
    /* ask(kind 'fire' | 'pop', t) -> true = draw it now */
    ask(kind, t){
      if (kind === 'fire'){ S.kind = 'fire'; S.until = t + P.fireS; S.shown.push({ kind, t }); return true; }
      if (S.kind === 'fire' && t < S.until){ S.dropped.push({ kind, t }); return false; }
      S.kind = kind; S.until = t + P.popS; S.shown.push({ kind, t }); return true; },
    /* what is on screen at t (for the tests / the log) */
    at(t){ return t < S.until ? S.kind : null; } };
}
