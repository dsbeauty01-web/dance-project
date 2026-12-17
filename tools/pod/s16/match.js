/* ── the ears of the page: pure functions, unit-tested (tools/pod/s16/test.mjs) on the real transcripts of 2026-12-17 ──
   RULE: the page decides only on a CLEAR word. A "no / not / don't" in the turn, both games in one turn, or a question = no decision:
   she answers live and her own echo (she heard the sound itself) or the next turn decides. Never a guess. */
const s16Neg = t => /\b(no|not|nope|don'?t|never|neither|wait|stop)\b/.test(t);
const s16Pick = t => { t = String(t || '').toLowerCase(); if (s16Neg(t) || /\?\s*$/.test(t)) return null;
  const f = /\bfree[sz]|\bfroze/.test(t), e = /\benerg|\benerj|\bgroov/.test(t); return f === e ? null : (f ? 'freeze' : 'energy'); };
/* HER lines: a real '?' ANYWHERE in her line = she is still asking, nothing is decided (real model 2026-12-17: "Freeze? Okay." must
   never count as his pick). She may open with her own little word ("No way! Game time!") - the key word counts anywhere in the line. */
const s16Asks = t => /\?(?!!)/.test(t);                 // "Freeze?!" is her excited echo, not a question; "Freeze? Okay." is a question
const s16Echo = t => { t = String(t || ''); if (s16Asks(t)) return null;
  const f = /free[sz]/i.test(t), e = /energ|groov/i.test(t); return f === e ? null : (f ? 'freeze' : 'energy'); };
const s16Both = t => /free[sz]/i.test(String(t || '')) && /energ|groov/i.test(String(t || ''));   // her line offered the two games
const s16Choice = t => { t = String(t || '').toLowerCase(); if (s16Neg(t) || /\?\s*$/.test(t)) return null;
  const c = /challeng/.test(t), g = /\bgame\b|\bplay\b|\bjump|\bskip\b|\bstraight\b|\bdance\b/.test(t);
  if (c !== g) return c ? 'challenge' : 'game';
  return !c && /\btry\b|\bpracti[cs]e\b|\bwarm.?up\b/.test(t) ? 'challenge' : null; };
const s16ChoiceEcho = t => { t = String(t || ''); if (s16Asks(t)) return null;
  const c = /\bchallenge\b/i.test(t), g = /\bgame time\b/i.test(t); return c === g ? null : (c ? 'challenge' : 'game'); };
const s16Go = t => { t = String(t || '').toLowerCase(); return !s16Neg(t) && !/\?\s*$/.test(t) && /\b(go|yes|yeah|yep|yup|ready|start|ok|okay|sure|let'?s)\b/.test(t); };
const s16GoEcho = t => { t = String(t || ''); return !s16Asks(t) && /\blet'?s go\b/i.test(t) && !/\bsay go\b|\bwhen you'?re ready\b|\btap\b/i.test(t); };
const s16Gap = n => Math.min(30000, 9000 + n * 4000);     // quiet -> she invites again after 9, 13, 17 ... 30 s, for as long as it takes
