// shared/kid-input.js — 2026-12-13. The child can always get a turn to Nova, in every game (Refael: "add text input to all games";
// a real girl in a cafe was NOT heard). One small module, mounted on the child's camera pane:
//   · "🎤 Tap and talk" — a big button. Tap = Nova listens NOW: the microphone is forced open (shared/nova-bridge.js tapTalk) and
//     the brain keeps that slice; tap again (or 6 s) = done. If the brain's voice detector made no turn of it, the brain
//     transcribes the slice itself and it becomes the child's turn (pod/rt_lk.py tap-talk). The button is the way through when the
//     voice detector misses a small voice in a loud room.
//   · "⌨️ Type" — a small box under the camera: whatever is typed becomes the child's turn exactly as if spoken (nova-bridge kidType ->
//     pod/rt_lk.py kid-type -> the same 'nova:kid' event, the same name catch / ready / chat path; typed "yes" = yes).
//   · askYes({ label }) — the big READY button for a yes/no question (the page decides what a press means).
//   · watchYesNo() — when one of HER lines is a yes/no question, a "👍 Yes!" chip shows for a few seconds; a tap types "Yes!".
//   · the turn clock: from the moment the child STOPPED (the brain's kid_stopped, or the Enter of a typed turn, or the end of a tap)
//     to HER first sound on this page — one 'reply-time' log line per turn, plus the turn's mic level ('kid-level').
// It never takes keyboard focus by itself; enable(false) (the dance) hides it and blurs it. Sizes [CLI-FILL]: lexi-ux-patterns
// "big tap targets for kids" (>= 64 px); QUESTION for Refael's eye.
import { kidType, tapTalk, onHerAudio, kidLastVoiceAt } from './nova-bridge.js';

const CSS = `
.kin{position:absolute;left:50%;bottom:1.6vh;translate:-50% 0;z-index:12;display:flex;align-items:center;gap:8px;max-width:96%;pointer-events:auto;font-family:Nunito,system-ui,sans-serif}
.kin[hidden]{display:none}
.kin .tap{min-height:64px;padding:0 20px;border-radius:999px;border:3px solid rgba(125,240,255,.85);background:rgba(8,20,34,.82);color:#7df0ff;font:800 clamp(16px,2.3vh,24px)/1 Nunito,system-ui;cursor:pointer;white-space:nowrap;touch-action:manipulation}
.kin .tap.on{background:#7df0ff;color:#08131f;box-shadow:0 0 0 6px rgba(125,240,255,.35),0 0 30px rgba(125,240,255,.8);animation:kinPulse 1s ease-in-out infinite}
@keyframes kinPulse{50%{scale:1.06}}
.kin form{display:flex;align-items:center;gap:4px;background:rgba(8,20,34,.75);border:2px solid rgba(215,205,240,.35);border-radius:999px;padding:3px 4px 3px 10px}
.kin label{font-size:16px;opacity:.85}
.kin input{width:clamp(80px,11vw,170px);border:0;outline:0;background:transparent;color:#fff;font:700 clamp(13px,1.8vh,17px) Nunito,system-ui}
.kin input::placeholder{color:rgba(255,255,255,.55)}
.kin form button{border:0;border-radius:999px;background:#ffc83d;color:#3a1d7a;font:800 14px Nunito,system-ui;padding:6px 10px;cursor:pointer}
.kin-yes{position:absolute;left:50%;bottom:calc(1.6vh + 78px);translate:-50% 0;z-index:13;display:none;font:800 clamp(26px,5.2vh,58px)/1 'Baloo 2',Nunito,system-ui;padding:.18em 1.1em;border-radius:999px;border:0;cursor:pointer;
  background:radial-gradient(circle at 35% 30%,#ffe27a,#ffc83d 45%,#ff9f1c);color:#3a1d7a;box-shadow:0 0 0 8px rgba(255,200,61,.3),0 0 50px rgba(255,200,61,.7);animation:kinBreathe 1.2s ease-in-out infinite}
.kin-yes.on{display:block}
@keyframes kinBreathe{50%{scale:1.06}}
.kin-note{position:absolute;left:50%;bottom:calc(1.6vh + 72px);translate:-50% 0;z-index:13;font:700 13px Nunito,system-ui;color:#ffd0a0;background:rgba(40,16,8,.85);padding:4px 10px;border-radius:10px;display:none}
.kin-note.on{display:block}`;

/* her yes/no questions: an auxiliary verb first, a question mark at the end ("Are you ready?", "Do you like to dance?", "Ready for our
   big fast dance?"). [CLI-FILL] the word list. */
