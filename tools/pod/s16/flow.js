/* LIVE wait, the heart of the intro: returns { v, via } only when the CHILD decided (via 'tap' | 'kid' = his words | 'her' = her echo of
   what she heard). Every kid turn gets HER live answer. Quiet = a fixed-kind invitation. NO timeout: she never moves on alone. */
async function s16Wait(tapped, { step, nudge, onKid, onHer }){
  let seenK = kid.textAt, herAt = leadS.her.at || 0, lastKid = 0, quietFrom = performance.now(), n = 0;
  for (;;){ const now = performance.now(); let v = tapped();
    if (v) return { v, via: 'tap' };
    if (kid.textAt > seenK){ seenK = kid.textAt; lastKid = quietFrom = now; const t = kid.text;
      log('lead-kid', JSON.stringify({ step, text: t })); leadAnswer();     // LIVE: she answers whatever was said, decision or not
      if (onKid && (v = onKid(t))) return { v, via: 'kid' }; }
    if (leadS.her.at > herAt){ herAt = leadS.her.at; quietFrom = now;
      if (onHer && lastKid && now - lastKid < 9000 && (v = onHer(leadS.her.text))) return { v, via: 'her' }; }
    if (herV.on) quietFrom = now;                                         // the quiet clock starts when SHE has finished
    if (now - quietFrom > s16Gap(n) && (!lastKid || now - lastKid > 6000)){ quietFrom = now; n++; leadMake(nudge, { name: leadS.name || undefined, step }); }
    await sleep(60); } }
/* her live line after a kid turn: wait until it STARTS (up to startMs: her answers started 2.1-3.3 s after his words on pod sb06faj2k1d64l) and is heard to the end (cap) */
async function s16HerLine(startMs = 3500, capMs = 9000){ const tw = performance.now();
  while (performance.now() - tw < startMs && !herV.on) await sleep(40);
  while (herV.on && performance.now() - tw < capMs) await sleep(40);
  return performance.now() - tw; }
/* an exact line of the script in her voice; the step label is the step she is in (a label for the log - it never changes her goal) */
async function s16Exact(key, text, capMs = 10000){ leadLine(key, text, { step: leadS.step || 'S16' }); return leadPlayed(text, capMs); }
