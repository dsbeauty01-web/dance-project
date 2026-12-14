/* test/kid_voice_test.mjs — 2026-12-13 Energy v7 speed. node test/kid_voice_test.mjs
   1) shared/nova-bridge.js voiceFeed (the child's REAL last word from the page's mic level): 'nova:kid-quiet' fires ~0.3-0.4 s after the
      last voiced buffer, never on her own voice, never on a short blip; kidLastVoiceAt() = the last voiced buffer.
   2) shared/smart-react.js: her instant reaction follows the skill nova-smart-reactions (not every turn, not a one-word yes, not the name
      turn, not at Ready, >= 8 s apart, rotated clips, one decision per turn).
   3) shared/kid-input.js: the reply clock of a spoken turn starts at the last word (source check). */
import { readFileSync, existsSync } from 'node:fs';
let fail = 0; const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fail++; };
const br = readFileSync(new URL('../shared/nova-bridge.js', import.meta.url), 'utf8');
const body = br.slice(br.indexOf('const VOICE = {'), br.indexOf('export function kidLastVoiceAt()'));
const events = [];
const env = { micGated: false, herOn: false, herOffAt: -1e9, localHoldUntil: 0, tapOpen: false };
const window = { dispatchEvent: e => events.push(e) };
class CustomEvent { constructor(type, o) { this.type = type; this.detail = o.detail; } }
const ECHO_TAIL_MS = 300;
const make = new Function('env', 'window', 'CustomEvent', 'ECHO_TAIL_MS',
  'let { micGated, herOn, herOffAt, localHoldUntil, tapOpen } = env;\n' + body.replace(/micGated \|\| herOn \|\| now - herOffAt < ECHO_TAIL_MS \|\| now < localHoldUntil/, 'env.micGated || env.herOn || now - env.herOffAt < ECHO_TAIL_MS || now < env.localHoldUntil').replace('!tapOpen', '!env.tapOpen') + '\nreturn { VOICE, voiceFeed };');
const { VOICE, voiceFeed } = make(env, window, CustomEvent, ECHO_TAIL_MS);
const BUF = 4096, RATE = 48000, MS = 1000 * BUF / RATE;     // 85.3 ms per buffer
let t = 0; const feed = (sec, pk) => { const end = t + sec * 1000; while (t < end) { t += MS; voiceFeed(pk + (Math.random() - 0.5) * pk * 0.2, t, BUF, RATE); } };
feed(3, 0.004);                                            // the room
ok(events.length === 0, 'room noise only: no event');
feed(1.5, 0.08); const lastVoice = VOICE.lastAt; feed(1.0, 0.004);
ok(events.length === 1 && events[0].type === 'nova:kid-quiet', 'a 1.5 s sentence -> one nova:kid-quiet');
const q = events[0]?.detail || {};
ok(q.voiceS >= 1.3 && q.voiceS <= 1.7, 'voice length ' + q.voiceS + ' s (1.5 s spoken)');
ok(q.lastVoiceAt === lastVoice && q.quietMs >= 300 && q.quietMs <= 400, 'fires ' + q.quietMs + ' ms after the last voiced buffer (target < 500 ms for the instant reaction)');
feed(0.15, 0.08); feed(1, 0.004);
ok(events.length === 1, 'a 0.15 s blip: no event');
env.herOn = true; feed(2, 0.09); env.herOn = false; env.herOffAt = t; feed(1, 0.004);
ok(events.length === 1, 'her own voice (echo) never counts as the child');
feed(0.6, 0.08); feed(0.2, 0.004); feed(0.8, 0.08); feed(0.6, 0.004);
ok(events.length === 2 && events[1].detail.voiceS >= 1.4, 'a 0.2 s breath inside a sentence = one turn (' + events[1]?.detail.voiceS + ' s)');
feed(5, 0.03); ok(VOICE.floor > 0.004, 'a louder room lifts the floor (' + VOICE.floor.toFixed(4) + ')');

