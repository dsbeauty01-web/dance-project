async function script16Intro(tAsk){
  const step = (st, nm) => { leadS.step = st; leadS.t[st] = Math.round(performance.now() - tAsk); leadStep(st, nm || null); log('lead', 's16 step ' + st); };
  let name = S16_KID0, pick = S16_PICK0, via = 'page';
  log('lead', 'first line played=' + await leadPlayed(LEAD_L.greet, 15000));             // the greeting - or, on the page he was sent to, the question
  if (!pick){
    /* NAME, live. Done when the page caught a name, OR he already named a game, OR her own answer offered the two games
       (she heard a name the page's ear could not spell - she goes on, so the page goes on WITH her, never against her). */
    step('NAME');
    const rN = await s16Wait(() => leadS.name || s16.tap, { step: 'NAME', nudge: 's16quiet',
      onKid: t => { const p = s16Pick(t); if (p) return p; const n = !/\?\s*$/.test(t) ? catchName(t, { asked: true }) : null; if (n) leadS.name = n; return n; },
      onHer: h => s16Both(h) ? 'offered' : null });
    name = leadS.name || null; if (rN.v === 'freeze' || rN.v === 'energy'){ pick = rN.v; via = rN.via; }
    log('lead', 's16 name step done: ' + JSON.stringify({ name, how: rN.via, v: rN.v === name ? 'name' : rN.v }));
    if (!pick && rN.via === 'kid'){                         // her "cool name! two games..." is said under the NAME goal and heard to the end
      const k0 = kid.textAt; await s16HerLine();            // BEFORE her goal changes (a goal swapped under her answer would skip the two games)
      if (kid.textAt > k0){ const p = s16Pick(kid.text); if (p){ pick = p; via = 'kid'; await s16HerLine(); } } }   // he picked while she was still offering
    if (!pick){ step('PICK', name); s16Bar('pick'); const kP0 = kid.textAt;      // a pick said while her offer line is still playing counts (robot 2026-12-18 pod kyefg16y6eknpy: it was lost, she asked 5 more times)
      /* 2026-12-17 polish: the other game's page is fetched NOW, while he thinks, so the jump after his pick loads from the cache */
      try { const o = S16_GAME === 'freeze' ? 'energy7' : 'freeze4'; for (const h of [o, o + '.html']){ const l = document.createElement('link'); l.rel = 'prefetch'; l.href = location.pathname.replace(/(freeze4|energy7)(\.html)?$/, h); document.head.appendChild(l); } } catch (e) {}
      /* SAFETY NET in code, not in her prompt (real model 2026-12-17, 1 run in 8: she loved the name and asked "do you dance at home?"
         instead of offering the games): the two games are ALWAYS offered - if her own line did not name both, the page asks for the line. */
      { const tw = performance.now(); while (!s16Both(leadS.her.text) && performance.now() - tw < 2500) await sleep(60); }   // her words arrive just after her voice (robot 2026-12-17: the offer went out twice)
      if (!s16Both(leadS.her.text) || rN.via !== 'kid' && rN.via !== 'her'){ log('lead', 's16: her line did not offer the two games - the offer line goes out');
        await s16Exact('offer', "I've got two games - Freeze, or Energy Groove! Which one do you wanna try?", 9000); }
      const pE = !s16.tap && kid.textAt > kP0 && s16Pick(kid.text);
      const rP = pE ? { v: pE, via: 'early' } : await s16Wait(() => s16.tap, { step: 'PICK', nudge: 's16pickq', onKid: s16Pick, onHer: s16Echo }); pick = rP.v; via = rP.via; }
    s16Bar(null); leadS.pick = pick; log('lead', 's16 pick ' + pick + ' via ' + via + ' (name ' + (name || '-') + ')');
    if (via === 'tap') await s16Exact('pick', S16_SHORT[pick] + ' it is! Woo!', 7000);      // a tap is never silent
    else if (via === 'kid') await s16HerLine();                                             // her live cheer starts... and is heard to the end
    /* via 'her': the cheer the page just read IS her line - it is heard to the end below */
    { const tw = performance.now(); while (herV.on && performance.now() - tw < 7000) await sleep(40); }
    if (pick !== S16_GAME){                                  // the other game's page: a clean scene change AFTER her cheer, never mid-talk
      s16Count((pick === 'energy' ? '⚡ ' : '❄️ ') + S16_NAME[pick]);
      const u = new URL(location.href); u.pathname = u.pathname.replace(/(freeze4|energy7)(\.html)?$/, pick === 'energy' ? 'energy7' : 'freeze4');
      u.searchParams.set('pick', pick); u.searchParams.set('rc', '1'); u.searchParams.set('autostart', '1');   // robot 2026-12-17: the new page sat on its Play screen - no second tap u.searchParams.delete('kidname');
      try { if (name) sessionStorage.setItem('s16kid', JSON.stringify({ name, at: Date.now() })); else sessionStorage.removeItem('s16kid'); } catch (e) {}
      log('lead', 's16: opening the ' + pick + ' game ' + u.pathname); await sleep(350); location.href = u.toString(); await new Promise(() => {}); }
  }
  leadS.name = name; leadS.pick = pick;
  /* CHOICE: a little challenge first, or the game (words, her echo, or a tap) */
  step('CHOICE', name); s16Bar('choice');
  const kC0 = kid.textAt;                                    // the same for the choice: words said while she is still asking are never lost
  if (!S16_PICK0) await s16Exact('choice', s16ChoiceQ(name, pick), 12000);                  // (the arriving page already asked it as its first line)
  const cE = !s16.choice && kid.textAt > kC0 && s16Choice(kid.text);
  const rC = cE ? { v: cE, via: 'early' } : await s16Wait(() => s16.choice, { step: 'CHOICE', nudge: 's16choice', onKid: s16Choice, onHer: s16ChoiceEcho });
  const choice = rC.v; s16Bar(null); log('lead', 's16 choice ' + choice + ' via ' + rC.via);
  if (rC.via === 'kid') await s16HerLine(); else { const tw = performance.now(); while (herV.on && performance.now() - tw < 6000) await sleep(40); }
  if (choice === 'challenge'){
    if (rC.via === 'tap') await s16Exact('chgo', "Challenge! Let's go!", 6000);
    /* LIVE FIRST (Refael 01:27: "if a challenge causes a problem, ditch it - the script is secondary to the live"):
       the challenge can never hold her. An error or 40 s without an end = it is dropped, logged, and she simply goes on talking. */
    let res = 'dropped';
    try { res = await Promise.race([s16Challenge(), sleep(40000).then(() => 'dropped')]); }
    catch (e) { log('lead', 's16 CHALLENGE DROPPED (error): ' + String(e && e.message || e).slice(0, 120)); }
    if (res === 'dropped'){ log('lead', 's16 challenge dropped - live goes on'); try { s16ChallengeOff(); } catch (e) {} }
    leadS.challenge = res;
    /* HER REACTION, live, two beats (Refael 01:26: "she never waits for the judge"):
       beat 1 goes out the moment the challenge ends - a happy general line that needs no verdict;
       beat 2 is the verdict in HER words - did it: an amazing freeze / did not: a nice freeze, almost a statue (praise both ways,
       never a negative word) / not seen: no verdict at all. Then the exact invitation line. He answers by voice or the button. */
    const kindR = /^(held|win)$/.test(res) ? 's16chwin' : /^(noshow|nobar)$/.test(res) ? 's16chunseen' : res === 'dropped' ? 's16chskip' : 's16chnice';
    log('lead', 's16 challenge result ' + res + ' -> ' + kindR);
    step('READY', name);
    const kGo0 = kid.textAt;                                 // a "go" said while she is still reacting or inviting counts (never lost)
    if (res !== 'dropped') await leadPlayed(leadMake('s16chdone', { step: 'READY' }), 7000);                        // beat 1, at once (heard to the end: beat 2 never cuts it)
    s16Bar('go');
    await leadPlayed(leadMake(kindR, { name: name || undefined, step: 'READY' }), 12000);    // beat 2: the verdict, hers (no invitation in it)
    /* the invitation is the script's exact line: it INVITES ("say go"), she never sounds like she starts the game herself
       (2026-12-17: her own verdict ended "Ready for the real game? Go!" in Refael's play and twice for the robot) */
    await s16Exact('ready', "Ready for the real game? Say go, or tap Go!", 9000);
    const rG = kid.textAt > kGo0 && s16Go(kid.text) ? { v: true, via: 'early' }
      : await s16Wait(() => s16.go, { step: 'READY', nudge: 's16go', onKid: t => s16Go(t), onHer: h => s16GoEcho(h) });
    s16Bar(null); if (rG.via === 'kid') await s16HerLine();
    leadStep('GO'); leadS.step = 'GO';
    await s16Exact('fun3', "Woo! Let's get ready!", 8000);
  } else {                                                  // "the game": his choice IS the go
    leadStep('GO'); leadS.step = 'GO';
    await s16Exact('fun3', rC.via === 'tap' ? "Game time! Let's get ready!" : "Let's get ready!", 8000);
  }
  leadStep('GAME'); leadS.step = 'GAME'; log('lead', 's16 done: first line -> game ' + Math.round(performance.now() - tAsk) + ' ms, pick ' + pick + ', choice ' + choice + ', name ' + (name || '-'));
  return 'pass';
}
