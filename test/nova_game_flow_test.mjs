// NOVA GAME FLOW test (no network, no browser): shared/nova-game-flow.js on the REAL shared/voice-first.js core with a FAKE voice service
// (the same surface as the WebRTC data channel) + a fake camera + fake music. Proves the founder's step flow and the truth gate.
//   node test/nova_game_flow_test.mjs
import { voiceFirst } from '../shared/voice-first.js';
import { createNovaGame, STEPS, CORE } from '../shared/nova-game-flow.js';
let fail = 0; const check = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fail++; };
const sleep = ms => new Promise(r => setTimeout(r, ms));
globalThis.performance = globalThis.performance || { now: () => Date.now() };

/* fake voice service: response.create -> her audio for DUR ms; a tool call -> function args done + response.done (no message) */
function fake(DUR = 40) {
  const sent = []; let busy = 0, maxBusy = 0;
  const t = { sent, get maxBusy() { return maxBusy; }, onmessage: null,
    send(o) { sent.push(o);
      if (o.type === 'response.create') { busy++; maxBusy = Math.max(maxBusy, busy);
        setTimeout(() => t.onmessage({ type: 'response.created' }), 2);
        setTimeout(() => t.onmessage({ type: 'output_audio_buffer.started' }), 5);
        setTimeout(() => t.onmessage({ type: 'response.output_audio_transcript.done', transcript: String(o.response?.instructions || '(after tool)').slice(0, 60) }), 5 + DUR - 2);
        setTimeout(() => { busy--; t.onmessage({ type: 'output_audio_buffer.stopped' }); t.onmessage({ type: 'response.done', response: { status: 'completed', output: [{ type: 'message' }] } }); }, 5 + DUR); } },
    tool(name, args) { t.onmessage({ type: 'response.created' });
      t.onmessage({ type: 'response.function_call_arguments.done', name, call_id: 'c' + sent.length, arguments: JSON.stringify(args) });
      t.onmessage({ type: 'response.done', response: { status: 'completed', output: [{ type: 'function_call' }] } }); },
    kid(ms = 30) { t.onmessage({ type: 'input_audio_buffer.speech_started' }); setTimeout(() => t.onmessage({ type: 'input_audio_buffer.speech_stopped' }), ms); } };
  return t;
}
/* fake camera: a list of results, one per check */
function fakeCam(results) { const calls = []; let i = 0;
  const next = async (kind, o) => { calls.push(kind); await sleep(20); if (kind === 'goLow' && o.onLower && results.lower) o.onLower(); return { res: results.list[Math.min(i++, results.list.length - 1)] }; };
  return { calls, statue: o => next('statue', o), goLow: o => next('goLow', o) }; }
function fakeMusic() { const ev = []; return { ev, play() { ev.push('play'); }, pause() { ev.push('pause'); }, stop() { ev.push('stop'); } }; }

const FAST = { capMs: 20000, idleMs: 300, freezeRounds: 3, freezeDanceMs: [20, 40], energyRounds: 2, breakMs: 50, echoWaitMs: 20 };
async function game({ results, opts = {}, script }) {
  const T = fake(); const cam = fakeCam(results); const music = fakeMusic(); const logs = [];
  const flow = createNovaGame({ cam, music, opts: { ...FAST, ...opts }, log: (l, k, d) => logs.push({ l, k, d }) });
  const vf = await voiceFirst({ transport: T, tools: flow.tools, onEvent: k => flow.onEvent(k) });
  flow.attach(vf); const done = flow.run();
  const until = async (c, ms = 3000) => { const t = Date.now(); while (!c()) { if (Date.now() - t > ms) throw new Error('timeout'); await sleep(10); } };
  if (script) await script({ T, flow, until });
  const S = await done;
  const lines = T.sent.filter(o => o.type === 'response.create').map(o => o.response?.instructions || '');
  const facts = T.sent.filter(o => o.type === 'conversation.item.create' && o.item.type === 'message').map(o => o.item.content[0].text);
  return { S, T, cam, music, logs, lines, facts };
}
const nameAndPick = pick => async ({ T, flow, until }) => {
  await until(() => flow.S.step === 'NAME' && T.sent.some(o => o.type === 'response.create'));
  await sleep(60); T.tool('child_name', { name: 'Rafi' });
  await until(() => flow.S.step === 'PICK'); await sleep(60); T.tool('game_pick', { game: pick }); };
