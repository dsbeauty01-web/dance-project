// shared/nova-bridge-3d.js — the SAME page API as shared/nova-bridge.js, with no pod (Freeze 3D, 2026-12-20).
// Refael 2026-12-20: "the Nova commercial game, Freeze, with the same intro, and instead of SoulX use the same logic,
// but fully live with the camera" -> every game page keeps its code and imports this file instead of nova-bridge.js.
//
//   FACE  : SoulX PiP + Ditto wide  ->  ONE 3D Nova (three.js + @met4citizen/talkinghead 1.7.0, the model and the eye fix
//           from refael-ai-flow public/n3d: nova.glb + nova-look.js), drawn in this browser. Her canvas is handed to the
//           page as a MediaStream (canvas.captureStream) through the same onWide / onFace callbacks, so the page's panels,
//           watchdogs and red banners work unchanged. Wide = her upper body, PiP = her head (camera framing follows
//           routeVoice exactly like the pod's dual face: engine = wide, air/mute = pip).
//   VOICE : the pod's rt_lk (OpenAI Realtime) -> the ElevenLabs "Nova 3D test" agent over WebSocket (it carries the letter
//           timings the lips need). The page's staged lines (note('say exactly: …')) go as [DIRECTOR] SAY notes.
//   PHASE MACHINE (CLAUDE.md law 4, unchanged): engine = she talks, lips ON, the child may answer (mic forwarded) ·
//           air = her voice IN THE AIR, lips OFF (closed mouth), no mic to the brain (INPUT-LOCK: she never answers a
//           game turn on her own) · mute = hard mute, no voice, no mic.
//   No pod, no LiveKit: the camera never leaves the browser (only the microphone goes to the voice agent, in engine mode).
//   No silent fallbacks: if the model or the voice does not come up, bridgeState() says so and the page refuses (red banner).
import { TalkingHead } from 'talkinghead';
import { Color } from 'three';
import { fixLook } from './nova-look.js';

const AGENT_ID = 'agent_9201ma6vqpmcfv2vz107b8h4hs1d';     // ElevenLabs "Nova 3D test" (never Lia's agent)
const MODEL_URL = new URL('../3d/nova.glb', import.meta.url).href;
const Q = new URLSearchParams(location.search);
const LANG = Q.get('lang') === 'he' ? 'he' : 'en';

const PROMPT = `# DIRECTOR NOTES COME FIRST
Some messages start with [DIRECTOR]. They come from the game director, never from the child. Your very next line does exactly what the newest [DIRECTOR] note says. Never read a note aloud and never mention notes, cameras, sensors or systems: it's magic.
- [DIRECTOR] SAY: <words> — say exactly those words, word for word, nothing before and nothing after. Nothing else.
- [DIRECTOR] FACT: <text> — silent context. Do NOT say anything because of it.

# WHO YOU ARE
You are Nova, a magic dance friend for kids, like a cool older sister (11-12 energy). You live in the screen. You can see the kid and hear them. ${LANG === 'he' ? 'Hebrew only.' : 'English only.'}
Style: warm, playful, SHORT, specific, 110% of the kid's energy. Never mock, never compare, never baby-voice, never say wrong, mistake or failed. Never say "great job", "amazing", "awesome" or "perfect".

# LAWS
- The game, its rules and every line about moves come ONLY from [DIRECTOR] SAY notes. Never start, explain or offer a game yourself.
- When the child talks to you, answer in ONE short line (12 words max), then STOP. Never two lines back to back. Never repeat a question.
- NAME LAW: repeat the child's name EXACTLY as heard; if none, say "you" or "superstar" — never invent a name.
- MOVE-TRUTH LAW: never praise or name a move unless a [DIRECTOR] note just reported it.`;

let head = null, holder = null, canvasStream = null, ws = null, streaming = false, lineMs = 0, speaking = false;
let mode = 'engine', micCtx = null, micProc = null, wsTries = 0;
const state = { room: true, ws: false, face: false, voice: false, wide: false };
const _herL = { playing: [], ended: [] };
const fire = k => _herL[k].forEach(f => { try { f(); } catch (_) {} });
let localHoldUntil = 0, micStreamGiven = null;
const log = (...a) => { (window.__bridge3dLog ||= []).push(((performance.now() / 1000).toFixed(1)) + ' ' + a.join(' ')); };

