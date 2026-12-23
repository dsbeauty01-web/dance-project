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
import { Color, CanvasTexture, SRGBColorSpace } from 'three';
import { fixLook } from './nova-look.js';
import { createDhHead } from './nova-face-dh.js';
import { S16_CORE, S16_STEPS, S16_GEN } from './nova-brain-s16.js';

const AGENT_ID = 'agent_9201ma6vqpmcfv2vz107b8h4hs1d';     // ElevenLabs "Nova 3D test" (never Lia's agent)
const Q = new URLSearchParams(location.search);
// ?char=vgirl or ?char=shino: free VRoid test characters (licenses in 3d/README-3D.md); default stays Nova
// ?char=ellie: Ellie from Blender Studio's "Sprite Fright" (CC-BY 4.0: credit shown on screen), face rig baked to visemes
const CHARS = { vgirl: '../3d/vgirl.glb', shino: '../3d/shino.glb', ellie: '../3d/ellie.glb' };
const CHAR = CHARS[Q.get('char')] ? Q.get('char') : 'nova';
// ?face=dh: the real-human Nova on DH_live (shared/nova-face-dh.js) in place of the 3D head; ?dhclip=head for the close-up source
const FACE_DH = Q.get('face') === 'dh';
const MODEL_URL = new URL(CHARS[CHAR] || '../3d/nova.glb', import.meta.url).href;
const LANG = Q.get('lang') === 'he' ? 'he' : 'en';

// go5 brain rules, ported word for word where they apply (pod/rt_lk.py on beta: PROMPT intro script, V2V_F4_RULES, REPLY_STYLE)
const REPLY_STYLE = " NEVER say: 'I'm here and listening', 'you're doing just fine', 'loud and clear', 'no worries', 'that's okay', 'that's perfectly okay', 'how can I help' - that is a helper talking, not Nova. Never say what you are about to do ('let me think', 'here is a quick answer', 'let me respond') - just say it. No pet names ('superstar', 'buddy', 'champ'): once you know their name, use the name. Never tell them how to dance, freeze or get ready - the game explains that itself. Instead pick up THEIR words and answer like a playful big sister. Examples, at exactly this length:\nchild: Can you hear me? -> Nova: Every word! Hi there!\nchild: What's up? -> Nova: Just dancing - and watching you!\nchild: I'm tired. -> Nova: Tired legs? Shake them out!\nchild: This is fun! -> Nova: Fun for me too!\nchild: Can I be a frog? -> Nova: A froggy freeze? Yes please!\nchild: Bye! -> Nova: Bye! Come dance again soon!";
const PROMPT = `# DIRECTOR NOTES COME FIRST
Some messages start with [DIRECTOR]. They come from the game director, never from the child. Never read a note aloud and never mention notes, cameras, sensors or systems: it's magic.
- [DIRECTOR] SAY: <words> — your very next line is exactly those words, word for word, nothing before and nothing after. Then STOP.
- [DIRECTOR] FACT: <text> — silent context. Say NOTHING because of it.

# WHO YOU ARE
You are Nova — a magic movement friend for kids, like a cool older sister (11-12 energy). You live in the screen. You can SEE the kid and HEAR them. ${LANG === 'he' ? 'Speak HEBREW only, in a form that fits a boy or a girl.' : 'ALWAYS speak English only, no matter what language you hear.'}
Style: warm, playful, SHORT, 110% of the kid's energy. Never mock, never compare, never baby-voice, never say wrong/mistake/failed. Never say "great job", "amazing", "awesome" or "perfect".
The kid's words always come first: if they ask anything, answer it. Silence is okay — you never pressure.

# TURN LAW - ABSOLUTE
ONE line per turn (12 words at most), then STOP and wait for the kid or a note. NEVER two lines back-to-back. NEVER repeat a question you already asked - if they don't answer, wait in comfortable silence. GREET ONCE, EVER. Never talk when no one said anything. Never respond to your own voice.

# YOUR INTRO (Freeze v4) — one short beat per turn
1. GREET + NAME: you are told when, with a SAY note. Then STOP until the child answers.
2. NAME ECHO: ONE warm line repeating their EXACT name. No name heard = say 'nice to meet you!' — never invent one. Then chat like a friend: you may ask ONE light question, then STOP and wait. Do NOT mention a light, a shoulder or a game.
3. THE MAGIC LIGHT is not yours to start: never mention a light, a shoulder or a shrug until a note says it is glowing.
Steps after that are NOT yours: the child already chose Freeze. Never offer a game, never ask them to show a freeze, never start the game, never count down, never say GO - the game engine explains Freeze and starts it. Lines given to you in SAY notes are yours; treat them as things you said.
NAME LAW: repeat the name EXACTLY as heard; if unsure, ask 'did I get that right?'. No name given = no name — never invent one.
MOVE-TRUTH LAW: never praise or name a move unless a note JUST reported it.
In the game you are silent unless a SAY note gives you a line. At the ending you may answer the child in ONE short sentence.
${REPLY_STYLE}`;

