/* beta/lib/energy-game.js — NOVA ENERGY DANCE, the pure logic (no DOM): the page (beta/energy.html), the Node test
   (test/energy_test.mjs) and the offline tuner (tools/energy_tune.mjs) all run THIS code, so a recording judged offline is
   judged exactly as the page would judge it.
   Plan: docs/NOVA-ENERGY-DANCE-PLAN-v2-2026-12-05.md (sections 3, 5, 6). Build notes + every measured number:
   docs/NOVA-ENERGY-DANCE-2026-12-05.md.

   Frames are kp.js play-recording frames ({ lShoulder:[x,y,conf], ... }, x,y 0..1 of the camera picture, y down).
   aspect = picture height / width, so (x, y*aspect) is a square space; every length below is in SHOULDER WIDTHS (sw) of
   the body in that frame, which does not change when the child steps closer or further away.

   NOTHING HERE CAN SAY NO: detectors only ever report a move that was seen; the meter never goes below 0; there is no
   miss, no fail, no score that drops (plan section 1: "Nobody can lose"). */

const GATE = { min: 0.30, ankle: 0.45 };                                           // beta/lib/kp.js Law 7
const ok = (f, n) => f && f[n] && f[n][2] >= (n.endsWith('Ankle') ? GATE.ankle : GATE.min);
const pt = (f, n, A) => ok(f, n) ? [f[n][0], f[n][1] * A] : null;
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
const median = a => { if (!a.length) return null; const s = [...a].sort((x, y) => x - y), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
export const quantile = (a, q) => { if (!a.length) return null; const s = [...a].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.max(0, Math.round(q * (s.length - 1))))]; };

/* ── THE SONG (media/nova-dance-along.mp4, 150.65 s, measured: docs/NOVA-DANCE-ALONG-2026-12-05.md "Beat grid") ── */
export const SONG = {
  warmFrom: 0, warmTo: 22,          // plan 5: WARM-UP = the song's quiet intro (rms < 0.10 at 0-21 s, measured) - full effort is measured here
  meterFrom: 22, meterTo: 144,      // the meter runs in the song body; the outro from 144 s belongs to the ending (measured fade)
  end: 150.65,
  /* plan 6: her lines ONLY in the song's 3 real quiet gaps (2 s blocks with rms < 0.10, measured), one line per gap */
  gaps: [{ from: 58, to: 60 }, { from: 74, to: 78 }, { from: 106, to: 108 }],
  warmLineAt: 1.5,                  // [CLI-FILL] "Show me your wiggle!" 1.5 s into the quiet intro (plan 2 row 4: one line)
  duck: 0.30,                       // plan 6: the music ducked to 0.30 under a line
};

/* ── THE 3 MOVES (plan 3, times checked on Nova's pose track media/nova-dance-ref.json by the reviewer, section 12 #1) ──
   clip = the cut shown in MOVE SCHOOL (media/energy-<id>.mp4, full frame like the song, silent, normal speed - plan 12 #5),
   cut 3-4 s out of Nova's window (plan 3 "show it 3-4 s"); still = the frame of the clip shown under the word card and the
   "Yes!" (her voice only over a still picture, plan 3). [CLI-FILL] the cut points and still frames: picked on the pose track
   (docs/NOVA-ENERGY-DANCE-2026-12-05.md "move clips"). */
export const MOVES = [
  { id: 'swing', word: 'SWING!', nova: [28, 34], cut: [28.0, 32.0], stillS: 1.2, cue: 'rail' },        // hip centre 0.45 <-> 0.60
  { id: 'low',   word: 'GO LOW!', nova: [35, 40], cut: [34.4, 38.2], stillS: 1.0, cue: 'meter' },      // torso 0.57 sw, wrists at knees (35.4 s)
  { id: 'sky',   word: 'SKY!',   nova: [103, 105.3], cut: [102.8, 105.8], stillS: 1.6, cue: 'pose' },  // both wrists over the nose 103.6-105.0 s
];

