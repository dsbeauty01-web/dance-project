/* test/proof/frost_strip.mjs — THE FROZEN SCREEN (shared/frost-window.js) on the game's two panes, as a 5-frame strip:
   before the cut · cut + 0.2 s · mid-hold · hold-end (+0.1 s, the shatter) · after (+0.5 s). 2026-11-30.
     node test/proof/frost_strip.mjs OUT.png HER.png HERFACE.png HIS.png CLIP.json T [gold|silver|melt]
   HER.png = a still of her freeze clip (her pane, object-fit contain) · HERFACE.png = the PiP tile picture · HIS.png + CLIP.json
   at T = his camera picture and its real keypoints (not mirrored, like test/proof/ice_strip.mjs). The page's own modules are
   used (shared/nova-lights.js: the E2 ice rim; shared/frost-window.js), served from the repo.
   It also proves the camera picture is untouched: the pixels of his picture read back through a canvas (what the detector
   gets from the <video>) hash the same before the cut and mid-hold; and it reports the frost layer's draw cost per frame. */
import { readFileSync, writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { launch, serve } from '../lib/browser.mjs';
const [out, herP, faceP, hisP, clipP, tS, kind = 'gold'] = process.argv.slice(2);
const b64 = p => 'data:image/png;base64,' + readFileSync(p).toString('base64');
const rec = JSON.parse(readFileSync(clipP, 'utf8')); const f = rec.frames[Math.min(rec.frames.length - 1, Math.round(+tS * rec.fps))];
const k = {}; for (const [n, p] of Object.entries(f)) if (Array.isArray(p) && p[2] >= 0.3) k[n] = { x: p[0], y: p[1], vis: p[2] };
const { srv, url } = await serve();
const browser = await launch(); const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
await page.goto(url + '/beta/play.css');
await page.evaluate(({ her, face, his }) => { document.open(); document.write(`<!doctype html><html><head><style>
  body{margin:0;background:#000;overflow:hidden;font-family:Nunito,system-ui}
  #stage{position:fixed;inset:0;display:flex}
  #novaPane{position:relative;flex:0 0 50%;background:#1b1030;overflow:hidden}
  #novaPane .amb{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;transform:scaleX(2.2);filter:blur(28px)}
  #novaPane .body{position:absolute;inset:0;width:100%;height:100%;object-fit:contain}
  .pip{position:absolute;left:12px;top:56px;width:min(24%,30vh);aspect-ratio:1;border-radius:18px;overflow:hidden;border:3px solid rgba(255,255,255,.7)}
  .pip img{width:100%;height:100%;object-fit:cover}
  #camPane{position:relative;flex:0 0 50%;overflow:hidden}
  #cam{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
  #fx{position:absolute;inset:0;width:100%;height:100%}
  #cap{position:fixed;left:50%;bottom:4vh;transform:translateX(-50%);z-index:45;font:800 30px Nunito,system-ui;color:#ffb35e;background:rgba(20,12,40,.75);padding:8px 18px;border-radius:14px}
  </style></head><body><div id="stage"><div id="novaPane"><img class="amb" src="${her}"><img class="body" src="${her}"><div class="pip"><img src="${face}"></div></div>
  <div id="camPane"><img id="cam" src="${his}"><canvas id="fx"></canvas></div></div><div id="cap">FREEZE like a star!</div></body></html>`); document.close(); },
  { her: b64(herP), face: b64(faceP), his: b64(hisP) });
await page.waitForFunction(() => [...document.images].every(i => i.complete && i.naturalWidth));
await page.evaluate(async ({ url, k, w, h }) => {
  const L = await import(url + '/shared/nova-lights.js'), F = await import(url + '/shared/frost-window.js');
  const $ = id => document.getElementById(id), pip = document.querySelector('.pip');
  const lights = L.createLights($('fx'), { video: { videoWidth: w, videoHeight: h }, fit: 'cover', mirror: false });
  const frost = F.createFrostWindow({ z: 41, panes: () => [$('novaPane'), $('camPane')].map(e => e.getBoundingClientRect()), playerPane: () => $('camPane').getBoundingClientRect(),
    clear: () => { const z = [], r = pip.getBoundingClientRect(); z.push({ x: r.left, y: r.top, w: r.width, h: r.height });
      const hd = lights.head(); if (hd){ const c = $('fx').getBoundingClientRect(); z.push({ x: c.left + hd.x, y: c.top + hd.y, r: Math.max(70, hd.r * 1.35) }); } return z; } });
  setInterval(() => lights.feed(k), 33);
  /* the detector's view: his picture read back through a canvas (createSource reads the <video> element the same way) */
  window.camHash = () => { const c = document.createElement('canvas'), im = $('cam'); c.width = im.naturalWidth; c.height = im.naturalHeight; const g = c.getContext('2d'); g.drawImage(im, 0, 0);
    const d = g.getImageData(0, 0, c.width, c.height).data; let hsh = 2166136261; for (let i = 0; i < d.length; i += 7) hsh = Math.imul(hsh ^ d[i], 16777619) >>> 0; return hsh.toString(16); };
  /* the frost layer's own cost: time spent in its rAF callback (wrap requestAnimationFrame for callbacks from frost-window) */
  window.cost = []; const raf0 = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = cb => raf0(t => { const s = performance.now(); cb(t); if (cb.name === 'frame' && window.inHold) window.cost.push(performance.now() - s); });
  window.go = (holdS, kind) => { const t0 = performance.now() / 1000; window.t0 = t0; window.inHold = true;
    lights.ice(true, { deep: 0 }); frost.start(holdS);
    const iv = setInterval(() => { const s = performance.now() / 1000 - t0, p = Math.min(1, s / holdS); lights.iceDeep(p * p); frost.progress(p);
      if (s >= 0.6 && !window.pulsed){ window.pulsed = 1; lights.icePulse(); frost.pulse(); }
      if (s >= holdS){ clearInterval(iv); frost.end(kind); lights.ice(false); window.inHold = false; } }, 16); };
}, { url, k, w: rec.w, h: rec.h });
await page.waitForTimeout(600);
const H = 2.5, shots = [['before', null], ['cut+0.2', 0.2], ['mid-hold', H / 2], ['hold-end+0.1', H + 0.1], ['after+0.5', H + 0.5]];
const files = [], hash0 = await page.evaluate(() => window.camHash());
files.push(out.replace(/\.png$/, '_0.png')); writeFileSync(files[0], await page.screenshot());
await page.evaluate(([h, k]) => window.go(h, k), [H, kind]);
let hashMid = null;
for (let i = 1; i < shots.length; i++){
  await page.waitForFunction(s => performance.now() / 1000 - window.t0 >= s, shots[i][1]);
  const fn = out.replace(/\.png$/, `_${i}.png`); writeFileSync(fn, await page.screenshot()); files.push(fn);
  if (i === 2) hashMid = await page.evaluate(() => window.camHash());
}
const cost = await page.evaluate(() => { const c = window.cost.slice().sort((a, b) => a - b); return { n: c.length, median: c[c.length >> 1], p95: c[Math.floor(c.length * 0.95)], max: c[c.length - 1] }; });
await browser.close(); srv.close();
execFileSync('python3', ['-c', `
import sys
from PIL import Image, ImageDraw
fs = sys.argv[2:]; lab = ${JSON.stringify(shots.map(s => s[0]))}
ims = [Image.open(f).convert('RGB').resize((640, 360)) for f in fs]
st = Image.new('RGB', (640, 380 * len(ims)), (0, 0, 0))
for i, im in enumerate(ims):
    st.paste(im, (0, i * 380 + 20)); ImageDraw.Draw(st).text((8, i * 380 + 4), lab[i], fill=(255, 255, 255))
st.save(sys.argv[1])`, out, ...files]);
console.log(JSON.stringify({ strip: out, frames: files, camera_hash_before: hash0, camera_hash_mid_hold: hashMid, camera_untouched: hash0 === hashMid, frost_draw_ms: cost }));