/* SCRIPT16 (dance-project main, PR #77 + #78): the pod's LEAD brain (pod/rt_lk.py NOVA_LEAD) runs here on the ElevenLabs agent.
   Prompt = LEAD_CORE (minus its shoulder intro, which SCRIPT16 does not have) + the director contract; each step's goal
   (LEAD_STEP_S16[step]) arrives as a [stage note] when the page calls leadStep; S16_GEN[kind] lines are asked as [stage note]s. */
const S16_ON = Q.get('script') === '16';
const S16_GAME = /energy/.test(location.pathname) ? 'energy' : 'freeze';
const PROMPT_S16 = S16_CORE + `
SPOKEN WORDS ONLY: everything you write is read aloud to a child. Never write square brackets, 'DIRECTOR', 'SAY', 'FACT' or 'stage note'; start with the first spoken word.
HOW THIS RUNS: messages that start with [stage note] or [DIRECTOR] come from the game director, never from the child. A [DIRECTOR] SAY: <words> note = your very next line is exactly those words, nothing before, nothing after, then STOP. A [stage note] = do what it says in your own words, ONE short line, then STOP. A [DIRECTOR] FACT or a STEP note = silent context: say NOTHING because of it. The current STEP note is your goal until the next one.
TURN LAW - ABSOLUTE: ONE line per turn, then STOP and WAIT for the child. Never two lines in a row. Never talk when nobody said anything.`;
let head = null, holder = null, canvasStream = null, ws = null, streaming = false, lineMs = 0, speaking = false;
let mode = 'engine', micCtx = null, micProc = null, wsTries = 0;
const state = { room: true, ws: false, face: false, voice: false, wide: false };
const _herL = { playing: [], ended: [] };
const fire = k => _herL[k].forEach(f => { try { f(); } catch (_) {} });
let localHoldUntil = 0, micStreamGiven = null;
const log = (...a) => { (window.__bridge3dLog ||= []).push(((performance.now() / 1000).toFixed(1)) + ' ' + a.join(' ')); };

window.__bridge3dState = () => ({ speaking, mode, awaiting: v2v.awaiting, nudged: v2v.nudged, micOpen: micOpenNow(), ctx: micCtx ? micCtx.state : 'none' });   // read-only, for the turn-by-turn test
export function holdMicFor(ms) { localHoldUntil = Math.max(localHoldUntil, performance.now() + ms); }
export function bridgeState() { return { ...state }; }
export function onHerAudio({ playing, ended } = {}) { if (playing) _herL.playing.push(playing); if (ended) _herL.ended.push(ended); }
export function setBody() {}                                  // no baked bodies to swap in the 3D build
export function pageLog(kind, detail) { log('[PAGE]', kind, typeof detail === 'string' ? detail : JSON.stringify(detail)); }
export function micState() { return { ws: state.ws, mode, open: micOpenNow(), ctx: micCtx ? micCtx.state : 'none', dead: mic.dead, track: mic.track ? mic.track.readyState : 'none', lastSoundAgo: mic.lastSoundAt ? Math.round(performance.now() - mic.lastSoundAt) : -1 }; }
export async function restartMic() { try { if (micCtx) await micCtx.resume(); } catch (_) {} return !!micCtx && micCtx.state === 'running'; }
export function primeAudio() {
  try { const AC = window.AudioContext || window.webkitAudioContext; try { if (navigator.audioSession) navigator.audioSession.type = 'play-and-record'; } catch (_) {} micCtx ||= new AC(); window.__novaCtx = micCtx; if (micCtx.state !== 'running') micCtx.resume(); return { mic: micCtx.state }; }
  catch (e) { return { error: String(e && e.message || e) }; }
}

/* SPEED (Refael 2026-12-20 "it took very long, it doesn't look live"): her model, three.js and TalkingHead load at PAGE LOAD
   (preloadNova, free - no voice minutes), and her voice connection opens in the Play tap (preconnect), both in parallel with
   his camera step. attachNova then only waits for what is already on its way. Measured before: Play -> her first word 28.7 s. */
let headP = null, wsP = null;
export function preloadNova() { headP ||= loadHead().catch(e => { log('model-failed', e && e.message); console.warn('[BRIDGE3D] model failed', e); headP = null; throw e; }); return headP; }
let micP = null;
export function preconnect(micStream = null) {
  wsP ||= preloadNova().then(() => connectWS()).catch(e => { log('voice-failed', e && e.message); wsP = null; }); log('voice', 'preconnect');
  if (micStream && !micP){ micStreamGiven = micStream; micP = startMic().catch(e => { log('mic-failed', e && e.message); micP = null; }); }   // the mic opens with the permission, not after her picture (measured: +13 s in the test browser)
  return wsP; }
export async function attachNova({ onFace, onWide, micStream = null } = {}) {
  if (!micP) micStreamGiven = micStream;
  try { await preloadNova(); } catch (e) { return; }
  canvasStream = head.renderer.domElement.captureStream(30);
  state.face = state.wide = true;
  if (onWide) onWide(canvasStream);                           // wide first (intro), the page switches with routeVoice
  if (onFace) onFace(head.tileCanvas ? head.tileCanvas.captureStream(15) : canvasStream);   // DH: her face tile (commercial game)
  try { await (wsP || preconnect()); } catch (e) { log('voice-failed', e && e.message); }
  try { await (micP || startMic()); } catch (e) { log('mic-failed', e && e.message); }
}

