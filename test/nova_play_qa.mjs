// NOVA PLAY QA (headless Chrome, fake voice ?vfmock=1 + fake camera ?camfake=1): the WHOLE session of beta/nova-play.html for BOTH games -
// intro -> pick -> game rounds -> goodbye -> end - plus the 5-min cap and the SoulX face banner logic.
//   PW=/opt/npm-tools/node_modules/playwright/index.js node test/nova_play_qa.mjs [baseURL]
// Serve: a folder with a symlink dance-project -> the repo, `python3 -m http.server 8766` in it.
// Checks: never two replies at once (window.mockClash 0), no page errors, no win claimed without the camera fact (a cheer note only
// after a 'fact' log line), the goodbye names a REAL logged event, the 5-min cap exists, the face fallback banner logic.
import { createRequire } from 'module'; const { chromium } = createRequire(import.meta.url)(process.env.PW || 'playwright');
const BASE = process.argv[2] || 'http://localhost:8766/dance-project/beta/nova-play.html';
let fail = 0; const check = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fail++; };
const b = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'] });
const person = `(dx, dy) => ({ nose: { x: .5 + dx, y: .30 + dy, vis: .9 }, lShoulder: { x: .42 + dx, y: .42 + dy, vis: .9 }, rShoulder: { x: .58 + dx, y: .42 + dy, vis: .9 },
  lElbow: { x: .38 + dx, y: .55 + dy, vis: .9 }, rElbow: { x: .62 + dx, y: .55 + dy, vis: .9 }, lWrist: { x: .36 + dx, y: .66 + dy, vis: .9 }, rWrist: { x: .64 + dx, y: .66 + dy, vis: .9 },
  lHip: { x: .45 + dx, y: .70 + dy, vis: .9 }, rHip: { x: .55 + dx, y: .70 + dy, vis: .9 } })`;

