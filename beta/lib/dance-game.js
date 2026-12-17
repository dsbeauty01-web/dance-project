/* beta/lib/dance-game.js — DANCE ALONG (docs/NOVA-DANCE-GAME-PLAN-2026-12-05.md option B; build notes and every number:
   docs/NOVA-DANCE-ALONG-2026-12-05.md). PURE (no DOM): the page and the Node test (test/dance_along_test.mjs) judge alike.

   Nova's pose was taken ONCE offline from Refael's video (tools/dance_extract.mjs, the page's own MoveNet Lightning) ->
   media/nova-dance-ref.json (kp.js play-recording format, 5 frames a second, the centre crop = Nova only).
   Live: on every scored beat the child's big ARM and LEG shapes are compared with Nova's MIRRORED pose (the child copies
   her like a mirror). gold / silver / nothing - never a minus, never a "miss" shown (CLAUDE.md law: never negative). */

/* the song clock (measured on the video's own audio, docs/NOVA-DANCE-ALONG-2026-12-05.md §beat): spectral-flux
   autocorrelation + a comb search over the whole 150.5 s track */
export const BPM = 99.4, BEAT = 60 / BPM, BEAT_OFFSET = 0.51;
/* [CLI-FILL] the dance part that is scored: the music is quiet up to ~21 s (intro, measured rms 0.03-0.07 vs 0.12-0.14 in
   the song) and fades from 144 s. Every 2nd beat is scored (1.21 s apart) so the gold flashes stay readable. */
export const SCORE = { fromS: 22, toS: 143, everyBeats: 2 };
/* her voice only in the music breaks (task: "max 1 short line per break, never over the chorus"). Breaks = 2 s blocks of
   the track with rms < 0.10 (song body 0.11-0.15), measured; the outro (144 s on) belongs to the ending. */
export const BREAKS = [{ from: 14.0, to: 20.0, line: 'Big arms, ready?' }, { from: 58.0, to: 60.0, line: 'Big arms!' },
  { from: 74.0, to: 78.0, line: "You're on fire!" }, { from: 106.0, to: 108.0, line: 'Copy my legs!' }];
/* [CLI-FILL] the judge's numbers - no spec gives them; set on the clip test (test/dance_along_test.mjs), QUESTION for
   Refael's play:
     big    a segment counts as a BIG shape when it is >= 55 deg away from hanging straight down (arms) / 30 deg (legs);
            a beat with no big shape is not scored (a still child can never collect gold on a quiet pose)
     gold   every big segment within 30 deg of hers and the mean of all seen segments within 28 deg
     silver every big segment within 50 deg
     window the child's best frame from 0.15 s before the beat to 0.45 s after it (children copy late)
     moving the child must be DANCING: over the last 1.6 s (two scored beats) some arm or leg segment turned >= 25 deg - a
            child standing still in any pose gets nothing (the clip test: a held frame of the girl collected 7 gold without it) */
export const JUDGE = { bigArm: 55, bigLeg: 30, gold: 30, goldMean: 28, silver: 50, before: 0.15, after: 0.45, moveS: 1.6, moveDeg: 25 };

const SEG = { lUpper: ['lShoulder', 'lElbow'], lFore: ['lElbow', 'lWrist'], rUpper: ['rShoulder', 'rElbow'], rFore: ['rElbow', 'rWrist'],
  lThigh: ['lHip', 'lKnee'], lShin: ['lKnee', 'lAnkle'], rThigh: ['rHip', 'rKnee'], rShin: ['rKnee', 'rAnkle'] };
const LEG = new Set(['lThigh', 'lShin', 'rThigh', 'rShin']);
const GATE = { min: 0.30, ankle: 0.45 };                                          // beta/lib/kp.js Law 7
const ok = (f, n) => f && f[n] && f[n][2] >= (n.endsWith('Ankle') ? GATE.ankle : GATE.min);

/* the mirror of a recording frame: x -> 1-x and left <-> right (what a child copying her face-to-face shows the camera) */
export function mirror(f){ const o = {}; for (const [n, p] of Object.entries(f || {})){
  const m = n[0] === 'l' && n[1] === n[1].toUpperCase() ? 'r' + n.slice(1) : n[0] === 'r' && n[1] === n[1].toUpperCase() ? 'l' + n.slice(1) : n;
  o[m] = [+(1 - p[0]).toFixed(4), p[1], p[2]]; } return o; }