/* ── THRESHOLDS: the plan's starting values (plan 3 table + 5). EVERY ONE IS A QUESTION until a real child's recording
   exists (plan 9 step 0; the founder has been asked for one). Re-tune with tools/energy_tune.mjs on that recording. ── */
export const T = {
  /* SWING (plan 3): the shoulder-and-hip centre sways >= 0.35 sw each way (= >= 0.70 sw from one side to the other),
     2 full sways inside 2.5 s. QUESTION. hyst = how far the centre must come back before a side counts as reached
     [CLI-FILL 0.15 sw: above MoveNet's still-body jitter, measured <= 0.06 sw on test/clips/frozen-body]. */
  swingEach: 0.35, swingN: 2, swingWinS: 2.5, swingHyst: 0.15,
  /* GO LOW (plan 3): torso (shoulder centre to hip centre) shrinks >= 35 % vs the child's standing torso, OR both wrists
     within 0.5 sw of the knees. QUESTION. [CLI-FILL] the torso is measured in sw (the plan says "vs the standing torso";
     in sw a child stepping back is not "going low"), held >= 0.15 s (one frame of jitter never fires). The torso rule
     counts only while the child FACES the camera (shoulders >= 0.75 x their widest of the last 8 s): turned sideways the
     shoulders look narrow, the torso/sw ratio jumps (5.3 measured on the test girl at 94 s) and the next frame "shrank"
     - a false GO LOW, found on test/clips/dance-kid-mirrored (94-99 s: she turns round). A standing sample over 2.6 sw is
     not a body facing the camera (Nova 1.5, the test girl 2.1, measured) and is not used. [CLI-FILL] 0.75 / 2.6. */
  lowShrink: 0.28, lowKneeSw: 0.5, lowHoldS: 0.15, lowFacing: 0.75, lowMaxRatio: 2.6,   /* 2026-12-05 0.35 -> 0.28: the test girl bends 13-32 %; tools/energy_tune.mjs showed 0.25-0.30 catches her with no false fires [CLI-FILL] */
  /* ARMS UP / SKY (plan 3): both wrists above the nose for >= 0.3 s. QUESTION. */
  skyHoldS: 0.3,
  /* ENERGY (plan 5): mean joint speed of the visible joints / shoulder width, per second over the real time between
     frames, median-filtered, EMA 0.6/0.4. [CLI-FILL] baseS 0.2 = the speed is taken over ~0.2 s of the child's own frames
     (not frame to frame: at 30 fps MoveNet's jitter alone reads as ~0.5 sw/s, measured on frozen-body at 24 fps), median
     of the last 3 values. */
  baseS: 0.2, ema: 0.6, medN: 3,
  /* METER (plan 5): fills above calm, drains ~8 %/s (QUESTION), tiers warm / gold / sparkles / FIRE, FIRE once per ~40 s.
     calm = the child standing during the 3 word cards (median); full = p90 of the warm-up x 1.2 (QUESTION).
     [CLI-FILL] fill 0.25/s at full effort (full effort holds the bar rising: 0 -> FIRE in ~6 s; half effort ~ +0.045/s);
     tiers at 0.25 / 0.5 / 0.75 / 1.0; after FIRE the bar falls back to 0.6; full is at least calm + 0.8 sw/s
     (a child who stood still in the warm-up must not get a FIRE from a sneeze). */
  drain: 0.08, fill: 0.25, fullX: 1.2, fullQ: 0.9, minSpan: 0.8, tiers: [0.25, 0.5, 0.75, 1.0], fireEveryS: 40, afterFire: 0.6,
  /* defaults when calibration had no body to measure [CLI-FILL]: the medians of the clip test (docs: "energy per clip") */
  calmDefault: 0.25, fullDefault: 2.0,
  /* BONUS (plan 5): the 3 moves count at ANY time in the song, each max once per 4 s; done within +-1.5 s of Nova doing
     the same move in the video = an extra "with Nova!" sparkle */
  bonusEveryS: 4, withNovaS: 1.5,
};

