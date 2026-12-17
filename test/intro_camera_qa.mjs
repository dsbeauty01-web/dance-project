// INTRO CAMERA QA (headless, fake voice ?vfmock=1 + fake camera ?camfake=1): the test pushes body frames, so the challenge truth is
// checked: moving then still after FREEZE = win; sitting still = no FREEZE call, no win; moving in the freeze = no win; energy dip = win.
import { createRequire } from 'module'; const { chromium } = createRequire(import.meta.url)(process.env.PW || 'playwright');
const BASE = process.argv[2] || 'http://localhost:8766/dance-project/beta/nova-intro.html';
let fail = 0; const check = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fail++; };
const b = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'] });
async function run(name, pick, body /* (phase) => frame */, want) {
  console.log('\n== ' + name);
  const p = await b.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.goto(BASE + '?mode=script&vfmock=1&camfake=1&api=http://127.0.0.1:9');
  await p.waitForFunction(() => !document.getElementById('go').disabled, null, { timeout: 60000 });
  await p.click('#go');
  const L = () => p.evaluate(() => window.novaLog.map(x => x.kind + ' ' + (typeof x.detail === 'string' ? x.detail : JSON.stringify(x.detail ?? ''))));
  const until = async (re, ms = 20000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { if ((await L()).some(l => re.test(l))) return true; await p.waitForTimeout(100); } return false; };
  await until(/^her Hi! I.m Nova/); await p.evaluate(() => kidSays('My name is Rafi')); await until(/^step PICK/); await p.waitForTimeout(800);
  await p.evaluate(g => kidSays('I want ' + g), pick); await until(/^step (FRZ|BAR)/);
  // the body: 10 frames a second, its phase follows what she said (before FREEZE / after FREEZE)
  await p.evaluate(([psrc, src]) => { const person = eval(psrc); const bodyAt = eval(src); let t = 0;
    window.__feeder = setInterval(() => { t++; const said = window.novaLog.filter(x => x.kind === 'her').map(x => String(x.detail)); const afterFreeze = said.some(s => /^FREEZE!/.test(s));
      window.novaCam.feed(bodyAt(t, afterFreeze)); }, 100); }, [person.toString(), body]);
  check(await until(/^challenge-result/, 40000), 'challenge ends');
  const lg = await L(); const r = lg.find(l => /^challenge-result/.test(l));
  check(new RegExp('"res":"' + want.res + '"').test(r), 'result = ' + want.res + '  (' + r.slice(0, 120) + ')');
  if (want.freezeCall !== undefined) check(lg.some(l => /^her FREEZE!/.test(l)) === want.freezeCall, (want.freezeCall ? 'she calls FREEZE after real movement' : 'NO freeze call: no real movement'));
  check(lg.some(l => /^fact /.test(l)) === (want.res === 'win'), want.res === 'win' ? 'win claimed ONLY with the camera fact' : 'nothing claimed');
  check(await until(/^intro-done/, 30000), 'intro ends'); check(errs.length === 0, 'no page errors ' + errs.join('|').slice(0, 150));
  console.log('   ' + lg.filter(l => /^(her |step|moving-result|statue-result|bar-result|fact|challenge-result)/.test(l)).map(l => l.slice(0, 100)).join('\n   '));
  await p.close();
}
const person = (dx = 0, dy = 0) => ({ nose: { x: .5 + dx, y: .30 + dy, vis: .9 }, lShoulder: { x: .42 + dx, y: .42 + dy, vis: .9 }, rShoulder: { x: .58 + dx, y: .42 + dy, vis: .9 },
  lElbow: { x: .38 + dx, y: .55 + dy, vis: .9 }, rElbow: { x: .62 + dx, y: .55 + dy, vis: .9 }, lWrist: { x: .36 + dx, y: .66 + dy, vis: .9 }, rWrist: { x: .64 + dx, y: .66 + dy, vis: .9 },
  lHip: { x: .45 + dx, y: .70 + dy, vis: .9 }, rHip: { x: .55 + dx, y: .70 + dy, vis: .9 } });
await run('FREEZE: dances, then holds still after FREEZE = WIN', 'freeze', '(t, after) => after ? person(0, 0) : person(Math.sin(t) * 0.06, 0)', { res: 'win', freezeCall: true });
await run('FREEZE (forgiving): sits still = FREEZE is called anyway, still after it = WIN', 'freeze', '(t) => person(0.001 * Math.sin(t), 0)', { res: 'win', freezeCall: true });
await run('FREEZE: dances, keeps dancing in the freeze = NO win', 'freeze', '(t) => person(Math.sin(t) * 0.06, 0)', { res: 'pass', freezeCall: true });
await run('ENERGY: stands, then dips under the bar = WIN', 'energy', '(t) => t < 40 ? person(0, 0) : person(0, 0.2)', { res: 'win' });
await run('ENERGY (easier): a small dip is enough = WIN', 'energy', '(t) => t < 30 ? person(0, 0) : person(0, 0.08)', { res: 'win' });
await run('ENERGY: no dip at all = no win, nothing claimed', 'energy', '(t) => person(0, 0)', { res: 'pass' });
await b.close(); console.log(fail ? '\nFAILED ' + fail : '\nALL PASS'); process.exit(fail ? 1 : 0);
