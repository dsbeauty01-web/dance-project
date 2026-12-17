/* THE CHALLENGE, on this game's own engine (his words: "take the game's css html effects, accurate, fun") */
async function s16Challenge(){
  leadStep('GO');                                                                      // no free answers while the challenge runs: timing first
  if (S16_GAME === 'freeze') return s16FreezeChallenge();
  /* Energy Groove: the gold bar (the game's own low-beat judge + effects) */
  await s16Exact('ch1', "Here's the challenge: go low, low, low, under the gold bar!");
  const bar = placeBar(); if (!bar) return 'nobar';
  const tArm = performance.now(), beat = createLowBeat({ bar }); DROP = { beat, armedAt: tArm }; beat.start(tArm); slideBar(bar);
  hint(bar.point === 'shoulders' ? '⬇ Duck under the bar!' : '⬇ Head under the bar!');
  let lowered = false;
  while (!DROP.won && performance.now() - tArm < 14000){
    if (!lowered && performance.now() - tArm > 7000){ lowered = true; const y = beat.raise(); lights.levelBar({ y, p: beat.progress() }); leadLine('lower', LEAD_L.lower, { step: 'GO' }); }
    await sleep(60); }
  const won = !!DROP.won; DROP.done = true; if (!won){ lights.levelBar(null); hint(null); }
  log('lead', 's16 bar challenge: ' + (won ? 'win' : 'pass'));
  if (won){ lights.levelBar(null); hint(null); }
  return won ? 'win' : 'pass'; }
/* FREEZE CHALLENGE = ONE REAL ROUND OF THE GAME (item 4, Refael: "use the freeze game for the music, the cues, the detection").
   The engine is the game's own (beta/lib/freeze-game.js createFreezeGame, non-timeline mode): its still-calibration, its 3 s warning
   before the stop, its Hold judge on his body with the measured thresholds, its star / not-yet / not-seen verdict. This function only
   DRESSES the engine's events with the game's own effects (card, speed glow, the song, the sting, ice on the body, the hold ring,
   snow + gold burst) and a big 3 - 2 - 1. Timeline: her one line (the judge learns his still body meanwhile) -> music 5.5 s, with
   3, 2, 1 over its last 3 s -> FREEZE (music cuts, sting, ice) -> 2.5 s hold -> the result is RETURNED, never spoken here.
   Any problem (song missing, an effect throws, no result in 20 s) = it throws -> script16Intro drops the challenge and she goes on. */
async function s16FreezeChallenge(){
  const song = window.__s16song = new Audio('../freezegame/animal-freeze-song.mp3'); song.volume = 0.55; song.preload = 'auto';
  let out = null, fail = null, over = false, fzAt = 0; const timers = [];
  song.addEventListener('error', () => { fail = fail || 'the challenge song did not load'; });
  const later = (ms, f) => timers.push(setTimeout(() => { try { f(); } catch (e) { fail = fail || String(e && e.message || e); } }, ms));
  const mini = createFreezeGame({ tune, pace: { rounds: 1, danceS: [5.5, 5.5], cueS: 3, holdS: 2.5, resultS: 0.2 }, on: (type, d) => { try {
    if (type === 'calibrated') log('lead', 's16 freeze challenge: calibrated on his still body, move bar ' + d.thrMove);
    if (type === 'phase' && d.phase === 'dance'){ card('Dance!', '💃'); lights.speedGlow(true); song.currentTime = 0;
      const p = song.play(); if (p && p.catch) p.catch(e => { fail = fail || 'the challenge song did not play: ' + String(e && e.message || e).slice(0, 60); }); }
    if (type === 'cue'){ card(TXT.animals.statue, EMO.statue); [3, 2, 1].forEach((n, i) => later(i * 1000, () => s16Count(String(n)))); }   // "three, two, one" over the music
    if (type === 'freeze'){ fzAt = performance.now(); s16Count('FREEZE!'); later(700, () => s16Count('')); song.pause(); sting(); lights.speedGlow(false); lights.ice(true); card('FREEZE!', '🧊'); }
    if (type === 'star' || type === 'notyet' || type === 'skip')
      log('judge', 's16 freeze challenge ' + JSON.stringify({ outcome: d.outcome, hold: d.hold, seen: d.seen, frames: d.frames, maxE: d.maxE, thrMove: d.thrMove, brokeS: d.brokeS, almost: d.almost }));
    if (type === 'star'){ out = 'held'; ring(1, true); lights.ice(false); lights.snow('nose'); lights.burst('nose', 'gold'); }
    if (type === 'notyet') out = d.almost ? 'almost' : 'moved';
    if (type === 'skip') out = 'noshow';
    if (type === 'end') over = true;
  } catch (e) { fail = fail || String(e && e.message || e); } } });
  window.__s16fz = (frame, t) => { try { mini.feed(frame, t); } catch (e) { fail = fail || String(e && e.message || e); } };   // his real body, every camera frame
  mini.start(performance.now() / 1000);                                                 // the judge learns his still body while she explains
  await s16Exact('ch1', "Here's the challenge: dance with the music! When I count three, two, one - freeze like a statue!", 16000);   // robot 2026-12-17: 10 s was too short (reply delay + a 6 s line) -> a backup fired
  const iv = setInterval(() => { try { mini.tick(performance.now() / 1000); if (fzAt && !out) ring(Math.min(1, (performance.now() - fzAt) / 2500), false); }
    catch (e) { fail = fail || String(e && e.message || e); } }, 50);
  try { const t0 = performance.now(); while (!over && !fail && performance.now() - t0 < 20000) await sleep(40); }
  finally { clearInterval(iv); timers.forEach(clearTimeout); }
  if (fail || !out){ s16ChallengeOff(); throw new Error('freeze challenge: ' + (fail || 'no result in 20 s')); }
  await sleep(out === 'held' ? 700 : 200);                                              // the gold burst is seen before the screen is cleared
  s16ChallengeOff(); log('lead', 's16 freeze challenge: ' + out);
  return out; }
/* everything a challenge may have left on screen, off - used when a challenge is dropped mid-way (live first) */
function s16ChallengeOff(){ window.__s16fz = null; s16Count(''); const off = [() => card(null), () => ring(null), () => lights.ice(false), () => lights.iceDeep(0), () => lights.speedGlow(false), () => lights.levelBar(null), () => hint(null), () => { if (typeof DROP !== 'undefined' && DROP) DROP.done = true; }];
  for (const f of off){ try { f(); } catch (e) {} } try { window.__s16song && window.__s16song.pause(); } catch (e) {} }
