/* test/energy2_test.mjs — offline checks of Energy Dance 2 (beta/lib/energy2-game.js) on recorded keypoints, fake clock.
   node test/energy2_test.mjs            (exit 1 on any failed check; prints the measured numbers for the build doc)
   Clips: test/clips/*.json (README there). cafe-close = Refael's café screenshot 2026-12-06 (right half, slow drift + noise,
   10 s, MoveNet via tools/dance_extract.mjs) - head and shoulders only, the situation of his failed play. */
import { readFileSync } from 'node:fs';
import { createBodyCheck, partsSeen, createScore, createMoves, createDetectors2, cueSchedule, novaOnsets, novaFires, createReactions, createEnergy, createArmEnergy, createWordLane, starsFor, SONG, SC, MV, CLOSE, WORD, bodyOf } from '../beta/lib/energy2-game.js';
import { createDetectors } from '../beta/lib/energy-game.js';

const clip = n => JSON.parse(readFileSync(new URL(`./clips/${n}.json`, import.meta.url)));
/* girl-cam15 = the test girl exactly as Run A's fake camera shows her (640x480, mirrored, 15 fps); nova-dance-15 = Nova's own
   dance at 15 fps (centre crop) - tools/dance_extract.mjs <video> <out> 15 wasm, 2026-12-06 (the live page tracks ~10-15 fps) */
const ref = JSON.parse(readFileSync(new URL('../media/nova-dance-ref.json', import.meta.url)));
let fails = 0; const check = (ok, msg) => { console.log((ok ? '  ok   ' : '  FAIL ') + msg); if (!ok) fails++; };
const fps = r => r.fps || 30;
const frameAt = (r, t) => { const F = r.frames, d = F.length / fps(r); const u = ((t % d) + d) % d; return F[Math.min(F.length - 1, Math.floor(u * fps(r)))]; };

/* ── 1. BODY CHECK ── */
console.log('\n1. BODY CHECK (pass = head+shoulders+hips+knees 1.5 s; close mode after 15 s with only the upper body)');
function runCheck(name, secs = 20){
  const r = clip(name), A = r.h / r.w, B = createBodyCheck(); let st, t = 0; const dt = 1 / fps(r), hints = {};
  for (; t < secs; t += dt){ st = B.feed(frameAt(r, t), t, A); hints[st.hint] = (hints[st.hint] || 0) + 1; if (st.done) break; }
  const top = Object.entries(hints).sort((a, b) => b[1] - a[1]).map(([k, v]) => k + ':' + v).join(' ');
  return { name, pass: st.pass, close: st.closeMode, at: +t.toFixed(2), anklesSeen: B.S.anklesSeen, hints: top };
}
for (const n of ['frozen-body', 'still-sway', 'dance-hype', 'dance-kid-mirrored', 'pose-armsup', 'doc-off-side', 'doc-too-far', 'edge/dance-hype.too-far', 'edge/frozen-body.dark']){
  const r = runCheck(n); check(r.pass && !r.close && r.at <= 4, `${n.padEnd(26)} PASS at ${r.at}s ankles ${r.anklesSeen} (${r.hints})`); }
for (const n of ['cafe-close', 'refael-freeze-round-2026-10-19', 'doc-too-close', 'doc-half-body', 'edge/dance-hype.half-body', 'edge/dance-hype.too-close']){
  const r = runCheck(n); check(!r.pass && r.close && r.at >= 15 && /^back/.test(r.hints), `${n.padEnd(26)} NO pass; hint "step back" (${r.hints}); CLOSE MODE at ${r.at}s`); }
{ const r = runCheck('empty-room'); check(!r.pass && !r.close, `empty-room                 nobody: no pass, no close mode (${r.hints})`); }
{ /* the café frame itself: what the gate sees */
  const r = clip('cafe-close'), A = r.h / r.w, s = partsSeen(r.frames[50], A);
  check(s.head && s.shoulders && !s.hips && !s.knees, `cafe-close frame 50: head ${s.head} shoulders ${s.shoulders} hips ${s.hips} knees ${s.knees} (MoveNet put hips at y 1.05 c 0.40 = outside the picture)`); }

/* ── 2. NOVA'S POSE TRACK -> the move cards ── */
console.log('\n2. MOVE CARDS from Nova\'s own track (media/nova-dance-ref.json)');
const cards = cueSchedule(ref);
console.log('  cards: ' + cards.map(c => `${c.move.toUpperCase()}@${c.at}(in ${c.showAt})`).join('  '));
check(cards.some(c => c.move === 'swing' && Math.abs(c.at - 28.2) < 0.7), 'first SWING card at ~0:28 (plan 10 #2)');
check(cards.some(c => c.move === 'low' && Math.abs(c.at - 34.6) < 0.7), 'GO LOW card at ~0:35');
check(cards.some(c => c.move === 'sky' && Math.abs(c.at - 103.7) < 0.7), 'SKY card at ~1:43');
check(cards.filter(c => c.move === 'sky').length >= 2, `fix 2: one-hand SKY - Nova's raised hands give more SKY cards (${cards.filter(c => c.move === 'sky').map(c => c.at).join(', ')})`);
check(cards.every((c, i) => !i || c.at - cards[i - 1].at >= 3), 'no two cards closer than 3 s (cue density)');
check(cards.every(c => c.at >= SONG.meterFrom && c.at <= SONG.meterTo), 'cards only inside 22-144 s');

