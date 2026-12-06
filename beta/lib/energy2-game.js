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
  lostS: 2.0 };   // plan 4: body lost > 2 s in the song -> the meter pauses + a small "Step back!" hint, no score lost

export function createScore(opt = {}){
  const P = { ...SC, ...(opt.closeMode ? { full: CLOSE.full } : {}), ...opt };
  const M = createMeter({ fullDefault: P.full, calmDefault: P.calmDefault });
  const S = { calm: P.calmDefault, full: P.full, raised: false, energies: [], songS: 0, goldS: 0, fires: 0, lastSeen: null, paused: false, pausedS: 0, level: 0, tier: 0 };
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
      if (M.level >= P.goldLevel || r.fire) S.goldS += dt;
      S.level = M.level; S.tier = M.tier;
      return { ...r, paused: false };
    },
    share(){ const span = SONG.meterTo - SONG.meterFrom; return S.goldS / span; },
    /* the 3 stars filling during the song: [0..1, 0..1, 0..1] */
    starFill(){ const sh = this.share(); return P.starAt.map((a, i) => Math.max(0, Math.min(1, (sh - (i ? P.starAt[i - 1] : 0)) / (a - (i ? P.starAt[i - 1] : 0))))); },
    stars(){ return starsFor(this.share(), S.fires, P); },
  };
}
export function starsFor(share, fires, P = SC){ const base = P.starAt.filter(a => share >= a).length; return Math.max(1, Math.min(3, base + (fires >= P.fireBonusN ? 1 : 0))); }

/* ── CLOSE MODE detectors (plan 10 #1: "arms-only scoring: SWING by shoulders, SKY, LOW = shoulder drop") ────────────
   SWING and SKY are energy-game.js's own detectors (bodyOf falls back to the shoulder centre when no hips are seen).
   LOW in close mode = the shoulder centre drops >= closeLowSw shoulder widths below where it was in the body check, held
   lowHoldS. [CLI-FILL] 0.5 sw: a seated adult leaning forward to the table drops his shoulders ~0.5-0.8 sw; breathing and
   talking move them < 0.1 sw (cafe-close: shoulder centre p5-p95 range measured in the build doc). */
export const CLOSE = { lowSw: 0.5, lowHoldS: 0.15 };
export function createMoves(closeMode, opt = {}){
  const D = createDetectors(opt), P = { ...CLOSE, ...opt };
  const S = { scY: [], baseY: null, lowSince: null, armed: true };
  return { D, S, closeMode,
    setBase(frames, A){ const ys = frames.map(f => bodyOf(f, A)).filter(Boolean).map(b => b.sc[1] / b.sw); if (ys.length >= 3) S.baseY = median(ys); },
    feed(f, t, A){
      const out = D.feed(f, t, A).filter(e => !(closeMode && e.move === 'low'));   // in close mode GO LOW comes from the shoulders only
      if (closeMode){ const b = f ? bodyOf(f, A) : null;
        if (b && S.baseY != null){ const drop = b.sc[1] / b.sw - S.baseY;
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
export const snapBeat = t => CUE.beat0 + Math.round((t - CUE.beat0) / beatS) * beatS;
export function novaOnsets(ref){
  const D = createDetectors(), A = ref.h / ref.w, out = [];
  ref.frames.forEach((f, i) => { for (const e of D.feed(f, i / ref.fps, A)){
    const on = e.move === 'swing' ? e.t - e.inS : e.move === 'low' ? e.t - ET.lowHoldS : e.t - ET.skyHoldS;
    out.push({ move: e.move, on: +on.toFixed(2), fire: +e.t.toFixed(2) }); } });
  return out.sort((a, b) => a.on - b.on);
}
export function cueSchedule(ref, opt = {}){
  const P = { ...CUE, ...opt }, cards = [], lastBy = {};
  for (const o of novaOnsets(ref)){
    const at = +snapBeat(o.on).toFixed(2);
    if (at < SONG.meterFrom || at > SONG.meterTo) continue;
    if (lastBy[o.move] != null && at - lastBy[o.move] < P.sameGapS) continue;
    if (cards.length && at - cards[cards.length - 1].at < P.anyGapS) continue;
    lastBy[o.move] = at; cards.push({ move: o.move, at, showAt: +(at - P.leadBeats * beatS).toFixed(2) });
  }
  return cards;
}
/* Nova's fire times per move (for the "together with me!" bonus) */
export function novaFires(ref){ const o = { swing: [], low: [], sky: [] }; for (const e of novaOnsets(ref)) o[e.move].push(e.fire); return o; }

/* ── THE REACTION BANK (plan 10 #6): baked lines triggered by what the camera sees, max 1 per gapS, never the same
   line twice in a row; priority FIRE > star > together > move > tier. The words are audio/energy2/lines.json. ── */
export const REACT = { gapS: 4,
  bank: { swing: ['r_swing', 'r_swing2'], low: ['r_low', 'r_low2'], sky: ['r_sky', 'r_sky2'], fire: ['r_fire', 'r_fire2'],
    star: ['r_star'], together: ['r_together'], gold: ['r_gold'], energy: ['r_energy'], back: ['r_back'], firstcard: ['r_nextmove'] },
  prio: { fire: 5, star: 4, back: 4, together: 3, swing: 2, low: 2, sky: 2, firstcard: 2, energy: 1, gold: 1 } };
export function createReactions(opt = {}){
  const P = { ...REACT, ...opt }, S = { last: -1e9, lastKey: null, n: {}, said: [], pending: null };
  return { S,
    /* offer(kind, t) -> the line key to play now, or null (rate-limited) */
    offer(kind, t){
      const list = P.bank[kind]; if (!list) return null;
      if (t - S.last < P.gapS){ if (!S.pending || P.prio[kind] > P.prio[S.pending.kind]) S.pending = { kind, t }; return null; }
      const i = (S.n[kind] = (S.n[kind] || 0) + 1) - 1; let k = list[i % list.length]; if (k === S.lastKey && list.length > 1) k = list[(i + 1) % list.length];
      if (k === S.lastKey) return null;
      S.last = t; S.lastKey = k; S.pending = null; S.said.push({ t: +t.toFixed(2), kind, key: k }); return k;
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
