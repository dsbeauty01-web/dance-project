/* nova-face-dh.js — ?face=dh: the real-human Nova (DH_live mini, github.com/kleinlee/DH_live) in place of the 3D head.

   Refael 2026-12-21: "this is much better" (DH_live on a real face) -> "try the Ditto intro with this model", at the size
   Nova has in the game. DH_live runs in the phone's browser (WASM + WebGL, no GPU server); its runtime lives on the
   site at /w/dh/nova.html (same origin as the game page, so its picture can be read).

   This is a drop-in for the few TalkingHead calls nova-bridge-3d.js makes (renderer.domElement, streamStart,
   streamAudio, setMixerGain, audioCtx, and no-op poses), so the bridge's voice, turn laws and SCRIPT16 brain are
   unchanged. Her picture is drawn into a 540x960 canvas = the 9:16 frame of Ditto Nova's clips (1076x1924), so the
   page lays her out exactly where Ditto Nova stands. Her voice: the agent's PCM plays here, and each piece is handed
   to DH_live as a WAV when it starts to play, which moves her mouth (as public/n3d/dh-nova.html, tested 2026-12-21).
   Her body: DH_live loops her own ping-pong clip (the waist-up source, 17 s), no jumps. */

const W = 540, H = 960;
const LEAD_S = 0.14;          // [CLI-FILL] 140 ms schedule lead = public/n3d/dh-nova.html (measured: no underrun on the test phone emulation)
const FEED_EARLY_MS = 40;     // the WAV goes to DH_live 40 ms before its sound plays (= dh-nova.html; its mouth starts on the buffer)

export function createDhHead(opts = {}) {
  const which = opts.clip === 'head' ? 'head' : 'waist';
  const canvas = document.createElement('canvas'); canvas.width = W; canvas.height = H;
  const g = canvas.getContext('2d');
  g.fillStyle = '#e9dff2'; g.fillRect(0, 0, W, H);

  const frame = document.createElement('iframe');
  frame.title = 'Nova face engine'; frame.setAttribute('allow', 'autoplay');
  frame.style.cssText = 'position:fixed;left:-10000px;top:0;width:360px;height:640px;border:0;pointer-events:none';
  frame.src = location.origin + '/w/dh/nova.html?c=' + which;
  document.body.appendChild(frame);

  let ready = false, src = null, perf = null;
  const readyP = new Promise(res => {
    window.addEventListener('message', e => {
      if (e.source !== frame.contentWindow || !e.data || e.data.rf !== 'dh') return;
      if (e.data.t === 'ready' && !ready) { ready = true; res(true); }
      else if (e.data.t === 'perf') perf = e.data;
    });
    setTimeout(() => res(false), 25000);
  });

  /* her picture: the engine's own canvas, scaled to cover the 9:16 frame (bottom-anchored: her waist sits on the frame's edge) */
  const draw = () => {
    try {
      src ||= frame.contentDocument && frame.contentDocument.getElementById('canvas_video');
      if (src && src.width > 8 && src.height > 8) {
        const s = Math.max(W / src.width, H / src.height), dw = src.width * s, dh = src.height * s;
        g.drawImage(src, (W - dw) / 2, H - dh, dw, dh);
      }
    } catch (_) {}
    requestAnimationFrame(draw);
  };
  requestAnimationFrame(draw);

  /* her voice */
  let ac = null, gain = null, playAt = 0, srcs = [], seg = null, lineOn = false, endTimer = null, onStart = null, onEnd = null;
  const ctx = () => {
    if (!ac) { ac = new (window.AudioContext || window.webkitAudioContext)(); gain = ac.createGain(); gain.connect(ac.destination); head.audioCtx = ac; }
    if (ac.state === 'suspended') ac.resume().catch(() => {});
    return ac;
  };
  ['pointerdown', 'touchstart', 'keydown'].forEach(t => window.addEventListener(t, () => { try { ctx(); } catch (_) {} }, { capture: true, passive: true }));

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
      try { frame.contentWindow.postMessage({ rf: 'dh', t: 'wav', buf }, location.origin, [buf]); } catch (_) {} },
    Math.max(0, (t - ac.currentTime) * 1000 - FEED_EARLY_MS));
  }
  function checkEnd() {
    clearTimeout(endTimer);
    const left = playAt - ac.currentTime;
    if (left > 0.02) { endTimer = setTimeout(checkEnd, left * 1000 + 30); return; }
    if (lineOn) { lineOn = false; seg = null; try { onEnd && onEnd(); } catch (_) {} }
  }

  const head = {
    kind: 'dh',
    renderer: { domElement: canvas },
    audioCtx: null,
    poseTemplates: { side: null, hip: null, wide: null, turn: null }, poseName: 'side',
    morphs: [], mtAvatar: {}, opt: {},
    ready: () => readyP, perf: () => perf, frame,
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
      if (!lineOn) { lineOn = true; setTimeout(() => { try { onStart && onStart(); } catch (_) {} }, Math.max(0, (t - c.currentTime) * 1000)); }
      clearTimeout(endTimer); endTimer = setTimeout(checkEnd, (playAt - c.currentTime) * 1000 + 30);
    },
    streamInterrupt() {
      for (const s of srcs) { try { s.stop(); } catch (_) {} } srcs = []; playAt = 0; seg = null;
      try { frame.contentWindow.postMessage({ rf: 'dh', t: 'clear' }, location.origin); } catch (_) {}
      checkEnd();
    },
  };
  return head;
}