/* ── 3. THE SONG, simulated: a clip as the child, synced to song time; calm from a body-check hold ── */
console.log('\n3. THE SONG (meter 22-144 s). Fix 4 - stars from EFFORT (song-average of (energy - 0.45) / (2.0 - 0.45), 0..1): 2 stars >= 0.07, 3 >= 0.5 + a FIRE');
function song(name, { close = false, synced = false, from = SONG.meterFrom, ownCalm = false } = {}){
  const r = clip(name), A = r.h / r.w, dt = 1 / fps(r), E = close ? createArmEnergy() : createEnergy(), Sc = createScore({ closeMode: close }), Mv = createMoves(close), bon = { swing: 0, low: 0, sky: 0, jump: 0 }, at = { swing: [], low: [], sky: [], jump: [] };
  /* calm = the child standing still in the body check: the clip's own first 1.5 s only for the clips that ARE standing
     (ownCalm); a dancing clip gets the default (a dancer's first 1.5 s is not "standing still") */
  const calm = [], E0 = close ? createArmEnergy() : createEnergy();
  if (ownCalm) for (let t = 0; t < 1.5; t += dt){ const f = frameAt(r, synced ? from - 1.5 + t : t); const e = E0.feed(f, t, A); if (t > 0.4) calm.push(e); }
  const cal = Sc.setCalm(calm); Mv.setBase(Array.from({ length: 10 }, (_, i) => frameAt(r, i * dt)), A);
  let maxLevel = 0, pausedS = 0;
  for (let t = from; t < SONG.meterTo; t += dt){
    const f = frameAt(r, synced ? t : t - from), seen = !!(f && bodyOf(f, A)), e = seen ? E.feed(f, t, A) : null;
    const k = Sc.tick(e, seen, dt, t); if (k.paused) pausedS += dt; maxLevel = Math.max(maxLevel, k.level);
    for (const ev of Mv.feed(f, t, A)){ bon[ev.move]++; at[ev.move].push(+t.toFixed(1)); }
  }
  return { name, calm: cal.calm, full: +Sc.S.full.toFixed(2), raised: Sc.S.raised, share: +Sc.share().toFixed(3), effort: +Sc.effort().toFixed(3), fires: Sc.S.fires, stars: Sc.stars(), fill: Sc.starFill().map(x => +x.toFixed(2)), bon, at, pausedS: +pausedS.toFixed(1) };
}
const R = {};
const BAND = { 'frozen-body': 1, 'still-sway': 1, 'repo-idle-sway': 1, 'repo-dance-sub': 2, 'repo-dance-active': 2, 'upperbody': 2, 'nova-dance-15': 3, 'girl-cam15': 3, 'dance-kid-mirrored': 3, 'dance-hype': 3, 'repo-dance-hype': 3 };
const WHAT = { 'frozen-body': 'still (frozen)', 'still-sway': 'still (standing sway)', 'repo-idle-sway': 'still (idle sway)', 'repo-dance-sub': 'light dance', 'repo-dance-active': 'medium dance', 'upperbody': 'medium (arms routine)',
  'nova-dance-15': "NOVA'S OWN dance", 'girl-cam15': 'the test girl (Run A camera)', 'dance-kid-mirrored': 'the test girl (5 fps)', 'dance-hype': 'energetic', 'repo-dance-hype': 'energetic' };
for (const n of Object.keys(BAND)){ const synced = /girl|nova|kid/.test(n);
  const x = R[n] = song(n, { synced, from: synced ? 0 : SONG.meterFrom, ownCalm: BAND[n] === 1 });
  console.log(`  ${(n + ' (' + WHAT[n] + ')').padEnd(46)} effort ${String(x.effort).padEnd(5)} FIRE ${x.fires} stars ${x.stars} (want ${BAND[n]})  gold-share ${x.share} calm ${x.calm} moves ${JSON.stringify(x.bon)}`);
  check(x.stars === BAND[n], `fix 4: ${WHAT[n]} -> ${BAND[n]} star${BAND[n] > 1 ? 's' : ''} (effort ${x.effort}, FIRE ${x.fires})`); }
R['pose-armsup'] = song('pose-armsup', {});
console.log('  (info, star tuning spread - more recordings, close mode where the clip has no legs)');
for (const [n, o] of [['repo-idle-sway', {}], ['repo-dance-sub', {}], ['repo-dance-active', {}], ['refael-slow-wave', { close: true }], ['refael-wave2-fast', { close: true }], ['refael-freeze-round-2026-10-19', { close: true }], ['upperbody', {}], ['upperbody', { close: true }], ['still-sway', { close: true }]]){
  try { const x = song(n, o); console.log(`  ${n.padEnd(32)} close ${!!o.close} calm ${x.calm} full ${x.full} gold-share ${x.share} FIRE ${x.fires} stars ${x.stars} moves ${JSON.stringify(x.bon)} paused ${x.pausedS}s`); } catch (e){ console.log('  ' + n + ' (no clip)'); } }
