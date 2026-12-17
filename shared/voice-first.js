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

export async function voiceFirst({ keyUrl, scene = 'intro', voice, audioCtx, onEvent = () => {}, transport = null, mic = null, tools = [], lang = 'en', key = null, bargeIn = false, earlyMs = 400 } = {}) {
  /* earlyMs (Refael test 76w, replies p50 1.5 s): when the child spoke at least this long, she starts answering the moment they stop - the
     model already has their sound - instead of waiting ~0.5-1 s for the written words. Shorter sounds (noise) still wait for words.
     0 = always wait for the written words. */
  /* key: an already-fetched one-time key (promise) - the page fetches it while the child is still on the first screen (2 s faster start).
     bargeIn: false (default) = a sound never cuts her mid-sentence (Refael test 2026-12-15: noise cut her at 51.4 s and 62.8 s); she says
     her short line to the end, then answers. true = the old behaviour (any sound stops her). */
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
    let tk = performance.now(); let k;
    if (key) { k = await key; emit('api', { call: 'one-time key (fetched early)', ms: Math.round(performance.now() - tk) }); }
    else { emit('api', { call: 'POST key server', url: keyUrl });
      const r = await fetch(keyUrl, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scene, voice }) });
      emit('api', { call: 'key server answered', status: r.status, ms: Math.round(performance.now() - tk) });
      if (!r.ok) throw new Error('key server ' + r.status);
      k = await r.json(); }
    if (!k || !k.client_secret) throw new Error('no one-time key');
    const pc = new RTCPeerConnection();
    pc.ontrack = e => { const st = e.streams[0];
      /* sound flicker on good wifi (Refael 2026-12-15, no interruptions in the log): a 150 ms cushion before her sound plays, so a late
         packet is waited for instead of heard as a click. ?vbuf=<ms> to try other values; 0 = the browser's own. */
      try { const ms = +(new URLSearchParams(location.search).get('vbuf') ?? 150); if (ms > 0 && e.receiver) { if ('jitterBufferTarget' in e.receiver) e.receiver.jitterBufferTarget = ms; if ('playoutDelayHint' in e.receiver) e.receiver.playoutDelayHint = ms / 1000; } emit('api', { call: 'her sound cushion', ms }); } catch (_) {} /* PHONE SOUND (Refael Android test 2026-12-16: log said she spoke, he heard nothing). A detached Audio() may stay silent on Android
         Chrome: the element now lives in the page, plays inline at full volume, and if play() is refused it retries on the next tap. */
      const el = document.createElement('audio'); el.id = 'nova-voice'; el.autoplay = true; el.setAttribute('playsinline', ''); el.volume = 1; el.muted = false;
      el.style.display = 'none'; (document.body || document.documentElement).appendChild(el); el.srcObject = st;
      el.addEventListener('playing', () => emit('api', { call: 'her voice playing', paused: el.paused }), { once: true });
      const tryPlay = () => el.play().then(() => true).catch(err => { emit('error', { message: 'her voice could not play: ' + err.message + ' (tap the screen)' });
        const again = () => { document.removeEventListener('pointerdown', again, true); el.play().catch(() => {}); }; document.addEventListener('pointerdown', again, true); return false; });
      tryPlay();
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

  /* real words: at least one word of 2+ letters, and not a known noise phrase of the speech model */
  const NOISE = /^(you|thank you\.?|thanks for watching!?|bye\.?|uh+|um+|hmm+|mm+|ah+|oh)$/i;
  const realWords = t => /[A-Za-z\u0590-\u05FF]{2,}/.test(t) && !NOISE.test(t.replace(/[.!?,]+$/g, '').trim());
  // ---- ONE MOUTH: the queue ----
  const Q = []; let cur = null; let silentSince = performance.now(); let toolPending = false; let followUp = false; let toolsOpen = 0; let heardKid = false; let replyDue = false;
  let stopAt = 0, replyFrom = 0, silentTool = false, thinkId = null, thinkText = '';
  let talkStartMs = null, earlyFired = false, listenOnly = false, dly = null;
  /* ECHO GUARD (Refael phone test 2026-12-16, room mua: at 39.9 s the 'child' said her own 33.8 s line word for word - the phone
     speaker went back into the mic). Her recent lines are kept; a 'child' line that is mostly her words is echo: logged, no answer.
     Talk that STARTS while she speaks (or within 0.8 s after) never gets the early reply - it waits for the words and this check. */
  let herStopAt = -1e9, startedOnHer = false; const herRecent = [];
  const words = t => String(t || '').toLowerCase().replace(/[^a-z\u0590-\u05ff' ]+/g, ' ').split(/\s+/).filter(Boolean);
  const echoOf = t => { const k = words(t); if (k.length < 3) return false; const now = performance.now();
    return herRecent.some(h => now - h.at < 20000 && (k.filter(w => h.w.has(w)).length / k.length) >= 0.6); };     // early reply + end-of-intro listen-only   // reply clock (CLOCK LAW) + silent tools + think()
  const QUIET_MS = 350;                                             // [CLI-FILL] a breath between two of her lines
  function pump() {
    if (cur || state.speaking || state.responding || state.kidTalking) return;
    /* her answer after a tool call goes through the SAME mouth (found by test/nova_game_test.mjs 2026-12-15: it went out on top of her
       line, and beside a queued line before response.created arrived). It goes first: it is her answer to the child. */
    if (followUp && toolsOpen > 0) return;                                        // her follow-up waits for the tool answer
    if (followUp) { followUp = false; replyDue = false; state.responding = true; T.send({ type: 'response.create' }); return; }
    /* ONE TRIGGER (skill voice-first-avatar): the service never answers by itself (create_response false). The page answers the child
       ONLY when real words arrived - empty noise gets no reply (Refael test 2026-12-15: 52.5 s and 64.0 s, noise made her repeat and
       go off script; 49.6 s, her auto answer and a page push collided). Her answer to the child goes before any queued line. */
    if (replyDue) { replyDue = false; state.responding = true; T.send({ type: 'response.create' }); return; }
    if (!Q.length) return;
    if (performance.now() - silentSince < QUIET_MS) { setTimeout(pump, QUIET_MS); return; }
    cur = Q.shift(); state.queue = Q.length;
    if (cur.first && (state.lines.length || heardKid)) { const c = cur; cur = null; emit('api', { call: 'opener dropped - she already answered' }); c.done(); setTimeout(pump, 0); return; }
    state.responding = true;
    if (cur.think) { T.send({ type: 'response.create', response: { conversation: 'none', output_modalities: ['text'], instructions: cur.text, metadata: { nova: 'think' } } }); cur.sentAt = performance.now(); return; }
    const instructions = cur.exact
      ? 'Say exactly these words, nothing before or after, in your warm voice: "' + cur.text.replace(/"/g, "'") + '"'
      : cur.text;
    T.send({ type: 'response.create', response: { instructions } });
    cur.sentAt = performance.now();
  }
  function enqueue(text, exact, first = false, think = false) {
    return new Promise(done => { Q.push({ text, exact, first, think, done }); state.queue = Q.length; pump(); });
  }

  // ---- events from the voice service ----
  const sendRaw = T.send.bind(T); let deltas = 0;
  T.send = o => { emit('out', o.type + (o.response && o.response.instructions ? ' | ' + o.response.instructions.slice(0, 140) : '') + (o.session && o.session.instructions ? ' | instructions ' + o.session.instructions.length + ' chars' : '') + (o.item && o.item.content ? ' | ' + JSON.stringify(o.item.content).slice(0, 140) : '')); sendRaw(o); };
  T.onmessage = m => {
    if (/delta$/.test(m.type)) { deltas++; } else { emit('in', m.type + (m.type === 'response.done' && m.response ? ' | ' + m.response.status + (m.response.usage ? ' tokens ' + m.response.usage.total_tokens : '') : '') + (deltas ? ' (+' + deltas + ' deltas)' : '')); deltas = 0; }
    switch (m.type) {
      case 'session.created': case 'session.updated': if (!state.connected) { state.connected = true; emit('connected'); } break;
      case 'response.created': state.responding = true; if (m.response && m.response.metadata && m.response.metadata.nova === 'think') { thinkId = m.response.id; thinkText = ''; } break;
      case 'response.output_text.done': case 'response.text.done': if (thinkId && m.response_id === thinkId) thinkText = m.text || thinkText; break;
      case 'output_audio_buffer.started': state.speaking = true; emit('her-start');
        if (replyFrom) { emit('reply-time', { ms: Math.round(performance.now() - replyFrom) }); replyFrom = 0; } break;   // the child's last word -> her first sound
      case 'output_audio_buffer.stopped': case 'output_audio_buffer.cleared': herStopAt = performance.now();
        state.speaking = false; silentSince = performance.now(); emit('her-stop');
        if (cur) { const c = cur; cur = null; c.done(); } setTimeout(pump, 0); break;
      case 'response.done': state.responding = false;
        if (thinkId && m.response && m.response.id === thinkId) { thinkId = null; const c = cur; cur = null; if (c) c.done(thinkText); setTimeout(pump, 0); break; }   // think(): text only, never spoken
        if (toolPending && silentTool) { toolPending = false; silentTool = false; }    // a silent tool: the page already answered out loud
        if (toolPending) { toolPending = false;                                     // the tool answer needs her voice only if she said nothing yet
          const spoke = (m.response && m.response.output || []).some(o => o.type === 'message');
          if (!spoke) followUp = true; }
        if (cur && m.response && m.response.status !== 'completed' && !state.speaking) { const c = cur; cur = null; c.done(); }
        setTimeout(pump, 0); break;
      case 'response.output_audio_transcript.done': herRecent.push({ at: performance.now(), w: new Set(words(m.transcript)) }); if (herRecent.length > 4) herRecent.shift(); state.lines.push(m.transcript); emit('her-text', m.transcript); break;
      case 'input_audio_buffer.speech_started': startedOnHer = state.speaking || performance.now() - herStopAt < 800; state.kidTalking = true; talkStartMs = m.audio_start_ms ?? null; state.talkT0 = performance.now(); emit('kid-start'); break;
      case 'input_audio_buffer.speech_stopped': { state.kidTalking = false; state.kidTextDue = true; stopAt = performance.now(); emit('kid-stop');
        const dur = (m.audio_end_ms != null && talkStartMs != null) ? m.audio_end_ms - talkStartMs : stopAt - (state.talkT0 || stopAt);
        earlyFired = false;
        if (earlyMs > 0 && dur >= earlyMs && !listenOnly && !startedOnHer) { earlyFired = true; heardKid = true; replyDue = true; replyFrom = stopAt; emit('early-reply', { spokeMs: Math.round(dur) }); }
        setTimeout(pump, 0); break; }
      case 'conversation.item.input_audio_transcription.completed': { state.kidTextDue = false; const said = String(m.transcript || '').trim();
        if (realWords(said) && !earlyFired && echoOf(said)) { emit('echo', said); setTimeout(pump, 0); break; }   // her own voice came back
        if (realWords(said)) { state.lastKid = said; heardKid = true; if (!earlyFired && !listenOnly) { replyDue = true; replyFrom = stopAt || performance.now(); } emit('kid-text', said); }
        else if (earlyFired) emit('noise-answered', said);                            // the known cost of the early reply: a long noise got an answer
        else emit('noise', said);                                                     // no words = no answer
        setTimeout(pump, 0); break; }
      case 'conversation.item.input_audio_transcription.failed': state.kidTextDue = false; emit('noise', '(transcription failed)'); break;
      case 'response.function_call_arguments.done': {
        /* Refael test 2026-12-15: the tool call arrives BEFORE the child's words are written out (22.8 s: name Rafi, then "you: My name
           is Rafi"). A page check on what the child really said needs those words: wait for them (max 1.5 s), and hold her follow-up
           until the tool answer is sent. */
        toolPending = true; toolsOpen++;
        const tool = tools.find(t => t.name === m.name), t0 = performance.now();
        const run = () => { if (state.kidTextDue && performance.now() - t0 < 1500) { setTimeout(run, 50); return; }
          let out = 'ok';
          try { out = String((tool && tool.handler ? tool.handler(JSON.parse(m.arguments || '{}')) : 'ok') ?? 'ok'); } catch (e) { out = 'error: ' + e.message; }
          if (out.startsWith('\u00a7silent ')) { out = out.slice(8); silentTool = true; }   // the page spoke for her (instant echo): no follow-up line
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
    turn_detection: { type: 'semantic_vad', eagerness: 'high', create_response: false, interrupt_response: !!bargeIn } } } } });   // OpenAI realtime guide: "Keep VAD, but disable automatic responses"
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
    /* think(instructions): a SILENT text answer from the same model (OpenAI out-of-band response, conversation 'none'): never spoken,
       never added to the talk. Used by the planner (brain=2). Goes through the same line, so it never clashes with her voice. */
    think(instructions) { return enqueue(instructions, false, false, true); },
    /* listen(false): she still hears and the words are still written down, but she does NOT answer the child (end of the intro) */
    listen(on = true) { listenOnly = !on; if (listenOnly) replyDue = false; },
    /* whenQuiet(): resolves when she is silent, not answering, nothing queued and the child is not talking (the page waits for this
       instead of guessing a time) */
    whenQuiet(minMs = 300) { return new Promise(ok => { let since = null; const tk = setInterval(() => {
      const q = !state.speaking && !state.responding && !state.kidTalking && !cur && !Q.length && !replyDue && !followUp && !toolsOpen;
      if (!q) since = null; else if (since == null) since = performance.now(); else if (performance.now() - since >= minMs) { clearInterval(tk); ok(); } }, 50); }); },
    /* delayVoice(ms) (skill realtime-lipsync-no-delay section 8): ONLY the playback of her voice waits, by the measured delay of a
       lips engine, so sound is never ahead of the mouth. The brain, turn-taking and the queue never wait. ms 0 = back to the <audio>
       element at once. Played from ONE place only: the element is muted while the delayed copy plays. -> true when applied. */
    delayVoice(ms = 0) { if (!audioCtx || !voiceNode) return false; const el = T.audioEl;
      try { if (!dly) { dly = audioCtx.createDelay(2); voiceNode.connect(dly); }
        if (ms > 0) { dly.delayTime.value = Math.min(ms, 2000) / 1000; try { dly.connect(audioCtx.destination); } catch (_) {} if (el) el.muted = true; }
        else { try { dly.disconnect(audioCtx.destination); } catch (_) {} if (el) el.muted = false; }
        emit('api', { call: 'her voice playback delay', ms }); return true; } catch (e) { emit('error', { message: 'delayVoice: ' + e.message }); return false; } },
    close() { try { T.pc && T.pc.close(); T.mic && T.mic.getTracks().forEach(t => t.stop()); } catch (_) {} },
  };
}