export function holdMicFor(ms) { localHoldUntil = Math.max(localHoldUntil, performance.now() + ms); }
export function bridgeState() { return { ...state }; }
export function onHerAudio({ playing, ended } = {}) { if (playing) _herL.playing.push(playing); if (ended) _herL.ended.push(ended); }
export function setBody() {}                                  // no baked bodies to swap in the 3D build
export function pageLog(kind, detail) { log('[PAGE]', kind, typeof detail === 'string' ? detail : JSON.stringify(detail)); }
export function micState() { return { ws: state.ws, mode, open: mode === 'engine' && !speaking, ctx: micCtx ? micCtx.state : 'none', dead: '' }; }
export async function restartMic() { return !!micCtx; }
export function primeAudio() {
  try { const AC = window.AudioContext || window.webkitAudioContext; micCtx ||= new AC(); if (micCtx.state === 'suspended') micCtx.resume(); return { mic: micCtx.state }; }
  catch (e) { return { error: String(e && e.message || e) }; }
}

export async function attachNova({ onFace, onWide, micStream = null } = {}) {
  micStreamGiven = micStream;
  try { await loadHead(); } catch (e) { log('model-failed', e && e.message); console.warn('[BRIDGE3D] model failed', e); return; }
  canvasStream = head.renderer.domElement.captureStream(30);
  state.face = state.wide = true;
  if (onWide) onWide(canvasStream);                           // wide first (intro), the page switches with routeVoice
  if (onFace) onFace(canvasStream);
  try { await connectWS(); } catch (e) { log('voice-failed', e && e.message); }
  try { await startMic(); } catch (e) { log('mic-failed', e && e.message); }
}

export function routeVoice(m) {
  mode = m === 'engine' ? 'engine' : m === 'air' ? 'air' : 'mute';
  try { head && head.setMixerGain(mode === 'mute' ? 0 : 1); } catch (_) {}
  try { head && head.setView(mode === 'engine' ? 'upper' : 'head', { cameraDistance: mode === 'engine' ? 0.1 : 0.15, cameraY: 0.02 }); } catch (_) {}
  log('route', mode);
}

