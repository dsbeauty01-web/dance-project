// shared/face-closeup.js — Nova's CLOSE-UP: her live talking face, head and shoulders, IN her room (2026-12-03, intro C).
//
// Used by beta/freeze4.html under the page flag `introface` (default off) for the intro and the ending talk. The picture
// is the live SoulX face stream handed over by shared/nova-bridge.js; this module only SHOWS it (no lips, no detection, no
// lights are made here) and owns the camera move between the close-up and the game's corner tile (shared/face-pip.js).
//
// Why it looks like this (Refael's brief 2026-12-03 after the A/B: the first cut was "a window over a blurred room and
// reads like a video call"):
//   · NO window. No frame, no gold outline, no rounded box, no drop shadow: those are UI, and UI is what read as a video
//     call (game-vfx-juice: "light must behave like light, never like UI").
//   · A real close-up framing. Her head and shoulders stand on the BOTTOM edge of her half, as a camera that moved in
//     would cut her; the picture is as wide as her half allows (lexi-ux-patterns Pattern 1: introduction / emotional
//     moments = closeup mode, "only avatar + kid, both BIG").
//   · Her real room behind her. The wall of her own room clip (the same clip the game plays), at close-up scale and in
//     soft focus, fills her half - not the blurred copy of her whole body that the margins of the game use.
//   · One light. The SoulX picture has its own pale-pink wall behind her head. Its edge colours are read from the live
//     picture and laid on the room wall as a soft glow that is strongest where the picture ends, and the picture's
//     left / right / top edges are feathered - so there is no visible edge and no colour step, and never any black.
//   · THE STEP BACK / STEP IN = one move on one curve: her face travels to the corner tile's own place and size while the
//     close-up wall dissolves into the whole room (her body is standing there), the feather hardens into the tile's
//     corners. cubic-bezier(.45,0,.25,1), 650 ms (game-vfx-juice: "nothing moves linearly"; the brief: "eased 0.5-0.7 s").
//
// Numbers — [CLI-FILL], no spec gives a close-up; each is measured or derived, QUESTION for the founder's eye:
//   side      min(100 % of her half's width, 86 % of its height): the 14 % above her cap is wall (and the top bar, 48 px).
//   feather   left/right 7 % of the picture; top 2.4 % (her cap starts 2.5 % under the picture's top edge, measured on
//             the published 512x512 picture - a wider top feather would dissolve the cap).
//   room      the part of her room clip that is wall only: x 70-100 %, y 15-52 % of the 1076x1924 frame (measured on
//             freezegame/idle_sway.mp4 frame 0: back wall, right of her, above the skirting; one wall lamp at its edge).
//   focus     blur 9 px on the wall (a close-up lens: the wall is out of focus; the game's margins use 28 px).
//   glow      her picture's own edge colours (left edge -> right edge, upper 40 %), a soft copy of the picture's box 16 %
//             larger, blurred by 8 % of its side.
//   lean      1.03 while the child talks (the body's is 1.045; a big face needs less to read as leaning in).
//
// API
//   const C = mountFaceCloseup(pane, { before, room, log })
//   C.root / C.face / C.video         the close-up layer, the picture box (id novaFaceBig), its <video>
//   C.stepOut(tileEl, { ms })  → Promise   close-up → the tile's place (the caller shows the tile when it resolves)
//   C.stepIn(tileEl, { ms })   → Promise   the tile's place → close-up (the caller hides the tile first)
//   C.reset()                         back to the resting close-up (no move running)
//   C.state → { roomDrawn, glow }