check(R['frozen-body'].fires === 0 && R['frozen-body'].stars === 1 && R['frozen-body'].bon.swing + R['frozen-body'].bon.low + R['frozen-body'].bon.sky === 0, 'frozen body: no FIRE, no move, 1 star (never 0)');
check(R['still-sway'].fires === 0 && R['still-sway'].stars === 1, 'standing sway: no FIRE, 1 star');
check(R['dance-hype'].stars === 3 && R['dance-hype'].fires >= 2, 'energetic dancing (dance-hype): 3 stars, FIRE x2+');
check(R['pose-armsup'].bon.sky >= 1, 'pose-armsup: SKY seen');
check(Object.values(R).every(x => x.fill.every((v, i) => v >= 0 && v <= 1)) && R['frozen-body'].fill[0] === 1, 'star 1 fills for everyone (never 0 stars); fills stay 0..1');

/* ── 4. THE CAFÉ CASE: sitting close must give step-back + CLOSE MODE, never "nice try"; close-mode moves ── */
console.log('\n4. CAFÉ CASE (Refael 2026-12-06: head and shoulders only)');
{ const r = runCheck('cafe-close');
  check(r.close && !r.pass, `body check -> step back for 15 s, then close mode (${r.hints})`);
  const x = song('cafe-close', { close: true });
  { const y = song('refael-freeze-round-2026-10-19', { close: true }), u = song('upperbody', { close: true });
    check(y.share > 0.2 && u.share > 0.5, `close mode: Refael's real arm play (freeze round) gold-share ${y.share}; Nova's arm routine gold-share ${u.share} - arm dancing fills the meter`); }
  check(x.share === 0 && x.fires === 0,  `close mode, sitting still: the meter stays low (gold-share ${x.share})`);
  { const w = song('refael-slow-wave', { close: true }), y = song('refael-freeze-round-2026-10-19', { close: true }), u = song('upperbody', { close: true });
    check(w.bon.low <= 1, `fix 7: close mode follows the player's resting shoulders - refael-slow-wave GO LOW ${w.bon.low} (was 8-9: he sat lower after 1.5 s)`);
    check(x.stars === 1 && w.stars === 2 && y.stars === 2 && u.stars === 3, `fix 4 close mode: sitting still ${x.stars} star (effort ${x.effort}), Refael waving ${w.stars} (${w.effort}), his freeze round ${y.stars} (${y.effort}), Nova's arm routine ${u.stars} (${u.effort})`); }
  check(x.bon.swing + x.bon.low + x.bon.sky === 0 && x.pausedS < 1, `close mode, sitting still: no false move, meter running (paused ${x.pausedS}s, FIRE ${x.fires}, stars ${x.stars})`);
  /* the café body leaning down 0.7 sw, then up, then arms up (built from his real frame) */
  const c = clip('cafe-close'), A = c.h / c.w, base = c.frames[50], M = createMoves(true); M.setBase([base, base, base], A);
  const sw = bodyOf(base, A).sw / A, moved = (dy, arms) => { const f = JSON.parse(JSON.stringify(base));
    for (const k of Object.keys(f)) if (Array.isArray(f[k])) f[k][1] += dy * sw;
    if (arms){ f.lWrist = [0.6, 0.1, 0.8]; f.rWrist = [0.3, 0.1, 0.8]; f.lElbow = [0.65, 0.3, 0.8]; f.rElbow = [0.25, 0.3, 0.8]; } return f; };
  const got = []; let t = 0;
  for (let i = 0; i < 10; i++, t += 0.1) got.push(...M.feed(moved(0, false), t, A));
  for (let i = 0; i < 10; i++, t += 0.1) got.push(...M.feed(moved(0.7, false), t, A));   // 1.0 s down: > CLOSE.lowHoldS 0.4
  for (let i = 0; i < 10; i++, t += 0.1) got.push(...M.feed(moved(0, true), t, A));
  check(got.some(e => e.move === 'low' && e.close), `close mode GO LOW = shoulders drop (${JSON.stringify(got.filter(e => e.move === 'low'))})`);
  check(got.some(e => e.move === 'sky'), 'close mode SKY = a hand clearly over the head');
  const sy = c.frames.map(f => bodyOf(f, A)).filter(Boolean).map(b => b.sc[1] / b.sw).sort((a, b) => a - b);
  console.log(`  cafe-close shoulder centre (sw units) p5 ${sy[Math.floor(sy.length * 0.05)].toFixed(3)} p95 ${sy[Math.floor(sy.length * 0.95)].toFixed(3)} (range vs the 0.5 sw low line)`);
}

/* ── 5. STARS + REACTIONS ── */
console.log('\n5. STARS + REACTION BANK');
check(starsFor(0, 0) === 1 && starsFor(0.05, 3) === 1 && starsFor(0.07, 0) === 2 && starsFor(0.45, 3) === 2 && starsFor(0.6, 0) === 2 && starsFor(0.6, 1) === 3 && starsFor(1, 9) === 3,
  'stars: 1 always, 2 at effort 0.07, 3 at 0.5 only with a FIRE (her 3-star line says "on FIRE"), max 3');
{ const Rx = createReactions(); const said = [];
  for (let t = 0; t < 20; t += 0.5){ const k = Rx.offer(t % 2 ? 'swing' : 'low', t) || Rx.flush(t); if (k) said.push([t, k]); }
  check(said.every((s, i) => !i || s[0] - said[i - 1][0] >= 4), `max 1 line per 4 s (${said.map(s => s[0] + ':' + s[1]).join(' ')})`);
  check(said.every((s, i) => !i || s[1] !== said[i - 1][1]), 'never the same line twice in a row'); }
{ const Rx = createReactions(), said = [];
  for (let t = 0; t < 120; t += 0.5){ const k = Rx.offer('together', t); if (k) said.push([t, k]); }
  check(said.every((s, i) => !i || s[0] - said[i - 1][0] >= 20), `fix 7: one line again only after 20 s ("Together with me!" at ${said.map(s => s[0]).join(', ')} s - Run A had it 6x in 2 min)`); }
{ const Sx = createScore({}); Sx.setCalm([0.25, 0.25, 0.25]); let order = true, seen = 0;
  for (let t = 22; t < 144; t += 1 / 15){ Sx.tick(2.2, true, 1 / 15, t); const f = Sx.starFill(), n = f.filter(x => x >= 1).length; if (f.some((x, i) => i && x > 0 && f[i - 1] < 1)) order = false; seen = Math.max(seen, n); }
  check(order && seen === 3, 'fix 7: the stars fill in order (star 2 never before star 1)'); }
