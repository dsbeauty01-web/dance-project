// FIXES from Refael's live test 76w (2026-12-16): (1) an old coach note is erased by the pick, (2) the picked game is locked in her
// instructions, (3) too close to the camera -> "step back" before the bar, (4) the end step listens only, (5) early reply on long talk.
import { createRequire } from 'module'; const { chromium } = createRequire(import.meta.url)(process.env.PW || 'playwright');
const BASE = process.argv[2] || 'http://localhost:8766/dance-project/beta/nova-intro.html';
let fail = 0; const check = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fail++; };
const b = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'] });
async function open(q) { const p = await b.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.goto(BASE + '?mode=script&vfmock=1&camfake=1&api=http://127.0.0.1:9' + q);
  await p.waitForFunction(() => !document.getElementById('go').disabled, null, { timeout: 60000 }); await p.click('#go');
  const L = () => p.evaluate(() => window.novaLog.map(x => x.kind + ' ' + (typeof x.detail === 'string' ? x.detail : JSON.stringify(x.detail ?? ''))));
  const until = async (re, ms = 20000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { if ((await L()).some(l => re.test(l))) return true; await p.waitForTimeout(100); } return false; };
  const lastInstr = () => p.evaluate(() => { const u = window.mockOut.filter(o => o.type === 'session.update' && o.session && o.session.instructions); return u.length ? u[u.length - 1].session.instructions : ''; });
  await until(/^her Hi! I.m Nova/); return { p, L, until, errs, lastInstr }; }
const person = `(dx, dy, s = 1) => ({ nose: { x: .5 + dx, y: .30 * s + dy, vis: .9 }, lShoulder: { x: .5 - .08 * s + dx, y: .42 * s + dy, vis: .9 }, rShoulder: { x: .5 + .08 * s + dx, y: .42 * s + dy, vis: .9 },
  lElbow: { x: .38 + dx, y: .55 + dy, vis: .9 }, rElbow: { x: .62 + dx, y: .55 + dy, vis: .9 }, lWrist: { x: .36 + dx, y: .66 + dy, vis: .9 }, rWrist: { x: .64 + dx, y: .66 + dy, vis: .9 },
  lHip: { x: .45 + dx, y: .70 * s + dy, vis: s > 1.3 ? .1 : .9 }, rHip: { x: .55 + dx, y: .70 * s + dy, vis: s > 1.3 ? .1 : .9 } })`;

console.log('\n== (1)+(2)+(3): coach note, tap Energy, locked game, too close then steps back');
{ const { p, L, until, errs, lastInstr } = await open('&brain=2&fit=1');
  await p.evaluate(() => kidSays('My name is Lolo', 800)); await until(/^step PICK/);
  await p.evaluate(() => { window.mockOffTrack = true; kidSays('I feel like crazy today', 800); });
  check(await until(/^coach-note /), 'planner coach note written into the step');
  // close body first (shoulders 0.4+ wide, hips out of the picture), then after 3 s a body that stepped back
  await p.evaluate(([ps]) => { const person = eval(ps); let t = 0; window.__f = setInterval(() => { window.novaCam.feed(!window.__far ? person(0, 0, 1.6) : (t++ < 30 ? person(0, 0, 1) : person(0, 0.2, 1))); }, 100); }, [person]);
  await p.click('#pick button[data-g="energy"]');
  check(await until(/^step BAR/), 'tap Energy -> BAR step');
  const ins = await lastInstr();
  check(!/COACH NOTE/.test(ins), '(1) the old coach note is ERASED by the new step');
  check(/THE GAME IS ENERGY/.test(ins) && /Never say the word "freeze"/.test(ins), '(2) the game is LOCKED in her instructions');
  check(await until(/^fit .*"ok":false/), '(3) camera sees the child too close');
  check(await until(/^her \(note\) The child is too close/), '(3) she asks them to step back BEFORE the bar');
  await p.waitForTimeout(1500); await p.evaluate(() => { window.__far = true; });   // the child steps back
  check(await until(/^fit-after .*"ok":true/, 15000), '(3) after stepping back the fit is ok');
  check(await until(/^bar .*armed/, 15000), '(3) the bar is set only after that');
  check(await until(/^challenge-result/, 40000), 'challenge ends');
  check(await p.evaluate(() => window.mockClash) === 0, 'never two replies at once'); check(errs.length === 0, 'no page errors ' + errs.join('|').slice(0, 150)); await p.close(); }

console.log('\n== (4)+(5): early reply, long noise, end step listens only');
{ const { p, L, until, errs } = await open('');
  await p.evaluate(() => kidSays('My name is Rafi', 800));
  check(await until(/^early-reply /), '(5) long talk -> she starts at once (early reply)');
  await until(/^you My name is Rafi/); const lg = await L(); const iE = lg.findIndex(l => /^early-reply/.test(l)), iY = lg.findIndex(l => /^you My name is Rafi/.test(l));
  check(iE >= 0 && iY > iE, '(5) the answer started BEFORE the written words arrived (early ' + iE + ', words ' + iY + ')');
  if (!(iE >= 0 && iY > iE)) console.log(lg.slice(0, 25).join('\n'));
  check(await until(/^name "?Rafi/), '(5) the name still passes the truth check (it waits for the words)');
  await p.waitForTimeout(1500);
  await p.evaluate(() => kidSays('', 900)); check(await until(/^noise-answered/), '(5) known cost, logged: a long noise got an answer');
  await p.evaluate(() => kidSays('', 250)); await p.waitForTimeout(800); check((await L()).filter(l => /^noise ignored/.test(l)).length >= 1, '(5) a short noise is still ignored');
  await p.waitForTimeout(1200); await p.evaluate(() => kidSays('I want freeze please', 800)); await until(/^step FRZ/);
  await p.evaluate(([ps]) => { const person = eval(ps); window.__f = setInterval(() => window.novaCam.feed(person(0.001, 0)), 100); }, [person]);
  check(await until(/^listen-only/, 40000), '(4) end step: listen only');
  const n0 = await p.evaluate(() => window.mockOut.filter(o => o.type === 'response.create').length);
  await p.evaluate(() => { kidSays('wow this is so fun', 800); setTimeout(() => kidSays('OK okay yes', 800), 1500); });
  await until(/^intro-done/, 20000); await p.waitForTimeout(500);
  const creates = await p.evaluate(() => window.mockOut.filter(o => o.type === 'response.create').map(o => (o.response && o.response.instructions || '(reply to child)').slice(-80)));
  const after = creates.slice(n0); check(after.every(t => t !== '(reply to child)'), '(4) in the end step she answers the child NOTHING: ' + JSON.stringify(after));
  check(errs.length === 0, 'no page errors ' + errs.join('|').slice(0, 150)); await p.close(); }
await b.close(); console.log(fail ? '\nFAILED ' + fail : '\nALL PASS'); process.exit(fail ? 1 : 0);
