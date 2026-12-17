/* test/kid_input_test.mjs — shared/kid-input.js (yes/no question test) + shared/live-steady.js (the flicker fallback's switch logic,
   on a fake live picture). node test/kid_input_test.mjs */
let fail = 0; const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fail++; };
/* kid-input imports the bridge (browser globals): only its pure regex is tested here, read from the file */
import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../shared/kid-input.js', import.meta.url), 'utf8');
const YESNO_RE = eval(src.match(/export const YESNO_RE = (\/.*\/i);/)[1]); const isYesNo = t => YESNO_RE.test(String(t || '').trim());
for (const t of ['Are you ready?', 'Ready for our big fast dance?', 'Whoa, Mia, so low! Ready for our big fast dance?', 'Do you dance at home?', 'Mia! Hi! Do you like pizza?', 'Can you go low?'])
  ok(isYesNo(t), 'yes/no question: ' + t);
for (const t of ["What's your name?", 'What did you eat today?', "Let's go!", 'Yesss! So low!', 'Where do you live?'])
  ok(!isYesNo(t), 'not yes/no: ' + t);
/* live-steady on a fake clock + a fake <video> without requestVideoFrameCallback (the polling path) */
let now = 0; globalThis.performance = { now: () => now };
const timers = []; globalThis.setInterval = (f, ms) => { timers.push({ f, ms, next: now + ms }); return timers.length; }; globalThis.clearInterval = () => {};
const { createSteady, STEADY } = await import('../shared/live-steady.js');
const v = { currentTime: 0 }, logs = [], sw = [];
const S = createSteady({ video: v, log: (k, d) => logs.push(d), onSwitch: (m, why) => sw.push([m, +(now / 1000).toFixed(1), why]), active: () => true });
function run(toMs, fps){ while (now < toMs){ now += 10; if (fps && Math.floor(now / (1000 / fps)) !== Math.floor((now - 10) / (1000 / fps))) v.currentTime += 1 / fps; for (const t of timers) while (t.next <= now){ t.next += t.ms; t.f(); } } }
run(5000, 25); ok(sw.length === 0, 'steady 25 fps: no switch');
run(5600, 0); ok(sw.length === 1 && sw[0][0] === 'fallback' && /frozen/.test(sw[0][2]), 'frozen picture -> her local clip within ' + STEADY.freezeMs + ' ms (+ one check): ' + JSON.stringify(sw[0]));
run(7000, 25); ok(sw.length === 1, 'back to 25 fps: still on her clip (not steady 3 s yet)');
run(9500, 25); ok(sw.length === 2 && sw[1][0] === 'live', 'steady 3 s -> live again: ' + JSON.stringify(sw[1]));
run(12000, 7); ok(sw.length === 3 && sw[2][0] === 'fallback' && /low/.test(sw[2][2]), 'weak network 7 fps -> her clip: ' + JSON.stringify(sw[2]));
run(14000, 25); run(15000, 3); run(16500, 25); ok(sw.length === 3, 'a 1 s dip while on the clip restarts the 3 s: no flapping');
run(19000, 25); ok(sw[sw.length - 1][0] === 'live' && sw.length === 4, 'steady again -> live (4 switches in all, each logged): ' + logs.length + ' log lines');
console.log(fail ? `\n${fail} FAILED` : '\nALL PASS'); process.exit(fail ? 1 : 0);