/* Energy Dance OWN fix 3 (review 2026-12-06): effortBy 'seen' - leaving the picture never lowers the stars; a short burst is
   not 3 stars (floor 30 s seen). Energy Dance 2's default ('song') is checked unchanged above. */
{ const run = (o, gone) => { const Sx = createScore(o); Sx.setCalm([0.25, 0.25, 0.25]);
    for (let t = 22; t < 144; t += 1 / 15){ const away = gone(t); Sx.tick(away ? null : 1.4, !away, 1 / 15, t); } return Sx; };
  const stay = run({ effortBy: 'seen' }, () => false), left = run({ effortBy: 'seen' }, t => t > 60), burst = run({ effortBy: 'seen' }, t => t > 30);
  const old = run({}, t => t > 60);
  console.log(`  OWN effort by seen time: danced all ${stay.effort().toFixed(3)} (${stay.stars()}*), left at 60 s ${left.effort().toFixed(3)} (${left.stars()}*, seen ${left.seenS().toFixed(0)} s), 8 s then gone ${burst.effort().toFixed(3)} (${burst.stars()}*); song-average (Energy Dance 2) left at 60 s ${old.effort().toFixed(3)} (${old.stars()}*)`);
  check(Math.abs(left.effort() - stay.effort()) < 0.03 && left.stars() === stay.stars(), 'OWN fix 3: leaving the picture at 60 s keeps the same effort and stars as dancing it all');
  check(old.effort() < left.effort(), 'Energy Dance 2 unchanged: its song-average still drops when the child leaves');
  check(burst.effort() < stay.effort() * 0.5, 'OWN fix 3: 8 s of dancing then gone is divided by the 30 s floor, not by 8 s'); }
{ const M = createMoves(false); M.setLowHold(0.3); check(M.D.P.lowHoldS === 0.3 && createMoves(false).D.P.lowHoldS === MV.lowHoldS && MV.lowHoldS === 0.4, 'OWN fix 9: setLowHold changes only that game\'s GO LOW hold (0.3 s); the shared MV stays 0.4 s'); }
{ const nf = novaFires(ref); check(nf.sky.length >= 1 && nf.low.length >= 1, `Nova's fires: swing ${nf.swing.length}, low ${nf.low.length}, sky ${nf.sky.length}`); }