const { createSmartReact, REACT } = await import('../shared/smart-react.js');
const R = createSmartReact(); let now = 0;
const turn = (voiceS, step = 'CHAT', extra = {}) => { now += 3000; R.newTurn(); return R.decide({ now, voiceS, src: 'local', wide: true, herOn: false, shown: true, step, rand: 0.3, ...extra }); };
let d = turn(2.6); ok(!!d.hum && /audio\/react\/s_(ooh|mmhm|uhhuh|mmm)\.mp3$/.test(d.hum), 'a real sentence in CHAT -> her instant sound in her voice: ' + d.hum);
const first = d.hum;
ok(R.decide({ now, voiceS: 2.6, src: 'server', wide: true, shown: true, step: 'CHAT' }).dup === true, "the brain's kid_stopped for the same turn is ignored");
d = turn(2.6); ok(!d.hum && d.why.includes('hummed last turn'), 'never two turns in a row');
now += 9000; d = turn(2.6); ok(!!d.hum && d.hum !== first, 'later turn: a different clip (' + d.hum.split('/').pop() + ')');
now += 9000; d = turn(0.6); ok(!d.hum && /short turn/.test(d.why.join()), 'a one-word "yes" (0.6 s): no hum, her answer comes');
now += 9000; d = turn(2.0, 'READY'); ok(!d.hum && /Ready/.test(d.why.join()), 'Ready: no hum');
now += 9000; d = turn(2.0, 'NAME'); ok(!d.hum && /name/.test(d.why.join()), 'the name turn: no hum');
now += 9000; d = turn(2.0, 'LIGHT', { herOn: true }); ok(!d.hum, 'never over her voice');
now += 9000; d = turn(2.0, 'LIGHT'); ok(!!d.hum, 'LIGHT, a real sentence, 9 s after: hum');
d = turn(2.0, 'LIGHT'); now += 1; d = turn(2.0, 'LIGHT'); ok(!d.hum && /since the last/.test(d.why.join()), '< 8 s since the last: no hum');
let hums = 0; const R2 = createSmartReact(); let n2 = 0; for (let i = 0; i < 12; i++){ n2 += 4000; R2.newTurn(); if (R2.decide({ now: n2, voiceS: 2, wide: true, shown: true, step: 'CHAT' }).hum) hums++; }
ok(hums >= 2 && hums <= 6, '12 long turns 4 s apart -> ' + hums + ' hums (the skill: about 1 in 3, never every turn)');

const ki = readFileSync(new URL('../shared/kid-input.js', import.meta.url), 'utf8');
ok(/kidLastVoiceAt\(\)/.test(ki) && /at: lv, serverLagMs/.test(ki) && /clock: 'last-word'/.test(ki), "reply-time of a spoken turn starts at the child's last voiced buffer (clock 'last-word', serverLagMs logged)");
const e7 = readFileSync(new URL('../beta/energy7.html', import.meta.url), 'utf8');
ok(/addEventListener\('nova:kid-quiet'/.test(e7) && /createSmartReact\(\{ dir: (E7_REACT_DIR|E7_DIR)[,} ]/.test(e7), 'energy7 reacts at the local last word (nova:kid-quiet)');
// 2026-12-13 voice pick (Refael: coral, B.mp3): energy7's instant sounds are the coral set, the same keys; Freeze v4 keeps the shimmer set
ok(/const E7_REACT_DIR = '\.\.\/audio\/energy7_coral\/s_'/.test(e7), 'energy7 instant sounds come from audio/energy7_coral/ (coral)');
const coral = REACT.clips.filter(c => existsSync(new URL('../audio/energy7_coral/s_' + c + '.mp3', import.meta.url)) && existsSync(new URL('../audio/react/s_' + c + '.mp3', import.meta.url)));
ok(coral.length === REACT.clips.length, 'every instant sound exists in coral AND the shimmer original is kept (' + coral.length + '/' + REACT.clips.length + ')');
ok(REACT.dir === '../audio/react/s_' && !/energy7_coral/.test(readFileSync(new URL('../beta/freeze4.html', import.meta.url), 'utf8')), 'Freeze v4 keeps the shimmer instant sounds (audio/react/s_*)');
ok(/(E7_REACT_DIR|E7_DIR) \+ c \+ '\.mp3'/.test(e7), 'a missing coral sound = the red banner (checked with the body clips from Play)');
// ENERGY v8 (law 13): >= 8 variants per canned sound set, every file present, speed/pitch jitter, >= 12 s apart
const m8 = e7.match(/const E7_CLIPS = \[([^\]]+)\]/); const e7clips = m8 ? m8[1].split(',').map(x => x.trim().replace(/'/g, '')) : [];
ok(e7clips.length >= 8 && e7clips.every(c => existsSync(new URL('../audio/energy7_coral/s_' + c + '.mp3', import.meta.url))), 'energy7 has >= 8 instant sounds and every file exists (' + e7clips.length + ')');
ok(/playbackRate = 0\.97 \+ Math\.random\(\) \* 0\.06/.test(e7) && /gapMs: 12000/.test(e7), 'energy7 instant sounds: +-3 % speed/pitch jitter, >= 12 s apart');
console.log(fail ? `\n${fail} FAILED` : '\nALL PASS'); process.exit(fail ? 1 : 0);
