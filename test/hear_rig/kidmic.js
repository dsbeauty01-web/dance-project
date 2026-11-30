/* rig + proof: the child's microphone = a stream the test can speak into (window.__kidSay), with a real microphone's
   noise floor, and optionally her own voice leaking back in (window.__RIG_ECHO = 0..1, a phone with weak echo cancelling). */
(() => {
  const md = navigator.mediaDevices; if (!md || !md.getUserMedia) return;
  const real = md.getUserMedia.bind(md); let ctx = null, dest = null;
  const ensure = () => { if (!ctx) { ctx = window.__rigAC || (window.__rigAC = new AudioContext()); dest = ctx.createMediaStreamDestination();
      const n = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate), d = n.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * 0.002;
      const ns = ctx.createBufferSource(); ns.buffer = n; ns.loop = true; ns.connect(dest); ns.start();
      const e = ctx.createGain(); e.gain.value = +(window.__RIG_ECHO || 0); const dl = ctx.createDelay(1); dl.delayTime.value = 0.06; e.connect(dl); dl.connect(dest); window.__rigEcho = e; }
    return dest; };
  window.__kidMic = { asked: [], given: 0, said: 0 };
  md.getUserMedia = async (c) => {
    window.__kidMic.asked.push(JSON.stringify(c).slice(0, 120));
    if (window.__SYNTH_MEDIA) {   // no fake devices at all (they would also fake the tab capture): camera = a canvas, microphone = the stand-in
      const out = new MediaStream(); window.__kidMic.given++;
      if (c && c.video) { const cv = document.createElement('canvas'); cv.width = 320; cv.height = 240; const g = cv.getContext('2d'); setInterval(() => { g.fillStyle = '#223'; g.fillRect(0, 0, 320, 240); g.fillStyle = '#7df'; g.fillRect((Date.now() / 20) % 320, 100, 20, 20); }, 100); out.addTrack(cv.captureStream(10).getVideoTracks()[0]); }
      if (c && c.audio) out.addTrack(ensure().stream.getAudioTracks()[0].clone());
      return out; }
    const s = await real(c);
    if (c && c.audio) { s.getAudioTracks().forEach(t => { t.stop(); s.removeTrack(t); }); window.__kidMic.given++;
      const t = ensure().stream.getAudioTracks()[0].clone(); if (!c.video) return new MediaStream([t]); s.addTrack(t); }
    return s;
  };
  /* 2026-11-30: a room (cafe) looped under everything, from the first second (window.__kidBg(b64, gain)) */
  window.__kidBg = async (b64, gain) => {
    ensure(); if (ctx.state === 'suspended') await ctx.resume();
    const bin = atob(b64), u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
    const buf = await ctx.decodeAudioData(u.buffer), n = ctx.createBufferSource(), g = ctx.createGain(); g.gain.value = +gain || 1;
    n.buffer = buf; n.loop = true; n.connect(g); g.connect(dest); n.start(); return buf.duration;
  };
  window.__kidSay = async (b64) => {
    ensure(); if (ctx.state === 'suspended') await ctx.resume();
    const bin = atob(b64), u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
    const buf = await ctx.decodeAudioData(u.buffer), n = ctx.createBufferSource();
    n.buffer = buf; n.connect(dest); n.connect(ctx.destination); n.start(); window.__kidMic.said++; return buf.duration;
  };
})();