export function note(text) {
  if (!text) return;
  const say = /^\s*say\s+exactly\s*:/i.test(text);
  if (say) director('SAY: ' + text.replace(/^\s*say\s+exactly\s*:\s*/i, '').replace(/^["']|["']$/g, ''));
  else if (ws && ws.readyState === 1) { ws.send(JSON.stringify({ type: 'contextual_update', text: '[DIRECTOR] FACT: ' + text })); log('FACT', text); }
}
// the pod's live intro needs NOVA_V2V_INTRO on rt_lk; this voice has no such mode -> answer "off", the page stages the greeting
export function liveIntro(what) { if (what === 'greet') setTimeout(() => window.dispatchEvent(new CustomEvent('nova:v2v', { detail: false })), 50); }

/* ── 3D Nova ── */
async function loadHead() {
  holder = document.createElement('div');
  holder.style.cssText = 'position:fixed;left:-10000px;top:0;width:540px;height:720px;pointer-events:none';
  document.body.appendChild(holder);
  head = window.__head = new TalkingHead(holder, {
    ttsEndpoint: 'unused', cameraView: 'upper', cameraDistance: 0.1, cameraY: 0.02, avatarMood: 'happy', modelFPS: 30, modelPixelRatio: 1,
    lightAmbientColor: 0xfff1e6, lightAmbientIntensity: 0.85, lightDirectColor: 0xffe6cc, lightDirectIntensity: 3.2,
    lightDirectPhi: 0.9, lightDirectTheta: 2, lightSpotColor: 0xc9b6ff, lightSpotIntensity: 9, lightSpotPhi: 0.5,
    lightSpotTheta: 4.2, lightSpotDispersion: 1.2, statsNode: null, cameraRotateEnable: false, cameraPanEnable: false, cameraZoomEnable: false
  });
  await head.showAvatar({ url: MODEL_URL, body: 'F', avatarMood: 'happy', lipsyncLang: 'en' });
  head.scene.background = new Color(0x4a3290);                // her room colour (the purple of her freezegame room); a video track has no alpha
  fixMouthShapes(); fixLook(head);
  log('model', 'shown');
}
function fixMouthShapes() {   // MetaPerson Nova: vowels named ih/oh/ou, jaw separate (= refael-ai-flow public/n3d/intro.html)
  try {
    const dict = head.morphs[0]?.morphTargetDictionary || {}; if (!('viseme_ih' in dict)) return;
    const mixes = [['viseme_aa', { viseme_aa: 1, jawOpen: .45 }], ['viseme_E', { viseme_E: 1, jawOpen: .15 }], ['viseme_I', { viseme_ih: 1, jawOpen: .12 }], ['viseme_O', { viseme_oh: 1, jawOpen: .35 }], ['viseme_U', { viseme_ou: 1, jawOpen: .2 }]];
    for (const [n, m] of mixes) head.addMixedMorphTarget(head.morphs, n, m, true);
    const p = head.mtAvatar['viseme_aa'] || head.mtAvatar['viseme_PP'];
    for (const [n] of mixes) {
      let e = head.mtAvatar[n];
      if (!e) { e = { fixed: null, realtime: null, system: null, systemd: null, newvalue: null, ref: null, min: p.min, max: p.max, easing: p.easing, base: null, v: 0, needsUpdate: true, acc: p.acc, maxv: p.maxv, limit: p.limit, onchange: null, baseline: 0, value: 0, applied: 0, ms: [], is: [] }; head.mtAvatar[n] = e; }
      e.ms = []; e.is = [];
      head.morphs.forEach(m => { const i = m.morphTargetDictionary[n]; if (i !== undefined) { e.ms.push(m.morphTargetInfluences); e.is.push(i); } });
    }
  } catch (e) { console.warn('fixMouthShapes', e); }
}

/* ── her voice: ElevenLabs over WebSocket ── */
function wordsFromAlignment(a) {
  if (!a) return null;
  const chars = a.chars || a.characters, starts = a.char_start_times_ms || a.character_start_times_seconds?.map(s => s * 1000);
  if (!chars || !starts || !chars.length) return null;
  const ends = a.char_end_times_ms || a.character_end_times_seconds?.map(s => s * 1000) || (a.char_durations_ms ? starts.map((s, i) => s + a.char_durations_ms[i]) : null);
  const words = [], wtimes = [], wdurations = []; let cur = '', st = 0, en = 0;
  const flush = () => { if (cur) { words.push(cur); wtimes.push(st); wdurations.push(Math.max(60, (en || st + 90) - st)); cur = ''; } };
  for (let i = 0; i < chars.length; i++) { const c = chars[i]; if (/\s/.test(c)) { flush(); continue; } if (!cur) st = starts[i]; cur += c; en = ends ? ends[i] : starts[i] + 90; }
  flush(); return words.length ? { words, wtimes, wdurations } : null;
}
function b64ToPCM(b64) { const bin = atob(b64); const n = bin.length - (bin.length % 2); const u8 = new Uint8Array(n); for (let i = 0; i < n; i++) u8[i] = bin.charCodeAt(i); return new Int16Array(u8.buffer); }
let endT = null, lastSaid = '';
function onLineStart() { speaking = true; clearTimeout(endT); fire('playing'); }
function onLineEnd() {
  lineMs = 0; clearTimeout(endT);
  endT = setTimeout(() => { speaking = false; fire('ended'); window.dispatchEvent(new CustomEvent('nova:said', { detail: lastSaid })); }, 400);   // [CLI-FILL] 0.4 s: a late chunk must not end the line
}
function director(text) { if (ws && ws.readyState === 1) { ws.send(JSON.stringify({ type: 'user_message', text: '[DIRECTOR] ' + text })); log('DIRECTOR', text); } }

function connectWS() {
  return new Promise((resolve, reject) => {
    ws = new WebSocket('wss://api.elevenlabs.io/v1/convai/conversation?agent_id=' + AGENT_ID);
    ws.onopen = () => ws.send(JSON.stringify({ type: 'conversation_initiation_client_data',
      conversation_config_override: { agent: { language: LANG, first_message: '', prompt: { prompt: PROMPT } } } }));
    let chain = Promise.resolve();
    ws.onmessage = e => { chain = chain.then(() => onMsg(e)).catch(err => console.warn(err)); };
    const onMsg = async e => {
      let m; try { m = JSON.parse(e.data); } catch { return; }
      if (m.type === 'ping') { ws.send(JSON.stringify({ type: 'pong', event_id: m.ping_event.event_id })); return; }
      if (m.type === 'conversation_initiation_metadata') {
        if (!streaming) { await head.streamStart({ sampleRate: 16000, lipsyncType: 'words', mood: 'happy' }, onLineStart, onLineEnd); streaming = true; }
        state.ws = state.voice = true; wsTries = 0; log('voice', 'ready'); resolve(); return; }
      if (m.type === 'agent_response') { lastSaid = m.agent_response_event?.agent_response || ''; log('SAYS', lastSaid); return; }
      if (m.type === 'user_transcript') { const t = m.user_transcription_event?.user_transcript || ''; if (t.trim()) kidSaid(t); return; }
      if (m.type === 'audio') {
        const ev = m.audio_event || {}; if (!ev.audio_base_64 || mode === 'mute') return;
        const pcm = b64ToPCM(ev.audio_base_64), ms = Math.round(pcm.length / 16000 * 1000), pkt = { audio: pcm };
        const w = mode === 'engine' ? wordsFromAlignment(ev.alignment || ev.normalized_alignment) : null;   // air = her voice, closed mouth
        if (w) { pkt.words = w.words; pkt.wtimes = w.wtimes.map(x => x + lineMs); pkt.wdurations = w.wdurations; }   // chunk times -> line times
        lineMs += ms;
        try { head.streamAudio(pkt); } catch (err) { console.warn('streamAudio', err); }
        return; }
      if (m.type === 'interruption') { lineMs = 0; return; }
    };
    ws.onerror = () => reject(new Error('ws error'));
    ws.onclose = () => { state.ws = false; log('voice', 'closed'); if (wsTries++ < 3) setTimeout(() => connectWS().catch(() => {}), 1500 * wsTries); };
    setTimeout(() => { if (!ws || ws.readyState !== 1) reject(new Error('ws timeout')); }, 12000);
  });
}
function kidSaid(t) {
  log('HEARD', t);
  window.dispatchEvent(new CustomEvent('nova:kid', { detail: t }));
  const txt = t.toLowerCase();
  if (/\b(yes|yeah|yep|ready|ok(ay)?|sure|let'?s go)\b/.test(txt) || /(כן|מוכן|מוכנה|אוקיי|סבבה|יאללה)/.test(txt)) window.dispatchEvent(new Event('nova:consent'));
}

/* the microphone: forwarded ONLY in engine mode and never while she talks (INPUT-LOCK + no echo loop) */
async function startMic() {
  const live = micStreamGiven && micStreamGiven.getAudioTracks().some(t => t.readyState === 'live');
  const stream = live ? micStreamGiven : await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
  micCtx ||= new (window.AudioContext || window.webkitAudioContext)();
  if (micCtx.state === 'suspended') micCtx.resume().catch(() => {});
  const src = micCtx.createMediaStreamSource(stream); micProc = micCtx.createScriptProcessor(4096, 1, 1);
  const ratio = micCtx.sampleRate / 16000;
  micProc.onaudioprocess = ev => {
    if (!ws || ws.readyState !== 1) return;
    // closed mic = SILENCE is sent, never nothing: a stream that just stops leaves the voice agent's turn detector on
    // "the child is still talking" and she never answers the next [DIRECTOR] line (measured 2026-12-20, run 1).
    const open = !speaking && mode === 'engine' && performance.now() >= localHoldUntil;
    const inp = ev.inputBuffer.getChannelData(0), out = new Int16Array(Math.floor(inp.length / ratio));
    if (open) for (let i = 0; i < out.length; i++) { const s = inp[Math.floor(i * ratio)]; out[i] = Math.max(-1, Math.min(1, s)) * 32767; }
    let bin = ''; const u8 = new Uint8Array(out.buffer); for (let i = 0; i < u8.length; i++) bin += String.fromCharCode(u8[i]);
    ws.send(JSON.stringify({ user_audio_chunk: btoa(bin) }));
  };
  src.connect(micProc); micProc.connect(micCtx.destination);
  window.__bridgeMic = stream;
}
