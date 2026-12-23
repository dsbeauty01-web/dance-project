/* nova-face-dh.js — ?face=dh: the real-human Nova (DH_live mini, github.com/kleinlee/DH_live) in place of the 3D head.

   Refael 2026-12-21: "this is much better" (DH_live on a real face) -> "try the Ditto intro with this model", at the size
   Nova has in the game. DH_live runs in the phone's browser (WASM + WebGL, no GPU server); its runtime lives on the
   site at /w/dh/nova.html (same origin as the game page, so its picture can be read).

   This is a drop-in for the few TalkingHead calls nova-bridge-3d.js makes (renderer.domElement, streamStart,
   streamAudio, setMixerGain, audioCtx, and no-op poses), so the bridge's voice, turn laws and SCRIPT16 brain are
   unchanged. Her picture is drawn into a 540x960 canvas = the 9:16 frame of Ditto Nova's clips (1076x1924), so the
   page lays her out exactly where Ditto Nova stands. Her voice: the agent's PCM plays here, and each piece is handed
   to DH_live as a WAV when it starts to play, which moves her mouth (as public/n3d/dh-nova.html, tested 2026-12-21).
   Her body: see the body bank below. */

const W = 540, H = 960;
/* 2026-12-23 (Refael: "body looks weird, side to side, lips do not seem real"): the engine now speaks on her calm closed-mouth body.
   The old talk clip had her own mouth moving under the drawn lips and played forward and backward. */
const TALK_BODY = 'hands';   /* 2026-12-23: soft talking hands, her own mouth closed, forward only, starts and ends in the neutral stance (Refael: the intro must match the commercial game) */
const REST = [0.45, 4.75];    // [CLI-FILL] measured on hands/01.mp4 (5.16 s): before 0.45 s and after 4.75 s both arms hang at her sides = the only moments she may cut to the listening body
const TILE = { x: 0.335, y: 0.172, s: 0.33 };   // her face in every 716x1284 clip: left, top (of the height), side (of the width) = the small in-game face
const LEAD_S = 0.14;          // [CLI-FILL] 140 ms schedule lead = public/n3d/dh-nova.html (measured: no underrun on the test phone emulation)
const FEED_EARLY_MS = 40;     // the WAV goes to DH_live 40 ms before its sound plays (= dh-nova.html; its mouth starts on the buffer)

/* Her body bank (Refael 2026-12-22, coordinator brief): three DH_live clips of the same knees-up Nova from the approved
   neutral still, each its own engine frame, all looping (ping-pong, from the prep) all the time:
   listen = while the child talks or nobody talks, talk = while she speaks (lips), celebrate = a cheering line or the dance.
   The one she shows gets the voice; switching is a 350 ms crossfade, so no jumps. ?dhclip=waist|head = the old single clip. */
const FADE_MS = 350;          // [CLI-FILL] 350 ms crossfade between body clips; QUESTION (no spec), smooth on the test recording
const SNAP_MS = 140;          // [CLI-FILL] 140 ms into the freeze pose: a freeze is a snap, not a melt; QUESTION
const CHEER = /\b(yes{2,}|whoa+|boom|you did it|nailed it|woo+|yay+|high five)\b/i;   // [CLI-FILL] her allowed cheer words (CLAUDE.md persona) -> celebrate clip