const law = (r, tag) => {
  check(!r.T.sent.some(o => o.type === 'response.cancel'), `${tag}: no response.cancel ever`);
  check(r.T.maxBusy === 1, `${tag}: one mouth - never two lines at once (max ${r.T.maxBusy})`);
  check(!r.lines.some(l => /great job|amazing|awesome|perfect/i.test(l.replace(/NEVER say: great job, amazing, awesome, perfect/g, ''))), `${tag}: no banned praise in any steered line`);
  check(!r.facts.some(f => /\b(oops|wrong|bad|failed|loser)\b/i.test(f)), `${tag}: never negative in the facts`);
};

// 1. FREEZE path, the camera sees a statue in round 2 only
{ const r = await game({ results: { list: ['pass', 'win', 'pass'] }, script: nameAndPick('freeze') });
  check(JSON.stringify(r.S.steps) === '["NAME","PICK","FREEZE","BREAK","BYE"]', 'freeze: NAME > PICK > FREEZE > BREAK > BYE (' + r.S.steps.join(' > ') + ')');
  check(r.S.name === 'Rafi' && r.S.pick === 'freeze' && r.S.pickHow === 'voice', 'freeze: name and pick came from HER tools');
  check(r.cam.calls.join(',') === 'statue,statue,statue', 'freeze: three statue checks on the camera');
  check(r.music.ev.filter(e => e === 'pause').length === 3 && r.music.ev.filter(e => e === 'play').length >= 3, 'freeze: the music plays and stops each round');
  check(r.S.wins.length === 1 && r.S.wins[0].round === 2, 'freeze: one win, round 2 (the camera win only)');
  check(r.facts.filter(f => /saw the child hold a real statue/.test(f)).length === 1, 'freeze truth gate: exactly one win fact, for the camera win');
  check(r.facts.filter(f => /did not see a 3-second statue/.test(f)).length === 2, 'freeze truth gate: the two passes claim nothing');
  check(/hold a real statue/.test(r.S.byeThing) && r.facts.some(f => /one true thing to name in the goodbye: the camera saw them hold a real statue/.test(f)), 'goodbye names one real thing (the statue the camera saw)');
  check(r.S.ended && /Begin PHASE BYE/.test(r.lines[r.lines.length - 1]), 'goodbye is her last line');
  check(r.T.sent.some(o => o.type === 'session.update' && o.session.instructions === CORE + '\n' + STEPS.FREEZE), 'freeze: the phase is a prompt state (session.update)');
  law(r, 'freeze'); }

// 2. ENERGY path, the camera sees a go-low in round 1, the bar slides up ('lower') on each
{ const r = await game({ results: { list: ['win', 'pass'], lower: true }, script: nameAndPick('energy') });
  check(JSON.stringify(r.S.steps) === '["NAME","PICK","ENERGY","BREAK","BYE"]', 'energy: NAME > PICK > ENERGY > BREAK > BYE (' + r.S.steps.join(' > ') + ')');
  check(r.cam.calls.join(',') === 'goLow,goLow', 'energy: two go-low bars on the camera');
  check(r.lines.filter(l => /You got it/.test(l)).length === 1 && /You got it, Rafi!/.test(r.lines.find(l => /You got it/.test(l))), 'energy: "You got it, Rafi!" said exactly once (the one camera win), exact words via say()');
  check(r.lines.filter(l => /Lower, lower/.test(l)).length === 2 && r.facts.filter(f => /bar slid up/.test(f)).length === 2, "energy: on 'lower' the bar fact + one cheer-on, claim nothing");
  check(/under the gold bar/.test(r.S.byeThing), 'energy: goodbye names the bar the camera saw');
  law(r, 'energy'); }

