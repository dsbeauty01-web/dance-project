/* ── SCRIPT16 v3 (Refael 2026-12-17 01:00 - his flow, word for word where it must be, LIVE everywhere else) ──
   v4 logic pass (2026-12-17, items 1-2-3; source of truth = tools/pod/s16/*.js, spliced by tools/pod/s16/build.py, tested by
   tools/pod/s16/test.mjs - never edit this block in the page by hand):
   1. greet  "Hi! I'm Nova, your AI dance teacher! What's your name?"            (the ONE fixed opening line)
   2. NAME   her live answer: "<name>! Cool name!" + her two games (Freeze / Energy Groove)   -> waits for the pick
      PICK   words | her own echo | a tap  -> "<Game> it is!" (hers live; by tap: the page's line, so a tap is never silent)
      (other game's page? opened only AFTER her cheer is heard to the end; that page does NOT greet again - its first line is the question)
      CHOICE "wanna try a little <game> challenge first, or play the game?"  words | her echo | a tap
        challenge -> the challenge -> READY "Ready for the game? Say go, or tap Go!" -> go (voice or tap) -> the game
        game      -> straight to the game (choosing the game IS the go - no second "ready?")
   3. she waits for the child in EVERY step: NO timeout, no auto-pick, no auto-start; quiet = she invites again (longer and
      longer gaps, 9 s -> 30 s), and an invitation can only be one of the brain's fixed nudge kinds - it can never explain a game. */
const S16 = Q.get('script') === '16';
const S16_GAME = /energy7/.test(location.pathname) ? 'energy' : 'freeze';
const S16_NAME = { freeze: 'Freeze', energy: 'Energy Groove' };
const S16_SHORT = { freeze: 'Freeze', energy: 'Groove' };
/* arriving from the other game's page: the pick is in the URL, the name stays in this tab's session store (never in a URL) */
const S16_PICK0 = S16 && Q.get('pick') === S16_GAME ? S16_GAME : null;
const S16_KID0 = (() => { if (!S16_PICK0) return null; try { const o = JSON.parse(sessionStorage.getItem('s16kid') || 'null');
  return o && Date.now() - o.at < 120000 && typeof o.name === 'string' ? o.name.replace(/[^\p{L} '-]/gu, '').slice(0, 20) || null : null; } catch (e) { return null; } })();
const s16ChoiceQ = (name, game) => (name ? name + ', wanna' : 'Wanna') + ' try a little ' + S16_SHORT[game] + ' challenge first, or play the game?';
/* the arriving page's FIRST line replaces the greeting everywhere the page waits for "the greeting" (no second "what's your name?") */
if (S16_PICK0) LEAD_L.greet = S16_NAME[S16_PICK0] + '! ' + s16ChoiceQ(S16_KID0, S16_PICK0);
const S16_STEP0 = S16_PICK0 ? 'CHOICE' : 'NAME';             // her goal while that first line plays
const s16 = { tap: null, choice: null, go: false };
function s16Bar(kind){                                   // one button row for every question: 'pick' | 'choice' | 'go' | null
  let b = document.getElementById('s16pick');
  if (!b){ b = document.createElement('div'); b.id = 's16pick';
    b.style.cssText = 'position:fixed;left:50%;bottom:9%;transform:translateX(-50%);display:none;gap:18px;z-index:60'; document.body.appendChild(b); }
  b.innerHTML = ''; if (!kind){ b.style.display = 'none'; return; }
  const btn = (label, color, fn) => { const x = document.createElement('button'); x.textContent = label;
    x.style.cssText = 'font:800 30px system-ui,sans-serif;padding:16px 34px;border:0;border-radius:999px;color:#1d1240;background:' + color + ';box-shadow:0 8px 30px #0008;cursor:pointer';
    x.onclick = () => { fn(); log('s16', 'tapped ' + label); }; b.appendChild(x); };
  if (kind === 'pick'){ btn('⚡ Energy Groove', '#ffb020', () => s16.tap = 'energy'); btn('❄️ Freeze', '#7fd8ff', () => s16.tap = 'freeze'); }
  if (kind === 'choice'){ btn('🏆 Challenge', '#ffd84d', () => s16.choice = 'challenge'); btn('🎵 Play the game', '#8ef0b0', () => s16.choice = 'game'); }
  if (kind === 'go') btn('▶ GO!', '#8ef0b0', () => s16.go = true);
  b.style.display = 'flex'; }
function s16Count(t){ let d = document.getElementById('s16count');
  if (!d){ d = document.createElement('div'); d.id = 's16count';
    d.style.cssText = 'position:fixed;left:50%;top:42%;transform:translate(-50%,-50%);font:900 120px system-ui,sans-serif;color:#ffc83d;text-shadow:0 6px 40px #000c;z-index:61;pointer-events:none;display:none;text-align:center';
    document.body.appendChild(d); }
  d.textContent = t || ''; d.style.display = t ? 'block' : 'none'; }