/* ── 6. the baked lines exist and their words were checked ── */
console.log('\n6. BAKED LINES');
const VJ = JSON.parse(readFileSync(new URL('../audio/energy2/voice.json', import.meta.url)));
{ const L = JSON.parse(readFileSync(new URL(`../audio/energy2/${VJ.default}/lines.json`, import.meta.url)));
  const need = ['intro', 'outro_1', 'outro_2', 'outro_3', 'bc_step_back', 'bc_closer', 'bc_found', 'bc_close_mode', 'r_swing', 'r_low', 'r_sky', 'r_fire', 'r_star', 'r_back', 'r_together', 'r_gold', 'r_energy', 'r_nextmove', 'r_jump', 'r_ready', 'r_combo'];
  check(need.every(k => L.lines[k]?.words_ok), `voice ${L.voice}: ${need.length} lines present, each transcribed back word for word`);
  const bad = /\b(no|wrong|bad|didn'?t|missed|fail|try again)\b/i; check(Object.values(L.lines).every(l => !bad.test(l.text)), 'no negative words in any line'); }

/* ── 7. THE MOVES v2 (fixes 2, 3, 5) on the recordings ── */
console.log('\n7. MOVES v2: GO LOW (real low only), SKY (one hand), JUMP');
function moves(name, { synced = true, close = false, loops = 1 } = {}){
  const r = clip(name), A = r.h / r.w, f0 = fps(r), M = createMoves(close), ev = { swing: [], low: [], sky: [], jump: [] }, raw = [];
  M.setBase(r.frames.slice(0, 15), A);
  for (let L = 0; L < loops; L++) r.frames.forEach((f, i) => { const t = (L * r.frames.length + i) / f0; for (const e of M.feed(f, t, A)){ ev[e.move].push(+t.toFixed(1)); raw.push(e); } });
  return { ev, raw };
}
const oldLow = name => { const r = clip(name), A = r.h / r.w, D = createDetectors(), o = []; r.frames.forEach((f, i) => { for (const e of D.feed(f, i / fps(r), A)) if (e.move === 'low') o.push(+e.t.toFixed(1)); }); return o; };
const LOWWIN = [34.0, 41.5];   // Nova's GO LOW window in the song (energy-game.js MOVES low nova 35-40, her track 34.6-40.4)
const inWin = t => t >= LOWWIN[0] && t <= LOWWIN[1];
for (const n of ['nova-dance-15', 'girl-cam15', 'dance-kid-mirrored']){
  const { ev } = moves(n), old = oldLow(n);
  console.log(`  ${n.padEnd(20)} GO LOW before ${old.length} [${old.join(' ')}] -> now ${ev.low.length} [${ev.low.join(' ')}]   SKY [${ev.sky.join(' ')}]   JUMP [${ev.jump.join(' ')}]`);
  check(ev.low.length >= 1 && ev.low.every(inWin), `fix 3: ${n} GO LOW only inside the low window ${LOWWIN.join('-')} s (${ev.low.length}x)`);
}
{ const { ev } = moves('../../media/nova-dance-ref');
  check(ev.low.length >= 1 && ev.low.every(inWin), `fix 3: Nova's own 5 fps track (the cards' source) GO LOW only in her window [${ev.low.join(' ')}]`); }
{ const n = moves('girl-cam15').ev; check(n.low.length <= 4, `fix 3: the test girl's ordinary bends (13 s, 132-136 s) no longer count: ${n.low.length} GO LOW in the song (was 8 on this track)`); }
for (const n of ['dance-hype', 'repo-dance-active', 'repo-dance-sub', 'still-sway', 'frozen-body', 'upperbody']){
  const { ev } = moves(n, { loops: 6 }); check(ev.low.length === 0, `fix 3: ${n} (60 s of dancing / standing) no GO LOW (${ev.low.length})`); }
{ const { ev, raw } = moves('repo-freezefrog', { loops: 2 }); const e = raw.find(x => x.move === 'low');
  check(ev.low.length >= 1 && e.legBend, `fix 3: a real squat (frog) IS a GO LOW (torso ${e?.shrink}, hands ${e?.hands} U, legs bent ${e?.legBend})`);
  check(ev.jump.length === 0, 'fix 5: the frog squat is not a jump'); }
/* SKY, one hand */
{ const g = moves('girl-cam15').ev, nv = moves('nova-dance-15').ev;
  check(g.sky.length >= 1, `fix 2: the test girl now gets SKY (${g.sky.join(' ')}) - she never raises both hands at once`);
  check(nv.sky.some(t => Math.abs(t - 104.2) < 1), `fix 2: Nova's both-hands SKY at ~1:44 still counts (${nv.sky.join(' ')})`); }
{ const a = moves('pose-armsup', { loops: 2 }).raw.filter(e => e.move === 'sky'), o = moves('own-left-up', { loops: 2 }).raw.filter(e => e.move === 'sky');
  check(a.length && a.every(e => e.both), `fix 2: both hands up = SKY 'both' (the bigger sparkle) ${a.length}x`);
  check(o.length && o.every(e => !e.both), `fix 2: ONE hand up = SKY ${o.length}x (above the nose ${o[0]?.above} U)`); }
for (const n of ['pose-bear', 'pose-star', 'still-sway', 'frozen-body', 'dance-hype']){ const { ev } = moves(n, { loops: 4 }); check(ev.sky.length === 0, `fix 2: ${n} - hands not above the head, no SKY (${ev.sky.length})`); }
/* JUMP */
for (const n of ['dance-hype', 'pose-star']){ const { raw } = moves(n, { loops: 2 }), j = raw.filter(e => e.move === 'jump');
  check(j.length >= 1, `fix 5: ${n} - a real hop is a JUMP (rise ${j[0]?.rise} U, back in ${j[0]?.airS} s)`); }
for (const n of ['girl-cam15', 'nova-dance-15', 'dance-kid-mirrored']){ const { ev } = moves(n); check(ev.jump.length <= 2, `fix 5: ${n} - no JUMP spam (${ev.jump.length}: ${ev.jump.join(' ')})`); }
for (const n of ['still-sway', 'frozen-body', 'repo-dance-active', 'repo-idle-walkalong']){ const { ev } = moves(n, { loops: 6 }); check(ev.jump.length === 0, `fix 5: ${n} - no JUMP (${ev.jump.length})`); }
{ /* built from the test girl standing (girl-cam15 at 42 s): a jump, a quick squat, a long squat then standing up */
  const r = clip('girl-cam15'), A = r.h / r.w, base = r.frames[Math.round(42 * 15)], dt = 1 / 15;
  const U = (() => { const b = bodyOf(base, A); return Math.hypot(b.sc[0] - b.hc[0], b.sc[1] - b.hc[1]); })();
  const pose = (lift, squat = 0) => { const f = JSON.parse(JSON.stringify(base));
    for (const k of Object.keys(f)) if (Array.isArray(f[k])){ const leg = /Ankle/.test(k) ? 0 : /Knee/.test(k) ? 0.25 : 1; f[k][1] -= lift * U / A; f[k][1] += squat * leg * U / A; } return f; };
  const run = seq => { const M = createMoves(false); M.setBase(Array(10).fill(base), A); const out = []; let t = 0; for (const [n, fn] of seq) for (let i = 0; i < n; i++, t += dt) out.push(...M.feed(fn(i), t, A).map(e => ({ ...e, t: +t.toFixed(2) }))); return out; };
  const hop = [[45, () => pose(0)], [3, i => pose(0.15 * (i + 1))], [3, i => pose(0.45 - 0.15 * (i + 1))], [30, () => pose(0)]];
  const j = run(hop).filter(e => e.move === 'jump'); check(j.length === 1, `fix 5: a built hop (hips + feet up 0.45 U for 0.4 s) = 1 JUMP (${JSON.stringify(j)})`);
  const sq = [[45, () => pose(0)], [5, i => pose(0, 0.1 * (i + 1))], [20, () => pose(0, 0.5)], [4, i => pose(0, 0.5 - 0.125 * (i + 1))], [30, () => pose(0)]];
  check(run(sq).filter(e => e.move === 'jump').length === 0, 'fix 5: a built squat (hips down 0.5 U for 1.3 s, then up fast) = no JUMP');
  const sqLong = [[45, () => pose(0)], [5, i => pose(0, 0.1 * (i + 1))], [60, () => pose(0, 0.5)], [3, i => pose(0, 0.5 - 0.167 * (i + 1))], [30, () => pose(0)]];
  check(run(sqLong).filter(e => e.move === 'jump').length === 0, 'fix 5: a LONG squat (4 s - the standing line sinks with it) then standing up fast = no JUMP (the knees do not rise)'); }
{ const nf = novaFires(ref); check(Array.isArray(nf.jump), `Nova's jumps on her track: ${nf.jump.length} (for "with Nova")`); }

/* ── 8. BIG WORDS (fix 1): one lane over the child, FIRE first; the card has its own place ── */
console.log('\n8. BIG WORDS - FIRE never collides with a card or a bonus word');
{ const L = createWordLane();
  check(L.ask('pop', 10) === true && L.at(10.2) === 'pop', 'a bonus word shows');
  check(L.ask('fire', 10.3) === true && L.at(10.4) === 'fire', 'FIRE takes the lane at once (the bonus word is taken away)');
  check(L.ask('pop', 11) === false && L.ask('pop', 12.8) === false && L.at(12.8) === 'fire', 'a bonus word during FIRE (2.6 s) is not drawn');
  check(L.ask('pop', 13.0) === true, 'after FIRE the bonus words come back'); }
{ const page = readFileSync(new URL('../beta/energy2.html', import.meta.url), 'utf8');
  check(/G\.lane\.ask\('pop'/.test(page) && /G\.lane\.ask\('fire'/.test(page), 'the page asks the lane before drawing a bonus word or FIRE');
  check(/^\s*baseFrames = \[\]; closeMode = false;/m.test(page), 'fix 7: "Play again" resets close mode + the body-check frames (the reset was inside a comment)');
  check(/const LEAD = \{ from: 15\.5, count: \[18\.70, 19\.49, 20\.29, 21\.08\], go: 21\.87/.test(page) && !/novaHold/.test(page), 'fix 3: the lead-in = the song from 15.5 s, 4-3-2-1 on its measured pulse, DANCE! on the drop (21.87 s) - no beeps on a still frame');
  check(/function checkSaid|checkSaid\.since >= 0\.8|t - checkSaid\.since >= 0\.8/.test(page), 'fix 7: the body-check voice waits until the request holds 0.8 s');
  /* LAYOUT v2 (2026-12-06 fix pass, Refael's 1884x922 screenshot): the page's own computeLayout() + layoutDance() run in Chrome
     on the real CSS + font at 5 sizes x 2 camera shapes */
  let chromium = null; const { createRequire } = await import('node:module'); const req = createRequire(import.meta.url);
  for (const p of ['playwright-core', '/opt/npm-tools/node_modules/playwright-core', '/opt/node-tools/node_modules/playwright-core']) { try { ({ chromium } = req(p)); break; } catch {} }
  check(!!chromium, 'playwright-core found for the layout check (no silent skip)');
  const fnSrc = name => { const i = page.indexOf('function ' + name + '('); if (i < 0) return ''; let d = 0, j = page.indexOf('{', i); for (let k = j; k < page.length; k++){ if (page[k] === '{') d++; else if (page[k] === '}' && !--d) return page.slice(i, k + 1); } return ''; };
  const SRC = ['const VID_AR = 16 / 9, CAM_W = 0.30; let LAY = null;', fnSrc('computeLayout'), fnSrc('px'), fnSrc('layoutDance'), fnSrc('placeCard')].join('\n');
  check(SRC.includes('function layoutDance') && SRC.includes('function computeLayout'), 'the layout functions are found in the page');
  if (chromium){
    const html = page.replace(/<script type="module">[\s\S]*?<\/script>/, '');            // the layout only - no camera, no loading
    const br = await chromium.launch({ executablePath: '/usr/bin/google-chrome', headless: true, args: ['--no-sandbox'] });
    for (const [w, h] of [[1920, 1080], [1884, 922], [1440, 900], [1366, 768], [1280, 720], [1024, 768]]) for (const camAR of [4 / 3, 16 / 9]){
      const pg = await br.newPage({ viewport: { width: w, height: h } }); await pg.setContent(html, { waitUntil: 'load' });
      const fontOk = await pg.evaluate(async () => { await document.fonts.ready; await document.fonts.load('800 40px "Baloo 2"'); return document.fonts.check('800 40px "Baloo 2"'); });
      if (w === 1920 && camAR > 1.5) check(fontOk, 'layout check uses the real font (Baloo 2 loaded)');
      const R = await pg.evaluate(([SRC, camAR]) => {
        const st = document.createElement('style'); st.textContent = '*{animation:none!important;transition:none!important}'; document.head.appendChild(st);
        document.querySelectorAll('.screen').forEach(x => x.classList.toggle('on', x.id === 'sDance')); document.getElementById('camBox').className = 'pip';
        const sd = document.getElementById('stars'); for (let i = 0; i < 3; i++){ const s = document.createElement('div'); s.className = 'star'; sd.appendChild(s); }
        window.__e2 = { screen: 'sDance' };
        const f = new Function('$', 'pose', 'SC', 'innerWidth', 'innerHeight', SRC + '\nreturn layoutDance();');
        const L = f(id => document.getElementById(id), { S: { w: camAR > 1.5 ? 1280 : 640, h: camAR > 1.5 ? 720 : 480 } }, { goldLevel: 0.5 }, innerWidth, innerHeight);
        const rect = el => { const r = el.getBoundingClientRect(); return { l: r.left, t: r.top, r: r.right, b: r.bottom }; }, grow = (r, k) => { const cx = (r.l + r.r) / 2, cy = (r.t + r.b) / 2, hw = (r.r - r.l) / 2 * k, hh = (r.b - r.t) / 2 * k; return { l: cx - hw, r: cx + hw, t: cy - hh, b: cy + hh }; };
        const out = { L, cards: [] }; const c = document.getElementById('card');
        c.classList.add('in'); for (const wd of ['GO LOW!', 'SWING!', 'SKY!']){ c.innerHTML = `<svg class="pict" viewBox="0 0 100 100"></svg><div><span class="lbl">NEXT</span>${wd}</div>`; out.cards.push(grow(rect(c), 1.15)); }
        document.body.classList.add('fire'); out.fire = grow(rect(document.querySelector('#fireWord span')), 1.15);
        const p = document.getElementById('pop'); p.classList.add('on', 'big'); p.firstChild.textContent = 'COMBO ×16!'; out.pop = grow(rect(p.firstChild), 1.15);
        out.cam = rect(document.getElementById('camBox')); out.video = rect(document.getElementById('nova')); out.meter = rect(document.getElementById('meter'));
        const ss = [...document.querySelectorAll('#stars .star')].map(x => grow(rect(x), 1.2));   /* each star pops to x1.2 */
        out.stars = { l: Math.min(...ss.map(r => r.l)), t: Math.min(...ss.map(r => r.t)), r: Math.max(...ss.map(r => r.r)), b: Math.max(...ss.map(r => r.b)) };
        document.getElementById('cJump').style.display = ''; out.chips = rect(document.getElementById('chips'));
        out.chipsScroll = document.getElementById('chips').scrollHeight <= document.getElementById('chips').clientHeight + 2;
        out.count = rect(document.getElementById('count'));
        return out; }, [SRC, camAR]);
      const hit = (a, b) => a.l < b.r - 0.5 && b.l < a.r - 0.5 && a.t < b.b - 0.5 && b.t < a.b - 0.5, inside = (a, b, m = 0) => a.l >= b.l - m && a.r <= b.r + m && a.t >= b.t - m && a.b <= b.b + m;
      const scr = { l: 0, t: 0, r: w, b: h }, bad = [], tag = `${w}x${h} cam ${camAR > 1.5 ? '16:9' : '4:3'}`;
      const vw = R.video.r - R.video.l, vh = R.video.b - R.video.t;
      if (Math.abs(vw / vh - 16 / 9) > 0.02) bad.push('video not 16:9 (cropped)');
      for (const [k, o] of [['camera', R.cam], ['stars', R.stars], ['chips', R.chips], ['meter', R.meter], ...R.cards.map(c => ['card', c])]) if (hit(o, R.video)) bad.push(k + ' over Nova\'s video');
      for (const [k, o] of [['video', R.video], ['camera', R.cam], ['stars (pop x1.2)', R.stars], ['chips', R.chips], ['meter', R.meter], ...R.cards.map(c => ['card (flash)', c])]) if (!inside(o, scr, -4)) bad.push(k + ' off screen / no margin');
      for (const c of R.cards){ if (hit(c, R.cam)) bad.push('card x camera'); if (hit(c, R.chips)) bad.push('card x chips'); if (hit(c, R.stars)) bad.push('card x stars'); }
      if (hit(R.stars, R.chips)) bad.push('stars x chips'); if (hit(R.chips, R.cam)) bad.push('chips x camera'); if (!R.chipsScroll) bad.push('chips wrap out of their row');
      if (!inside(R.fire, R.cam, 0.02 * w) || !inside(R.pop, R.cam, 0.02 * w)) bad.push('FIRE / word not on the camera');
      const camShare = (R.cam.r - R.cam.l) / w; if (camShare < 0.27 || camShare > 0.33) bad.push(`camera ${Math.round(camShare * 100)} % of the width`);
      if (R.meter.b - R.meter.t < 40 || Math.abs((R.meter.r - R.meter.l) - vw) > 2) bad.push('energy bar thin or not as wide as the video');
      if (bad.length && process.env.LAYDBG) console.log(JSON.stringify({ L: R.L, stars: R.stars, chips: R.chips, fire: R.fire, cam: R.cam, video: R.video, pop: R.pop }));
      check(!bad.length, `layout v2 ${tag}: whole video ${Math.round(vw)}x${Math.round(vh)} (all 3 dancers), camera ${Math.round((R.cam.r - R.cam.l) / w * 100)} % bottom-right, bar ${Math.round(R.meter.b - R.meter.t)} px, nothing over a dancer, all on screen ${bad.length ? '- ' + [...new Set(bad)].join(', ') : ''}`);
      await pg.close(); }
    await br.close(); } }

/* ── 9. VOICE SWAP (fix 6): a folder per voice, one word picks it, Valf stays the default ── */
console.log('\n9. VOICE SWAP');
{ const { existsSync } = await import('node:fs'), fsu = p => new URL('../' + p, import.meta.url);
  check(VJ.default === 'oai_shimmer', `the default voice = OpenAI shimmer (Refael 2026-12-06: Valf "the ugliest voice"; shimmer = the voice he chose for Nova) - default ${VJ.default}`);
  check(existsSync(fsu('audio/energy2/el_jessica/lines.json')) && existsSync(fsu('media/energy2-intro-el_jessica.mp4')), 'Jessica is built too (&voice=el_jessica)');
  const L = JSON.parse(readFileSync(fsu(`audio/energy2/${VJ.default}/lines.json`))), I = JSON.parse(readFileSync(fsu(`media/energy2-intro-${VJ.default}.json`)));
  check(Object.keys(L.lines).every(k => existsSync(fsu(`audio/energy2/${VJ.default}/${k}.mp3`))) && existsSync(fsu(`media/energy2-intro-${VJ.default}.mp4`)), `${VJ.default}: every line + its intro video are in its own folder`);
  const w = L.lines.intro.words, card = m => I.cards.find(c => c.move === m).at;   /* tools/energy2_media.sh: swing on "Swing", low +0.45 s pause, sky/go +0.75 s */
  check(Math.abs(card('swing') - w.swing[0]) < 0.01 && Math.abs(card('low') - (w.go_low[0] + 0.45)) < 0.01 && Math.abs(card('sky') - (w.sky[0] + 0.75)) < 0.01 && Math.abs(card('go') - (w.lets_go[0] + 0.75)) < 0.01,
    'the intro cards follow the voice\'s own word times (stored in its lines.json) - another voice re-cuts with tools/energy2_media.sh <voice>');
  const page = readFileSync(new URL('../beta/energy2.html', import.meta.url), 'utf8');
  check(/Q\.get\('voice'\)/.test(page) && /is not built/.test(page), 'the page takes &voice=<name>, and a voice that is not built is a red banner (no silent fallback)');
  for (const v of Object.keys(VJ.voices)) console.log(`  ${v.padEnd(12)} ${existsSync(fsu(`audio/energy2/${v}/lines.json`)) ? 'BUILT' : 'sample only'} - ${VJ.voices[v]}`); }

/* ── 10. SESSION LOG (job 1, 2026-12-06): every game page saves its play log on the pod ── */
console.log('\n10. SESSION LOG - every game page saves its play log on the pod (Nova\'s volume), during the play and at unload');
{ for (const f of ['beta/energy2.html', 'beta/freeze4.html', 'beta/dance.html']){ const pg = readFileSync(new URL('../' + f, import.meta.url), 'utf8');
    check(/import \{ sessionLog \} from '\.\.\/shared\/session-log\.js'/.test(pg) && /(SL|SLOG)\.push\(e\)/.test(pg), `${f}: its own log() lines go to shared/session-log.js (no second log)`); }
  const rt = readFileSync(new URL('../pod/rt_lk.py', import.meta.url), 'utf8');
  check(/add_post\("\/slog\/\{sid\}", slog_post\)/.test(rt) && /NOVA_SESSIONS_DIR/.test(rt), 'pod/rt_lk.py: POST /slog/<sid> -> NOVA_SESSIONS_DIR/<date>/<game>-<sid>.jsonl + .summary.json');
  const sh = readFileSync(new URL('../tools/pod/nova_final_pod.sh', import.meta.url), 'utf8'), np = readFileSync(new URL('../tools/pod/nova_play.py', import.meta.url), 'utf8');
  check(/NOVA_SESSIONS_DIR=\$NF_VOLUME_DIR\/nova-sessions/.test(sh) && /ln -sfn \$NOVA_SESSIONS_DIR \$OUT\/sessions/.test(sh), 'the pod keeps them on Nova\'s network volume and shows them on :8099 /sessions/');
  check(/_NS\.pull\(pid\)/.test(np) && /C\.terminate = terminate/.test(np), 'every terminate (nova_play.py terminate, nova_go.py kill_pod) pulls the sessions first');
  const { spawnSync } = await import('node:child_process');
  const r = spawnSync('python3', [new URL('./session_log_test.py', import.meta.url).pathname], { encoding: 'utf8', timeout: 240000 });
  for (const l of (r.stdout || '').split('\n').filter(l => /^\s+(ok|FAIL)/.test(l))) console.log('   ' + l.trim());
  check(r.status === 0, `end to end (test/session_log_test.py: the real pod handler + Chrome, the tab closed mid-game) ${r.status === 0 ? 'ALL PASS' : 'FAILED: ' + (r.stderr || '').slice(-300)}`); }

console.log(fails ? `\n${fails} FAILED` : '\nALL PASS'); process.exit(fails ? 1 : 0);