// 3. TRUTH GATE: the camera only ever says 'pass' -> no win line, no win fact, the goodbye claims no win
for (const pick of ['freeze', 'energy']) {
  const r = await game({ results: { list: ['pass'] }, script: nameAndPick(pick) });
  check(r.S.wins.length === 0, `truth gate (${pick}): a 'pass' is never a win`);
  check(!r.lines.some(l => /You got it/i.test(l)) && !r.lines.some(l => /Cheer the statue/.test(l)), `truth gate (${pick}): no win line was ever asked`);
  check(!r.facts.some(f => /saw the child (hold|go LOW)/.test(f)), `truth gate (${pick}): no win fact`);
  check(r.S.byeThing === 'they picked ' + (pick === 'freeze' ? 'Freeze' : 'Energy') + ' and danced with you', `truth gate (${pick}): goodbye names the real pick, not a win`);
  law(r, 'pass-' + pick); }

// 4. the backup button: a tap is a FACT, the page never speaks over her
{ const r = await game({ results: { list: ['pass'] }, script: async ({ T, flow, until }) => {
    await until(() => flow.S.step === 'NAME'); await sleep(60); T.tool('child_name', { name: 'Mia' });
    await until(() => flow.S.step === 'PICK'); flow.button('pick', 'energy'); } });
  check(r.S.pick === 'energy' && r.S.pickHow === 'button' && r.facts.some(f => /tapped the energy button/.test(f)), 'button: the tap picks Energy and is told to her as a fact');
  check(r.S.steps.includes('ENERGY'), 'button: the Energy game runs'); }

// 5. IDLE: nobody talks -> 3 nudges at 15 s (here 300 ms) each, then goodbye
{ const r = await game({ results: { list: ['pass'] } });
  check(r.S.nudges === 3 && r.logs.filter(x => x.k === 'nudge').length === 3, 'idle: exactly 3 nudges');
  check(JSON.stringify(r.S.steps) === '["NAME","BYE"]' && r.S.ended, 'idle: after the 3rd nudge, goodbye (' + r.S.steps.join(' > ') + ')');
  check(r.lines.filter(l => /still there/.test(l)).length === 3, 'idle: each nudge is one line of hers through the queue');
  check(r.S.byeThing === 'they came to play with you today', 'idle: the goodbye claims nothing the child did not do');
  law(r, 'idle'); }

// 6. a child who talks is not idle (the voice moves the idle clock)
{ let talks = 0; const r = await game({ results: { list: ['pass'] }, opts: { idleMs: 250 }, script: async ({ T, flow, until }) => {
    await until(() => flow.S.step === 'NAME');
    for (let i = 0; i < 6; i++) { await sleep(120); T.kid(20); talks++; }
    T.tool('child_name', { name: 'Noa' }); await until(() => flow.S.step === 'PICK'); await sleep(50); T.tool('game_pick', { game: 'freeze' }); } });
  check(talks === 6 && r.logs.filter(x => x.k === 'nudge' && x.d.what === 'name').length === 0, 'idle: a talking child gets no nudge'); }

// 7. 5-minute HARD CAP (here 1.2 s): the game stops, music stops, goodbye
{ const r = await game({ results: { list: ['pass'] }, opts: { capMs: 1200, freezeDanceMs: [5000, 5000] }, script: nameAndPick('freeze') });
  check(r.S.over === 'cap' && r.S.steps[r.S.steps.length - 1] === 'BYE' && !r.S.steps.includes('BREAK'), 'cap: the game is cut and she says goodbye (' + r.S.steps.join(' > ') + ')');
  check(r.music.ev[r.music.ev.length - 1] === 'stop', 'cap: the music stops');
  check(r.facts.some(f => /Time is up for today/.test(f)), 'cap: she is told time is up (a fact)');
  law(r, 'cap'); }

console.log(fail ? `\n${fail} FAILED` : '\nALL PASS'); process.exit(fail ? 1 : 0);