/* ── one frame -> the body numbers every detector uses (null = no usable body) ── */
export function bodyOf(f, A){
  const ls = pt(f, 'lShoulder', A), rs = pt(f, 'rShoulder', A); if (!ls || !rs) return null;
  const sw = dist(ls, rs); if (sw < 1e-3) return null;
  const lh = pt(f, 'lHip', A), rh = pt(f, 'rHip', A), sc = mid(ls, rs), hc = lh && rh ? mid(lh, rh) : null;
  const nose = pt(f, 'nose', A) || (pt(f, 'lEye', A) && pt(f, 'rEye', A) ? mid(pt(f, 'lEye', A), pt(f, 'rEye', A)) : null);
  return { sw, sc, hc, cx: hc ? (sc[0] + hc[0]) / 2 : sc[0], torso: hc ? dist(sc, hc) : null, nose,
    lw: pt(f, 'lWrist', A), rw: pt(f, 'rWrist', A), lk: pt(f, 'lKnee', A), rk: pt(f, 'rKnee', A) };
}

/* ── THE DETECTORS. createDetectors() -> feed(frame, t, aspect) returns the moves that FIRED on this frame:
   [{ move, t, ...measure }]. A move fires once when it happens and re-arms when it is over. ── */
export function createDetectors(opt = {}){
  const P = { ...T, ...opt };
  const S = { sw: [], swLong: [], torsoR: [], standing: null, ext: [], cand: null, dir: 0, lowSince: null, lowArmed: true, skySince: null, skyArmed: true, last: null };
  const D = {
    S,
    /* the child's standing torso (in sw), measured in calibration; until then the rolling 75th percentile of the last 8 s */
    setStanding(r){ if (r > 0) S.standing = r; },
    standing(t){ if (S.standing) return S.standing; const r = S.torsoR.filter(x => x[0] >= t - 8).map(x => x[1]); return r.length >= 3 ? quantile(r, 0.75) : null; },
    /* the live cue progress for the lights (0..1), shown while the child tries a move */
    progress: { swing: 0, low: 0, sky: 0 },
    feed(f, t, A){
      const out = [], b = f ? bodyOf(f, A) : null; S.last = b;
      if (!b){ S.lowSince = S.skySince = null; return out; }
      S.sw.push([t, b.sw]); while (S.sw.length && S.sw[0][0] < t - 3) S.sw.shift();
      const sw = median(S.sw.map(x => x[1]));                       // the body scale: median shoulder width of the last 3 s
      S.swLong.push([t, b.sw]); while (S.swLong.length && S.swLong[0][0] < t - 8) S.swLong.shift();
      const facing = b.sw >= P.lowFacing * quantile(S.swLong.map(x => x[1]), 0.9);   // turned sideways = the shoulders look narrow
      if (b.torso != null && facing && b.torso / b.sw <= P.lowMaxRatio){ S.torsoR.push([t, b.torso / b.sw]); while (S.torsoR.length && S.torsoR[0][0] < t - 8) S.torsoR.shift(); }

      /* SWING: the centre's turning points (hysteresis), a sway = turning point to turning point >= 2 x swingEach */
      const x = b.cx / sw, H = P.swingHyst;
      if (S.cand == null) S.cand = { x, t };                         // dir 0: cand = the anchor the first move is measured from
      else if (S.dir === 0){ if (Math.abs(x - S.cand.x) > H){ S.dir = Math.sign(x - S.cand.x); S.ext.push(S.cand); S.cand = { x, t }; } }
      else if ((x - S.cand.x) * S.dir >= 0) S.cand = { x, t };       // still going the same way: the side is further out
      else if ((S.cand.x - x) * S.dir > H){                          // came back by more than the hysteresis: that side was reached
        S.ext.push(S.cand); if (S.ext.length > 6) S.ext.shift(); S.dir = -S.dir; S.cand = { x, t }; }
      { const need = 2 * P.swingEach, E = [...S.ext, S.cand], n = E.length; let sways = 0, k = n - 1;
        while (k > 0 && Math.abs(E[k].x - E[k - 1].x) >= need && E[n - 1].t - E[k - 1].t <= P.swingWinS){ sways++; k--; }
        D.progress.swing = Math.min(1, sways / P.swingN + (n >= 2 ? Math.min(1, Math.abs(E[n - 1].x - E[n - 2].x) / need) / P.swingN / 2 : 0));
        if (sways >= P.swingN){ out.push({ move: 'swing', t, sways, amp: +Math.abs(E[n - 1].x - E[n - 2].x).toFixed(2), inS: +(E[n - 1].t - E[k].t).toFixed(2) });
          S.ext = []; S.cand = { x, t }; S.dir = 0; } }

      /* GO LOW: the torso shrinks >= lowShrink vs standing, or both wrists within lowKneeSw of the knees, held lowHoldS */
      const st = D.standing(t), tr = b.torso != null ? b.torso / b.sw : null;
      const shrink = st && tr != null && facing ? 1 - tr / st : null;
      const knee = b.lw && b.rw && b.lk && b.rk ? Math.max(dist(b.lw, b.lk), dist(b.rw, b.rk)) / sw : null;
      const low = (shrink != null && shrink >= P.lowShrink) || (knee != null && knee <= P.lowKneeSw);
      D.progress.low = Math.max(0, Math.min(1, Math.max(shrink != null ? shrink / P.lowShrink : 0, knee != null ? (2 - knee) / (2 - P.lowKneeSw) : 0)));
      if (low){ if (S.lowSince == null) S.lowSince = t;
        if (S.lowArmed && t - S.lowSince >= P.lowHoldS){ S.lowArmed = false; out.push({ move: 'low', t, shrink: shrink != null ? +shrink.toFixed(2) : null, knee: knee != null ? +knee.toFixed(2) : null, standing: st ? +st.toFixed(2) : null }); } }
      else { S.lowSince = null; S.lowArmed = true; }

      /* SKY: both wrists above the nose, held skyHoldS */
      const sky = !!(b.nose && b.lw && b.rw && b.lw[1] < b.nose[1] && b.rw[1] < b.nose[1]);
      { const up = w => w && b.nose ? Math.max(0, Math.min(1, 1 - (w[1] - b.nose[1]) / (2 * sw))) : 0; D.progress.sky = Math.min(up(b.lw), up(b.rw)); }
      if (sky){ if (S.skySince == null) S.skySince = t;
        if (S.skyArmed && t - S.skySince >= P.skyHoldS){ S.skyArmed = false; out.push({ move: 'sky', t, above: +(Math.min(b.nose[1] - b.lw[1], b.nose[1] - b.rw[1]) / sw).toFixed(2) }); } }
      else { S.skySince = null; S.skyArmed = true; }
      return out;
    },
  };
  return D;
}

