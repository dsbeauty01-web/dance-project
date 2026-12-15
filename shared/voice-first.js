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

export async function voiceFirst({ keyUrl, scene = 'intro', voice, audioCtx, onEvent = () => {}, transport = null, mic = null } = {}) {
  const state = { connected: false, speaking: false, queue: 0, lastKid: '', lines: [], responding: false };
  const emit = (k, d) => { try { onEvent(k, d); } catch (_) {} };
  const voiceNode = audioCtx ? audioCtx.createGain() : null;          // her voice, for the speakers AND any lips engine
  if (voiceNode) voiceNode.connect(audioCtx.destination);

  // ---- transport: real WebRTC, or a test double with the same surface (send(obj), onmessage(obj)) ----
  const T = transport || await webrtc();
  async function webrtc() {
    const r = await fetch(keyUrl, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scene, voice }) });
    if (!r.ok) throw new Error('key server ' + r.status);
    const k = await r.json(); if (!k.client_secret) throw new Error('no one-time key');
    const pc = new RTCPeerConnection();
    pc.ontrack = e => { const st = e.streams[0]; const el = new Audio(); el.srcObject = st; el.muted = true; el.play().catch(() => {});
      if (audioCtx) audioCtx.createMediaStreamSource(st).connect(voiceNode); };
    const m = mic || await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    m.getAudioTracks().forEach(t => pc.addTrack(t, m));
    const dc = pc.createDataChannel('oai-events'); const t = { send: o => dc.send(JSON.stringify(o)), onmessage: null, pc, mic: m };
    dc.onmessage = ev => { let o; try { o = JSON.parse(ev.data); } catch (_) { return; } t.onmessage && t.onmessage(o); };
    const opened = new Promise((ok, no) => { dc.onopen = ok; setTimeout(() => no(new Error('voice channel did not open in 12 s')), 12000); });
    const offer = await pc.createOffer(); await pc.setLocalDescription(offer);
    const a = await fetch('https://api.openai.com/v1/realtime/calls?model=' + encodeURIComponent(k.model), { method: 'POST', body: offer.sdp,
      headers: { Authorization: 'Bearer ' + k.client_secret, 'Content-Type': 'application/sdp' } });
    if (!a.ok) throw new Error('voice connect ' + a.status);
    await pc.setRemoteDescription({ type: 'answer', sdp: await a.text() }); await opened;
    return t;
  }

  // ---- ONE MOUTH: the queue ----
  const Q = []; let cur = null; let silentSince = performance.now();
  const QUIET_MS = 350;                                             // [CLI-FILL] a breath between two of her lines
  function pump() {
    if (cur || !Q.length || state.speaking || state.responding || state.kidTalking) return;
    if (performance.now() - silentSince < QUIET_MS) { setTimeout(pump, QUIET_MS); return; }
    cur = Q.shift(); state.queue = Q.length; state.responding = true;
    const instructions = cur.exact
      ? 'Say exactly these words, nothing before or after, in your warm voice: "' + cur.text.replace(/"/g, "'") + '"'
      : cur.text;
    T.send({ type: 'response.create', response: { instructions } });
    cur.sentAt = performance.now();
  }
  function enqueue(text, exact) {
    return new Promise(done => { Q.push({ text, exact, done }); state.queue = Q.length; pump(); });
  }

  // ---- events from the voice service ----
  T.onmessage = m => {
    switch (m.type) {
      case 'session.created': case 'session.updated': if (!state.connected) { state.connected = true; emit('connected'); } break;
      case 'response.created': state.responding = true; break;
      case 'output_audio_buffer.started': state.speaking = true; emit('her-start'); break;
      case 'output_audio_buffer.stopped': case 'output_audio_buffer.cleared':
        state.speaking = false; silentSince = performance.now(); emit('her-stop');
        if (cur) { const c = cur; cur = null; c.done(); } setTimeout(pump, 0); break;
      case 'response.done': state.responding = false;
        if (cur && m.response && m.response.status !== 'completed' && !state.speaking) { const c = cur; cur = null; c.done(); }
        setTimeout(pump, 0); break;
      case 'response.output_audio_transcript.done': state.lines.push(m.transcript); emit('her-text', m.transcript); break;
      case 'input_audio_buffer.speech_started': state.kidTalking = true; emit('kid-start'); break;
      case 'input_audio_buffer.speech_stopped': state.kidTalking = false; emit('kid-stop'); setTimeout(pump, 0); break;
      case 'conversation.item.input_audio_transcription.completed': state.lastKid = m.transcript || ''; emit('kid-text', state.lastKid); break;
      case 'error': emit('error', m.error); break;
    }
  };

  return {
    state, voiceNode,
    setStep(instructions) { T.send({ type: 'session.update', session: { type: 'realtime', instructions } }); },
    say(text) { return enqueue(text, true); },
    ask(instruction) { return enqueue(instruction, false); },
    close() { try { T.pc && T.pc.close(); T.mic && T.mic.getTracks().forEach(t => t.stop()); } catch (_) {} },
  };
}
