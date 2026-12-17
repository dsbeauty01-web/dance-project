/* NOVA LIGHT - her mouth drawn in the browser (2026-12-15). No GPU picture: her baked body clip plays, and a mouth picture from
   tools/light/make_mouth_kit.py is pasted on her face, opened by the loudness of her LIVE voice (cartoon style).
   Same level rule as tools/light/light_proof.py (judge the look there, frame by frame).
     const m = await lightMouth({ video, canvas, kitUrl: '../media/light/', audioCtx, voiceNode });
     m.state  -> { level, db, drawn }
   video: her body <video> (playing, looping), canvas: where she is shown (the page shows the canvas, not the video),
   voiceNode: an AudioNode carrying her voice (the analyser taps it; it does not change what is heard). */
export const LEVEL_RULE = { floorDb: -42, topDb: -14, attack: 0.75, release: 0.35 };   // v1 rule (kept for ?mouth=1)
/* v2 SYLLABLE RULE (2026-12-16, Refael: "moves too little"). Her OpenAI voice sits loud almost all the time (her_voice_intro.wav: speech
   p10 -38 dB, p50 -20.6, p90 -15.8), so v1 kept the mouth half open with little change. v2 opens on each SYLLABLE: loudness compared to
   its own slow average (relative) + a little absolute loudness, gated by silence; time-based smoothing (same on any frame rate); a 70 ms
   hold so the mouth changes at most ~14 times a second; and a vowel WIDTH from the sound's brightness (round "o/u" narrower, "e/i"
   wider). Same numbers in tools/light/light_proof.py. [CLI-FILL] all values, measured on her_voice_intro.wav - QUESTION: tune by eye. */
export const RULE2 = { gateDb: -42, absLo: -42, absHi: -16, relSpan: 10, relOffset: 2, wRel: 0.8, gamma: 1.1,
  tauSlow: 0.35, tauAttack: 0.025, tauRelease: 0.06, holdMs: 70, cLo: 900, cHi: 3200, wMin: 0.84, wMax: 1.16, tauWidth: 0.08, openBoost: 0.35 };   // openBoost: the widest mouth picture is only a little open (strip 2026-12-16) -> stretch it taller, up to +35 % at the top level
export function makeRule2(N, R = RULE2) {           // -> step(db, centroidHz, dtSec, nowMs) -> { level, width }
  let slow = -40, lv = 0, level = 0, lastChange = -1e9, width = 1;
  const clamp = (x, a, b) => Math.min(Math.max(x, a), b), ease = (tau, dt) => 1 - Math.exp(-dt / tau);
  return function step(db, cHz, dt, now) {
    slow += (db - slow) * ease(R.tauSlow, dt);
    let tgt = 0;
    if (db > R.gateDb) { const rel = clamp((db - slow + R.relOffset) / R.relSpan, 0, 1), abs = clamp((db - R.absLo) / (R.absHi - R.absLo), 0, 1);
      tgt = Math.pow(R.wRel * rel + (1 - R.wRel) * abs, R.gamma) * (N - 1); }
    lv += (tgt - lv) * ease(tgt > lv ? R.tauAttack : R.tauRelease, dt);
    const want = Math.round(lv);
    if (want !== level && (now - lastChange >= R.holdMs || (want === 0 && db <= R.gateDb))) { level = want; lastChange = now; }
    const wt = cHz > 0 ? R.wMin + (R.wMax - R.wMin) * clamp((cHz - R.cLo) / (R.cHi - R.cLo), 0, 1) : 1;
    width += (wt - width) * ease(R.tauWidth, dt);
    return { level, width: level > 0 ? width : 1 };
  };
}

export async function lightMouth({ video, canvas, kitUrl, audioCtx, voiceNode, rule = 2 }) {
  const kit = await (await fetch(kitUrl + 'mouth_kit.json')).json();
  const img = new Image(); img.src = kitUrl + 'mouth_sprites.png'; await img.decode();
  const S = kit.sprite, N = kit.levels, P = kit.patch, fps = kit.fps, T = kit.track;
  const an = audioCtx.createAnalyser(); an.fftSize = 1024; an.smoothingTimeConstant = 0; voiceNode.connect(an);
  const buf = new Float32Array(an.fftSize), spec = new Float32Array(an.frequencyBinCount), ctx = canvas.getContext('2d');
  const V2 = rule !== 1, step2 = makeRule2(kit.levels); let tPrev = performance.now();
  const state = { level: 0, db: -99, drawn: 0, on: true, muted: false };   // muted: her closed body mouth only (another face talks, e.g. the SoulX panel)
  canvas.width = kit.size[0]; canvas.height = kit.size[1];
  const R = LEVEL_RULE; let lv = 0;
  function frame(){
    if (!state.on) return;
    an.getFloatTimeDomainData(buf); let s = 0; for (let i = 0; i < buf.length; i++) s += buf[i] * buf[i];
    const db = 20 * Math.log10(Math.max(Math.sqrt(s / buf.length), 1e-6));
    let wScale = 1;
    if (V2) { const now = performance.now(), dt = Math.min(0.1, (now - tPrev) / 1000); tPrev = now;
      an.getFloatFrequencyData(spec); let num = 0, den = 0; const hz = audioCtx.sampleRate / an.fftSize;
      for (let i = 2; i < spec.length; i++) { const p = Math.pow(10, spec[i] / 10); num += p * i * hz; den += p; }
      const r = step2(db, den > 0 ? num / den : 0, dt, now); state.db = Math.round(db); state.level = r.level; wScale = r.width; state.width = +r.width.toFixed(2); }
    else { const tgt = Math.min(Math.max((db - R.floorDb) / (R.topDb - R.floorDb), 0), 1) * (N - 1);
      lv += (tgt - lv) * (tgt > lv ? R.attack : R.release);
      state.db = Math.round(db); state.level = Math.round(lv); }
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    const j = state.muted ? 0 : state.level;
    if (j > 0 && video.readyState >= 2){                      // level 0 = her own closed mouth on the body: nothing drawn
      const bi = Math.min(T.length - 1, Math.floor(video.currentTime * fps) % T.length), [x, y, fh, roll] = T[bi];
      const side = P * fh * (canvas.width / kit.size[0]);
      ctx.save(); ctx.translate(x * canvas.width / kit.size[0], y * canvas.height / kit.size[1]); ctx.rotate(roll * Math.PI / 180);
      ctx.scale(wScale, V2 ? 1 + RULE2.openBoost * Math.pow(j / (N - 1), 2) : 1);   // v2: vowel width + taller when wide open
      ctx.drawImage(img, j * S, 0, S, S, -side / 2, -side / 2, side, side); ctx.restore(); state.drawn++;
    }
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
  return { state, mute(on){ state.muted = !!on; }, stop(){ state.on = false; try { voiceNode.disconnect(an); } catch (_){} } };
}
