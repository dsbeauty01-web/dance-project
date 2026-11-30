/* beta/lib/freeze-game.js — Animal Freeze, the honest version. Pure (no DOM, no audio) → the page drives it
   and the Node replay tests run the very same code on recorded plays.

   The judge is beta/freeze2 (measured: docs/FREEZE2-MEASURED.md, test/freeze2_realdata_test.mjs).
   What changed against the live pod/pages/animal-freeze.html:
     · no `judge.ok || Pose.still` fallback — a round scores ONLY when the freeze2 Hold says 'held'
       AND the pose was present ≥ 80% of the freeze window (mission Phase 1.2);
     · no pose / no detector → the round SKIPS: no star, no penalty, the game moves on and always ends;
     · stars only, medal at the end; nothing numeric is emitted for the screen.

   Drive it:  g = createFreezeGame({ tune, on });  g.start(t);  per detection g.feed(frame|null, t);  per tick g.tick(t)
   frame = a play-recording frame (beta/lib/kp.js); null = the detector produced nothing (or threw). t in seconds. */
import { createJudges } from '../freeze2/judges.js';
import { Hold } from '../freeze2/hold.js';
import { toJudge, medalFor } from './kp.js';
import { buildSchedule, FREEZE_TIMELINE, songEndS, speakWindows } from '../../shared/music-engine.js';

export const FREEZE_PACE = {
  rounds: 6,
  // pacing, not judging: how long the music plays before it stops. Not a threshold.
  danceS: [6, 9],
  /* 2026-11-27 FAIR FREEZE (Refael's play B, 1 star of 6; measured on his recording, docs/FREEZE-FAIR-2026-11-27.md): the animal
     was first shown AT the music stop, so he moved INTO the pose for 1.9-2.8 s and stood perfectly still only after the
     2.5 s window had closed. The approved live game (main pod/pages/animal-freeze.html, READY.md scheduler) warned ~3 s
     before every freeze. cueS = that lead: the animal is announced while the music still plays. The judge is unchanged. */
  /* 2026-11-27 (Refael: "music longer" + "trick: yes"): trickRound = that round's music lasts only trickS before it stops again,
     with no warning - the old game's STAB (main pod/pages/animal-freeze.html FREEZES #6: 64.702 - 60.987 - 2.5 = 1.2 s of
     melody, "the STAB gets none" = no warning). 0 = off. The page sets it on the 'statue' round: no pose to move into. */
  trickRound: 0, trickS: 1.2,
  cueS: 0,          // off unless the page asks (freeze4 passes 3.0); other pages keep their flow
  holdS: 2.5,       // the hold length the freeze2 judge was measured on (realdata test windows; script.json round 1)
  calibS: 2.0,      // freeze2 script.json calibrationS
  resultS: 1.6,     // how long the star/skip moment shows
  seenMin: 0.8,     // mission Phase 1.2: pose present ≥ 80% of the freeze window, or the round skips
  lostS: 1.0,       // no pose this long → "I can't see you — step back"
};

export { FREEZE_TIMELINE };
export const ANIMALS = ['flamingo', 'bear', 'frog', 'star', 'statue', 'bear'];