/* ── ENERGY: mean joint speed (sw per second) of the joints seen now and ~baseS ago, median of the last medN, EMA ── */
const EJ = ['nose', 'lShoulder', 'rShoulder', 'lElbow', 'rElbow', 'lWrist', 'rWrist', 'lHip', 'rHip', 'lKnee', 'rKnee', 'lAnkle', 'rAnkle'];
export function createEnergy(opt = {}){
  const P = { ...T, ...opt }, buf = [], raw = [];
  const E = { value: 0, raw: 0, n: 0,
    feed(f, t, A){
      const b = f ? bodyOf(f, A) : null;
      if (!b){ return E.value; }                                     // no body: the value is held (never punished for leaving the frame)
      const pts = {}; for (const n of EJ){ const p = pt(f, n, A); if (p) pts[n] = p; }
      buf.push({ t, pts, sw: b.sw }); while (buf.length > 2 && buf[1].t <= t - P.baseS) buf.shift();
      const o = buf[0]; if (o.t > t - P.baseS * 0.6 || t - o.t > P.baseS * 4) return E.value;   // not enough time between frames yet / a gap
      const dt = t - o.t, sw = (o.sw + b.sw) / 2; let s = 0, k = 0;
      for (const n of EJ) if (pts[n] && o.pts[n]){ s += dist(pts[n], o.pts[n]) / sw / dt; k++; }
      if (k < 3) return E.value;
      raw.push(s / k); if (raw.length > P.medN) raw.shift();
      E.raw = median(raw); E.value = E.n++ ? P.ema * E.value + (1 - P.ema) * E.raw : E.raw;
      return E.value;
    } };
  return E;
}

