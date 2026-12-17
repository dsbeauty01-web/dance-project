// INTRO FLOW QA (headless Chrome, fake voice ?vfmock=1, fake camera with no body). Runs the whole intro the way a child would, plus the
// traps from Refael's tests: room noise, a made-up name, a name correction, 2-3 inputs at once. node test/intro_flow_qa.mjs [baseURL]
import { createRequire } from 'module'; const { chromium } = createRequire(import.meta.url)(process.env.PW || 'playwright');
const BASE = process.argv[2] || 'http://localhost:8766/dance-project/beta/nova-intro.html';
let fail = 0; const check = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fail++; };
const b = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'] });

async function run(name, pick, extra) {
  console.log('\n== ' + name);
  const p = await b.newPage(); const errs = [];
  p.on('pageerror', e => errs.push(e.message));
  await p.goto(BASE + '?mode=script&vfmock=1&api=http://127.0.0.1:9');   // key server unreachable on purpose: the mock needs none
  await p.waitForFunction(() => !document.getElementById('go').disabled, null, { timeout: 60000 });
  const L = () => p.evaluate(() => window.novaLog.map(x => x.kind + ' ' + (typeof x.detail === 'string' ? x.detail : JSON.stringify(x.detail ?? ''))));
  const warmIdx = (await L()).findIndex(l => l.startsWith('camera warm'));
  check(warmIdx >= 0, 'camera warmed BEFORE Play (point 1)');
  await p.click('#go');
  const until = async (re, ms = 20000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { if ((await L()).some(l => re.test(l))) return true; await p.waitForTimeout(100); } return false; };
  const her = async () => (await L()).filter(l => l.startsWith('her ')).length;
  check(await until(/^step NAME/), 'step NAME right at connect');
  check(await until(/^her Hi! I.m Nova/), 'she greets'); await p.waitForTimeout(600); check((await L()).filter(l => /^her Hi! I.m Nova/.test(l)).length === 1, 'she greets only once');
  // noise: no answer
  let n = await her(); await p.evaluate(() => kidSays('')); await p.waitForTimeout(1500);
  check(await her() === n && (await L()).some(l => /^noise ignored/.test(l)), 'room noise gets NO answer (point 2)');
  if (extra === 'bad') { await p.evaluate(() => { window.mockBad = true; kidSays('Hi there'); }); await p.waitForTimeout(2500);
    check((await L()).some(l => /blocked.*name not heard.*Jackson/.test(l)) && !(await L()).some(l => /^name /.test(l)), 'a made-up name (Jackson) is BLOCKED'); }
  await p.evaluate(() => kidSays('My name is Rafi')); check(await until(/^name "?Rafi/), 'real name saved: Rafi'); check(await until(/^step PICK/), 'step PICK after the name');
  if (extra === 'correct') { await p.waitForTimeout(1500); await p.evaluate(() => kidSays('No, my name is Socrates')); check(await until(/name-corrected.*Socrates/), 'name corrected to Socrates (point 7)'); }
  await p.waitForTimeout(1200);
  if (extra === 'burst') {   // 2-3 inputs at once: the child talks while the pick echo and a page note are queued
    await p.evaluate((g) => { kidSays('I want ' + g); setTimeout(() => kidSays('hurry up please'), 200); }, pick);
  } else await p.evaluate((g) => kidSays('I want ' + g), pick);
  check(await until(new RegExp('^pick .*' + pick)), 'pick saved: ' + pick);
  check(await until(new RegExp('^step ' + (pick === 'freeze' ? 'FRZ' : 'BAR'))), 'challenge step starts after her echo');
  check(await until(/^challenge-result/, 40000), 'challenge ends');
  const lg = await L();
  if (pick === 'freeze') { check(lg.some(l => /moving-result.*pass/.test(l)), 'no body moving on camera = no movement = pass');
    check(!lg.some(l => /^fact /.test(l)), 'NO win claimed without the camera seeing it (points 5+6)');
    check(lg.some(l => /^statue-result .*pass/.test(l)), 'no body on camera = the freeze is not won'); }
  check(await until(/^intro-done/, 30000), 'intro ENDS cleanly (point 8)');
  const fin = await L();
  check(!fin.some(l => /^refused .*banned/.test(l)), 'no banned word (point 9)');
  const clash = await p.evaluate(() => window.mockClash); check(clash === 0, 'never two replies at once (0 refused, point 4): ' + clash);
  check(errs.length === 0, 'no page errors ' + (errs.join(' | ').slice(0, 200)));
  const order = fin.filter(l => /^(her|you|step|name|pick|noise|fact|challenge-result|intro-done|blocked|name-corrected)/.test(l)).map(l => l.slice(0, 90));
  console.log('   ' + order.join('\n   '));
  await p.close();
}
await run('FREEZE, happy path', 'freeze');
await run('ENERGY, with a made-up name trap', 'energy', 'bad');
await run('FREEZE, name correction', 'freeze', 'correct');
await run('FREEZE, 2 inputs at once', 'freeze', 'burst');
await b.close();
console.log(fail ? '\nFAILED ' + fail : '\nALL PASS'); process.exit(fail ? 1 : 0);
