# BAKE — Kling dance (Nova + 2 girls) → live-lips body · 2026-12-05

**Result: NOT BAKED. Stopped at the free CPU pre-flight, before any pod.**
The clip fails the repo's lip gate on 12 checks. Per the brief ("if the face is too small or the clip can't be handled, do not improvise — stop and report"), no pod was started.

- **Cost:** $0.00 RunPod (cap $1.50). **Pods created:** none. **Pod id:** none. Pods of other sessions (`nova-check-1205`, `lab-flashtalk-*`) were not touched.
- **Source:** `media/kling-dance/nova_and_girls_dance_full.mp4` (1920x1080, 29.97 fps, 4515 frames, 150.65 s).
- **Bakes:** nothing deleted, nothing registered, no `.BROKEN` created.

## What was run (Bake Factory order, CPU steps first — `tools/pod/ditto_body_prep.py` docstring: "Run it before you ever rent a pod")
1. **Nova head track** (MediaPipe FaceLandmarker, 500x320 crop that follows her nose, every frame; girls excluded by x-range). Needed because the full 1920x1080 frame finds **0** faces (same as the 2026-10-31 full-body finding in `tools/pod/ditto_fullbody.py`).
2. **`ditto_body_prep.py --crop 608:1080:675:0`** (full-height 9:16 on Nova, girls outside the box) → `prebake_gate.py` (plain, as the tool calls it).
3. **`prebake_gate.py --track`** (Ditto-like tracker) on the same crop. Summary + checks: `docs/kling-dance-bake/gate_nova_dance_2026-12-05.json`.
4. Not run: `clip_scan.py` / MuseTalk `genavatar` / `bake_verify.sh` (pod-only). Pointless after step 3: the motion fails are properties of the clip, and the LAW says lips never go on a fast body.

## Measured numbers
Nova head track (source pixels, 4515 frames):
| measure | value | needed |
|---|---|---|
| face height (forehead→chin) p5/p50/p95 | 86 / 95 / 106 px of 1080 | Ditto band 200–470 px in a 1920-high frame → needs ≥2.1x upscale of real pixels |
| face found | 93.7 % · longest gap 1.03 s | ≥99 % · ≤120 ms |
| mouth gap / face p50 / p95 | 0.061 / 0.111 | p95 ≤0.025 (REJECT >0.040) — she grins/sings open-mouthed all through |
| head move per frame p95 / max | 20.6 % / 68 % of face | p95 ≤2.5 % (REJECT >4.0) |
| head rotation per frame p95 | 8.8° | ≤1.5° (REJECT >3.0) |
| yaw / pitch / roll p5–p95 | −11…7° / −16…20° / −16…21° (extremes ±70°) | pitch ≤12°, roll ≤8° range |

Gate verdicts on the Nova crop (1080x1920 @ 25 fps, 3768 frames):
| run | verdict | key numbers |
|---|---|---|
| plain (as `ditto_body_prep.py` calls it) | **REJECT** | face found 4.8 %, no-face run 29.7 s, mouth_p95 0.109, disp_p95 10.1 %, rot_v_p95 12.4° |
| `--track` | **REJECT** (12 REJECT, 3 SOFTEN) | face found 92.5 %, face_px p50 167, mouth_p95 0.113, disp_p95 29.8 %, rot_v_p95 7.3°, smo_res_p95 9.2°, pitch range 36°, roll range 37° |

"Bake only the talking segments" — there are none. Windows where her head is at least SOFTEN-calm (disp <4 %, rot <3°): longest **2.7 s** (0.07–2.74 s and 4.70–7.44 s, the intro), 26 % of frames in total. Calm **and** closed-mouth: longest **0.93 s**. The Factory's PARTS verdict needs 3 windows ≥6 s; BAKEABLE needs one ≥15 s.

"Crop on Nova" — does not save it. A crop only fixes face size (and even then from ~95 real pixels, soft); the fails that matter are mouth open + head speed, which no crop changes.

## Why, in one line
This is a dance body: open-mouth grin and fast head the whole 2:30. The CONTEXT phase-machine LAW already covers it: GAME = her live voice **in the air** over the dancing body; the lips engine gets no audio on fast bodies.

## What would work
1. **Use it as-is as a GAME body (no bake needed):** Nova's live voice in the air over the dance, exactly like `nova_idlegroove_v2`. Zero cost.
2. **For live lips beside the dancing girls:** generate short calm talk clips of Nova in the same purple studio (closed-mouth smile, gentle sway, static camera, ≥15 s, girls idle or out of frame), framed so her face is ≥200 px in a 1080x1920 frame (head-and-chest, not full figure). Gate them with `ditto_body_prep.py` (free) first, then bake on a pod. Switch talk body ↔ dance body at phase edges.
3. Or reuse the existing gated talk bodies (`nova_idle2`, `docs/nova-ditto/nova_body_closed.mp4`, gate SOFTEN) for INTRO/BETWEEN/ENDING and play this clip only in GAME.

## Notes for the Factory
- `[CLI-FILL]` `tools/pod/clip_scan.py` takes `face_recognition.face_landmarks(...)[0]` — on a 3-character clip that can be a girl's face, not Nova's. Any future multi-character clip must be cropped to Nova before `clip_scan` / `genavatar`.
- `ditto_body_prep.py` without `--track` finds Nova on only 4.8 % of frames here (small face in a tall frame); `--track` finds 92.5 %.
- The 1080x1920 crop is a scratch candidate only (not committed, not a bake).
