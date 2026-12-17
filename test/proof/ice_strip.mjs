/* test/proof/ice_strip.mjs — the freeze ICE effect (shared/nova-lights.js) drawn on real pictures + their real MoveNet keypoints,
   at any framing, as a strip of frames: 0.2 s (frost climbing), 0.7 s (the "frozen" pulse), 2.4 s (fully deep). 2026-11-30.
     node test/proof/ice_strip.mjs OUT.png LIGHTS.js  img1.png:clip1.json:t1  img2.png:clip2.json:t2 ...
   LIGHTS.js = the nova-lights.js to draw with (the shipped one, or an older copy for a before/after).
   Each picture is shown like the player's pane (640 x 640, object-fit cover, not mirrored: the keypoints are the picture's own). */
import { readFileSync, writeFileSync } from 'node:fs';
import { launch } from '../lib/browser.mjs';
const [out, lightsPath, ...cases] = process.argv.slice(2);
const lightsSrc = readFileSync(lightsPath, 'utf8');
const browser = await launch(); const page = await browser.newPage({ viewport: { width: 640 * 3, height: 640 * cases.length } });
await page.setContent(`<html><body style="margin:0;background:#000"></body></html>`);
const data = cases.map(c => { const [img, clip, t] = c.split(':'); const rec = JSON.parse(readFileSync(clip, 'utf8'));
  const f = rec.frames[Math.min(rec.frames.length - 1, Math.round(+t * rec.fps))];
  return { img: 'data:image/png;base64,' + readFileSync(img).toString('base64'), w: rec.w, h: rec.h, f }; });
await page.evaluate(async ({ lightsSrc, data }) => {
  const mod = await import(URL.createObjectURL(new Blob([lightsSrc], { type: 'text/javascript' })));
  window.L = [];
  data.forEach((d, r) => { for (let c = 0; c < 3; c++){
    const box = document.createElement('div'); box.style.cssText = `position:absolute;left:${c * 640}px;top:${r * 640}px;width:640px;height:640px;overflow:hidden`;
    const im = document.createElement('img'); im.src = d.img; im.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;object-fit:cover';
    const cv = document.createElement('canvas'); cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%';
    box.append(im, cv); document.body.append(box);
    const k = {}; for (const [n, p] of Object.entries(d.f)) if (Array.isArray(p)) k[n] = { x: p[0], y: p[1], vis: p[2] };
    const lights = mod.createLights(cv, { video: { videoWidth: d.w, videoHeight: d.h }, fit: 'cover', mirror: false });
    window.L.push({ lights, k, c }); } });
}, { lightsSrc, data });
// feed the same keypoints at 30 Hz (with the gate the games use: < 0.30 = absent), freeze at t=0, deepen over 2.5 s, pulse at 0.6 s
const gate = k => Object.fromEntries(Object.entries(k).filter(([, p]) => p.vis >= 0.3));
await page.evaluate((gateSrc) => { const gate = eval(gateSrc); const t0 = performance.now();
  window.L.forEach(x => x.lights.ice(true, { deep: 0 }));
  setInterval(() => { const s = (performance.now() - t0) / 1000;
    window.L.forEach(x => { x.lights.feed(gate(x.k)); const p = Math.min(1, s / 2.5); x.lights.iceDeep(p * p); if (s >= 0.6 && !x.pulsed){ x.pulsed = 1; x.lights.icePulse(); } }); }, 33);
  window.t0 = t0; }, gate.toString());
// three moments: every column animates the same; screenshot column c at its moment
const shots = [0.2, 0.65, 2.4];
for (let c = 0; c < 3; c++){
  await page.waitForFunction(s => (performance.now() - window.t0) / 1000 >= s, shots[c]);
  const buf = await page.screenshot({ clip: { x: c * 640, y: 0, width: 640, height: 640 * cases.length } });
  writeFileSync(out.replace(/\.png$/, `_${c}.png`), buf);
}
await browser.close();
console.log('wrote', out.replace(/\.png$/, '_{0,1,2}.png'));