/* ── THE METER: level 0..1, tiers, FIRE. calm/full from calibration (calibrate()), else the defaults. ── */
export function createMeter(opt = {}){
  const P = { ...T, ...opt };
  const M = { level: 0, tier: 0, calm: P.calmDefault, full: P.fullDefault, lastFire: -1e9, fires: 0, peak: 0, cal: null,
    calibrate({ calmSamples = [], warmSamples = [] } = {}){
      const calm = calmSamples.length >= 3 ? median(calmSamples) : null, p = warmSamples.length >= 5 ? quantile(warmSamples, P.fullQ) : null;
      M.calm = calm ?? P.calmDefault;
      M.full = Math.max(p != null ? p * P.fullX : P.fullDefault, M.calm + P.minSpan);
      M.cal = { calm: +M.calm.toFixed(3), full: +M.full.toFixed(3), calmN: calmSamples.length, warmN: warmSamples.length, warmP90: p != null ? +p.toFixed(3) : null, fromDefaults: calm == null || p == null };
      return M.cal; },
    /* tick(energy, dt, t) -> { level, tier, tierUp, fire } */
    tick(e, dt, t){
      const norm = Math.max(0, Math.min(1.5, (e - M.calm) / (M.full - M.calm)));
      M.level = Math.max(0, Math.min(1, M.level + (P.fill * norm - P.drain) * dt));
      let fire = false;
      if (M.level >= 1 && t - M.lastFire >= P.fireEveryS){ fire = true; M.fires++; M.lastFire = t; }
      if (M.level >= 1 && !fire) M.level = Math.min(M.level, 0.999);     // full but FIRE is resting: the bar stays at the top
      if (fire) M.level = P.afterFire;
      const tier = fire ? 4 : P.tiers.filter(x => M.level >= x).length;
      const tierUp = tier > M.tier && tier < 4 ? tier : 0; M.tier = Math.min(3, tier); M.peak = Math.max(M.peak, fire ? 4 : M.tier);
      return { level: M.level, tier, tierUp, fire, norm };
    } };
  return M;
}

/* ── BONUSES during the song (plan 5): any time, each move at most once per bonusEveryS; "with Nova!" when Nova does the
   same move in the video within withNovaS. novaFires = { swing:[t..], low:[..], sky:[..] } from Nova's own track. ── */
export function createBonus(novaFires = {}, opt = {}){
  const P = { ...T, ...opt };
  const B = { counts: { swing: 0, low: 0, sky: 0 }, withNova: { swing: 0, low: 0, sky: 0 }, last: {}, log: [],
    take(ev, songT){
      if (B.last[ev.move] != null && songT - B.last[ev.move] < P.bonusEveryS) return null;
      B.last[ev.move] = songT; B.counts[ev.move]++;
      const nf = novaFires[ev.move] || [], withNova = nf.some(x => Math.abs(x - songT) <= P.withNovaS);
      if (withNova) B.withNova[ev.move]++;
      const r = { move: ev.move, songT: +songT.toFixed(2), n: B.counts[ev.move], withNova }; B.log.push(r); return r; } };
  return B;
}

