/* test/energy2_test.mjs — offline checks of Energy Dance 2 (beta/lib/energy2-game.js) on recorded keypoints, fake clock.
   node test/energy2_test.mjs            (exit 1 on any failed check; prints the measured numbers for the build doc)
   Clips: test/clips/*.json (README there). cafe-close = Refael's café screenshot 2026-12-06 (right half, slow drift + noise,
   10 s, MoveNet via tools/dance_extract.mjs) - head and shoulders only, the situation of his failed play. */
import { readFileSync } from 'node:fs';
import { createBodyCheck, partsSeen, createScore, createMoves, cueSchedule, novaOnsets, novaFires, createReactions, createEnergy, createArmEnergy, starsFor, SONG, SC, bodyOf } from '../beta/lib/energy2-game.js';

const clip = n => JSON.parse(readFileSync(new URL(`./clips/${n}.json`, import.meta.url)));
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
check(cards.every((c, i) => !i || c.at - cards[i - 1].at >= 3), 'no two cards closer than 3 s (cue density)');
check(cards.every(c => c.at >= SONG.meterFrom && c.at <= SONG.meterTo), 'cards only inside 22-144 s');

/* ── 3. THE SONG, simulated: a clip as the child, synced to song time; calm from a body-check hold ── */
console.log('\n3. THE SONG (meter 22-144 s), stars from the share at gold+ (QUESTION thresholds 20/40/60 %)');
function song(name, { close = false, synced = false, from = SONG.meterFrom } = {}){
  const r = clip(name), A = r.h / r.w, dt = 1 / fps(r), E = close ? createArmEnergy() : createEnergy(), Sc = createScore({ closeMode: close }), Mv = createMoves(close), bon = { swing: 0, low: 0, sky: 0 };
  const calm = [], E0 = close ? createArmEnergy() : createEnergy();
  for (let t = 0; t < 1.5; t += dt){ const f = frameAt(r, synced ? from - 1.5 + t : t); const e = E0.feed(f, t, A); if (t > 0.4) calm.push(e); }
  const cal = Sc.setCalm(calm); Mv.setBase(Array.from({ length: 10 }, (_, i) => frameAt(r, i * dt)), A);
  let maxLevel = 0, pausedS = 0;
  for (let t = from; t < SONG.meterTo; t += dt){
    const f = frameAt(r, synced ? t : t - from), seen = !!(f && bodyOf(f, A)), e = seen ? E.feed(f, t, A) : null;
    const k = Sc.tick(e, seen, dt, t); if (k.paused) pausedS += dt; maxLevel = Math.max(maxLevel, k.level);
    for (const ev of Mv.feed(f, t, A)) bon[ev.move]++;
  }
  return { name, calm: cal.calm, full: +Sc.S.full.toFixed(2), raised: Sc.S.raised, share: +Sc.share().toFixed(3), fires: Sc.S.fires, stars: Sc.stars(), fill: Sc.starFill().map(x => +x.toFixed(2)), bon, pausedS: +pausedS.toFixed(1) };
}
const R = {};
for (const [n, o] of [['dance-kid-mirrored', { synced: true, from: 0 }], ['dance-hype', {}], ['still-sway', {}], ['frozen-body', {}], ['pose-armsup', {}]]){
  const x = R[n] = song(n, o); console.log(`  ${n.padEnd(20)} calm ${x.calm} full ${x.full}${x.raised ? ' (raised)' : ''} gold-share ${x.share} FIRE ${x.fires} stars ${x.stars} fill ${x.fill} moves ${JSON.stringify(x.bon)} paused ${x.pausedS}s`); }
console.log('  (info, star tuning spread - more recordings, close mode where the clip has no legs)');
for (const [n, o] of [['repo-idle-sway', {}], ['repo-dance-sub', {}], ['repo-dance-active', {}], ['refael-slow-wave', { close: true }], ['refael-wave2-fast', { close: true }], ['refael-freeze-round-2026-10-19', { close: true }], ['upperbody', {}], ['upperbody', { close: true }], ['still-sway', { close: true }]]){
  try { const x = song(n, o); console.log(`  ${n.padEnd(32)} close ${!!o.close} calm ${x.calm} full ${x.full} gold-share ${x.share} FIRE ${x.fires} stars ${x.stars} moves ${JSON.stringify(x.bon)} paused ${x.pausedS}s`); } catch (e){ console.log('  ' + n + ' (no clip)'); } }
check(R['frozen-body'].fires === 0 && R['frozen-body'].stars === 1 && R['frozen-body'].bon.swing + R['frozen-body'].bon.low + R['frozen-body'].bon.sky === 0, 'frozen body: no FIRE, no move, 1 star (never 0)');
check(R['still-sway'].fires === 0 && R['still-sway'].stars === 1, 'standing sway: no FIRE, 1 star');
check(R['dance-hype'].stars === 3 && R['dance-hype'].fires >= 2, 'energetic dancing (dance-hype): 3 stars, FIRE x2+');
check(R['dance-kid-mirrored'].stars >= 2, 'the test girl dancing the song: 2+ stars');
check(R['pose-armsup'].bon.sky >= 1, 'pose-armsup: SKY seen');