const STYLE = `
.nova-close{position:absolute;inset:0;z-index:4;overflow:hidden;pointer-events:none;visibility:hidden;container-type:size;--nc-l:rgb(220,176,180);--nc-r:rgb(230,190,190)}
#novaPane[data-stage=wide] .nova-close,.nova-close.step{visibility:visible}
#novaPane[data-live-wide="0"] .nova-close{visibility:hidden}
.nova-close .nc-room{position:absolute;left:-5%;top:-5%;width:110%;height:110%;filter:blur(9px);opacity:0}
.nova-close .nc-room.drawn{opacity:1}
.nova-close .nc-glow{position:absolute;left:50%;bottom:0;width:min(100cqw,86cqh);aspect-ratio:1/1;translate:-50% 0;transform-origin:50% 100%;scale:1.16;
  background:linear-gradient(to right,var(--nc-l),var(--nc-r));filter:blur(calc(min(100cqw,86cqh) * .08))}
.nova-close .nc-face{position:absolute;left:50%;bottom:0;width:min(100cqw,86cqh);aspect-ratio:1/1;translate:-50% 0;transform-origin:0 0;
  overflow:hidden;--nc-fx:7%;--nc-ft:2.4%;
  -webkit-mask-image:linear-gradient(to right,transparent 0,#000 var(--nc-fx),#000 calc(100% - var(--nc-fx)),transparent 100%),linear-gradient(to bottom,transparent 0,#000 var(--nc-ft));
  -webkit-mask-composite:source-in;
  mask-image:linear-gradient(to right,transparent 0,#000 var(--nc-fx),#000 calc(100% - var(--nc-fx)),transparent 100%),linear-gradient(to bottom,transparent 0,#000 var(--nc-ft));
  mask-composite:intersect;
  transition:scale .3s ease-out,filter .3s ease-out}
.nova-close .nc-face video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
#novaPane.listening[data-stage=wide] .nova-close .nc-face{scale:1.03;filter:brightness(1.05) saturate(1.05)}
#novaPane.arrive .nova-close .nc-face{animation:f4arrive 1300ms ease-out}
`;
const EASE = 'cubic-bezier(.45,0,.25,1)';
export const CLOSEUP = { ms: 650, room: { x0: 0.70, x1: 1.0, y0: 0.15, y1: 0.52 } };