/* segment angles in degrees (image y down: hanging straight down = 90). aspect = picture height / width. */
export function angles(f, aspect){ const a = {};
  for (const [s, [p, q]] of Object.entries(SEG)) if (ok(f, p) && ok(f, q)){
    a[s] = Math.atan2((f[q][1] - f[p][1]) * aspect, f[q][0] - f[p][0]) * 180 / Math.PI; }
  return a; }
const d = (x, y) => { const v = Math.abs(x - y) % 360; return v > 180 ? 360 - v : v; };
export function bigSegs(a){ return Object.keys(a).filter(s => d(a[s], 90) >= (LEG.has(s) ? JUDGE.bigLeg : JUDGE.bigArm)); }

/* one comparison: { grade:'gold'|'silver'|null, worst, mean, big } */
export function compare(refA, kidA){
  const big = bigSegs(refA); if (!big.length) return { grade: null, why: 'no big shape', big };
  if (big.some(s => kidA[s] == null)) return { grade: null, why: 'big part not seen', big };
  const worst = Math.max(...big.map(s => d(refA[s], kidA[s])));
  const both = Object.keys(refA).filter(s => kidA[s] != null), mean = both.reduce((m, s) => m + d(refA[s], kidA[s]), 0) / both.length;
  const grade = worst <= JUDGE.gold && mean <= JUDGE.goldMean ? 'gold' : worst <= JUDGE.silver ? 'silver' : null;
  return { grade, worst: Math.round(worst), mean: Math.round(mean), big };
}

/* the reference track: Nova's pose at song time t (nearest of the 5-a-second frames), mirrored */
export function refAt(ref, t){ const i = Math.round(t * ref.fps); return ref.frames[Math.max(0, Math.min(ref.frames.length - 1, i))]; }
export function scoredBeats(){ const out = []; for (let k = 0; ; k++){ const t = BEAT_OFFSET + k * BEAT; if (t > SCORE.toS) break;
  if (t >= SCORE.fromS && k % SCORE.everyBeats === 0) out.push(+t.toFixed(3)); } return out; }

/* createDanceJudge({ ref, refAspect }) - feed(frame, songT, aspect) every camera frame; tick(songT) returns the beats
   that closed since the last call: [{ i, t, grade, worst, mean, why }] */
export function createDanceJudge({ ref, refAspect = ref.h / ref.w }){
  const beats = scoredBeats(), buf = [], J = { beats, next: 0, results: [], streak: 0, best: 0, gold: 0, silver: 0 };
  const refA = t => angles(mirror(refAt(ref, t)), refAspect);
  J.feed = (frame, t, aspect) => { if (!frame || t == null) return; buf.push({ t, a: angles(frame, aspect) }); while (buf.length && buf[0].t < t - 3) buf.shift(); };
  J.tick = (t) => { const out = [];
    while (J.next < beats.length && t > beats[J.next] + JUDGE.after){
      const tb = beats[J.next], ra = refA(tb); let best = { grade: null, why: 'no child frame' };
      if (!bigSegs(ra).length){ const r = { i: J.next, t: tb, grade: null, why: 'no big shape (not scored)', skip: true, streak: J.streak }; J.results.push(r); out.push(r); J.next++; continue; }
      const rank = g => g === 'gold' ? 2 : g === 'silver' ? 1 : 0;
      const span = {}; for (const f of buf) if (f.t >= tb + JUDGE.after - JUDGE.moveS && f.t <= tb + JUDGE.after) for (const [k, v] of Object.entries(f.a)){
        const q = span[k] || (span[k] = { a: v, max: 0 }); q.max = Math.max(q.max, d(q.a, v)); }
      const moved = Math.max(0, ...Object.values(span).map(q => q.max));
      if (moved < JUDGE.moveDeg) best = { grade: null, why: 'not moving (' + Math.round(moved) + ' deg)' };
      else for (const f of buf) if (f.t >= tb - JUDGE.before && f.t <= tb + JUDGE.after){ const c = compare(ra, f.a);
        if (rank(c.grade) > rank(best.grade) || (rank(c.grade) === rank(best.grade) && (c.worst ?? 999) < (best.worst ?? 999))) best = c; }
      if (best.grade === 'gold'){ J.gold++; J.streak++; J.best = Math.max(J.best, J.streak); } else { if (best.grade === 'silver') J.silver++; J.streak = 0; }
      const r = { i: J.next, t: tb, ...best, streak: J.streak }; J.results.push(r); out.push(r); J.next++; }
    return out; };
  J.done = t => t > SCORE.toS + JUDGE.after + 0.1;
  return J;
}