/* ── 4. THE CAFÉ CASE: sitting close must give step-back + CLOSE MODE, never "nice try"; close-mode moves ── */
console.log('\n4. CAFÉ CASE (Refael 2026-12-06: head and shoulders only)');
{ const r = runCheck('cafe-close');
  check(r.close && !r.pass, `body check -> step back for 15 s, then close mode (${r.hints})`);
  const x = song('cafe-close', { close: true });
  { const y = song('refael-freeze-round-2026-10-19', { close: true }), u = song('upperbody', { close: true });
    check(y.share > 0.2 && u.stars >= 2, `close mode: Refael's real arm play (freeze round) gold-share ${y.share} stars ${y.stars}; Nova's arm routine gold-share ${u.share} stars ${u.stars} - arm dancing fills the meter`); }
  check(x.share === 0 && x.fires === 0,  `close mode, sitting still: the meter stays low (gold-share ${x.share})`);
  check(x.bon.swing + x.bon.low + x.bon.sky === 0 && x.pausedS < 1, `close mode, sitting still: no false move, meter running (paused ${x.pausedS}s, FIRE ${x.fires}, stars ${x.stars})`);
  /* the café body leaning down 0.7 sw, then up, then arms up (built from his real frame) */
  const c = clip('cafe-close'), A = c.h / c.w, base = c.frames[50], M = createMoves(true); M.setBase([base, base, base], A);
  const sw = bodyOf(base, A).sw / A, moved = (dy, arms) => { const f = JSON.parse(JSON.stringify(base));
    for (const k of Object.keys(f)) if (Array.isArray(f[k])) f[k][1] += dy * sw;
    if (arms){ f.lWrist = [0.6, 0.1, 0.8]; f.rWrist = [0.3, 0.1, 0.8]; f.lElbow = [0.65, 0.3, 0.8]; f.rElbow = [0.25, 0.3, 0.8]; } return f; };
  const got = []; let t = 0;
  for (let i = 0; i < 10; i++, t += 0.1) got.push(...M.feed(moved(0, false), t, A));
  for (let i = 0; i < 10; i++, t += 0.1) got.push(...M.feed(moved(0.7, false), t, A));
  for (let i = 0; i < 10; i++, t += 0.1) got.push(...M.feed(moved(0, true), t, A));
  check(got.some(e => e.move === 'low' && e.close), `close mode GO LOW = shoulders drop (${JSON.stringify(got.filter(e => e.move === 'low'))})`);
  check(got.some(e => e.move === 'sky'), 'close mode SKY = both hands over the nose');
  const sy = c.frames.map(f => bodyOf(f, A)).filter(Boolean).map(b => b.sc[1] / b.sw).sort((a, b) => a - b);
  console.log(`  cafe-close shoulder centre (sw units) p5 ${sy[Math.floor(sy.length * 0.05)].toFixed(3)} p95 ${sy[Math.floor(sy.length * 0.95)].toFixed(3)} (range vs the 0.5 sw low line)`);
}

/* ── 5. STARS + REACTIONS ── */
console.log('\n5. STARS + REACTION BANK');
check(starsFor(0, 0) === 1 && starsFor(0.25, 0) === 1 && starsFor(0.45, 0) === 2 && starsFor(0.65, 0) === 3 && starsFor(0.45, 2) === 3 && starsFor(0.9, 5) === 3, 'stars: min 1, 20/40/60 %, +1 for FIRE x2, max 3');
{ const Rx = createReactions(); const said = [];
  for (let t = 0; t < 20; t += 0.5){ const k = Rx.offer(t % 2 ? 'swing' : 'low', t) || Rx.flush(t); if (k) said.push([t, k]); }
  check(said.every((s, i) => !i || s[0] - said[i - 1][0] >= 4), `max 1 line per 4 s (${said.map(s => s[0] + ':' + s[1]).join(' ')})`);
  check(said.every((s, i) => !i || s[1] !== said[i - 1][1]), 'never the same line twice in a row'); }
{ const nf = novaFires(ref); check(nf.sky.length >= 1 && nf.low.length >= 1, `Nova's fires: swing ${nf.swing.length}, low ${nf.low.length}, sky ${nf.sky.length}`); }

/* ── 6. the baked lines exist and their words were checked ── */
console.log('\n6. BAKED LINES');
{ const L = JSON.parse(readFileSync(new URL('../audio/energy2/lines.json', import.meta.url)));
  const need = ['intro', 'outro_1', 'outro_2', 'outro_3', 'bc_step_back', 'bc_closer', 'bc_found', 'bc_close_mode', 'r_swing', 'r_low', 'r_sky', 'r_fire', 'r_star', 'r_back', 'r_together', 'r_gold', 'r_energy', 'r_nextmove'];
  check(need.every(k => L.lines[k]?.words_ok), `voice ${L.voice}: ${need.length} lines present, each transcribed back word for word`);
  const bad = /\b(no|wrong|bad|didn'?t|missed|fail|try again)\b/i; check(Object.values(L.lines).every(l => !bad.test(l.text)), 'no negative words in any line'); }

console.log(fails ? `\n${fails} FAILED` : '\nALL PASS'); process.exit(fails ? 1 : 0);
