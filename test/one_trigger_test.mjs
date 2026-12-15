// ONE TRIGGER + TOOLS ONLY IN THEIR STEP (skill voice-first-avatar, Refael test 2026-12-15: page pushed "Begin PHASE NAME" after
// she had greeted, and she called child_name("Nova")).   node test/one_trigger_test.mjs
import { voiceFirst } from '../shared/voice-first.js';
let fail = 0; const check = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fail++; };
const sleep = ms => new Promise(r => setTimeout(r, ms));
function fake() { const sent = []; const t = { sent, onmessage: null, send(o) { sent.push(o);
  if (o.type === 'response.create') { setTimeout(() => t.onmessage({ type: 'response.created' }), 5); setTimeout(() => t.onmessage({ type: 'output_audio_buffer.started' }), 20);
    setTimeout(() => { t.onmessage({ type: 'output_audio_buffer.stopped' }); t.onmessage({ type: 'response.done', response: { status: 'completed', output: [{ type: 'message' }] } }); }, 80); } } }; return t; }
const creates = T => T.sent.filter(o => o.type === 'response.create').length;
const tools = [{ name: 'child_name', handler: () => 'ok' }, { name: 'game_pick', handler: () => 'ok' }];
// 1. opener goes out when nobody spoke yet
{ const T = fake(); const vf = await voiceFirst({ transport: T, tools }); await vf.opener('greet'); check(creates(T) === 1, 'opener is said when nobody spoke yet'); }
// 2. the child spoke and she answered by herself -> the opener is DROPPED (no second push on top)
{ const T = fake(); const vf = await voiceFirst({ transport: T, tools });
  T.onmessage({ type: 'input_audio_buffer.speech_started' }); const p = vf.opener('greet');
  T.onmessage({ type: 'input_audio_buffer.speech_stopped' }); T.onmessage({ type: 'response.created' }); T.onmessage({ type: 'output_audio_buffer.started' });
  T.onmessage({ type: 'response.output_audio_transcript.done', transcript: 'Hi! I am Nova! What is your name?' });
  await sleep(50); T.onmessage({ type: 'output_audio_buffer.stopped' }); T.onmessage({ type: 'response.done', response: { status: 'completed', output: [{ type: 'message' }] } });
  await p; check(creates(T) === 0, 'opener dropped: she already answered the child herself (no page push on top)'); }
// 3. setStep sends ONLY that step's tools; a step with none sends tool_choice none
{ const T = fake(); const vf = await voiceFirst({ transport: T, tools });
  vf.setStep('PHASE NAME', ['child_name']); let u = T.sent.filter(o => o.type === 'session.update').pop().session;
  check(u.tools.length === 1 && u.tools[0].name === 'child_name' && u.tool_choice === 'auto', 'NAME step exposes only child_name');
  vf.setStep('PHASE GO', []); u = T.sent.filter(o => o.type === 'session.update').pop().session;
  check(u.tools.length === 0 && u.tool_choice === 'none', 'a step with no tools exposes none');
  check(T.sent.every(o => o.type !== 'response.cancel'), 'no response.cancel ever'); }
console.log(fail ? '\nFAILED ' + fail : '\nALL PASS'); process.exit(fail ? 1 : 0);
