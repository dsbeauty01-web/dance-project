/* shared/frost-window.js — THE FROZEN SCREEN (2026-11-30). Refael: "the detection works; make it like a detection window:
   when you need to freeze, the user needs to know it, like the whole screen is frozen in those 2 seconds".
   During every hold (from the cut to the judge's hold-end) the WHOLE screen reads as frozen: an ice-blue vignette on both
   panes (edges only - never a fill), frost crystals creeping in from the pane edges, a thin frosted rim on each pane, and a
   big hold-timer ring + "FROZEN" on the player's side. At hold-end it shatters (gold / silver) or melts (no medal) away.
   Laws: never red · never on a face (clear zones around her PiP tile and his head, cut out last, so nothing can cover them)
   · CSS/canvas only, no image assets · drawn on its own screen canvas: the camera frames the judge reads are untouched
   (the detector reads the <video> element, beta/lib/play.js createSource -> det.estimatePoses(video)).
   Timings (skill game-vfx-juice): grow-in 150 ms easeOutCubic (impact), "frozen" pulse 120 ms (the ice rim's pulse),
   shatter/melt 250 ms (hits 250-450 ms), shards 300-450 ms with gravity (burst particles), fades easeInQuad.
   [CLI-FILL] sizes: vignette from 58 % of the pane's half-diagonal, crystals reach 13 % of the pane's short side, ring
   radius min(15 % of the short side, 86 px), face clear zone 1.35 x his head radius (>= 70 px) and the PiP tile + 14 px.
   API: const fw = createFrostWindow({ panes: () => [rect, ...], playerPane: () => rect, clear: () => [{x,y,r}|{x,y,w,h}] })
        fw.start(holdS) · fw.progress(p) (0..1, optional: the page's music clock; else its own clock) · fw.pulse()
        fw.end('gold' | 'silver' | 'melt') · fw.active() · fw.destroy()                                                    */
const easeOutCubic = t => 1 - Math.pow(1 - t, 3), easeInQuad = t => t * t, easeOutExpo = t => (t >= 1 ? 1 : 1 - Math.pow(2, -10 * t));
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const T = { grow: 0.15, end: 0.25, pulse: 0.12, shardMin: 0.3, shardMax: 0.45 };
const TINT = '120,190,255', ICE = '190,236,255', WHITE = '240,250,255', GOLD = '255,210,90', SILVER = '226,232,245';