export const YESNO_RE = /(^|[.!]\s+|,\s*)(are|do|does|did|can|could|will|would|want|wanna|is|was|have|shall|ready)\b[^?.!]*\?\s*$/i;
export const isYesNo = t => YESNO_RE.test(String(t || '').trim());

export function mountKidInput({ root, log = () => {}, step = () => '', active = () => true, offline = false, tapMaxMs = 6000, yesMs = 7000, timeTurns = true } = {}) {
  if (!root) throw new Error('kid-input: no root');
  if (!document.getElementById('kinCss')) { const st = document.createElement('style'); st.id = 'kinCss'; st.textContent = CSS; document.head.appendChild(st); }
  const bar = document.createElement('div'); bar.className = 'kin';
  bar.innerHTML = '<button type="button" class="tap">🎤 Tap and talk</button><form autocomplete="off"><label>⌨️</label><input type="text" maxlength="120" enterkeyhint="send" placeholder="Type" aria-label="Type to Nova"><button type="submit">➤</button></form>';
  const yes = document.createElement('button'); yes.type = 'button'; yes.className = 'kin-yes'; yes.textContent = 'READY!';
  const note = document.createElement('div'); note.className = 'kin-note';
  root.appendChild(bar); root.appendChild(yes); root.appendChild(note);
  const tapB = bar.querySelector('.tap'), form = bar.querySelector('form'), input = bar.querySelector('input');
  const S = { on: true, tap: false, tapT: 0, tapAt: 0, yesT: 0, yesFn: null, turns: [], open: null, noteT: 0 };
  const say = (text, ms = 2500) => { note.textContent = text; note.classList.add('on'); clearTimeout(S.noteT); S.noteT = setTimeout(() => note.classList.remove('on'), ms); };

  /* ── the turn clock (one line per turn): opened when the child stops, closed by her first sound ── */
  let herOn = false;
  /* a turn is timed only once she can answer (active(): her greeting has played out - a sound behind the curtain is not a turn) */
  const openTurn = (from, extra = {}) => { if ((herOn && from === 'voice') || !active()) return; S.open = { at: performance.now(), from, step: step(), ...extra }; S.open.serverAt = performance.now(); };
  addEventListener('nova:kid-drop', () => { if (S.open && S.open.from === 'voice') S.open = null; });     // a dropped sound gets no answer: not a turn
  /* 2026-12-13 (Energy v7 speed): a spoken turn is timed from the child's REAL last word - the last voiced microphone buffer on this page
     (nova-bridge kidLastVoiceAt) - not from the brain's turn decision, which comes ~0.9 s later (its VAD silence + the trip: pod
     347hbacwsjde0j run 1, recording 2.8 s vs log 1.85 s). serverLagMs = how late the brain's kid_stopped came; msFromServer = the old number.
     No voiced buffer in the last 3 s (no mic meter, tap-and-talk) = the old clock, marked clock:'server'. */
  addEventListener('nova:kid-stopped', e => { const now = performance.now(), lv = kidLastVoiceAt ? kidLastVoiceAt() : 0, real = lv > 0 && now - lv < 3000 && now >= lv;
    openTurn('voice', { voiceS: +e.detail || 0, ...(real ? { at: lv, serverLagMs: Math.round(now - lv), clock: 'last-word' } : { clock: 'server' }) }); });
  addEventListener('nova:kid-level', e => { log('kid-level', JSON.stringify({ step: step(), ...(e.detail || {}) })); if (S.open && S.open.from === 'voice') S.open.peakDb = e.detail?.peakDb; });
  onHerAudio({ ended: () => { herOn = false; } });
  onHerAudio({ playing: () => { herOn = true; if (!S.open) return; const ms = Math.round(performance.now() - S.open.at);
    if (ms < 15000){ const r = { step: S.open.step, ms, from: S.open.from, ...(S.open.voiceS != null ? { kidVoiceS: S.open.voiceS } : {}), ...(S.open.peakDb != null ? { peakDb: S.open.peakDb } : {}),
        ...(S.open.clock ? { clock: S.open.clock, msFromServer: Math.round(performance.now() - S.open.serverAt) } : {}), ...(S.open.serverLagMs != null ? { serverLagMs: S.open.serverLagMs } : {}) };
      S.turns.push(r); if (timeTurns) log('reply-time', JSON.stringify(r)); else log('reply-time-kin', JSON.stringify(r)); }
    S.open = null; } });
  /* a turn she never answered (a dropped noise, a step line, the dance) closes silently after 15 s - only her answers are timed */
  setInterval(() => { if (S.open && performance.now() - S.open.at > 15000) S.open = null; }, 1000);

  /* ── typed turns ── */
  function typed(text, how = 'typed') {
    const t = String(text || '').trim(); if (!t) return false;
    const ok = kidType(t);
    log('typed', JSON.stringify({ text: t, how, step: step(), sent: ok || offline ? true : false }));
    if (!ok){ if (offline){ dispatchEvent(new CustomEvent('nova:kid-src', { detail: { src: how, text: t } })); dispatchEvent(new CustomEvent('nova:kid', { detail: t })); }
      else { say('Nova is not connected yet…'); return false; } }
    openTurn(how); return true;
  }
  form.addEventListener('submit', e => { e.preventDefault(); const t = input.value; input.value = ''; typed(t); input.blur(); });
  input.addEventListener('keydown', e => e.stopPropagation());          // the game's own keys never see what is typed
  /* 2026-12-14 (Refael live: she asked his name again while he was typing it): a key in the box = the child is talking. The page reads
     window.kidTypingAt (and 'nova:kid-typing') so no re-ask / nudge / own answer goes out over a child who is typing. */
  input.addEventListener('input', () => { window.kidTypingAt = performance.now(); dispatchEvent(new CustomEvent('nova:kid-typing')); });
  input.addEventListener('focus', () => { window.kidTypingAt = performance.now(); });

  /* ── Tap and talk ── */
  function tapSet(on, why) {
    if (on === S.tap) return; S.tap = on; tapB.classList.toggle('on', on); tapB.textContent = on ? '🎤 Listening… tap when done' : '🎤 Tap and talk';
    const ok = tapTalk(on); clearTimeout(S.tapT);
    if (on){ S.tapAt = performance.now(); S.tapT = setTimeout(() => tapSet(false, 'max ' + tapMaxMs / 1000 + ' s'), tapMaxMs); }
    else if (why === 'tap' || /^max/.test(why)) openTurn('tap', { voiceS: +((performance.now() - S.tapAt) / 1000).toFixed(1) });   // only when the CHILD ended it
    log('tap-talk', JSON.stringify({ on, why, step: step(), connected: ok }));
    if (on && !ok) say('Nova is not connected yet…');
  }
  tapB.addEventListener('click', () => tapSet(!S.tap, 'tap'));
  addEventListener('nova:kid', () => { if (S.tap) tapSet(false, 'her turn came'); });

  /* ── the READY / yes button ── */
  function askYes({ label = 'READY!', onYes = null, ms = 0 } = {}) {
    yes.textContent = label; yes.classList.add('on'); S.yesFn = onYes; clearTimeout(S.yesT);
    if (ms) S.yesT = setTimeout(hideYes, ms);
    log('yes-button', JSON.stringify({ label, step: step() }));
    return hideYes;
  }
  function hideYes(){ yes.classList.remove('on'); S.yesFn = null; clearTimeout(S.yesT); }
  yes.addEventListener('click', () => { const f = S.yesFn; log('yes-button', JSON.stringify({ pressed: yes.textContent, step: step() })); hideYes(); if (f) f(); else typed('Yes!', 'yes-button'); });
  /* her own yes/no question -> the "👍 Yes!" chip (a press types "Yes!" - the same turn as saying it) */
  let watching = false;
  function watchYesNo(on = true) { watching = on; }
  addEventListener('nova:said', e => { if (!watching || !S.on || S.yesFn) return; const t = String(e.detail || ''); if (isYesNo(t)) askYes({ label: '👍 Yes!', ms: yesMs }); });
  addEventListener('nova:kid', () => { if (!S.yesFn && yes.classList.contains('on')) hideYes(); });

  function enable(on) { S.on = !!on; bar.hidden = !on; if (!on){ if (document.activeElement === input) input.blur(); if (S.tap) tapSet(false, 'disabled'); hideYes(); } log('kid-input', on ? 'on' : 'off (no focus taken)'); }
  /* the page took the turn (a step line answers it later, or the dance): this turn is not timed */
  function noAnswer(why = '') { if (S.open){ log('reply-skip', JSON.stringify({ step: S.open.step, from: S.open.from, why })); S.open = null; } }
  return { enable, typed, noAnswer, askYes, hideYes, watchYesNo, tap: tapSet, turns: S.turns, el: bar, input, yesBtn: yes, state: S };
}
