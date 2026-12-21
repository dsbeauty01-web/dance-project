# 3D Nova on SCRIPT16 v4 (branch freeze3d-s16, from main e896a52)

The locked commercial intro (SCRIPT16 v4, PR #77 + #78) with ONE swap: Nova's face is a 3D character drawn in the player's browser
(three.js + TalkingHead, `3d/nova.glb`) and her brain is the ElevenLabs agent "Nova 3D test" instead of the pod. No pod, no LiveKit.

- `3d/freeze4.html`, `3d/energy7.html` = main `beta/freeze4.html`, `beta/energy7.html` with `<base href="../beta/">`, the bridge import
  swapped to `shared/nova-bridge-3d.js`, `shared/kid-input-3d.js`, flags from `3d/flags-3d.js`. Changes beyond the swap, all marked "3D NOVA":
  the game switch keeps `.html` (static hosts), the backup-clip fallback (live-steady) is off (her picture is local - a 2D clip would be a
  model change), and two test-only knobs `?revealfps=` / `?revealstop=` for a software-GL test browser.
- `shared/nova-bridge-3d.js`: the main bridge's exports on this voice. LEAD protocol: page lines go through ONE queue and are sent only
  when she is quiet (a message during her line would cut her off); `nova:lead-played` when her voice of that line ended; her answers to
  the child are the agent's live turns under the step goal. Mic capture on the AUDIO thread (AudioWorklet): with a main-thread
  ScriptProcessor the child's "I'm Rafi" arrived ~70 s late and broken while she drew in 3D - she never heard him and kept asking.
- `shared/nova-brain-s16.js`: generated from main `pod/rt_lk.py` (LEAD_CORE minus its shoulder intro, LEAD_STEP_S16, S16_GEN).

Open: `3d/freeze4.html?script=16&lang=en`. Robot scenarios (tools/pod/s16_robot.py) 1, 3, 4, 5 passed in a headless phone-size browser,
scenario 1 fully spoken through the microphone with an 11 s silence first.

## Test characters (?char=)
- `?char=vgirl` — `3d/vgirl.glb`: pixiv Inc.'s free sample VRoid girl "three-vrm-girl" (from pixiv/three-vrm v0.6.11 examples).
  Her VRM licence (VRoid Hub licence v1): everyone may use her, corporate commercial use allowed, modification and
  redistribution allowed, no credit needed. Converted with refael-ai-flow tools/n3d/vrm2th.py; hair recolored to Nova pink, purple top.
- `?char=shino` — `3d/shino.glb`: VRoid sample Sendagaya Shino, CC0 (OpenGameArt "VRoid Studio CC0 models").
- Default (no `char`) stays Nova (`3d/nova.glb`).

## ellie.glb — Ellie (Sprite Fright), Blender Studio, CC-BY 4.0
- Source: https://studio.blender.org/characters/ellie/v1/ (the character .blend, Blender 3.6), licence CC-BY 4.0: commercial use and changes allowed, credit required.
- Credit shown on screen when `?char=ellie`: "Ellie by Blender Studio (CC-BY 4.0)".
- Changes: her face rig's mouth poses (Aa, Ee, Eh, Oo, Uu, squeeze, smile) and eye/brow poses baked to the 15 Oculus visemes + ARKit shapes (eyeLook*, blinks, smiles, jaw) in Blender 3.6; body re-rigged to a Mixamo-named skeleton; hair Nova pink, jacket purple; flat colours instead of the film shaders. Build: refael-ai-flow `tools/n3d/ellie_bake.py` then `tools/n3d/nova_rig_fix.py` and gltf-transform sparse + prune.
