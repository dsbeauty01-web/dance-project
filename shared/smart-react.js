// shared/smart-react.js — 2026-12-13 (Energy v7 speed; Refael: "slow"). Her INSTANT reaction at the child's real last word, the rules of the
// skill nova-smart-reactions as one pure decision (test/kid_voice_test.mjs):
//   · fires on the page's own end-of-voice ('nova:kid-quiet', ~0.3-0.4 s after the last word) - not on the brain's kid_stopped (~0.9 s);
//     the brain's kid_stopped for the SAME turn is then ignored (one decision per turn), and is the fallback when there is no mic meter;
//   · only in a talk phase (wide), never over her voice, never before she is shown;
//   · a real sentence only: >= minVoiceS of voice (a one-word "yes" gets her answer, not a hum) and never at Ready (the answer IS a yes/no);
//   · never on the name turn (her answer says the name);
//   · not two turns in a row, and >= gapMs since the last one; clips rotated, never the same twice running;
//   · in HER voice: audio/react/s_* (gpt-realtime-2 shimmer 1.05, the LEAD_CORE young-girl line - beta/freeze4.html 2026-12-03).
// [CLI-FILL] minVoiceS 1.2 / gapMs 8000 = the skill's numbers; the clip set = the 'interest' sounds of the skill (Ooh / Mm-hm / Mmm /
// Uh-huh; 'Hmm' is the thinking sound for a question, not known at the last word, so not used here).
export const REACT = { minVoiceS: 1.2, gapMs: 8000, clips: ['ooh', 'mmhm', 'uhhuh', 'mmm'], dir: '../audio/react/s_' };

export function createSmartReact(opts = {}) {
  const R = { ...REACT, ...opts };
  const S = { last: -1e9, prevTurnHummed: false, lastClip: -1, turn: 0, decidedTurn: -1, n: 0 };
  return {
    S, R,
    newTurn() { S.turn++; },                                  // the child started talking (nova:hearing)
    /* ctx: { now, voiceS, src: 'local'|'server', wide, herOn, shown, step, awaitingName, enabled } -> { hum: url|null, why: [] } */
    decide(ctx) {
      const why = [];
      if (S.decidedTurn === S.turn) return { hum: null, why: ['decided at the last word already'], dup: true };
      S.decidedTurn = S.turn;
      if (ctx.enabled === false) why.push('off');
      if (!ctx.shown) why.push('she is not shown yet');
      if (!ctx.wide) why.push('not a talk phase');
      if (ctx.herOn) why.push('she is talking');
      if (!(ctx.voiceS >= R.minVoiceS)) why.push('short turn ' + (+ctx.voiceS || 0).toFixed(2) + ' s');
      if (ctx.step === 'READY') why.push('Ready: her answer is the reaction');
      if (ctx.awaitingName || ctx.step === 'NAME' || ctx.step === 'GREET') why.push('the name turn (her answer says it)');
      if (S.prevTurnHummed) why.push('hummed last turn');
      if (ctx.now - S.last < R.gapMs) why.push('< ' + R.gapMs / 1000 + ' s since the last');
      if (why.length) { S.prevTurnHummed = false; return { hum: null, why }; }
      let k = (S.lastClip + 1 + Math.floor((ctx.rand ?? Math.random()) * (R.clips.length - 1))) % R.clips.length;
      if (k === S.lastClip) k = (k + 1) % R.clips.length;
      S.lastClip = k; S.last = ctx.now; S.prevTurnHummed = true; S.n++;
      return { hum: R.dir + R.clips[k] + '.mp3', why: [] };
    },
  };
}
