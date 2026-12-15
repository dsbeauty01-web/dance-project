/* VOICE-FIRST CORE (2026-12-15) - one voice-to-voice core for every build (Nova light, Nova pro, Zara, any client).
   Why: in Refael's play every error came from layers ON TOP of the voice agent (lips routed through the GPU machine, a guard that killed
   and remade her answer, two lines made in one millisecond, a keyword list judging his words). The order is now fixed in code:
     1. VOICE: browser <-> OpenAI Realtime, WebRTC, nothing in between (a one-time key from our key server; the real key never ships).
     2. SCRIPT steers, never fights: steps = session instructions; scripted lines go through ONE queue (one mouth): a line starts only
        when she is silent; her own answers are never cancelled and remade.
     3. LIPS only LISTEN: vf.voiceNode carries her voice for any lips engine; a lips failure can never block or delay the voice.

   const vf = await voiceFirst({ keyUrl, scene, audioCtx, onEvent });
   vf.setStep(instructions)      -> session.update (she keeps talking normally; the next answer follows the new step)
   vf.say(text)                  -> she says these exact words (queued; resolves when it has played out)
   vf.ask(instruction)           -> she says one line of her own, steered (queued; resolves when played out)
   vf.state                      -> { connected, speaking, queue, lastKid, lines }
   events (onEvent(kind, detail)): 'connected', 'her-start', 'her-stop', 'her-text', 'kid-start', 'kid-stop', 'kid-text', 'error'
   ?vfmock=1 in tests: no network, a fake transport (test/voice_first_test.mjs). */