/* Nova's own moves in the song: the same detectors run over her pose track (media/nova-dance-ref.json). Her picture is a
   crop of the video, the detectors are mirror-free (swing/low/sky look the same in a mirror). */
export function novaMoveTimes(ref){
  const D = createDetectors(), A = ref.h / ref.w, out = { swing: [], low: [], sky: [] };
  ref.frames.forEach((f, i) => { for (const e of D.feed(f, i / ref.fps, A)) out[e.move].push(+e.t.toFixed(2)); });
  return out;
}

/* ── HER LINES IN THE SONG (plan 6): one per quiet gap, fact-fed (only what the camera really saw since the last gap),
   <= 4 words, never negative, ~4 cheers : 1 tip, a tip is future and about the target. Never the same line twice. ── */
export const LINES = {
  warm: 'Show me your wiggle!',
  move: { swing: 'Big SWING!', low: 'You went LOW!', sky: 'Hands to the SKY!' },
  fire: "You're on FIRE!", energy: 'Wow, so much energy!',
  tip: { sky: 'Now reach the SKY!', low: 'Now go LOW!', swing: 'Now SWING with me!' },
};
/* since = { counts:{move:n since the last gap}, fires: FIREs since the last gap, tier: the meter tier now }, said = Set */
export function gapLine(since, said, total = {}){
  const fresh = t => t && !said.has(t) ? t : null;
  if (since.fires > 0 && fresh(LINES.fire)) return { key: 'fire', text: LINES.fire, fact: since.fires + ' FIRE' };
  const order = Object.entries(since.counts || {}).filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]);
  for (const [m, n] of order){ const t = fresh(LINES.move[m]); if (t) return { key: 'move:' + m, text: t, fact: m + ' x' + n }; }
  if ((since.tier || 0) >= 2 && fresh(LINES.energy)) return { key: 'energy', text: LINES.energy, fact: 'meter tier ' + since.tier };
  /* the tip: a move the child has not done yet in the song (Nova's next big one first: sky comes at 103 s). ONE tip per
     song at most (plan 6 "~4 cheers : 1 tip"; with 3 gaps that is 1) - a still child hears one tip, then the sparks. */
  if (Object.values(LINES.tip).some(t => said.has(t))) return null;
  for (const m of ['sky', 'low', 'swing']) if (!(total[m] > 0)){ const t = fresh(LINES.tip[m]); if (t) return { key: 'tip:' + m, text: t, fact: 'no ' + m + ' yet' }; }
  return null;                                                         // nothing true and new to say: she stays quiet (sparks carry it)
}

/* stars at the end (Freeze's ending shows stars): 1 for dancing the song + 1 for reaching the gold tier + 1 for a FIRE.
   [CLI-FILL] - nobody ends with 0 (plan 1: "Nobody can lose"). */
export function starsFor(peakTier, fires){ return 1 + (peakTier >= 2 ? 1 : 0) + (fires > 0 ? 1 : 0); }
/* the ONE real moment for her ending line (truth: from the counts only) */
export function realMoment(counts, fires){
  const NUM = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve', 'thirteen', 'fourteen',
    'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen', 'twenty'];   // pod owwra5o0h5x7bm: "You swung 16 times" - a number in words reads and sounds like her
  /* more than twenty: "so many times" (no digits in her line) */
  const W = n => NUM[n] || 'so many', best = Object.entries(counts).sort((a, b) => b[1] - a[1])[0];
  const say = { swing: n => `you swung ${W(n)} times`, low: n => `you went low ${W(n)} times`, sky: n => `you reached the sky ${W(n)} times` };
  if (best && best[1] >= 2) return say[best[0]](best[1]);
  if (fires > 0) return fires === 1 ? 'you were on fire' : `you were on fire ${W(fires)} times`;
  if (best && best[1] === 1) return { swing: 'you did a big swing', low: 'you went low', sky: 'you reached the sky' }[best[0]];
  return 'you danced the whole song';
}

