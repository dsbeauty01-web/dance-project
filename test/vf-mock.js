/* vf-mock: a FAKE OpenAI Realtime service for headless QA of the intro (?vfmock=1). No network. It follows the real event order:
   response.create -> created -> audio started -> her transcript -> audio stopped -> response.done. A stand-in "model" calls the tools the
   way the real one should (name only when the child said "my name is X", pick only when the child said freeze/energy), and also
   tries the WRONG things the real one did (a name nobody said) when window.mockBad is set, so the page's guards are tested too.
   window.kidSays(text) = the child speaks (text '' = room noise). window.mockOut = every message the page sent. */
export function vfMock() {
  const out = window.mockOut = []; let instr = '', tools = [], lastKid = '', seq = 0, busy = false; window.mockClash = 0;
  const t = { onmessage: null, send(o) { out.push(o);
      if (o.type === 'session.update' && o.session) { if (o.session.instructions) instr = o.session.instructions; if (o.session.tools) tools = o.session.tools.map(x => x.name); }
      if (o.type === 'response.create') { if (o.response && o.response.conversation === 'none') think(o.response); else respond(o.response && o.response.instructions); } } };
  const ev = (m, ms = 0) => setTimeout(() => t.onmessage && t.onmessage(m), ms);
  function respond(over) {
    if (busy) { window.mockClash++; ev({ type: 'error', error: { code: 'conversation_already_has_active_response' } }, 5); return; }   // the real service refuses this
    busy = true; const id = 'r' + (++seq); ev({ type: 'response.created', response: { id } }, 5);
    /* a page line: the exact words of say(), or the RIGHT NOW part of a note, or the quoted words of the opener */
    const now = over && over.split('RIGHT NOW (stage note, never read aloud): ')[1];
    const say = !over ? reply() : /^Say exactly these words/.test(over) ? over.match(/"(.*)"/)[1]
      : now ? '(note) ' + now.slice(0, 70) : /Greet the child/.test(over) ? "Hi! I'm Nova! What's your name?" : over.slice(0, 60);
    if (say && say.tool) { ev({ type: 'response.function_call_arguments.done', name: say.tool, call_id: 'c' + seq, arguments: JSON.stringify(say.args) }, 20);
      ev({ type: 'response.done', response: { id, status: 'completed', output: [{ type: 'function_call' }] } }, 30); setTimeout(() => { busy = false; }, 30); return; }
    ev({ type: 'output_audio_buffer.started' }, 30); ev({ type: 'response.output_audio_transcript.done', transcript: say }, 90);
    ev({ type: 'output_audio_buffer.stopped' }, 120); ev({ type: 'response.done', response: { id, status: 'completed', output: [{ type: 'message' }] } }, 125); setTimeout(() => { busy = false; }, 125);
  }
  /* think(): an out-of-band TEXT answer (the planner) - never spoken. window.mockOffTrack = true makes the coach say the talk is off track */
  function think(r) { if (busy) { window.mockClash++; ev({ type: 'error', error: { code: 'conversation_already_has_active_response' } }, 5); return; }
    busy = true; const id = 'r' + (++seq); window.mockThinks = (window.mockThinks || 0) + 1;
    ev({ type: 'response.created', response: { id, metadata: r.metadata } }, 5);
    const off = !!window.mockOffTrack; window.mockOffTrack = false;
    ev({ type: 'response.output_text.done', response_id: id, text: JSON.stringify(off ? { on_track: false, note: 'Say their name and ask the question again, short and warm.' } : { on_track: true, note: '' }) }, 300);
    ev({ type: 'response.done', response: { id, status: 'completed', output: [{ type: 'message' }] } }, 320); setTimeout(() => { busy = false; }, 320); }
  function reply() {   // the stand-in model: reads the step instructions and the child's last words
    const k = lastKid.toLowerCase(), m = k.match(/name is (\w+)/);
    if (window.mockBad && tools.includes('child_name') && !m) { window.mockBad = false; return { tool: 'child_name', args: { name: 'Jackson' } }; }
    if (m && tools.includes('child_name')) { lastKid = ''; const nm = window.mockName || (m[1][0].toUpperCase() + m[1].slice(1)); window.mockName = null; return { tool: 'child_name', args: { name: nm } }; }   // mockName: the model spells it differently
    if (/freeze|energy/.test(k) && tools.includes('game_pick')) { lastKid = ''; return { tool: 'game_pick', args: { game: /freeze/.test(k) ? 'freeze' : 'energy' } }; }
    if (/PHASE NAME/.test(instr)) return "Hi! I'm Nova! What's your name?";
    if (/PHASE PICK/.test(instr)) return 'What do you feel like - Freeze, or more Energy?';
    return 'Okay!';
  }
  /* kidSays(text, talkMs): the child talks for talkMs (default 300 ms = short), then the written words arrive 120 ms later (the real
     service sends them AFTER the stop). The model hears the sound itself, so its next answer already knows the words. */
  let clock = 0;
  window.kidSays = (text, gapMs = 300) => { const a = (clock += 5000);
    ev({ type: 'input_audio_buffer.speech_started', audio_start_ms: a }, 0); ev({ type: 'input_audio_buffer.speech_stopped', audio_end_ms: a + gapMs }, gapMs);
    if (text) setTimeout(() => { lastKid = text; }, gapMs - 1);
    ev({ type: 'conversation.item.input_audio_transcription.completed', transcript: text }, gapMs + 120); };
  ev({ type: 'session.created' }, 10);
  return t;
}