export function createFreezeGame({ tune, pace = {}, on = () => {}, rng = Math.random }){
  const P = { ...FREEZE_PACE, ...pace };
  const T = { ...tune, seenMin: P.seenMin };
  const J = createJudges(T);
  const S = { phase: 'idle', round: 0, until: 0, hold: null, stars: 0, skips: 0, judged: 0, results: [], lastSeen: -1e9, seen: null, t: 0, calib: null };

  const emit = (type, data = {}) => on(type, { ...data, round: S.round, phase: S.phase });
  const set = (phase, until) => { S.phase = phase; S.until = until; emit('phase', { until }); };
  const danceLen = () => P.danceS[0] + rng() * (P.danceS[1] - P.danceS[0]);

  function start(t){ S.t = t; J.startSample('still'); set('calib', t + P.calibS); }

  /* ── TIMELINE MODE (plan 2026-11-29 package A; pace.timeline = shared/music-engine.js FREEZE_TIMELINE). The phases come
     from the MUSIC CLOCK (Music.t(), song seconds) and the approved table - not from random danceS. Drive it with
     tick(t, mt): t = the page clock the frames carry (the judge's clock), mt = song seconds (null until the song starts).
     After the calibration the game emits 'musicstart' and waits for the page to start the song. Events (all carry `mt`):
       dance (a round begins: song start / hold-end + resultS) · card (T - 8 beats) · cue (T - 4 beats) · tick (x5) ·
       freeze (T; trick:true on the trick, final:true on #11) · trick · star | notyet | skip (T + hold) · end (131.6 s).
     The judge is the SAME Hold, its thresholds untouched; its hold length comes from the table and its t0 is the cut in
     page time (t - (mt - T)), so the grace and the window sit exactly on the audio cut. */
  const TL = P.timeline ? { list: P.timeline, sched: buildSchedule(P.timeline), q: [], k: 0, mt0: null, endS: P.endS ?? songEndS(P.timeline), windows: speakWindows(P.timeline) } : null;
  function tlBuild(){
    const q = [], sc = TL.sched, L = TL.list;
    q.push({ at: 0, type: 'dance', i: 0 });
    for (const c of sc.cards) q.push({ at: c.t, type: 'card', i: c.i });
    for (const c of sc.cues) q.push({ at: c.t, type: 'cue', i: c.i });
    for (const k of sc.ticks) q.push({ at: k.t, type: 'tick', i: k.i, n: k.n, hz: k.hz });
    for (const c of sc.cuts){ q.push({ at: c.at, type: 'freeze', i: c.i }); q.push({ at: c.end, type: 'result', i: c.i });
      const nx = L[c.i + 1]; if (nx){ const d = Math.min(c.end + P.resultS, nx.at - 0.001); if (d > c.end) q.push({ at: d, type: 'dance', i: c.i + 1 }); } }
    q.push({ at: TL.endS, type: 'end', i: L.length - 1 });
    const order = { result: 0, dance: 1, card: 2, cue: 3, tick: 4, freeze: 5, end: 6 };
    q.sort((a, b) => a.at - b.at || order[a.type] - order[b.type]);
    TL.q = q; TL.k = 0;
  }
  function tlTick(t, mt){
    if (S.phase === 'calib'){ if (t < S.until) return; J.stopSample(); S.calib = J.finishCalibration(); emit('calibrated', { thrMove: S.calib.thr.move });
      tlBuild(); S.phase = 'music'; emit('musicstart', { timeline: TL.list.length }); return; }
    if (mt == null || S.phase === 'end') return;
    while (TL.k < TL.q.length && TL.q[TL.k].at <= mt){ const e = TL.q[TL.k++]; tlEvent(e, t, mt); if (S.phase === 'end') return; }
  }
  function tlEvent(e, t, mt){
    const f = TL.list[e.i], animal = f.clip, late = +((mt - e.at) * 1000).toFixed(1), base = { i: e.i, at: +e.at.toFixed(3), mt: +mt.toFixed(3), lateMs: late, animal, trick: !!f.trick, final: !!f.final };
    if (e.type === 'dance'){ S.round = e.i + 1; S.hold = null; S.phase = 'dance'; S.until = Infinity; emit('phase', { until: f.at, ...base }); return; }
    if (e.type === 'card'){ emit('card', { ...base, inS: +(f.at - mt).toFixed(2) }); return; }
    if (e.type === 'cue'){ emit('cue', { ...base, inS: +(f.at - mt).toFixed(2) }); return; }
    if (e.type === 'tick'){ emit('tick', { ...base, n: e.n, hz: e.hz }); return; }
    if (e.type === 'freeze'){ S.round = e.i + 1; const tCut = t - (mt - f.at);
      S.hold = new Hold(J, tCut, f.hold, T); S.phase = 'freeze'; S.until = Infinity; emit('phase', { until: f.at + f.hold, ...base });
      if (f.trick) emit('trick', base);
      emit('freeze', { ...base, hold: f.hold, tCut: +tCut.toFixed(3) }); return; }
    if (e.type === 'result'){ if (S.phase === 'freeze' && S.hold) judge(t, { ...base, at: +(f.at + f.hold).toFixed(3) }); return; }
    if (e.type === 'end'){ finish(); }
  }

  function feed(frame, t){
    S.t = t;
    const k = toJudge(frame);
    if (k){ J.update(k, t); }
    if (S.phase === 'freeze' && S.hold) S.hold.feed(k && J.sw(k) ? k : null, t);
    const present = !!(k && J.sw(k));
    if (present) S.lastSeen = t;
    seenCheck(t);
  }
  function seenCheck(t){
    const seen = t - S.lastSeen < P.lostS;
    if (seen !== S.seen){ S.seen = seen; emit('seen', { seen }); }
  }

  function tick(t, mt = null){
    S.t = t; seenCheck(t);
    if (S.phase === 'idle' || S.phase === 'end') return;
    if (TL) return tlTick(t, mt);
    if (S.phase === 'dance' && !S.cued && P.cueS > 0 && t >= S.until - P.cueS){ S.cued = true; emit('cue', { animal: ANIMALS[(S.round - 1) % ANIMALS.length], inS: +(S.until - t).toFixed(2) }); }
    if (t < S.until) return;
    if (S.phase === 'calib'){ J.stopSample(); S.calib = J.finishCalibration(); emit('calibrated', { thrMove: S.calib.thr.move }); nextRound(t); return; }
    if (S.phase === 'dance'){ S.hold = new Hold(J, t, P.holdS, T); set('freeze', t + P.holdS); emit('freeze', { animal: ANIMALS[(S.round - 1) % ANIMALS.length] }); return; }
    if (S.phase === 'freeze'){ judge(t); return; }
    if (S.phase === 'result'){ if (S.round >= P.rounds) finish(); else nextRound(t); }
  }

  function nextRound(t){ S.round++; S.hold = null; const trick = P.trickRound && S.round === P.trickRound; S.cued = !!trick; set('dance', t + (trick ? P.trickS : danceLen())); if (trick) emit('trick', {}); }

  function judge(t, extra = null){
    const h = S.hold, res = h.result ?? h.finish();
    const seenFrac = h.frames ? h.seen / h.frames : 0;
    let outcome;
    if (res === 'noshow') { outcome = 'skip'; S.skips++; }                  // not seen ≥ 80% → never judged
    else { S.judged++; if (res === 'held') { outcome = 'star'; S.stars++; } else outcome = 'notyet'; }
    const r = { round: S.round, outcome, t0: +h.t0.toFixed(3), t1: +(h.t0 + h.dur).toFixed(3), hold: res, seen: +seenFrac.toFixed(3), frames: h.frames, maxE: +h.maxE.toFixed(3), thrMove: +J.st.thr.move.toFixed(3),
      /* 2026-11-27 evidence only (no judging change): WHEN the hold broke, seconds after the music stopped, and the grace the judge gave */
      brokeS: h.brokeAt != null ? +(h.brokeAt - h.t0).toFixed(2) : null, graceS: T.stopGraceS,
      /* plan package B: 'almost' (the judge's own result: broke late in the hold) is shown silver - the outcome stays notyet */
      almost: res === 'almost', ...(extra || {}),
      /* 2026-11-30 graded judge evidence: the gold line, when the energy went over it, an elbow/wrist that came or went, why silver */
      goldLine: +(J.st.thr.tight ?? J.st.thr.move).toFixed(3), tightS: h.tightAt != null ? +(h.tightAt - h.t0).toFixed(2) : null,
      edgeS: h.edgeHit != null ? +(h.edgeHit - h.t0).toFixed(2) : null, silverWhy: h.silverWhy || null, trace: h.trace || [] };
    S.results.push(r);
    if (TL){ S.phase = 'result'; S.until = Infinity; emit('phase', { until: null }); } else set('result', t + P.resultS);
    emit(outcome, r);
  }

  function finish(){
    S.phase = 'end';
    const summary = { rounds: S.results.length, stars: S.stars, skips: S.skips, judged: S.judged, medal: medalFor(S.stars, S.judged), results: S.results,
      silvers: S.results.filter(r => r.almost).length };
    emit('end', summary);
  }

  return { start, feed, tick, state: S, judges: J, pace: P, timeline: TL ? { list: TL.list, windows: TL.windows, sched: TL.sched, endS: TL.endS } : null };
}
