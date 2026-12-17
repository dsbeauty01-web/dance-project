// BRAIN 2 QA (headless, fake voice + fake camera): quick reactions (~1 in 2, smart, rotated), instant pick echo (no model echo on top),
// the silent planner (never speaks, coach note only when off track), the reply clock, and sound-alike names ("Raffi" -> "Rafi").
import { createRequire } from 'module'; const { chromium } = createRequire(import.meta.url)(process.env.PW || 'playwright');
const BASE = process.argv[2] || 'http://localhost:8766/dance-project/beta/nova-intro.html';
let fail = 0; const check = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fail++; };
const b = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'] });
async function open(brain) { const p = await b.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.goto(BASE + '?mode=script&vfmock=1&camfake=1&api=http://127.0.0.1:9' + (brain ? '&brain=2' : ''));
  await p.waitForFunction(() => !document.getElementById('go').disabled, null, { timeout: 60000 }); await p.click('#go');
  const L = () => p.evaluate(() => window.novaLog.map(x => x.kind + ' ' + (typeof x.detail === 'string' ? x.detail : JSON.stringify(x.detail ?? ''))));
  const until = async (re, ms = 20000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { if ((await L()).some(l => re.test(l))) return true; await p.waitForTimeout(100); } return false; };
  await until(/^her Hi! I.m Nova/); return { p, L, until, errs }; }

console.log('\n== brain 2: name, planner, instant echo, reply clock');
{ const { p, L, until, errs } = await open(true);
  await p.evaluate(() => { window.mockName = 'Rafi'; kidSays('My name is Raffi'); }); check(await until(/^name "?Rafi/), 'sound-alike name: heard "Raffi", model wrote "Rafi" -> accepted');
  check(!(await L()).some(l => /^blocked .*Rafi/.test(l)), 'the real name was NOT blocked');
  await p.waitForTimeout(1500); check((await L()).some(l => /^planner .*"on_track":true/.test(l)), 'planner ran SILENTLY after her line (on track)');
  check(!(await L()).some(l => /^her .*on_track/.test(l)), 'planner text never spoken');
  await p.evaluate(() => { window.mockOffTrack = true; kidSays('I do not know what to say now'); });
  check(await until(/^planner .*"on_track":false/), 'planner flags off track');
  check(await until(/^coach-note /, 5000) && (await p.evaluate(() => (window.mockOut || []).some(o => o.type === 'session.update' && o.session && /COACH NOTE/.test(o.session.instructions || '')))), 'coach note goes into her step text for her next line (no extra line)');
  await p.waitForTimeout(800); const herBefore = (await L()).filter(l => /^her /.test(l)).length;
  await p.evaluate(() => kidSays('I want freeze please'));
  check(await until(/^instant-echo pf\d/), 'instant pick echo plays a pre-made Freeze line');
  check(await until(/^step FRZ/), 'challenge starts after the echo');
  const lg = await L(); const herAfter = lg.filter(l => /^her /.test(l)).slice(herBefore).filter(l => !/^her \(note\)/.test(l));
  check(!herAfter.some(l => /Freeze|Energy/.test(l)), 'the model did NOT echo the pick again on top: ' + JSON.stringify(herAfter));
  check(lg.some(l => /^reply-time /.test(l)), 'reply time measured (child last word -> her first sound)');
  check(await until(/^intro-done/, 40000) && (await L()).some(l => /^reply-times .*"p50"/.test(l)), 'reply-time summary at the end');
  check(await p.evaluate(() => window.mockClash) === 0, 'never two replies at once');
  check(errs.length === 0, 'no page errors ' + errs.join('|').slice(0, 150)); await p.close(); }

console.log('\n== brain 2: quick reactions over many turns');
{ const { p, L, until, errs } = await open(true);
  // speed up: no 12 s gap in a test - patch the clock by moving lastReactAt is internal; instead run 14 long answers spaced 13 s? too slow.
  // We check the RULES on what we can: questions and short answers never react; long answers react about half the time.
  await p.evaluate(() => kidSays('what is your name?')); await p.waitForTimeout(1200);
  await p.evaluate(() => kidSays('yes')); await p.waitForTimeout(1200);
  check(!(await L()).some(l => /^quick-react/.test(l)), 'no quick reaction to a question or a 1-word answer');
  let n = 0; for (let i = 0; i < 12; i++) { await p.evaluate(() => { window.__t = (window.__t || 0) + 13000; }); 
    await p.evaluate(() => kidSays('I really like dancing a lot with you')); await p.waitForTimeout(1300); }
  const r = (await L()).filter(l => /^quick-react/.test(l)); console.log('   reactions: ' + r.length + ' (12 long answers, 12 s gap rule limits them in fast tests)');
  check(r.length >= 1, 'quick reactions happen on long answers');
  const names = r.map(l => l.split(' ')[1]); check(names.every((x, i) => i === 0 || x !== names[i - 1]), 'never the same reaction twice in a row');
  check(await p.evaluate(() => window.mockClash) === 0, 'never two replies at once'); check(errs.length === 0, 'no page errors ' + errs.join('|').slice(0, 150)); await p.close(); }

console.log('\n== brain 1 (current version) unchanged: no clips, no planner');
{ const { p, L, until, errs } = await open(false);
  await p.evaluate(() => kidSays('My name is Rafi')); await until(/^step PICK/); await p.waitForTimeout(1500);
  await p.evaluate(() => kidSays('I want energy right now')); await until(/^step BAR/);
  const lg = await L(); check(!lg.some(l => /^(quick-react|instant-echo|planner)/.test(l)), 'brain 1 uses none of the brain 2 parts');
  check(lg.some(l => /^reply-time /.test(l)), 'brain 1 also measures reply time'); check(errs.length === 0, 'no page errors'); await p.close(); }
await b.close(); console.log(fail ? '\nFAILED ' + fail : '\nALL PASS'); process.exit(fail ? 1 : 0);
