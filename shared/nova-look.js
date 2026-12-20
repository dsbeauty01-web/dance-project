/* nova-look.js — makes 3D Nova look at the person in front of the screen.

   Why she looked down (measured 2026-12-20, headless, Nova's MetaPerson rig):
   1. TalkingHead's eye contact turns the head pose into eye shapes with a fixed formula tuned for Ready Player Me heads
      (eyesLookDown = -(2*headPitch - 0.5)), so on Nova's rig it always added ~0.33 of "look down".
   2. Every mood carries a baseline eyesLookDown 0.1, and the idle glances pick eyesRotateX up to +0.6 (= down).
   3. The camera sat ~7 cm below her eyes, and the idle body sway turned her head up to 0.3 rad away.
   Fix, all in the page (the model file is unchanged): subtract the bias from "look down", make glances small and
   mostly level, keep eye contact most of the time, halve the head sway, and put the camera at her eye height. */

const LOOK_DOWN_BIAS = 0.3;   // measured: 0.33 of look-down at rest; 0.3 leaves her eyes level on the camera

export function fixLook(head){
  try{
    // 1) eye shapes: remove the constant downward bias, keep real downward glances
    const d = head.mtAvatar?.eyesLookDown;
    if (d){ d.limit = x => Math.max(0, x - LOOK_DOWN_BIAS); d.needsUpdate = true; }

    // 2) eye contact most of the time (library defaults: idle 0.2, speaking 0.5)
    head.opt.avatarIdleEyeContact = 0.65;
    head.opt.avatarSpeakingEyeContact = 0.9;

    // 3) smaller, mostly level glances (library: left/right +-0.6, up/down -0.2..+0.6)
    const shrink = (vs) => {
      if (!vs) return;
      for (const k of ["eyesRotateY", "eyesRotateX"]){
        const a = vs[k]; if (!Array.isArray(a)) continue;
        for (let i = 0; i < a.length; i++){
          if (Array.isArray(a[i])) a[i] = k === "eyesRotateY" ? [-0.3, 0.3] : [-0.12, 0.12];
        }
      }
    };
    const t = head.animTemplateEyes;
    if (!head.__lookFixed) for (const part of [t?.idle, t?.speaking]) for (const alt of (part?.alt || [])) shrink(alt.vs);

    // 4) half the idle head turn, so her face stays toward the viewer
    if (!head.__lookFixed) for (const mood of Object.values(head.animMoods || {})){
      for (const a of (mood.anims || [])){
        if (a?.name !== "head") continue;
        for (const s of [a.idle, a.speaking]){
          const r = s?.vs?.bodyRotateY; if (!Array.isArray(r)) continue;
          for (let i = 0; i < r.length; i++) if (Array.isArray(r[i])) r[i] = r[i].map((v, j) => j < 2 ? v * 0.5 : v);   // [min, max, ...] -> half the range
        }
      }
    }

    head.__lookFixed = true;

    // 5) camera at her eye height (the framing target stays a little lower, so she keeps the same place on screen)
    const toEyes = () => {
      if (!head.objectLeftEye || !head.camera) return;
      const a = head.camera.position.clone(), b = a.clone();
      head.objectLeftEye.getWorldPosition(a); head.objectRightEye.getWorldPosition(b);
      const y = (a.y + b.y) / 2;
      if (head.cameraEnd) head.cameraEnd.y = y;
      if (head.cameraStart) head.cameraStart.y = y;
      head.camera.position.y = y;
    };
    if (!head.__lookWrapped){
      const sv = head.setView.bind(head);
      head.setView = (v, o) => { sv(v, o); toEyes(); };
      head.__lookWrapped = true;
    }
    head.setView(head.viewName);
  }catch(e){ console.warn("fixLook", e); }
}
