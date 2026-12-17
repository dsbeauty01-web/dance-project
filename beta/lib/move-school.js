/* beta/lib/move-school.js — NOVA ENERGY DANCE · MOVE SCHOOL (plan docs/NOVA-ENERGY-DANCE-PLAN-v2-2026-12-05.md section 3).
   PURE (no DOM): the page (beta/energy.html) and the Node test (test/energy_test.mjs) run the same sequence.

   For each of the 3 moves (energy-game.js MOVES):
     name  2 s     the big word card over a STILL frame of Nova in the pose + her voice says the word (plan 3 "name it")
     show  clip    the clip of Nova doing it, normal speed, SILENT (no voice while her body moves); ends when the clip ends
     try   5 s     the child's turn: the move's light cue on the child; the move's detector watches (plan 3 "your turn")
     got   1.5 s   seen -> gold flash + "Yes! <WORD>!"          (plan 3 "got it 1-2 s")
     nice  1.5 s   not seen in 5 s -> soft sparkle + "Ooh, nice try!" and on (never "no")
   While the word cards show, the child is standing and listening: that is the CALM measure for the energy meter and the
   child's STANDING torso for GO LOW (plan 5 "calm level = the kid standing during the 3 name-it cards (~6 s total)").

   The clock: the page passes its own monotonic time (seconds) and whether the clip has ended (the clip is the clock of
   "show"). [CLI-FILL] showCapS: a clip that never reports its end moves on after its length + 1.5 s (logged). */
import { MOVES, createDetectors, createEnergy, bodyOf, quantile } from './energy-game.js';

export const SCHOOL = { nameS: 2.0, tryS: 5.0, gotS: 1.5, niceS: 1.5, showCapS: 1.5 };
export const SCHOOL_LINES = { got: { swing: 'Yes! SWING!', low: 'Yes! LOW!', sky: 'Yes! SKY!' }, nice: 'Ooh, nice try!' };

export function createMoveSchool({ moves = MOVES, opt = {} } = {}){
  const S = { i: -1, step: 'idle', at: 0, results: [], calm: [], standing: [], det: null, done: false };
  const E = createEnergy(opt);
  const go = (step, t, extra = {}) => { S.step = step; S.at = t; return { type: 'step', step, i: S.i, move: moves[S.i]?.id, ...extra }; };
  const M = {
    S, moves,
    start(t){ S.i = 0; return [go('name', t)]; },
    /* tick(t, { clipEnded }) -> events */
    tick(t, { clipEnded = false } = {}){
      const out = [], el = t - S.at, mv = moves[S.i];
      if (S.step === 'name' && el >= SCHOOL.nameS) out.push(go('show', t));
      else if (S.step === 'show' && (clipEnded || el >= (mv.cut[1] - mv.cut[0]) + SCHOOL.showCapS)){
        S.det = createDetectors(opt); const st = M.standingTorso(); if (st) S.det.setStanding(st);
        out.push(go('try', t, { why: clipEnded ? 'clip ended' : 'clip end not reported (cap)' })); }
      else if (S.step === 'try' && el >= SCHOOL.tryS){ S.results.push({ move: mv.id, seen: false, triedS: SCHOOL.tryS }); out.push(go('nice', t, { line: SCHOOL_LINES.nice })); }
      else if ((S.step === 'got' && el >= SCHOOL.gotS) || (S.step === 'nice' && el >= SCHOOL.niceS)){
        S.i++; if (S.i >= moves.length){ S.done = true; out.push(go('done', t, { results: S.results })); } else out.push(go('name', t)); }
      return out; },
    /* feed(frame, t, aspect) -> events (a 'got' when the move's detector fires in its try window) */
    feed(f, t, A){
      const e = E.feed(f, t, A), out = [];
      if (S.step === 'name' && E.n){ S.calm.push(e); const b = f ? bodyOf(f, A) : null; if (b && b.torso != null) S.standing.push(b.torso / b.sw); }
      if (S.step === 'try' && S.det){ const mv = moves[S.i];
        for (const ev of S.det.feed(f, t, A)) if (ev.move === mv.id){ S.results.push({ move: mv.id, seen: true, inS: +(t - S.at).toFixed(2), ev }); out.push(go('got', t, { line: SCHOOL_LINES.got[mv.id], ev })); break; } }
      return out; },
    progress(){ return S.step === 'try' && S.det ? S.det.progress[moves[S.i].id] : 0; },
    /* the child's standing torso (sw): the median of the card frames, outliers (turned, > 2.6 sw) left out */
    standingTorso(){ const r = S.standing.filter(x => x > 0.6 && x <= 2.6); return r.length >= 3 ? quantile(r, 0.5) : null; },
    calmSamples(){ return [...S.calm]; },
  };
  return M;
}