export function createDhHead(opts = {}) {
  const names = opts.clip === 'head' ? ['head'] : opts.clip === 'waist' ? ['waist'] : ['talk'];   /* 2026-12-23: ONE engine. Three (listen, talk, celebrate) loaded and drew together and a real device fell under 10 fps = "not streaming" (Refael). Her calm body is a plain video now, the engine draws only while she speaks. */
  const bank = names[0] === 'talk';
  const canvas = document.createElement('canvas'); canvas.width = W; canvas.height = H;
  const g = canvas.getContext('2d');
  g.fillStyle = '#e9dff2'; g.fillRect(0, 0, W, H);

  /* the engine frames sit on screen behind the page at near-zero opacity (an off-screen frame may be throttled) */
  const clips = {};
  for (const c of names) {
    const f = document.createElement('iframe');
    f.title = 'Nova face engine ' + c; f.setAttribute('allow', 'autoplay');
    f.style.cssText = 'position:fixed;left:0;top:0;width:360px;height:640px;border:0;pointer-events:none;opacity:0.01;z-index:-9';
    f.src = location.origin + '/w/dh/nova.html?c=' + (c === 'talk' ? TALK_BODY : c);
    document.body.appendChild(f);
    clips[c] = { name: c, frame: f, ready: false, src: null };
  }
  /* THE GAME (2026-12-22): dance = a plain looping video of the same Nova, freeze = one still of her star pose. Neither needs the
     lips engine, so all three engine frames sleep during the song and the phone keeps its speed for the camera judge.
     Both are cut from her approved celebrate clip: dance.mp4 = forward only, 4 s, last 8 frames melt into the first (backward play looked unnatural, 2026-12-23), star.jpg = frame 80. */
  const GAME = location.origin + '/n3d/dhn/game/', POSE_T = 64 / 24;      // POSE_T: where the star pose sits in dance.mp4 = she drops into it and dances on from it
  if (bank) for (const vn of ['listen', 'dance']) {
    const v = document.createElement('video'); v.muted = v.loop = v.playsInline = true; v.preload = 'auto'; v.src = GAME + vn + '.mp4';
    v.style.cssText = 'position:fixed;left:0;top:0;width:2px;height:2px;opacity:0.01;pointer-events:none;z-index:-9'; document.body.appendChild(v);
    clips[vn] = { name: vn, video: v, src: v, ready: true, plain: true, paused: true }; v.onerror = () => console.warn('[dh-body] ' + vn + '.mp4 missing');
    if (vn === 'listen') { clips.listen.paused = false; v.play().catch(() => {}); ['pointerdown', 'touchstart'].forEach(t => window.addEventListener(t, () => { if (!clips.listen.paused) v.play().catch(() => {}); }, { passive: true })); }
  }
  if (bank) { const i = new Image(); i.src = GAME + 'star.jpg'; clips.star = { name: 'star', src: i, ready: true, plain: true }; i.onerror = () => console.warn('[dh-body] star.jpg missing'); }
  const first = clips[names[0]];
  let frame = first.frame, perf = null, ready = false;
  let shown = bank ? 'listen' : names[0], from = null, fadeAt = 0, want = 'auto', cheer = false, lineOnFlag = false;
  /* THE GAME'S SMALL FACE (2026-12-23, as in the approved commercial game: shared/face-pip.js): her face cut from the lips engine while
     she speaks, from her listening clip when she is quiet. Her big body keeps dancing / holding, so only ONE mouth moves. */
  const tileC = document.createElement('canvas'); tileC.width = tileC.height = 256; const tg = tileC.getContext('2d'); tg.fillStyle = '#e9dff2'; tg.fillRect(0, 0, 256, 256);
  let tile = false, finishing = false, tileN = 0;
  const readyP = new Promise(res => {
    window.addEventListener('message', e => {
      const c = Object.values(clips).find(x => x.frame && x.frame.contentWindow === e.source);
      if (!c || !e.data || e.data.rf !== 'dh') return;
      if (e.data.t === 'ready') { c.ready = true; if (!ready && Object.values(clips).every(x => x.ready)) { ready = true; runOnly(shown); res(true); } }
      else if (e.data.t === 'perf') perf = Object.assign({ clip: c.name }, e.data);
    });
    setTimeout(() => res(false), 25000);
  });
  /* only the clip on screen (and the one fading out) runs: the frames share the page's thread (measured 2026-12-22: 3 running = 2-4 fps) */
  const pause = (c, on) => { if (!c || c.paused === on) return; const restart = !on && c.name === 'talk'; c.paused = on; if (c.plain) { if (c.video) { if (on) c.video.pause(); else c.video.play().catch(() => {}); } return; } try { c.frame.contentWindow.postMessage({ rf: 'dh', t: 'pause', on, restart }, location.origin); } catch (_) {} };
  const runOnly = (...keep) => { if (tile) keep.push(lineOnFlag ? 'talk' : 'listen'); for (const c of Object.values(clips)) pause(c, !keep.includes(c.name)); };
  const pick = () => !bank ? names[0] : want === 'dance' ? 'dance' : want === 'freeze' ? 'star' : tile ? 'listen' : lineOnFlag || finishing ? 'talk' : 'listen';
  function setShown() {
    const n = pick(); if (n === shown) { if (ready && tile) runOnly(shown); return; }
    from = shown; shown = n; fadeAt = performance.now(); frame = clips[shown].frame || first.frame;
    if (shown === 'dance' && from === 'star') { try { clips.dance.video.currentTime = POSE_T; } catch (_) {} }
    if (ready) runOnly(...(shown === 'star' ? ['star'] : [from, shown]));
    try { console.log('[dh-body]', from, '->', shown); (window.__dhBody ||= []).push([Math.round(performance.now()), shown]); } catch (_) {}
  }

  /* her picture: the engine's canvas, cover-scaled into the 9:16 frame, bottom-anchored */
  const paint = (c, a) => {
    try {
      c.src ||= c.frame.contentDocument && c.frame.contentDocument.getElementById('canvas_video');
      const src = c.src, sw = src && (src.videoWidth || src.naturalWidth || src.width), sh = src && (src.videoHeight || src.naturalHeight || src.height);
      if (!(sw > 8 && sh > 8) || (c.video && src.readyState < 2)) return false;
      const s = Math.max(W / sw, H / sh), dw = sw * s, dh = sh * s;
      g.globalAlpha = a; g.drawImage(src, (W - dw) / 2, H - dh, dw, dh); g.globalAlpha = 1; return true;
    } catch (_) { return false; }
  };
  const engT = () => { try { const v = clips.talk.frame.contentWindow.eval('videoProcessor.video'); return v.currentTime; } catch (_) { return 0; } };
  const paintTile = () => { if (!tile || tileN++ % 2) return; const c = lineOnFlag ? clips.talk : clips.listen; if (!c) return;
    try { c.src ||= c.frame.contentDocument && c.frame.contentDocument.getElementById('canvas_video'); const s = c.src, sw = s.videoWidth || s.width, sh = s.videoHeight || s.height;
      if (sw > 8 && sh > 8 && !(c.video && s.readyState < 2)) tg.drawImage(s, sw * TILE.x, sh * TILE.y, sw * TILE.s, sw * TILE.s, 0, 0, 256, 256); } catch (_) {} };
  const draw = () => {
    if (finishing) { const t = engT(); if (t < REST[0] || t > REST[1]) { finishing = false; setShown(); } }   // her hands finish the move, then she rests
    paintTile();
    const k = from ? Math.min(1, (performance.now() - fadeAt) / (shown === 'star' ? SNAP_MS : FADE_MS)) : 1;
    if (from && k < 1) { paint(clips[from], 1); paint(clips[shown], k); }
    else { if (from && ready) runOnly(shown); from = null; if (!paint(clips[shown], 1)) paint(shown === 'dance' ? clips.star || first : clips.listen || first, 1); }
    requestAnimationFrame(draw);
  };
  requestAnimationFrame(draw);

  /* her voice */
  let ac = null, gain = null, playAt = 0, srcs = [], seg = null, lineOn = false, endTimer = null, onStart = null, onEnd = null;
  const ctx = () => {
    /* 2026-12-23 (Refael: "cannot hear her", she did speak): ONE sound channel. Her voice plays on the context the Play tap opened and the mic
       already runs on (primeAudio). A second context may stay blocked on an iPhone ('suspended' or 'interrupted'). */
    if (!ac) { ac = window.__novaCtx || new (window.AudioContext || window.webkitAudioContext)(); gain = ac.createGain(); gain.connect(ac.destination); head.audioCtx = ac; }
    if (ac.state !== 'running') ac.resume().catch(() => {});
    return ac;
  };
  const wakeAll = () => { try { if (ac && ac.state !== 'running') ac.resume().catch(() => {}); } catch (_) {} };   // never CREATES a context: the Play tap does
  ['pointerup', 'touchend', 'click', 'keydown'].forEach(t => window.addEventListener(t, wakeAll, { capture: true, passive: true }));
  /* no silent Nova: she has something to say and the browser blocks the sound -> one big button, a tap wakes it */
  let hearB = null;
  setInterval(() => { const blocked = !!ac && lineOn && ac.state !== 'running';
    if (blocked && !hearB) { hearB = document.createElement('button'); hearB.id = 'hearNova'; hearB.textContent = '🔊 Tap to hear Nova';
      hearB.style.cssText = 'position:fixed;left:50%;top:40%;transform:translate(-50%,-50%);z-index:99;font:800 24px system-ui,sans-serif;padding:18px 28px;border:0;border-radius:999px;background:#ffd84d;color:#1d1240;box-shadow:0 8px 30px #0008'; hearB.onclick = wakeAll; document.body.appendChild(hearB); }
    if (hearB) hearB.style.display = blocked ? 'block' : 'none'; }, 500);

  function wav(parts, n) {
    const b = new Uint8Array(44 + n), v = new DataView(b.buffer), w = (o, t) => { for (let i = 0; i < t.length; i++) b[o + i] = t.charCodeAt(i); };
    w(0, 'RIFF'); v.setUint32(4, 36 + n, true); w(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
    v.setUint32(24, 16000, true); v.setUint32(28, 32000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, 'data'); v.setUint32(40, n, true);
    let o = 44; for (const p of parts) { b.set(p, o); o += p.length; } return b.buffer;
  }
  function feed(raw, t) {
    if (!ready) return;
    if (seg && !seg.sent) { seg.parts.push(raw); seg.n += raw.length; return; }
    const s = seg = { parts: [raw], n: raw.length, sent: false };
    setTimeout(() => { s.sent = true; const buf = wav(s.parts, s.n);
      try { (clips[shown].frame && clips[shown].ready ? clips[shown].frame : frame).contentWindow.postMessage({ rf: 'dh', t: 'wav', buf }, location.origin, [buf]); } catch (_) {} },
    Math.max(0, (t - ac.currentTime) * 1000 - FEED_EARLY_MS));
  }
  function checkEnd() {
    clearTimeout(endTimer);
    const left = playAt - ac.currentTime;
    if (left > 0.02) { endTimer = setTimeout(checkEnd, left * 1000 + 30); return; }
    if (lineOn) { lineOn = false; seg = null; lineOnFlag = false; cheer = false; finishing = bank && shown === 'talk'; if (!finishing) setShown(); try { onEnd && onEnd(); } catch (_) {} }
  }

  const head = {
    kind: 'dh',
    renderer: { domElement: canvas }, tileCanvas: tileC,
    setTile(on) { on = !!on && bank; if (on === tile) return; tile = on; finishing = false; setShown(); if (ready) runOnly(shown, from || shown); },   // on = the game (small face talks), off = intro / ending (her body talks)
    audioCtx: null,
    poseTemplates: { side: null, hip: null, wide: null, turn: null }, poseName: 'side',
    morphs: [], mtAvatar: {}, opt: {},
    ready: () => readyP, perf: () => perf, get frame() { return frame; }, clips: names, shown: () => shown,
    cue(text) { cheer = CHEER.test(text || ''); if (lineOnFlag) setShown(); },
    body(k) { want = ['celebrate', 'dance', 'freeze'].includes(k) ? k : 'auto'; setShown(); },
    setView() {}, setMood() {}, setPoseFromTemplate() {}, playGesture() {}, stopGesture() {},
    setMixerGain(v) { ctx(); gain.gain.value = v; },
    async streamStart(_opts, a, b) { onStart = a; onEnd = b; ctx(); },
    streamAudio(pkt) {
      const c = ctx(), pcm = pkt && pkt.audio; if (!pcm || !pcm.length) return;
      const raw = new Uint8Array(pcm.buffer, pcm.byteOffset, pcm.length * 2).slice();
      const fl = new Float32Array(pcm.length); for (let i = 0; i < pcm.length; i++) fl[i] = pcm[i] / 32768;
      const b = c.createBuffer(1, fl.length, 16000); b.getChannelData(0).set(fl);
      const s = c.createBufferSource(); s.buffer = b; s.connect(gain);
      const t = Math.max(c.currentTime + LEAD_S, playAt); s.start(t); feed(raw, t);
      playAt = t + fl.length / 16000; srcs.push(s); s.onended = () => { srcs = srcs.filter(x => x !== s); };
      if (!lineOn) { lineOn = true; lineOnFlag = true; finishing = false; if (want === 'freeze' && !tile) want = 'auto';   /* she speaks again = the hold is over */ setShown(); setTimeout(() => { try { onStart && onStart(); } catch (_) {} }, Math.max(0, (t - c.currentTime) * 1000)); }
      clearTimeout(endTimer); endTimer = setTimeout(checkEnd, (playAt - c.currentTime) * 1000 + 30);
    },
    streamInterrupt() {
      for (const s of srcs) { try { s.stop(); } catch (_) {} } srcs = []; playAt = 0; seg = null;
      for (const c of Object.values(clips)) { if (c.frame) try { c.frame.contentWindow.postMessage({ rf: 'dh', t: 'clear' }, location.origin); } catch (_) {} }
      checkEnd();
    },
  };
  return head;
}