export function mountFaceCloseup(pane, { before = null, room = null, log = () => {} } = {}) {
  if (!document.getElementById('nova-close-css')) {
    const st = document.createElement('style'); st.id = 'nova-close-css'; st.textContent = STYLE; document.head.appendChild(st);
    // the feather is animated in the step (a registered property can be eased; unregistered it would snap at the end)
    try { for (const [name, v] of [['--nc-fx', '7%'], ['--nc-ft', '2.4%']]) window.CSS.registerProperty({ name, syntax: '<percentage>', inherits: false, initialValue: v }); } catch (_) {}
  }
  const root = document.createElement('div'); root.className = 'nova-close';
  root.innerHTML = '<canvas class="nc-room"></canvas><div class="nc-glow"></div><div class="nc-face" id="novaFaceBig"><video playsinline muted autoplay></video></div>';
  pane.insertBefore(root, before);
  const roomC = root.querySelector('.nc-room'), glow = root.querySelector('.nc-glow'), face = root.querySelector('.nc-face'), video = face.querySelector('video');
  const S = { roomDrawn: false, glow: '', anims: [] };

  // her room's wall, once (a still: nothing moves in an out-of-focus wall, and a playing blurred video costs pictures a
  // second). The wall is copied from the room clip the first time it has a picture - the page mounts this before the game,
  // while the clip is her calm idle - and every later size change redraws from that copy (a dance clip's arm can reach the wall).
  let wall = null;
  function drawRoom() {
    if (S.roomDrawn) return;
    const W = pane.clientWidth, H = pane.clientHeight; if (!W || !H) return;
    if (!wall) {
      if (!room || room.readyState < 2 || !room.videoWidth) return;
      const r = CLOSEUP.room, c = document.createElement('canvas'); c.width = Math.round((r.x1 - r.x0) * room.videoWidth); c.height = Math.round((r.y1 - r.y0) * room.videoHeight);
      try { c.getContext('2d').drawImage(room, r.x0 * room.videoWidth, r.y0 * room.videoHeight, c.width, c.height, 0, 0, c.width, c.height); }
      catch (e) { log('closeup', 'room wall not copied: ' + String(e).slice(0, 80)); return; }
      wall = c;
    }
    const k = Math.max(W / wall.width, H / wall.height), cw = W / k, ch = H / k;   // cover: the wall fills her half, no bars
    roomC.width = Math.round(W / 2); roomC.height = Math.round(H / 2);        // half size: it is shown out of focus
    roomC.getContext('2d').drawImage(wall, (wall.width - cw) / 2, (wall.height - ch) / 2, cw, ch, 0, 0, roomC.width, roomC.height);
    S.roomDrawn = true; roomC.classList.add('drawn'); log('closeup', 'room wall drawn ' + roomC.width + 'x' + roomC.height);
  }
  // the light on the wall = the colour at the top corners of her own live picture (so wall and picture can never drift apart)
  const probe = document.createElement('canvas'); probe.width = probe.height = 16; const pg = probe.getContext('2d', { willReadFrequently: true });
  function readGlow() {
    if (!video.videoWidth) return;
    try { pg.drawImage(video, 0, 0, 16, 16);
      const side = x => { let r = 0, g = 0, b = 0, n = 0; for (let y = 0; y < 7; y++) { const d = pg.getImageData(x, y, 1, 1).data; r += d[0]; g += d[1]; b += d[2]; n++; }
        return r + g + b < 60 * n ? null : `rgb(${Math.round(r / n)},${Math.round(g / n)},${Math.round(b / n)})`; };   // null: a black first frame is not her wall
      const l = side(0), r = side(15); if (!l || !r) return;
      if (l + r !== S.glow) { if (!S.glow) log('closeup', 'wall light ' + l + ' ' + r); S.glow = l + r; root.style.setProperty('--nc-l', l); root.style.setProperty('--nc-r', r); }
    } catch (_) {}
  }
  const tick = setInterval(() => { drawRoom(); readGlow(); }, 500);
  addEventListener('resize', () => { S.roomDrawn = false; drawRoom(); });

  // the transform that lays the picture box exactly over the tile (both measured where they are laid out, lean excluded)
  function toTile(tile) {
    const t = tile.getBoundingClientRect(), p = pane.getBoundingClientRect(), w = face.offsetWidth || 1;
    const x0 = p.left + face.offsetLeft - w / 2, y0 = p.top + face.offsetTop;   // translate:-50% is not in offsetLeft
    const k = t.width / w;
    return { t: `translate(${(t.left - x0).toFixed(1)}px,${(t.top - y0).toFixed(1)}px) scale(${k.toFixed(4)})`, radius: (parseFloat(getComputedStyle(tile).borderRadius) || 18) / k };
  }
  const REST = { transform: 'none', borderRadius: '0px', '--nc-fx': '7%', '--nc-ft': '2.4%' };
  function cancel() { S.anims.forEach(a => { try { a.cancel(); } catch (_) {} }); S.anims = []; }
  function run(el, frames, ms) { const a = el.animate(frames, { duration: ms, easing: EASE, fill: 'forwards' }); S.anims.push(a); return a.finished.catch(() => {}); }
  async function step(tile, out, ms) {
    cancel(); drawRoom();
    const k = toTile(tile), AT = { transform: k.t, borderRadius: k.radius.toFixed(1) + 'px', '--nc-fx': '0%', '--nc-ft': '0%' };
    root.classList.add('step');
    const p = [run(face, out ? [REST, AT] : [AT, REST], ms),
               run(roomC, out ? [{ opacity: 1 }, { opacity: 0 }] : [{ opacity: 0 }, { opacity: 1 }], ms),
               run(glow, out ? [{ opacity: 1 }, { opacity: 0 }] : [{ opacity: 0 }, { opacity: 1 }], ms)];
    const mine = S.anims.slice();
    await Promise.all(p);
    return mine.every(a => a.playState === 'finished');                        // false = another step took over
  }
  return {
    root, face, video,
    stepOut(tile, { ms = CLOSEUP.ms } = {}) { return step(tile, true, ms); },
    stepIn(tile, { ms = CLOSEUP.ms } = {}) { return step(tile, false, ms); },
    reset() { cancel(); root.classList.remove('step'); },
    destroy() { clearInterval(tick); cancel(); root.remove(); },
    get state() { return { roomDrawn: S.roomDrawn, glow: S.glow }; },
  };
}
