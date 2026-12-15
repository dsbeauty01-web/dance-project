// VOICE-FIRST CORE test (no network): a fake voice service checks the ONE-MOUTH rules of shared/voice-first.js.
//   node test/voice_first_test.mjs
import { voiceFirst } from '../shared/voice-first.js';
let fail = 0; const check = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fail++; };
const sleep = ms => new Promise(r => setTimeout(r, ms));
globalThis.performance = globalThis.performance || { now: () => Date.now() };

// fake service: each response.create -> response.created, audio started 50 ms later, stopped after DUR ms, response.done
function fake(DUR = 120) {
  const sent = []; let busy = 0, maxBusy = 0;
  const t = { sent, get maxBusy() { return maxBusy; }, onmessage: null,
    send(o) { sent.push(o);
      if (o.type === 'response.create') { busy++; maxBusy = Math.max(maxBusy, busy);
        setTimeout(() => t.onmessage({ type: 'response.created' }), 5);
        setTimeout(() => t.onmessage({ type: 'output_audio_buffer.started' }), 50);
        setTimeout(() => { t.onmessage({ type: 'response.output_audio_transcript.done', transcript: String(o.response?.instructions || '(after tool)').slice(0, 40) }); }, 50 + DUR - 10);
        setTimeout(() => { busy--; t.onmessage({ type: 'output_audio_buffer.stopped' }); t.onmessage({ type: 'response.done', response: { status: 'completed' } }); }, 50 + DUR); } } };
  return t;
}

// 1. two lines asked in the same millisecond never overlap (Refael's play: cheer + pick question = two voices)
{ const T = fake(); const vf = await voiceFirst({ transport: T });
  const a = vf.say('Whoa, Rafi!'), b = vf.say('Freeze or Energy?');
  await Promise.all([a, b]);
  check(T.maxBusy === 1, 'two lines asked at once play one after the other (max at once: ' + T.maxBusy + ')');
  check(T.sent.filter(o => o.type === 'response.create').length === 2, 'both lines were said');
  check(/Say exactly/.test(T.sent.find(o => o.type === 'response.create').response.instructions) && /Whoa, Rafi!/.test(T.sent.find(o => o.type === 'response.create').response.instructions), 'say() = exact words');
}
// 2. a scripted line waits while the child is talking, and while her own answer plays
{ const T = fake(); const vf = await voiceFirst({ transport: T });
  T.onmessage({ type: 'input_audio_buffer.speech_started' });
  const p = vf.say('Lower, lower!'); await sleep(200);
  check(T.sent.filter(o => o.type === 'response.create').length === 0, 'no line while the child talks');
  T.onmessage({ type: 'input_audio_buffer.speech_stopped' });
  T.onmessage({ type: 'response.created' }); T.onmessage({ type: 'output_audio_buffer.started' });   // her OWN answer to the child
  await sleep(150);
  check(T.sent.filter(o => o.type === 'response.create').length === 0, 'no line on top of her own answer');
  T.onmessage({ type: 'output_audio_buffer.stopped' }); T.onmessage({ type: 'response.done', response: { status: 'completed' } });
  await p; check(T.sent.filter(o => o.type === 'response.create').length === 1, 'the line goes out after her answer ends');
}
// 3. never a cancel: her answers are never killed and remade
{ const T = fake(); const vf = await voiceFirst({ transport: T });
  await vf.ask('Cheer the child in five words.'); vf.setStep('NEW STEP');
  check(!T.sent.some(o => o.type === 'response.cancel'), 'no response.cancel is ever sent');
  check(T.sent.some(o => o.type === 'session.update' && o.session.instructions === 'NEW STEP'), 'setStep = session.update only');
}
// 4. the follow-up after a tool call goes through the same one mouth: never on top of her line, never beside a queued line
{ const T = fake(); const vf = await voiceFirst({ transport: T, tools: [{ name: 'game_pick', handler: () => 'noted' }] });
  const p = vf.say('What do you feel like?');
  while (!vf.state.speaking) await sleep(5);                                   // her line is playing
  T.onmessage({ type: 'response.created' }); T.onmessage({ type: 'response.function_call_arguments.done', name: 'game_pick', call_id: 'c1', arguments: '{}' });
  T.onmessage({ type: 'response.done', response: { status: 'completed', output: [{ type: 'function_call' }] } });
  vf.say('Freeze it is!');                                                     // a scripted line queued right after the tool
  await p; await sleep(400);
  check(T.maxBusy === 1, 'tool follow-up never overlaps her line or a queued line (max at once: ' + T.maxBusy + ')');
  await sleep(600);
  check(T.sent.filter(o => o.type === 'response.create').length === 3, 'her line, the tool follow-up and the queued line all went out');
}
console.log(fail ? `\n${fail} FAILED` : '\nALL PASS'); process.exit(fail ? 1 : 0);
