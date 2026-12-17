/* THE CHALLENGE, on this game's own engine (his words: "take the game's css html effects, accurate, fun") */
async function s16Challenge(){
  leadStep('GO');                                                                      // no free answers while the challenge runs: timing first
  if (S16_GAME === 'freeze'){
    await s16Exact('ch1', "Here's the challenge: dance with the music, and when it stops, freeze like a statue!");
    const J = createJudges(tune), T = { ...tune, seenMin: 0.8 }; let hold = null, t0 = 0, res = null, lastT = performance.now() / 1000;
    const song = window.__s16song = new Audio('../freezegame/animal-freeze-song.mp3'); song.volume = 0.55;
    window.__s16fz = (k, t) => { lastT = t; J.update(k, t); if (hold){ const r = hold.feed(k, t); ring(Math.min(1, (t - t0) / 2.5), false);
      lights.iceDeep(Math.min(1, (t - t0) / 2.5)); if (r) res = r; } };
    card('Dance!', '💃'); lights.speedGlow(true); song.play().catch(() => {});
    await sleep(4500);
    song.pause(); lights.speedGlow(false); card('FREEZE!', '🧊'); lights.ice(true, { deep: 0 });
    await sleep(80); t0 = lastT; hold = new Hold(J, t0, 2.5, T);
    { const tw = performance.now(); while (!res && performance.now() - tw < 3400) await sleep(40); }
    if (!res && hold) res = hold.finish(); window.__s16fz = null; card(null); log('lead', 's16 freeze challenge: ' + res);
    if (res === 'held'){ ring(1, true); lights.flash('aboveHead'); setTimeout(() => { lights.snow('aboveHead'); lights.burst('aboveHead', 'gold'); }, 60);
      await sleep(500); ring(null); lights.ice(false); }
    else { ring(null); lights.ice(false); lights.iceDeep(0); }
    return res; }                                           // the result is REPORTED, never spoken here: her reaction is hers, live (script16Intro)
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
/* everything a challenge may have left on screen, off - used when a challenge is dropped mid-way (live first) */
function s16ChallengeOff(){ window.__s16fz = null; s16Count(''); const off = [() => card(null), () => ring(null), () => lights.ice(false), () => lights.iceDeep(0), () => lights.speedGlow(false), () => lights.levelBar(null), () => hint(null), () => { if (typeof DROP !== 'undefined' && DROP) DROP.done = true; }];
  for (const f of off){ try { f(); } catch (e) {} } try { window.__s16song && window.__s16song.pause(); } catch (e) {} }