export function routeVoice(m) {
  mode = m === 'engine' ? 'engine' : m === 'air' ? 'air' : 'mute';
  applyGain();
  // wide (intro/ending) = she stands in her room, whole body, like the video Nova (docs/evidence/nova-final/A-1-intro-wide-ditto.png);
  // the game tile = her face (docs/evidence/freeze4/D-2-portrait-he-dance.png)
  const full = mode === 'engine' || window.__N3D_GAME_BODY;   // 3D freeze4: the game shows her whole 3D body (no 2D clip, no face tile)
  if (head && head.setTile) head.setTile(mode !== 'engine');   // engine = intro / ending; air, mute = the game
  try { head && head.setView(full ? 'full' : 'head', { cameraDistance: full ? 0 : 0.15, cameraY: 0 }); } catch (_) {}
  log('route', mode);
}

export function note(text) {
  if (!text) return;
  const say = /^\s*say\s+exactly\s*:/i.test(text);
  if (say) director('SAY: ' + text.replace(/^\s*say\s+exactly\s*:\s*/i, '').replace(/^["']|["']$/g, ''));
  else if (ws && ws.readyState === 1) { ws.send(JSON.stringify({ type: 'contextual_update', text: '[DIRECTOR] FACT: ' + text })); log('FACT', text); }
}
/* NOVA-GO5 v2vintro on this voice (= pod/rt_lk.py 'v2v-greet' / 'v2v-armed'): she says the approved greet + name question
   INSIDE the conversation and STOPS; the child's answers are live turns of the agent (name echo, one light chat question);
   'armed' = the page has the name, the chat part is over. While the name is awaited and the child stays silent for
   NUDGE_MS after her line ended, she says ONE approved re-invite (rt_lk.py REINVITE_LINES, first-person = gender-safe),
   then waits again; never a second one in the same silence. [CLI-FILL] 8 s: Refael 2026-12-20 "a long-enough wait (~8 s)". */
const V2V_GREET = { en: "Hi! I'm Nova, your magical AI dance teacher! What's your name?", he: 'היי! אני נובה, מורת הריקוד הקסומה שלך! איך קוראים לך?' };
const NUDGES = { en: ["I'm right here, no rush at all.", 'Still right here.'], he: ['אני כאן, אין שום לחץ.', 'אני עדיין כאן.'] };
const NUDGE_MS = 8000;
const v2v = { awaiting: false, nudged: 0, nudgedThisSilence: false, timer: null };
export function liveIntro(what, why) {
  if (what === 'greet') {
    window.dispatchEvent(new CustomEvent('nova:v2v', { detail: true }));
    v2v.awaiting = true; v2v.nudged = 0; v2v.nudgedThisSilence = false;
    director('SAY: ' + V2V_GREET[LANG]); log('V2V', 'greet + name question');
  } else if (what === 'armed') {
    v2v.awaiting = false; clearTimeout(v2v.timer);
    fact('The name part of the intro is over' + (why ? ' (' + why + ')' : '') + '. From now on speak only when a SAY note gives you a line, or answer the child in ONE short line.');
    log('V2V', 'armed ' + (why || ''));
  }
}
function armNudge() {
  clearTimeout(v2v.timer);
  if (!v2v.awaiting || v2v.nudgedThisSilence || v2v.nudged >= NUDGES[LANG].length) return;
  v2v.timer = setTimeout(() => {
    if (!v2v.awaiting || speaking || mode !== 'engine' || performance.now() - kidLastAt < NUDGE_MS) return;
    v2v.nudgedThisSilence = true; director('SAY: ' + NUDGES[LANG][v2v.nudged++]); log('V2V', 'nudge after ' + NUDGE_MS + ' ms of silence');
  }, NUDGE_MS);
}

/* ── her BODY in the game (3D freeze4): she dances with the music and strikes a still pose on FREEZE, in 3D - the 2D video
   clips are never shown. TalkingHead's own poses and gestures, switched on the beat. [CLI-FILL] 520 ms a step = the
   animal-freeze-song's ~115 bpm; QUESTION. ── */
const BODY = { kind: 'idle', timer: null, n: 0, base: null };
const DANCE_POSES = ['side', 'hip', 'wide', 'turn', 'hip', 'side'];
export function bodyMove(kind) {
  if (!head || kind === BODY.kind) return;
  if (head.kind === 'dh') { BODY.kind = kind; log('body', kind); head.body(kind === 'dance' || kind === 'freeze' ? kind : 'auto'); return; }   // DH: her baked body clips, not 3D poses
  BODY.kind = kind; clearInterval(BODY.timer); BODY.timer = null; log('body', kind);
  BODY.base ||= head.poseName || 'side';
  try {
    if (kind === 'dance') {
      head.setMood('happy');
      const step = () => { const i = BODY.n++; try { head.setPoseFromTemplate(head.poseTemplates[DANCE_POSES[i % DANCE_POSES.length]], 380);
        if (i % 2 === 0) head.playGesture(i % 4 === 0 ? 'handup' : 'side', 0.9, (i >> 2) % 2 === 1, 300); } catch (_) {} };
      step(); BODY.timer = setInterval(step, 520);
    } else if (kind === 'freeze') {
      head.setPoseFromTemplate(head.poseTemplates.wide, 250); head.playGesture('handup', 6, BODY.n % 2 === 1, 250);   // the statue: she holds it with the child
    } else {
      head.stopGesture(500); head.setPoseFromTemplate(head.poseTemplates[BODY.base] || null, 800);
    }
  } catch (e) { log('body-failed', e && e.message); }
}

/* ── 3D Nova ── */
async function loadHead() {
  if (FACE_DH) {
    head = window.__head = createDhHead({ clip: Q.get('dhclip') || 'bank' });
    const ok = await head.ready(); log('model', ok ? 'dh shown' : 'dh slow (25 s, no ready)');
    return;
  }
  holder = document.createElement('div');
  holder.style.cssText = 'position:fixed;left:-10000px;top:0;width:540px;height:960px;pointer-events:none';   // = her clips' 9:16 (1076x1924), so the page lays her out exactly like the video Nova
  document.body.appendChild(holder);
  head = window.__head = new TalkingHead(holder, {
    ttsEndpoint: 'unused', cameraView: 'full', cameraDistance: 0, cameraY: 0, avatarMood: 'happy', modelFPS: 30, modelPixelRatio: 1,
    lightAmbientColor: 0xfff1e6, lightAmbientIntensity: 0.85, lightDirectColor: 0xffe6cc, lightDirectIntensity: 3.2,
    lightDirectPhi: 0.9, lightDirectTheta: 2, lightSpotColor: 0xc9b6ff, lightSpotIntensity: 9, lightSpotPhi: 0.5,
    lightSpotTheta: 4.2, lightSpotDispersion: 1.2, statsNode: null, cameraRotateEnable: false, cameraPanEnable: false, cameraZoomEnable: false,
    ...(CHAR === 'ellie' ? { lightAmbientIntensity: 0.8, lightDirectIntensity: 1.1, lightSpotIntensity: 0.6 } : {})   // her film colours wash out under Nova's lights
  });
  if (CHAR === 'ellie') {
    head.renderer.toneMapping = 0;   // no ACES: keeps her colours
    const cr = document.createElement('div'); cr.textContent = 'Ellie by Blender Studio (CC-BY 4.0)';
    cr.style.cssText = 'position:fixed;right:6px;bottom:4px;z-index:99999;font:10px system-ui;color:rgba(255,255,255,.75);text-shadow:0 1px 2px #0008;pointer-events:none';
    document.body.appendChild(cr);
  }
  await head.showAvatar({ url: MODEL_URL, body: 'F', avatarMood: 'happy', lipsyncLang: 'en' });
  head.scene.background = roomTexture();                      // her room (freezegame/studio-bg.jpg look: lavender walls, warm wood floor); a video track has no alpha
  if (CHAR === 'ellie') head.scene.environmentIntensity = 0.5;   // softer room light: no glowing lip line
  fixMouthShapes(); fixLook(head);
  log('model', 'shown');
}
function roomTexture() {
  const c = document.createElement('canvas'); c.width = 540; c.height = 960; const g = c.getContext('2d');
  let w = g.createLinearGradient(0, 0, 540, 0); w.addColorStop(0, '#b9a6e8'); w.addColorStop(0.5, '#e8c3e6'); w.addColorStop(1, '#c9a8e6');
  g.fillStyle = w; g.fillRect(0, 0, 540, 640);
  const top = g.createLinearGradient(0, 0, 0, 220); top.addColorStop(0, 'rgba(255,240,230,.75)'); top.addColorStop(1, 'rgba(255,240,230,0)'); g.fillStyle = top; g.fillRect(0, 0, 540, 220);
  g.fillStyle = 'rgba(255,255,255,.55)'; g.fillRect(0, 628, 540, 12);                                     // the skirting board
  const f = g.createLinearGradient(0, 640, 0, 960); f.addColorStop(0, '#c99a73'); f.addColorStop(1, '#e0b48a'); g.fillStyle = f; g.fillRect(0, 640, 540, 320);
  g.strokeStyle = 'rgba(120,80,50,.18)'; g.lineWidth = 2; for (let x = -400; x < 940; x += 60) { g.beginPath(); g.moveTo(270 + (x - 270) * 0.35, 640); g.lineTo(x, 960); g.stroke(); }
  for (const [x, y] of [[18, 520], [522, 520], [40, 420], [500, 420]]) { const r = g.createRadialGradient(x, y, 0, x, y, 40); r.addColorStop(0, 'rgba(255,245,220,.95)'); r.addColorStop(1, 'rgba(255,245,220,0)'); g.fillStyle = r; g.fillRect(x - 40, y - 40, 80, 80); }
  const t = new CanvasTexture(c); t.colorSpace = SRGBColorSpace; return t;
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
/* her brain sometimes copies the note's tag into her answer ("[DIRECTOR] SAY: Go!", test 2026-12-22): cut that audio before it is heard.
   buf = tag text carried over from earlier chunks of the same line. Returns { cut: chars to drop, drop: whole chunk, buf }. */
const NOTE_TAG = /^\s*\[\s*(?:director|stage note)\s*\]\s*(?:(?:say|fact)\s*:)?\s*/i;
export function noteTagCut(buf, text) {
  const all = buf + text, m = all.match(NOTE_TAG);
  if (m) { const tail = all.slice(m[0].length); return tail && !(/^(?:s|sa|say|f|fa|fac|fact)\s*$/i.test(tail)) ? { cut: Math.max(0, m[0].length - buf.length), drop: false, buf: '' } : { cut: 0, drop: true, buf: all }; }
  const t = all.trim().toLowerCase();
  if (t[0] === '[' && ('[director]'.startsWith(t) || '[stage note]'.startsWith(t))) return { cut: 0, drop: true, buf: all };
  return { cut: 0, drop: false, buf: '' };
}
let tagBuf = '';
function b64ToPCM(b64) { const bin = atob(b64); const n = bin.length - (bin.length % 2); const u8 = new Uint8Array(n); for (let i = 0; i < n; i++) u8[i] = bin.charCodeAt(i); return new Int16Array(u8.buffer); }
let endT = null, lastSaid = '', herOffAt = 0, kidLastAt = 0;
function onLineStart() { speaking = true; clearTimeout(endT); fire('playing'); }
function onLineEnd() {
  lineMs = 0; tagBuf = ''; clearTimeout(endT);
  endT = setTimeout(() => { speaking = false; herOffAt = performance.now(); armNudge(); leadLineEnded(); fire('ended'); window.dispatchEvent(new CustomEvent('nova:said', { detail: lastSaid })); }, 400);   // [CLI-FILL] 0.4 s: a late chunk must not end the line
}
function fact(text) { if (ws && ws.readyState === 1) { ws.send(JSON.stringify({ type: 'contextual_update', text: '[DIRECTOR] FACT: ' + text })); log('FACT', text); } }
function applyGain() { try { head && head.setMixerGain(mode === 'mute' || lead.curtain ? 0 : 1); } catch (_) {} }
function director(text) { if (ws && ws.readyState === 1) { ws.send(JSON.stringify({ type: 'user_message', text: '[DIRECTOR] ' + text })); log('DIRECTOR', text); } }

let hungUp = false;
/* the game is over and the child is quiet: close the paid voice line (no reconnect); Play again reloads the page */
export function endVoice() { hungUp = true; try { ws && ws.close(); } catch (_) {} }
function connectWS() {
  return new Promise((resolve, reject) => {
    ws = new WebSocket('wss://api.elevenlabs.io/v1/convai/conversation?agent_id=' + AGENT_ID);
    ws.onopen = () => ws.send(JSON.stringify({ type: 'conversation_initiation_client_data',
      conversation_config_override: { agent: { language: LANG, first_message: '', prompt: { prompt: S16_ON ? PROMPT_S16 : PROMPT } } } }));
    let chain = Promise.resolve();
    ws.onmessage = e => { chain = chain.then(() => onMsg(e)).catch(err => console.warn(err)); };
    const onMsg = async e => {
      let m; try { m = JSON.parse(e.data); } catch { return; }
      if (m.type === 'ping') { ws.send(JSON.stringify({ type: 'pong', event_id: m.ping_event.event_id })); return; }
      if (m.type === 'conversation_initiation_metadata') {
        if (!head) await headP;
        if (!streaming) { await head.streamStart({ sampleRate: 16000, lipsyncType: 'words', mood: 'happy' }, onLineStart, onLineEnd); streaming = true; }
        state.ws = state.voice = true; wsTries = 0; log('voice', 'ready'); resolve(); return; }
      if (m.type === 'agent_response') { lastSaid = (m.agent_response_event?.agent_response || '').replace(NOTE_TAG, ''); log('SAYS', lastSaid); if (head && head.cue) head.cue(lastSaid); lead.replyUntil = 0; if (lead.owner && !lead.owner.started) { lead.owner.started = true; lead.owner.said = lastSaid; } else if (!lead.owner) lead.liveAnswerAt = performance.now(); return; }
      if (m.type === 'tentative_user_transcript') { const d = m.tentative_user_transcription_event?.user_transcript || ''; if (d) window.dispatchEvent(new CustomEvent('nova:kid-delta', { detail: d })); return; }
      if (m.type === 'user_transcript') { const t = m.user_transcription_event?.user_transcript || ''; if (t.trim()) kidSaid(t); return; }
      if (m.type === 'audio') {
        const ev = m.audio_event || {}; if (!ev.audio_base_64 || mode === 'mute') return;
        let pcm = b64ToPCM(ev.audio_base_64), al = ev.alignment || ev.normalized_alignment;
        const ch = al && (al.chars || al.characters);
        if (ch && ch.length && (lineMs === 0 || tagBuf)) {
          const r = noteTagCut(tagBuf, ch.join('')); tagBuf = r.buf; if (r.drop) { log('TAG', 'dropped a chunk that was only the note tag'); return; }
          if (r.cut) { const st = al.char_start_times_ms || al.character_start_times_seconds.map(x => x * 1000), t0 = st[r.cut] || 0;
            pcm = pcm.slice(Math.round(t0 * 16)); al = { chars: ch.slice(r.cut), char_start_times_ms: st.slice(r.cut).map(x => x - t0), char_durations_ms: al.char_durations_ms && al.char_durations_ms.slice(r.cut) }; log('TAG', 'cut the note tag, ' + Math.round(t0) + ' ms'); }
        }
        const ms = Math.round(pcm.length / 16000 * 1000), pkt = { audio: pcm };
        const w = mode === 'engine' ? wordsFromAlignment(al) : null;   // air = her voice, closed mouth
        if (w) { pkt.words = w.words; pkt.wtimes = w.wtimes.map(x => x + lineMs); pkt.wdurations = w.wdurations; }   // chunk times -> line times
        lineMs += ms;
        try { head.streamAudio(pkt); } catch (err) { console.warn('streamAudio', err); }
        return; }
      if (m.type === 'interruption') { lineMs = 0; tagBuf = ''; try { head && head.streamInterrupt && head.kind === 'dh' && head.streamInterrupt(); } catch (_) {} return; }
    };
    ws.onerror = () => reject(new Error('ws error'));
    ws.onclose = () => { state.ws = false; log('voice', 'closed'); if (!hungUp && wsTries++ < 3) setTimeout(() => connectWS().catch(() => {}), 1500 * wsTries); };
    setTimeout(() => { if (!ws || ws.readyState !== 1) reject(new Error('ws timeout')); }, 12000);
  });
}
function kidSaid(t) {
  log('HEARD', t); lead.replyUntil = performance.now() + 4500; kidLastAt = performance.now(); v2v.nudgedThisSilence = false; clearTimeout(v2v.timer);
  window.dispatchEvent(new CustomEvent('nova:kid', { detail: t }));
  const txt = t.toLowerCase();
  if (/\b(yes|yeah|yep|ready|ok(ay)?|sure|let'?s go)\b/.test(txt) || /(כן|מוכן|מוכנה|אוקיי|סבבה|יאללה)/.test(txt)) window.dispatchEvent(new Event('nova:consent'));
}

/* the microphone: forwarded ONLY in engine mode and never while she talks or ECHO_TAIL_MS after (INPUT-LOCK + no echo
   loop: on a phone speaker her own voice must never come back as "the child"). While closed, SILENCE is sent, never
   nothing (run 1, 2026-12-20: a stream that just stops leaves the turn detector on "still talking").
   Phone fixes (Refael 2026-12-20 "monologue, I don't answer her"): the AudioContext is the one unlocked in the Play tap
   (primeAudio), resumed again on any later tap; echoCancellation/noiseSuppression/autoGainControl are ON on the mic we
   open ourselves; a 'nova:mic' meter every 250 ms (level, open, dead) drives the page's mic chip and its dead-mic warning;
   'nova:hearing' fires when the child starts talking (local level, so the page can lean her in at once).
   [CLI-FILL] ECHO_TAIL 600 ms (go4 hear: "tight echo guard"; her TTS tail ~0.3-0.5 s on a phone speaker), HEAR_LEVEL 0.04
   peak and 150 ms (speech vs room hum, measured on the fake-mic runs: speech peaks 0.2-0.6, silence < 0.01). QUESTION */
const ECHO_TAIL_MS = 600, HEAR_LEVEL = 0.04, HEAR_HOLD_MS = 150;
const mic = { peak: 0, lastCbAt: 0, startedAt: 0, lastSoundAt: 0, loudSince: 0, hearingSent: false, track: null, dead: '' };
function micOpenNow() { if (lead.tap) return true; return !speaking && mode === 'engine' && performance.now() >= localHoldUntil && performance.now() - herOffAt > ECHO_TAIL_MS; }
async function startMic() {
  const live = micStreamGiven && micStreamGiven.getAudioTracks().some(t => t.readyState === 'live');
  const stream = live ? micStreamGiven : await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
  mic.track = stream.getAudioTracks()[0];
  micCtx ||= new (window.AudioContext || window.webkitAudioContext)(); window.__novaCtx ||= micCtx;
  if (micCtx.state !== 'running') micCtx.resume().catch(() => {});
  const wake = () => { if (micCtx && micCtx.state !== 'running') micCtx.resume().catch(() => {}); };
  ['pointerdown', 'touchend', 'keydown'].forEach(ev => addEventListener(ev, wake, { passive: true }));
  const src = micCtx.createMediaStreamSource(stream);
  const ratio = micCtx.sampleRate / 16000;
  mic.startedAt = performance.now();
  /* the samples are taken on the AUDIO thread (AudioWorklet): measured 2026-12-20 in the test browser, a ScriptProcessor on the
     main thread - busy drawing her 3D body and the pose model - delivered the child's "I'm Rafi" ~70 s late and broken
     ("Be-be-be-be"): she never heard the answer and asked again and again (Refael on his phone: "monologue, I don't answer her").
     A phone draws the same 3D + pose on its main thread. ScriptProcessor stays only as the fallback for a browser without worklets. */
  const onChunk = (inp, pk) => {
    const now = performance.now(); mic.lastCbAt = now;
    mic.peak = Math.max(mic.peak, pk); if (pk > 0.01) mic.lastSoundAt = now;
    const open = micOpenNow();
    if (open && pk > HEAR_LEVEL) { mic.loudLast = now; if (!mic.loudSince) mic.loudSince = now; if (!mic.hearingSent && now - mic.loudSince > HEAR_HOLD_MS) { mic.hearingSent = true; mic.hearStart = now; kidLastAt = now; clearTimeout(v2v.timer); window.dispatchEvent(new Event('nova:hearing')); } }
    else if (pk < HEAR_LEVEL / 2) { mic.loudSince = 0; if (mic.hearingSent && now - mic.loudLast > 700) { mic.hearingSent = false; kidLastAt = now; window.dispatchEvent(new CustomEvent('nova:kid-stopped', { detail: +((mic.loudLast - mic.hearStart) / 1000).toFixed(2) })); } }
    if (!ws || ws.readyState !== 1) return;
    const out = new Int16Array(Math.floor(inp.length / ratio));
    if (open) for (let i = 0; i < out.length; i++) { const v = inp[Math.floor(i * ratio)]; out[i] = Math.max(-1, Math.min(1, v)) * 32767; }
    let bin = ''; const u8 = new Uint8Array(out.buffer); for (let i = 0; i < u8.length; i++) bin += String.fromCharCode(u8[i]);
    ws.send(JSON.stringify({ user_audio_chunk: btoa(bin) }));
  };
  let viaWorklet = false;
  try {
    const code = "class C extends AudioWorkletProcessor{constructor(){super();this.b=new Float32Array(2048);this.n=0}process(i){const c=i[0]&&i[0][0];if(c){for(let k=0;k<c.length;k++){this.b[this.n++]=c[k];if(this.n===2048){let p=0;for(let j=0;j<2048;j+=4){const a=Math.abs(this.b[j]);if(a>p)p=a}this.port.postMessage({s:this.b,p});this.b=new Float32Array(2048);this.n=0}}}return true}}registerProcessor('nova-mic',C)";
    await micCtx.audioWorklet.addModule(URL.createObjectURL(new Blob([code], { type: 'application/javascript' })));
    micProc = new AudioWorkletNode(micCtx, 'nova-mic'); micProc.port.onmessage = e => onChunk(e.data.s, e.data.p);
    const sink = micCtx.createGain(); sink.gain.value = 0; src.connect(micProc); micProc.connect(sink); sink.connect(micCtx.destination);
    viaWorklet = true;
  } catch (e) {
    micProc = micCtx.createScriptProcessor(2048, 1, 1);
    micProc.onaudioprocess = ev => { const inp = ev.inputBuffer.getChannelData(0); let pk = 0; for (let i = 0; i < inp.length; i += 4) { const a = Math.abs(inp[i]); if (a > pk) pk = a; } onChunk(inp, pk); };
    src.connect(micProc); micProc.connect(micCtx.destination);
  }
  log('mic', 'capture on the ' + (viaWorklet ? 'audio thread (AudioWorklet)' : 'main thread (ScriptProcessor fallback)') + ' at ' + micCtx.sampleRate + ' Hz');
  window.__bridgeMic = stream;
  setInterval(() => {
    const now = performance.now(); let dead = '';
    if (!mic.track || mic.track.readyState === 'ended') dead = 'ended';
    else if (micCtx.state !== 'running') dead = 'suspended';
    else if (now - Math.max(mic.lastCbAt, mic.startedAt) > 3000) dead = 'stalled';
    if (dead !== mic.dead) { mic.dead = dead; log('mic', dead ? 'DEAD: ' + dead : 'alive'); }
    window.dispatchEvent(new CustomEvent('nova:mic', { detail: { level: Math.min(1, mic.peak * 3), open: micOpenNow(), dead } }));
    mic.peak = 0;
  }, 250);
}

/* ── the LEAD protocol (main shared/nova-bridge.js exports, same names) on this voice ──
   Every page line goes through ONE queue: a line is sent only when she is quiet and no other reply is on its way (a message sent
   while she talks would cut her off). The line's owner gets its 'nova:lead-played' when her voice of it has ended (the page's
   leadPlayed waits for exactly that). Her answers to the child's own turns are live: the agent answers every turn by itself,
   under the current STEP note (= the pod's lead-answer). [CLI-FILL] 9 s: a sent line with no reply at all is given up (logged). */
const lead = { replyUntil: 0, on: false, step: '', name: null, queue: [], owner: null, curtain: false, tap: false, liveAnswerAt: 0, barge: false, game: false };
window.__bridge3dLead = lead;
function leadPump() {
  if (!lead.queue.length || !ws || ws.readyState !== 1) return;
  if (lead.owner) { if (performance.now() - lead.owner.sentAt > 9000 && !lead.owner.started) { log('LEAD', 'no reply in 9 s, given up: ' + lead.owner.key); window.dispatchEvent(new CustomEvent('nova:lead-warn', { detail: { type: 'lead_warn', what: 'no reply for ' + String(lead.owner.key).slice(0, 30) } })); lead.owner = null; } else return; }
  if (speaking || performance.now() - herOffAt < 250 || performance.now() < lead.replyUntil) return;   // her live answer to the child is on its way: never cut it
  const e = lead.queue.shift(); e.sentAt = performance.now(); lead.owner = e;
  ws.send(JSON.stringify({ type: 'user_message', text: e.msg })); log('LEAD-SEND', e.key + ' | ' + e.msg.slice(0, 90));
}
setInterval(leadPump, 120);
function leadLineEnded() {
  const o = lead.owner;
  if (o && o.started) { lead.owner = null; window.dispatchEvent(new CustomEvent('nova:lead-played', { detail: { text: o.key, step: lead.step, src: '3d' } })); log('LEAD-PLAYED', o.key); }
  window.dispatchEvent(new CustomEvent('nova:said', { detail: lastSaid }));
}
function leadQ(key, msg, kill) { if (kill) lead.queue.length = 0; lead.queue.push({ key, msg }); leadPump(); }
function nameFact() { return lead.name ? " The child's name is '" + lead.name + "' - if you say a name, say exactly that." : ''; }
export function setLead(on) { lead.on = !!on; }
export function leadHello() { lead.on = true; setTimeout(() => window.dispatchEvent(new CustomEvent('nova:lead', { detail: true })), 30); }
export function leadStep(step, name = null) {
  lead.step = step; if (name) lead.name = name;
  const blk = S16_STEPS[step];
  if (blk) fact('STEP ' + step + ' - your goal now:' + blk + (lead.name && step !== 'NAME' ? "\nThe child's name is '" + lead.name + "' - if you say their name, say exactly that. Never ask their name again." : ''));
  else if (step === 'GO' || step === 'GAME') fact('STEP ' + step + ': the game is starting. Say NOTHING by yourself - only lines given to you in SAY notes.');
  else fact('STEP ' + step);
}
export function leadSay(text, { kill = false, step = '', name = null } = {}) { if (name) lead.name = name; leadQ(text, '[DIRECTOR] SAY: ' + text, kill); }
export function leadGen(kind, { kill = false, step = '', id = null, name = null, said = null } = {}) {
  if (name) lead.name = name;
  const note = (S16_GEN[S16_GAME] || {})[kind] || ('[stage note] ' + kind);
  leadQ('gen:' + id, note + nameFact() + (said ? ' The child just said: "' + String(said).replace(/"/g, "'") + '".' : ''), kill);
}
export function leadBaked(key, { kill = false } = {}) { log('LEAD', 'baked line asked (no baked lines in 3D): ' + key); setTimeout(() => window.dispatchEvent(new CustomEvent('nova:lead-played', { detail: { text: key, src: '3d-none' } })), 50); }
export function leadAnswer() { /* live: the agent answers every child turn by itself, under the STEP note */ }
export function leadDrop() { log('LEAD', 'drop asked (a live answer cannot be withheld on this voice)'); }
export function leadNote({ fact: f, say = false } = {}) { if (!f) return; if (say) leadQ('note:' + performance.now(), '[stage note] ' + f + nameFact()); else fact(f); }
export function novaFact(move) { if (move) fact('REAL, detected by the game: ' + move + '.'); }
export function introFace() {}
export function herCurtain(on) { lead.curtain = !!on; applyGain(); }
export function herVoiceState() { return { el: true, live: !!(ws && ws.readyState === 1), muted: lead.curtain, ctx: head && head.audioCtx ? head.audioCtx.state : 'none', curtained: lead.curtain }; }
export function setBarge(on) { lead.barge = !!on; }
export function bargeState() { return { on: lead.barge, n: 0, floor: 0 }; }
export function kidLastVoiceAt() { return kidLastAt; }
export function kidVoiceNow() { return !!mic.hearingSent; }
export function releaseMicHold() { localHoldUntil = 0; }
export function gameWindow(open) { lead.game = !!open; }
export function sayBy(text) { if (text) leadQ(text, '[DIRECTOR] SAY: ' + text); }
export function tapTalk(on) { lead.tap = !!on; return !!(ws && ws.readyState === 1); }
export function kidType(text) {   // a typed turn = the child's turn exactly as if spoken (the robot's kid-input)
  const t = String(text || '').trim(); if (!t || !(ws && ws.readyState === 1)) return false;
  ws.send(JSON.stringify({ type: 'user_message', text: t.slice(0, 200) })); window.dispatchEvent(new CustomEvent('nova:kid-src', { detail: { src: 'typed', text: t } })); kidSaid(t); return true;
}