export async function voiceFirst({ keyUrl, scene = 'intro', voice, audioCtx, onEvent = () => {}, transport = null, mic = null, tools = [], lang = 'en' } = {}) {
  /* tools: [{ name, description, parameters, handler(args) -> string }] - the ONE-BOSS way for the page to learn things from the talk
     (the child's name, the game they picked): SHE understands the child and calls the tool; the page never judges words by a list. */
  const state = { connected: false, speaking: false, queue: 0, lastKid: '', lines: [], responding: false };
  const emit = (k, d) => { try { onEvent(k, d); } catch (_) {} };
  /* her voice plays through a plain <audio> element (the way Chrome plays a remote WebRTC track reliably); voiceNode is a TAP of the
     same sound for any lips engine (analysis only, never the speakers - no double sound). Refael 2026-12-15: "voice not coming". */
  const voiceNode = audioCtx ? audioCtx.createGain() : null;

  // ---- transport: real WebRTC, or a test double with the same surface (send(obj), onmessage(obj)) ----
  const T = transport || await webrtc();
  async function webrtc() {
    let tk = performance.now(); emit('api', { call: 'POST key server', url: keyUrl });
    const r = await fetch(keyUrl, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scene, voice }) });
    emit('api', { call: 'key server answered', status: r.status, ms: Math.round(performance.now() - tk) });
    if (!r.ok) throw new Error('key server ' + r.status);
    const k = await r.json(); if (!k.client_secret) throw new Error('no one-time key');
    const pc = new RTCPeerConnection();
    pc.ontrack = e => { const st = e.streams[0];
      /* sound flicker on good wifi (Refael 2026-12-15, no interruptions in the log): a 150 ms cushion before her sound plays, so a late
         packet is waited for instead of heard as a click. ?vbuf=<ms> to try other values; 0 = the browser's own. */
      try { const ms = +(new URLSearchParams(location.search).get('vbuf') ?? 150); if (ms > 0 && e.receiver) { if ('jitterBufferTarget' in e.receiver) e.receiver.jitterBufferTarget = ms; if ('playoutDelayHint' in e.receiver) e.receiver.playoutDelayHint = ms / 1000; } emit('api', { call: 'her sound cushion', ms }); } catch (_) {} const el = new Audio(); el.srcObject = st; el.autoplay = true; el.play().catch(err => emit('error', { message: 'her voice could not play: ' + err.message }));
      t.audioEl = el; if (audioCtx) { try { audioCtx.createMediaStreamSource(st).connect(voiceNode); } catch (_) {} } emit('her-track'); };
    const m = mic || await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    m.getAudioTracks().forEach(t => pc.addTrack(t, m));
    const dc = pc.createDataChannel('oai-events'); const t = { send: o => dc.send(JSON.stringify(o)), onmessage: null, pc, mic: m };
    dc.onmessage = ev => { let o; try { o = JSON.parse(ev.data); } catch (_) { return; } t.onmessage && t.onmessage(o); };
    let opened;  // armed after the answer is set (a cold key server or a slow SDP exchange must not eat the budget)
    pc.oniceconnectionstatechange = () => emit('api', { call: 'ice', state: pc.iceConnectionState });
    pc.onconnectionstatechange = () => emit('api', { call: 'connection', state: pc.connectionState });
    const offer = await pc.createOffer(); await pc.setLocalDescription(offer); tk = performance.now(); emit('api', { call: 'POST OpenAI call (SDP)', model: k.model });
    const a = await fetch('https://api.openai.com/v1/realtime/calls?model=' + encodeURIComponent(k.model), { method: 'POST', body: offer.sdp,
      headers: { Authorization: 'Bearer ' + k.client_secret, 'Content-Type': 'application/sdp' } });
    if (!a.ok) throw new Error('voice connect ' + a.status);
    const t0 = performance.now(); opened = new Promise((ok, no) => { if (dc.readyState === 'open') return ok(); dc.onopen = ok; setTimeout(() => no(new Error('voice channel did not open in 15 s (state ' + dc.readyState + ', ice ' + pc.iceConnectionState + ')')), 15000); });
    emit('api', { call: 'OpenAI call answered', status: a.status, ms: Math.round(performance.now() - tk) });
    await pc.setRemoteDescription({ type: 'answer', sdp: await a.text() }); await opened; emit('api', { call: 'voice channel open', ms: Math.round(performance.now() - t0) }); t.openMs = Math.round(performance.now() - t0);
    return t;
  }

  // ---- ONE MOUTH: the queue ----
  const Q = []; let cur = null; let silentSince = performance.now(); let toolPending = false; let followUp = false; let toolsOpen = 0; let heardKid = false;
  const QUIET_MS = 350;                                             // [CLI-FILL] a breath between two of her lines
  function pump() {
    if (cur || state.speaking || state.responding || state.kidTalking) return;
    /* her answer after a tool call goes through the SAME mouth (found by test/nova_game_test.mjs 2026-12-15: it went out on top of her
       line, and beside a queued line before response.created arrived). It goes first: it is her answer to the child. */
    if (followUp && toolsOpen > 0) return;                                        // her follow-up waits for the tool answer
    if (followUp) { followUp = false; state.responding = true; T.send({ type: 'response.create' }); return; }
    if (!Q.length) return;
    if (performance.now() - silentSince < QUIET_MS) { setTimeout(pump, QUIET_MS); return; }
    cur = Q.shift(); state.queue = Q.length;
    if (cur.first && (state.lines.length || heardKid)) { const c = cur; cur = null; emit('api', { call: 'opener dropped - she already answered' }); c.done(); setTimeout(pump, 0); return; }
    state.responding = true;
    const instructions = cur.exact
      ? 'Say exactly these words, nothing before or after, in your warm voice: "' + cur.text.replace(/"/g, "'") + '"'
      : cur.text;
    T.send({ type: 'response.create', response: { instructions } });
    cur.sentAt = performance.now();
  }
  function enqueue(text, exact, first = false) {
    return new Promise(done => { Q.push({ text, exact, first, done }); state.queue = Q.length; pump(); });
  }

  // ---- events from the voice service ----
  const sendRaw = T.send.bind(T); let deltas = 0;
  T.send = o => { emit('out', o.type + (o.response && o.response.instructions ? ' | ' + o.response.instructions.slice(0, 140) : '') + (o.session && o.session.instructions ? ' | instructions ' + o.session.instructions.length + ' chars' : '') + (o.item && o.item.content ? ' | ' + JSON.stringify(o.item.content).slice(0, 140) : '')); sendRaw(o); };
  T.onmessage = m => {
    if (/delta$/.test(m.type)) { deltas++; } else { emit('in', m.type + (m.type === 'response.done' && m.response ? ' | ' + m.response.status + (m.response.usage ? ' tokens ' + m.response.usage.total_tokens : '') : '') + (deltas ? ' (+' + deltas + ' deltas)' : '')); deltas = 0; }
    switch (m.type) {
      case 'session.created': case 'session.updated': if (!state.connected) { state.connected = true; emit('connected'); } break;
      case 'response.created': state.responding = true; break;
      case 'output_audio_buffer.started': state.speaking = true; emit('her-start'); break;
      case 'output_audio_buffer.stopped': case 'output_audio_buffer.cleared':
        state.speaking = false; silentSince = performance.now(); emit('her-stop');
        if (cur) { const c = cur; cur = null; c.done(); } setTimeout(pump, 0); break;
      case 'response.done': state.responding = false;
        if (toolPending) { toolPending = false;                                     // the tool answer needs her voice only if she said nothing yet
          const spoke = (m.response && m.response.output || []).some(o => o.type === 'message');
          if (!spoke) followUp = true; }
        if (cur && m.response && m.response.status !== 'completed' && !state.speaking) { const c = cur; cur = null; c.done(); }
        setTimeout(pump, 0); break;
      case 'response.output_audio_transcript.done': state.lines.push(m.transcript); emit('her-text', m.transcript); break;
      case 'input_audio_buffer.speech_started': state.kidTalking = true; heardKid = true; emit('kid-start'); break;
      case 'input_audio_buffer.speech_stopped': state.kidTalking = false; state.kidTextDue = true; emit('kid-stop'); setTimeout(pump, 0); break;
      case 'conversation.item.input_audio_transcription.completed': state.kidTextDue = false; state.lastKid = m.transcript || ''; emit('kid-text', state.lastKid); break;
      case 'response.function_call_arguments.done': {
        /* Refael test 2026-12-15: the tool call arrives BEFORE the child's words are written out (22.8 s: name Rafi, then "you: My name
           is Rafi"). A page check on what the child really said needs those words: wait for them (max 1.5 s), and hold her follow-up
           until the tool answer is sent. */
        toolPending = true; toolsOpen++;
        const tool = tools.find(t => t.name === m.name), t0 = performance.now();
        const run = () => { if (state.kidTextDue && performance.now() - t0 < 1500) { setTimeout(run, 50); return; }
          let out = 'ok';
          try { out = String((tool && tool.handler ? tool.handler(JSON.parse(m.arguments || '{}')) : 'ok') ?? 'ok'); } catch (e) { out = 'error: ' + e.message; }
          T.send({ type: 'conversation.item.create', item: { type: 'function_call_output', call_id: m.call_id, output: out } });
          emit('tool', { name: m.name, args: m.arguments, out, waitedMs: Math.round(performance.now() - t0) });
          toolsOpen--; setTimeout(pump, 0); };
        run(); break; }
      case 'error': emit('error', m.error); break;
    }
  };
  T.send({ type: 'session.update', session: { type: 'realtime', audio: { input: {
    transcription: { model: 'gpt-4o-mini-transcribe', language: lang },          // Refael 2026-12-15: room noise came back as Chinese / Italian
    noise_reduction: { type: 'near_field' },                                        // a laptop / phone mic close to the child
    turn_detection: { type: 'semantic_vad', eagerness: 'high' } } } } });         // "slow": answer as soon as the child is clearly done
  const toolSpec = t => ({ type: 'function', name: t.name, description: t.description, parameters: t.parameters || { type: 'object', properties: {} } });
  if (tools.length) T.send({ type: 'session.update', session: { type: 'realtime', tools: tools.map(toolSpec), tool_choice: 'auto' } });

  return {
    state, voiceNode,
    /* setStep(instructions, toolNames): the step's instructions AND only the step's tools (OpenAI realtime prompting guide: "only
       the active phase's tools are exposed"; Pipecat Flows: functions per node). toolNames undefined = keep the tools as they are. */
    setStep(instructions, toolNames) { const session = { type: 'realtime', instructions };
      if (Array.isArray(toolNames)) { session.tools = tools.filter(t => toolNames.includes(t.name)).map(toolSpec); session.tool_choice = session.tools.length ? 'auto' : 'none'; }
      T.send({ type: 'session.update', session }); },
    fact(text) { T.send({ type: 'conversation.item.create', item: { type: 'message', role: 'system', content: [{ type: 'input_text', text: '[stage note] ' + text }] } }); },
    say(text) { return enqueue(text, true); },
    ask(instruction) { return enqueue(instruction, false); },
    /* opener(instruction): her FIRST line only. ONE TRIGGER rule (Refael test 2026-12-15, 20.0 s): if she already spoke or is answering
       the child, it is dropped - the page never pushes a second reply on top of hers. */
    opener(instruction) { return enqueue(instruction, false, true); },
    close() { try { T.pc && T.pc.close(); T.mic && T.mic.getTracks().forEach(t => t.stop()); } catch (_) {} },
  };
}