/* ── THE SONG JUDGE: everything that happens while the dance video plays, on the VIDEO's clock (CLAUDE.md clock law).
   createSong({ novaFires, calmSamples, standing }) -> {
     feed(frame, songT, aspect) -> events [{ type:'bonus', move, withNova, n } | { type:'tier', tier } | { type:'fire', n }]
     clock(songT)               -> events [{ type:'warmline', text } | { type:'calibrated', ... } | { type:'gap', line|null, gap }]
     state { level, tier, energy, calibrated }   summary() }
   calmSamples = the child's energy while standing under the 3 word cards (MOVE SCHOOL); standing = the child's standing
   torso (sw) from the same cards. ── */
export function createSong({ novaFires = {}, calmSamples = [], standing = null, opt = {} } = {}){
  const D = createDetectors(opt), E = createEnergy(opt), M = createMeter(opt), B = createBonus(novaFires, opt);
  if (standing) D.setStanding(standing);
  const warm = [], said = new Set(), gapsDone = new Set(), log = [];
  let lastT = null, calibrated = false, warmSaid = false, since = { counts: { swing: 0, low: 0, sky: 0 }, fires: 0 };
  const G = { D, E, M, B, log, state: { level: 0, tier: 0, energy: 0, calibrated: false },
    feed(f, songT, A){
      const out = [], e = E.feed(f, songT, A); G.state.energy = e;
      if (songT >= SONG.warmFrom && songT < SONG.warmTo && E.n) warm.push(e);
      const fired = D.feed(f, songT, A);
      if (calibrated && songT >= SONG.meterFrom && songT <= SONG.meterTo){
        for (const ev of fired){ const r = B.take(ev, songT); if (r){ since.counts[r.move]++; out.push({ type: 'bonus', ...r }); } }
        const dt = lastT == null ? 0 : Math.max(0, Math.min(0.25, songT - lastT));
        const m = M.tick(e, dt, songT); G.state.level = m.level; G.state.tier = M.tier;
        if (m.fire){ since.fires++; out.push({ type: 'fire', n: M.fires, songT: +songT.toFixed(2) }); }
        else if (m.tierUp) out.push({ type: 'tier', tier: m.tierUp, songT: +songT.toFixed(2) });
      }
      lastT = songT; for (const o of out) log.push(o); return out; },
    clock(songT){
      const out = [];
      if (!warmSaid && songT >= SONG.warmLineAt && songT < SONG.warmTo){ warmSaid = true; out.push({ type: 'warmline', text: LINES.warm }); said.add(LINES.warm); }
      if (!calibrated && songT >= SONG.warmTo){ calibrated = true; G.state.calibrated = true;
        out.push({ type: 'calibrated', ...M.calibrate({ calmSamples, warmSamples: warm }), standing: D.S.standing ? +D.S.standing.toFixed(2) : null }); }
      for (const g of SONG.gaps) if (!gapsDone.has(g.from) && songT >= g.from && songT < g.to){
        gapsDone.add(g.from); const line = gapLine({ ...since, tier: M.tier }, said, B.counts); if (line) said.add(line.text);
        out.push({ type: 'gap', gap: g, line, since: JSON.parse(JSON.stringify(since)) }); since = { counts: { swing: 0, low: 0, sky: 0 }, fires: 0 }; }
      for (const o of out) log.push(o); return out; },
    summary(){ return { counts: { ...B.counts }, withNova: { ...B.withNova }, fires: M.fires, peakTier: M.peak, stars: starsFor(M.peak, M.fires),
      moment: realMoment(B.counts, M.fires), cal: M.cal }; },
  };
  return G;
}
