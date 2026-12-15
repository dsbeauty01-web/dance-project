/* NOVA LIGHT - her mouth drawn in the browser (2026-12-15). No GPU picture: her baked body clip plays, and a mouth picture from
   tools/light/make_mouth_kit.py is pasted on her face, opened by the loudness of her LIVE voice (cartoon style).
   Same level rule as tools/light/light_proof.py (judge the look there, frame by frame).
     const m = await lightMouth({ video, canvas, kitUrl: '../media/light/', audioCtx, voiceNode });
     m.state  -> { level, db, drawn }
   video: her body <video> (playing, looping), canvas: where she is shown (the page shows the canvas, not the video),
   voiceNode: an AudioNode carrying her voice (the analyser taps it; it does not change what is heard). */
export const LEVEL_RULE = { floorDb: -42, topDb: -14, attack: 0.75, release: 0.35 };   // [CLI-FILL] = light_proof.py

export async function lightMouth({ video, canvas, kitUrl, audioCtx, voiceNode }) {
  const kit = await (await fetch(kitUrl + 'mouth_kit.json')).json();
  const img = new Image(); img.src = kitUrl + 'mouth_sprites.png'; await img.decode();
  const S = kit.sprite, N = kit.levels, P = kit.patch, fps = kit.fps, T = kit.track;
  const an = audioCtx.createAnalyser(); an.fftSize = 1024; voiceNode.connect(an);
  const buf = new Float32Array(an.fftSize), ctx = canvas.getContext('2d');
  const state = { level: 0, db: -99, drawn: 0, on: true };
  canvas.width = kit.size[0]; canvas.height = kit.size[1];
  const R = LEVEL_RULE; let lv = 0;
  function frame(){
    if (!state.on) return;
    an.getFloatTimeDomainData(buf); let s = 0; for (let i = 0; i < buf.length; i++) s += buf[i] * buf[i];
    const db = 20 * Math.log10(Math.max(Math.sqrt(s / buf.length), 1e-6));
    const tgt = Math.min(Math.max((db - R.floorDb) / (R.topDb - R.floorDb), 0), 1) * (N - 1);
    lv += (tgt - lv) * (tgt > lv ? R.attack : R.release);
    state.db = Math.round(db); state.level = Math.round(lv);
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    const j = state.level;
    if (j > 0 && video.readyState >= 2){                      // level 0 = her own closed mouth on the body: nothing drawn
      const bi = Math.min(T.length - 1, Math.floor(video.currentTime * fps) % T.length), [x, y, fh, roll] = T[bi];
      const side = P * fh * (canvas.width / kit.size[0]);
      ctx.save(); ctx.translate(x * canvas.width / kit.size[0], y * canvas.height / kit.size[1]); ctx.rotate(roll * Math.PI / 180);
      ctx.drawImage(img, j * S, 0, S, S, -side / 2, -side / 2, side, side); ctx.restore(); state.drawn++;
    }
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
  return { state, stop(){ state.on = false; try { voiceNode.disconnect(an); } catch (_){} } };
}