export function createFrostWindow(opts = {}){
  const o = Object.assign({ panes: () => [], playerPane: () => null, clear: () => [], z: 41, dprMax: 1.5, now: () => performance.now() / 1000 }, opts);
  const cv = document.createElement('canvas'); cv.className = 'frost-window';
  cv.style.cssText = `position:fixed;inset:0;width:100vw;height:100vh;pointer-events:none;z-index:${o.z};display:none`;
  document.body.appendChild(cv);
  const cx = cv.getContext('2d'); let W = 0, H = 0, DPR = 1;
  function resize(){ DPR = Math.min(o.dprMax, devicePixelRatio || 1); W = innerWidth; H = innerHeight; cv.width = Math.round(W * DPR); cv.height = Math.round(H * DPR); cx.setTransform(DPR, 0, 0, DPR, 0, 0); }
  addEventListener('resize', resize); resize();

  /* crystals: seeded dendrites growing inward from points along every pane edge; each segment has a birth 0..1 */
  let seed = 1; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  function crystals(r){
    const out = [], reach = 0.13 * Math.min(r.width, r.height), step = Math.max(26, Math.min(r.width, r.height) / 9);
    const edges = [[r.left, r.top, r.right, r.top, Math.PI / 2], [r.left, r.bottom, r.right, r.bottom, -Math.PI / 2], [r.left, r.top, r.left, r.bottom, 0], [r.right, r.top, r.right, r.bottom, Math.PI]];
    for (const [x0, y0, x1, y1, inward] of edges){
      const len = Math.hypot(x1 - x0, y1 - y0), n = Math.max(2, Math.round(len / step));
      for (let i = 0; i <= n; i++){
        const f = (i + (rnd() - 0.5) * 0.6) / n, sx = x0 + (x1 - x0) * clamp(f), sy = y0 + (y1 - y0) * clamp(f);
        grow(out, sx, sy, inward + (rnd() - 0.5) * 0.7, reach * (0.45 + rnd() * 0.75), 0, 0, 2); } }
    return out;
  }
  function grow(out, x, y, a, len, b0, depth, maxD){                 // a stem in 5 pieces, side branches at +-60 deg
    const n = 5, seg = len / n;
    for (let i = 0; i < n; i++){
      const a2 = a + (rnd() - 0.5) * 0.25, x2 = x + Math.cos(a2) * seg, y2 = y + Math.sin(a2) * seg, b = b0 + (1 - b0) * (i + 1) / n * (depth ? 1 : 0.85);
      out.push({ x1: x, y1: y, x2, y2, b: Math.min(1, b), w: Math.max(0.6, (2.2 - depth * 0.7) * (1 - i / (n + 1))) });
      if (depth < maxD && i > 0 && i < n - 1 && rnd() < 0.7){
        const s = rnd() < 0.5 ? 1 : -1; grow(out, x2, y2, a2 + s * Math.PI / 3, seg * (n - i) * 0.45, b, depth + 1, maxD); }
      x = x2; y = y2; }
  }

  const S = { on: false, t0: 0, hold: 2.5, p: null, pulseAt: -1, end: null, endKind: 'melt', cr: [], panes: [], shards: [], raf: 0 };
  function start(holdS = 2.5){
    seed = 1130 + Math.floor(Math.random() * 1000);
    S.panes = (o.panes() || []).filter(r => r && r.width > 4 && r.height > 4);
    S.cr = S.panes.map(crystals); S.on = true; S.t0 = o.now(); S.hold = Math.max(0.3, +holdS || 2.5); S.p = null; S.pulseAt = -1; S.end = null; S.shards = [];
    cv.style.display = 'block'; if (!S.raf) S.raf = requestAnimationFrame(frame);
  }
  function end(kind = 'melt'){
    if (!S.on || S.end != null) return;
    S.end = o.now(); S.endKind = kind;
    if (kind !== 'melt'){                                                // shatter: shards fly out from the crystal tips
      const col = kind === 'gold' ? GOLD : SILVER;
      for (const list of S.cr) for (let i = 0; i < list.length; i += 9){ const s = list[i], a = Math.atan2(s.y2 - s.y1, s.x2 - s.x1), v = 260 + rnd() * 380;
        S.shards.push({ x: s.x2, y: s.y2, vx: Math.cos(a) * v * (rnd() - 0.2), vy: Math.sin(a) * v * (rnd() - 0.2) - 120, r: 3 + rnd() * 5, rot: rnd() * 6, life: T.shardMin + rnd() * (T.shardMax - T.shardMin), col }); } }
  }
  const pulse = () => { S.pulseAt = o.now(); };
  const progress = p => { S.p = clamp(+p || 0); };

  function ringPlace(pl, faces){                                        // centred on his side, never on his face
    const R = Math.min(86, 0.15 * Math.min(pl.width, pl.height)), cxp = pl.left + pl.width / 2;
    const cands = [0.72, 0.5, 0.3, 0.86].map(f => ({ x: cxp, y: pl.top + pl.height * f }));
    const free = c => faces.every(f => f.w ? (c.x + R < f.x - 8 || c.x - R > f.x + f.w + 8 || c.y + R + 34 < f.y - 8 || c.y - R > f.y + f.h + 8) : Math.hypot(c.x - f.x, c.y - f.y) > f.r + R + 34);
    return { ...(cands.find(free) || cands[0]), R };
  }

  let last = 0;
  function frame(){
    S.raf = 0; if (!S.on) return;
    const t = o.now(), dt = Math.min(0.05, t - (last || t)); last = t;
    const el = t - S.t0, grow = easeOutCubic(clamp(el / T.grow));
    const p = S.p != null ? S.p : clamp(el / S.hold);                   // the hold's own progress (the music clock if given)
    const e = S.end != null ? clamp((t - S.end) / T.end) : 0, fade = 1 - easeInQuad(e);
    const pu = S.pulseAt > 0 ? clamp(1 - (t - S.pulseAt) / T.pulse) : 0;
    cx.clearRect(0, 0, W, H);
    const faces = (o.clear() || []).filter(Boolean);
    if (fade > 0.001){
      S.panes.forEach((r, k) => {
        /* 1. the ice-blue vignette: elliptical, clear in the middle, frosted at the edges (never a fill) */
        const mx = r.left + r.width / 2, my = r.top + r.height / 2;
        cx.save(); cx.beginPath(); cx.rect(r.left, r.top, r.width, r.height); cx.clip();
        cx.translate(mx, my); cx.scale(r.width / 2, r.height / 2);
        const g = cx.createRadialGradient(0, 0, 0.58, 0, 0, 1.42), a = (0.42 + 0.1 * p + 0.12 * pu) * grow * fade;
        g.addColorStop(0, `rgba(${TINT},0)`); g.addColorStop(0.45, `rgba(${TINT},${(a * 0.6).toFixed(3)})`); g.addColorStop(1, `rgba(${ICE},${a.toFixed(3)})`);
        cx.fillStyle = g; cx.fillRect(-1, -1, 2, 2); cx.restore();
        /* 2. crystals creep in: 35 % at the cut (impact), the rest over the hold; light, additive */
        const reach = (0.35 * grow + 0.65 * easeOutCubic(p)), out = S.end != null ? 1 + 0.25 * easeOutExpo(e) : 1;
        cx.save(); cx.beginPath(); cx.rect(r.left, r.top, r.width, r.height); cx.clip(); cx.globalCompositeOperation = 'lighter'; cx.lineCap = 'round';
        for (const pass of [[3.2, 0.16], [1, 0.75]]){
          cx.strokeStyle = `rgba(${S.end != null && S.endKind === 'gold' ? GOLD : WHITE},${(pass[1] * fade * (0.8 + 0.4 * pu)).toFixed(3)})`;
          for (const s of S.cr[k]){ if (s.b > reach) continue;
            cx.lineWidth = s.w * pass[0]; cx.beginPath();
            cx.moveTo(mx + (s.x1 - mx) * out, my + (s.y1 - my) * out); cx.lineTo(mx + (s.x2 - mx) * out, my + (s.y2 - my) * out); cx.stroke(); } }
        cx.restore();
        /* 3. the frosted rim of the pane (the screen is glass, and it is cold) */
        cx.strokeStyle = `rgba(${WHITE},${(0.55 * grow * fade + 0.3 * pu).toFixed(3)})`; cx.lineWidth = 3; cx.strokeRect(r.left + 1.5, r.top + 1.5, r.width - 3, r.height - 3);
      });
      /* 4. the hold-timer ring + FROZEN on his side: the ring empties as the hold runs (no digits: stars, not numbers) */
      const pl = o.playerPane();
      if (pl){ const { x, y, R } = ringPlace(pl, faces), sc = (S.end != null ? 1 + 0.5 * easeOutExpo(e) : 1.25 - 0.25 * grow) * (1 + 0.06 * pu);
        const col = S.end != null ? (S.endKind === 'gold' ? GOLD : S.endKind === 'silver' ? SILVER : ICE) : WHITE;
        cx.save(); cx.translate(x, y); cx.scale(sc, sc); cx.globalAlpha = grow * fade;
        cx.lineWidth = Math.max(5, R * 0.14); cx.strokeStyle = `rgba(${ICE},.28)`; cx.beginPath(); cx.arc(0, 0, R, 0, Math.PI * 2); cx.stroke();
        cx.shadowColor = `rgba(${col},.9)`; cx.shadowBlur = 18 + 16 * pu; cx.strokeStyle = `rgba(${col},.95)`;
        cx.beginPath(); cx.arc(0, 0, R, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * (S.end != null ? 1 : 1 - p), false); cx.stroke();
        cx.shadowBlur = 14; cx.fillStyle = `rgba(${col},.97)`; cx.textAlign = 'center'; cx.textBaseline = 'middle';
        cx.font = `800 ${Math.round(R * 0.42)}px 'Baloo 2', Nunito, system-ui`; cx.lineWidth = 4; cx.strokeStyle = 'rgba(10,30,60,.55)';
        const word = S.end != null ? (S.endKind === 'gold' ? '⭐' : S.endKind === 'silver' ? '✨' : '') : 'FROZEN';
        if (word){ cx.strokeText(word, 0, 0); cx.fillText(word, 0, 0); }
        cx.restore(); }
    }
    /* 5. shards (shatter): additive specks with gravity, 300-450 ms */
    if (S.shards.length){ cx.save(); cx.globalCompositeOperation = 'lighter';
      for (const s of S.shards){ s.t = (s.t || 0) + dt; s.vy += 900 * dt; s.x += s.vx * dt; s.y += s.vy * dt; s.rot += 8 * dt; const a = 1 - easeInQuad(clamp(s.t / s.life));
        if (a <= 0) continue; cx.save(); cx.translate(s.x, s.y); cx.rotate(s.rot); cx.fillStyle = `rgba(${s.col},${a.toFixed(3)})`;
        cx.beginPath(); cx.moveTo(0, -s.r); cx.lineTo(s.r * 0.6, s.r * 0.5); cx.lineTo(-s.r * 0.6, s.r * 0.5); cx.closePath(); cx.fill(); cx.restore(); }
      cx.restore(); S.shards = S.shards.filter(s => s.t < s.life); }
    /* 6. the faces: cut out LAST, so nothing of the frost can ever sit on her face or his */
    if (faces.length){ cx.save(); cx.globalCompositeOperation = 'destination-out';
      for (const f of faces){
        if (f.w){ cx.fillStyle = '#000'; cx.beginPath(); (cx.roundRect ? cx.roundRect(f.x - 14, f.y - 14, f.w + 28, f.h + 28, 22) : cx.rect(f.x - 14, f.y - 14, f.w + 28, f.h + 28)); cx.fill(); }
        else { const g = cx.createRadialGradient(f.x, f.y, f.r * 0.85, f.x, f.y, f.r * 1.25); g.addColorStop(0, 'rgba(0,0,0,1)'); g.addColorStop(1, 'rgba(0,0,0,0)');
          cx.fillStyle = g; cx.beginPath(); cx.arc(f.x, f.y, f.r * 1.25, 0, Math.PI * 2); cx.fill(); } }
      cx.restore(); }
    if (S.end != null && e >= 1 && !S.shards.length){ S.on = false; cx.clearRect(0, 0, W, H); cv.style.display = 'none'; return; }
    S.raf = requestAnimationFrame(frame);
  }
  return { start, end, pulse, progress, active: () => S.on, canvas: cv,
    destroy(){ S.on = false; cancelAnimationFrame(S.raf); removeEventListener('resize', resize); cv.remove(); } };
}