async function open(q) {
  const p = await b.newPage({ viewport: { width: 1280, height: 800 } }); const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.goto(BASE + '?vfmock=1&camfake=1&fast=1&api=http://127.0.0.1:9' + q);
  await p.waitForFunction(() => !document.getElementById('go').disabled, null, { timeout: 60000 });
  const L = () => p.evaluate(() => window.novaLog.map(x => x.kind + ' ' + (typeof x.detail === 'string' ? x.detail : JSON.stringify(x.detail ?? ''))));
  const until = async (re, ms = 30000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { if ((await L()).some(l => re.test(l))) return true; await p.waitForTimeout(150); } return false; };
  return { p, L, until, errs };
}
/* the child's body, 10 frames a second. how(phase info) -> 'move' | 'still' | 'dip' | 'stand' */
async function feeder(p, policy) {
  await p.evaluate(([ps, pol]) => { const person = eval(ps), how = eval(pol); let t = 0;
    window.__feed = setInterval(() => { t++; if (!window.novaCam) return; const log = window.novaLog;
      const said = log.filter(x => x.kind === 'her').map(x => String(x.detail)); const afterFreeze = said.some(s => /^FREEZE!/.test(s));
      const lastArm = [...log].reverse().find(x => x.kind === 'bar' && x.detail && x.detail.armed); const lastRes = [...log].reverse().find(x => /bar-result|challenge-result/.test(x.kind));
      const armed = lastArm && (!lastRes || lastRes.t < lastArm.t);
      const ctx = { step: window.novaState.step, game: window.novaGame.game, phase: window.novaGame.phase, afterFreeze, armed };
      const h = how(ctx); window.novaCam.feed(h === 'move' ? person(Math.sin(t) * 0.06, 0) : h === 'dip' ? person(0, 0.2) : person(0.001 * Math.sin(t), 0)); }, 100); }, [person, policy]);
}
/* the intro, as a child: name, then the pick (voice) */
async function intro(T, pick) {
  check(await T.until(/^her Hi! I.m Nova/), 'she greets');
  await T.p.evaluate(() => kidSays('My name is Rafi')); check(await T.until(/^name "?Rafi/), 'name saved: Rafi');
  await T.until(/^step PICK/); await T.p.waitForTimeout(900);
  await T.p.evaluate(g => kidSays('I want ' + g), pick); check(await T.until(new RegExp('^pick .*' + pick)), 'pick saved: ' + pick);
  /* the FUN intro (2026-12-16): exact clips in order, 3-2-1 cards, no camera verdict, then the game */
  const say = pick === 'freeze' ? 'fi1' : 'ei1', cnt = pick === 'freeze' ? 'fc1' : 'ec1';
  check(await T.until(new RegExp('^fun-say "?' + say)), 'fun intro: says the pick line (' + say + ')');
  check(await T.until(new RegExp('^fun-count "?' + cnt), 15000), 'fun intro: 3-2-1 countdown clip (' + cnt + ')');
  check(await T.until(/^fun-ready "?rd1/, 15000), 'fun intro: "Woo! Let\'s get ready!"');
  check(await T.until(/^intro-done/, 15000), 'fun intro: then the game');
  check(!(await T.L()).some(l => /^(challenge-result|statue-result|moving-result)/.test(l)), 'fun intro: no camera verdict in the intro');
}
/* common end checks */
async function endChecks(T, lg) {
  const clash = await T.p.evaluate(() => window.mockClash); check(clash === 0, 'never two replies at once (mockClash ' + clash + ')');
  check(T.errs.length === 0, 'no page errors ' + T.errs.join(' | ').slice(0, 200));
  check(!lg.some(l => /^refused .*banned/.test(l)), 'no banned word');
  const out = await T.p.evaluate(() => window.mockOut.map(o => o.type)); check(!out.includes('response.cancel'), 'no response.cancel ever');
  /* truth gate: every cheer note ("The camera saw it") comes right after a camera fact */
  const cheers = lg.map((l, i) => [l, i]).filter(([l]) => /^her \(note\) The camera saw it/.test(l));
  const facts = lg.map((l, i) => [l, i]).filter(([l]) => /^fact /.test(l));
  check(cheers.length <= facts.length && cheers.every(([, i]) => facts.some(([, j]) => j < i)), 'no win claimed without a camera fact (' + cheers.length + ' cheers, ' + facts.length + ' facts)');
  const thing = (lg.find(l => /^bye-thing /.test(l)) || '').slice(10);
  const byeLine = lg.find(l => /^her \(note\) Goodbye now/.test(l)) || '';
  check(!!thing && byeLine.includes(thing), 'the goodbye names the real thing: "' + thing + '"');
  check(lg.some(l => /^session-end /.test(l)), 'the session ENDS (session-end logged)');
  check(await T.p.evaluate(() => getComputedStyle(document.getElementById('bye')).display !== 'none'), 'the bye screen shows');
  check(lg.some(l => /^reply-times /.test(l)), 'reply times logged at the end');
}

console.log('\n== FREEZE: whole session, child holds every statue');
{ const T = await open('&mode=script'); await T.p.click('#go'); check(await T.until(/^cap armed .*300000/), 'the 5-min cap is armed at Play (300000 ms)');
  await feeder(T.p, `c => c.step === 'FRZ' ? (c.afterFreeze ? 'still' : 'move') : c.game === 'freeze' ? (c.phase === 'freeze' ? 'still' : 'move') : 'stand'`);
  await intro(T, 'freeze');
  check(await T.until(/^intro-done /, 40000), 'the intro ends with "We\'re gonna dance"');
  check(await T.until(/^step GAME_F/), 'the Freeze GAME starts on the same page, same voice');
  check(await T.until(/^session-end /, 90000), 'game -> goodbye -> end');
  const lg = await T.L();
  check(lg.filter(l => /^freeze \{/.test(l)).length === 3, 'three music stops (fast test pace)');
  check(lg.filter(l => /^judge .*"outcome":"star"/.test(l)).length === 3, 'the judge gave a star for each real statue');
  check(lg.filter(l => /^fact freeze \d: statue held/.test(l)).length === 3, 'each star logged as a camera fact');
  check(/you froze like a statue 3 times/.test(lg.find(l => /^bye-thing/.test(l)) || ''), 'goodbye thing = 3 statues');
  const iMute = lg.findIndex(l => /^freeze \{/.test(l)); check(iMute >= 0 && !lg.slice(iMute, iMute + 3).some(l => /^her /.test(l)), 'she is quiet when the music stops (holds mute)');
  await endChecks(T, lg);
  console.log('   ' + lg.filter(l => /^(her |you |step|pick|freeze |judge|fact|bye-thing|session-end|end )/.test(l)).map(l => l.slice(0, 110)).join('\n   '));
  await T.p.close(); }

console.log('\n== FREEZE: the child keeps dancing in every freeze = NO star, nothing claimed');
{ const T = await open('&mode=script'); await T.p.click('#go');
  await feeder(T.p, `c => 'move'`); await intro(T, 'freeze');
  check(await T.until(/^session-end /, 120000), 'game -> goodbye -> end');
  const lg = await T.L();
  check(lg.filter(l => /^judge .*"outcome":"notyet"/.test(l)).length === 3, 'no statue seen in any round');
  check(!lg.some(l => /^fact /.test(l)) && !lg.some(l => /^her \(note\) The camera saw it/.test(l)), 'NO fact, NO cheer: the truth gate holds');
  check(/you picked Freeze/.test(lg.find(l => /^bye-thing/.test(l)) || ''), 'goodbye names only the real pick');
  await endChecks(T, lg); await T.p.close(); }

console.log('\n== ENERGY: whole session (lips mode), child dips under each bar');
{ const T = await open('&mode=lips'); await T.p.click('#go');
  await feeder(T.p, `c => c.armed ? 'dip' : 'stand'`); await intro(T, 'energy');
  check(await T.until(/^step GAME_E/, 40000), 'the Energy GAME starts on the same page, same voice');
  check(await T.until(/^session-end /, 90000), 'game -> goodbye -> end');
  const lg = await T.L();
  check(lg.filter(l => /^bar-result .*"round":\d.*"res":"win"/.test(l)).length === 2, 'two bars, both caught on camera');
  check(/you went under the gold bar 2 times/.test(lg.find(l => /^bye-thing/.test(l)) || ''), 'goodbye thing = 2 bars');
  check(lg.some(l => /^light mouth on/.test(l)), 'lips mode: the browser mouth is on (no face requested)');
  check(!(await T.p.evaluate(() => document.getElementById('err').style.display === 'block')), 'no red banner on a clean run');
  await endChecks(T, lg); await T.p.close(); }

console.log('\n== ENERGY: no dip at all = no win, nothing claimed');
{ const T = await open('&mode=script'); await T.p.click('#go');
  await feeder(T.p, `c => 'stand'`); await intro(T, 'energy');
  check(await T.until(/^session-end /, 120000), 'game -> goodbye -> end');
  const lg = await T.L();
  check(lg.filter(l => /^bar-result .*"round"/.test(l)).every(l => /"res":"pass"/.test(l)), 'every bar = pass');
  check(!lg.some(l => /^fact /.test(l)) && !lg.some(l => /^her \(note\) The camera saw it/.test(l)), 'NO fact, NO cheer');
  check(lg.some(l => /^her \(note\) One short cheer-on/.test(l)), '"Lower, lower!" cheer-on came (no claim)');
  await endChecks(T, lg); await T.p.close(); }

console.log('\n== THE CAP: a 20 s cap ends the session mid-game with a goodbye');
{ const T = await open('&mode=script&cap=20'); await T.p.click('#go');
  await feeder(T.p, `c => c.phase === 'freeze' ? 'still' : 'move'`); await intro(T, 'freeze');
  check(await T.until(/^cap \{/, 40000), 'the cap fires');
  check(await T.until(/^session-end .*"why":"cap"/, 30000), 'goodbye + end after the cap');
  const lg = await T.L(); const iEnd = lg.findIndex(l => /^end cap/.test(l));
  check(!lg.slice(iEnd).some(l => /^step (GAME|FRZ|BAR|GO)/.test(l)) && !lg.slice(iEnd).some(l => /^music play/.test(l)), 'nothing new starts after the cap');
  await endChecks(T, lg); await T.p.close(); }

console.log('\n== FACE: ?face=soulx with no pod = red [LIPS] banner at once, browser mouth stays, voice goes on');
{ const T = await open('&mode=lips&face=soulx'); await T.p.click('#go');
  check(await T.until(/^refused SoulX face not connected/), 'the failed face is named in a red banner');
  check(await T.p.evaluate(() => /\[LIPS\]/.test(document.getElementById('err').textContent)), 'the banner names the LIPS layer');
  check(await T.until(/^light mouth on/), 'the browser mouth is the fallback');
  check(await T.until(/^her Hi! I.m Nova/), 'her voice goes on'); await T.p.close(); }

console.log('\n== FACE: a (fake) face stream, D 200 ms: fed + voice delayed in the game; the stream stops = banner + mouth back');
{ const T = await open('&mode=lips&face=soulx&facefake=1&faced=200'); await T.p.click('#go');
  await feeder(T.p, `c => c.phase === 'freeze' ? 'still' : 'move'`); await intro(T, 'freeze');
  check(await T.until(/^face lips .*"on":true/, 40000), 'in the game the face lips go on (D 200 <= 400)');
  check(await T.until(/^api .*her voice playback delay.*"ms":200/), 'only her voice PLAYBACK waits by D (200 ms)');
  check(await T.p.evaluate(() => window.lightState && window.novaFace.state.feeding), 'feeding the face while it is healthy');
  check(await T.p.evaluate(() => document.getElementById('facebox').classList.contains('on')), 'the face panel shows in the game');
  await T.p.evaluate(() => window.faceFake.stop());
  check(await T.until(/^refused the SoulX face stream stopped/, 8000), 'a stalled face = red banner');
  check(await T.until(/^api .*her voice playback delay.*"ms":0/), 'her voice is back to undelayed at once');
  check(await T.p.evaluate(() => !document.getElementById('facebox').classList.contains('on')), 'the face panel is gone, the body mouth takes over');
  check(await T.until(/^session-end /, 90000), 'the session still ends cleanly');
  const lg = await T.L(); const iOn = lg.findIndex(l => /^face lips .*"on":true/.test(l)), iIntro = lg.findIndex(l => /^intro-done/.test(l));
  check(iIntro >= 0 && iOn > iIntro, 'the face is used only in the game (the intro is the wide body)');
  await endChecks(T, lg); await T.p.close(); }

console.log('\n== FACE: D 900 ms (> 400): lines play without face lips, 3 in a row = face off + banner');
{ const T = await open('&mode=lips&face=soulx&facefake=1&faced=900'); await T.p.click('#go');
  await feeder(T.p, `c => c.phase === 'freeze' ? 'still' : 'move'`); await intro(T, 'freeze');
  check(await T.until(/^face lips .*D 900 ms > 400/, 40000), 'D 900 > 400: face lips off, voice not delayed');
  check(await T.until(/^lips-late .*"n":3/, 40000), 'lips-late logged per line');
  check(await T.until(/^refused 3 lines in a row without face lips/, 5000), '3 in a row = face off + red banner');
  check(await T.until(/^session-end /, 90000), 'the session still ends cleanly');
  await endChecks(T, await T.L()); await T.p.close(); }

await b.close(); console.log(fail ? '\nFAILED ' + fail : '\nALL PASS'); process.exit(fail ? 1 : 0);
