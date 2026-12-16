# Lips speed test: can our GPU engines draw Nova's lips fast enough? (2026-12-16)

**Short answer:** yes, but only with **SoulX-FlashHead Lite using 0.64 s chunks**. The delay is about **0.83 s**, which is inside your new
"up to 0.8 s is OK" budget once we use the normal lip-sync allowance (see below). Nothing gets under 0.4 s with a clean face.
Ditto draws the best lips, but it can never get below about **1.15 s**, so it fails the 0.8 s budget in every setting.

- **D** = the time from when her voice arrives to when the lip picture for that voice is ready. Her voice playback is delayed by D.
  The brain and turn-taking never wait for it.
- **Budget (Refael, today):** D up to 400 ms is great, up to 800 ms is OK, above 800 ms fails.
- **Allowance:** the sync rule (ITU-R BT.1359, see skill `realtime-lipsync-no-delay` §2) lets the lips run up to about 60 ms ahead
  of the sound. So we delay her voice by D minus 60 ms. For SoulX 0.64 s that is about **770 ms**.
- **Test setup:** one RTX 4090 (RunPod Secure, 32 CPU cores). Her real voice `media/light/her_voice_intro.wav` (marin, 15.4 s), with
  1 s of silence before and 2 s after. Every clip is the engine's own output at full size, with her voice added using `-c:v copy`
  (TRUE-LOOK law).
- **How lips were measured:** `tools/qa/lip_proof.py`, the measure-don't-eyeball method from the take-8 skill.
  - **corr**: how closely the mouth opening follows the voice. Higher is better.
  - **silent**: how much the lips move while she is quiet. Under 1.2 is good.
  - **open/pucker**: open-mouth or puckered frames in silence.
  - **sharp**: how sharp the face is.

## SoulX-FlashHead Lite (face close-up, 512 x 512)

D = chunk length + render time (p95). A chunk uses only voice that has already arrived (no look-ahead).

| chunk | D (p95) | D at line start | real-time factor | corr | silent | open / pucker | sharp | verdict |
|---|---|---|---|---|---|---|---|---|
| 0.96 s (today) | 1194 ms | 1249 ms | 0.24 | 0.26 | 0.99 | 60 / 13 | 18.6, steady for 67 s | FAIL (too slow) |
| **0.64 s** | **829 ms** | 871 ms | 0.30 | 0.20 | 1.03 | 58 / 12 | 17.7, **no drift over 67 s** (16.6 -> 15.9) | **OK** (about 770 ms played) |
| 0.64 s + FP8 ("lossy accel") | 845 ms | 883 ms | 0.32 | - | - | - | same | no gain |
| 0.48 s | - | - | - | - | - | - | - | not possible: the model's video coder works in 8-frame steps, so a chunk must be 8, 16 or 24 frames |
| 0.32 s | 471 ms | 499 ms | 0.47 | 0.15 | 1.14 | 82 / 21 | **face melts**: 17 -> 12 after 4 s, ghost face by about 15 s | FAIL (picture breaks) |
| 0.32 s, 2 s voice window | 467 ms | 496 ms | 0.46 | 0.25 | 1.37 | 53 / 30 | melts faster (-> 8.0) | FAIL |
| 0.32 s, 1 memory frame | 422 ms | 438 ms | 0.32 | 0.19 | 1.21 | 21 / 7 | face gone by about 8 s (face found only 58 %) | FAIL |
| 0.16 s | - | - | - | - | - | - | - | not possible (smallest step is 8 frames = 0.32 s) |

Picture proof: `docs/lips-speed/end_compare.png` shows the frame at 17.5 s for each chunk size (0.32 s ones are melted).
`docs/lips-speed/end66_compare.png` shows 0.96 s and 0.64 s after 66 s of talking (both still clean).

Lip-follow numbers for SoulX are low **even today** (0.26 at 0.96 s). 0.64 s is close to today. 0.32 s is clearly worse.
The mouth starts within about 0.16 s of her first word in every SoulX clip.

## Ditto (take-8 recipe, her near-still square talk body, 1080 x 1080, face about 220 px)

D = (PRIME + chunk) x 40 ms + server response. "late" means the server had no new frame ready, so it repeated the last one
(the lips freeze for a moment).

| PRIME | chunk | D (p95) | late chunks | corr | silent | open / pucker | verdict |
|---|---|---|---|---|---|---|---|
| 35 | 1.0 s (old default) | 2699 ms | 0 | 0.64 | 0.58 | 0 / 0 | FAIL (slow) |
| 26 | 1.0 s | 2513 ms | 0 | 0.63 | 0.53 | 0 / 0 | FAIL (slow) |
| 20 | 1.0 s | 2368 ms | 0 | 0.62 | 0.51 | 0 / 0 | FAIL (slow) |
| 15 | 1.0 s | 2565 ms | 9 | 0.45 | 0.87 | 14 / 4 | FAIL |
| 10 | 1.0 s | 2364 ms | 10 | 0.42 | 1.25 | 44 / 9 | FAIL |
| 5 | 1.0 s | 2165 ms | 9 | 0.26 | 1.48 | 55 / 19 | FAIL (lips broken, about 0.44 s late) |
| 35 | 0.48 s | 1929 ms | 0 | 0.60 | 0.48 | 0 / 0 | FAIL (slow) |
| 26 | 0.48 s | 1752 ms | 0 | 0.57 | 0.60 | 0 / 0 | FAIL (slow) |
| 20 | 0.48 s | 1743 ms | 8 | 0.56 | 0.77 | 0 / 0 | FAIL (slow) |
| 15 | 0.48 s | 1606 ms | 24 | 0.49 | 1.13 | 16 / 6 | FAIL |
| 10 / 5 | 0.48 s | - | - | - | - | - | server cannot start (no frames ever ready) |
| 26 | 0.4 s (today's live) | 1475 ms | 0 | 0.62 | 0.63 | 0 / 0 | FAIL (slow), lips good |
| **26** | **0.2 s** | **1257 ms** | **0** | **0.61** | **0.68** | **0 / 0** | best Ditto: good lips, still FAIL on time |
| 20 | 0.2 s | 1149 ms | 1 | 0.57 | 0.66 | 0 / 0 | FAIL (time), lips OK |
| 15 / 10 / 5 | 0.2 s | - | - | - | - | - | server cannot start |

- **Why Ditto cannot go faster:** its motion model makes frames 10 at a time and needs about 15 to 20 frames (0.6 to 0.8 s) of her
  voice ahead of the frame it draws. That is Ditto's own design (`stream_pipeline_online.py`, `valid_clip_len` 10 frames), not
  our GPU. Below PRIME 20 the frames are not ready in time: the lips freeze, then fall out of sync, and below 15 the server will
  not start.
- **Ditto is fast on this machine:** one 0.2 to 0.4 s chunk takes 15 to 35 ms (real-time factor about 0.08). The old note "1.1 to
  1.2 s per 1 s of voice" does not happen on a 32-core 4090 host.
- **The "duplicates" bar fails on every Ditto clip (16 to 31 %).** This comes from her near-still body loop, not from the lips.

Proof clips (full resolution, her voice muxed `-c:v copy`):
- `docs/lips-speed/ditto_p26_c10.mp4`: today's live setting
- `docs/lips-speed/ditto_p26_c5.mp4`: best Ditto
- `docs/lips-speed/ditto_p5_c25.mp4`: PRIME too small, broken lips
- `docs/lips-speed/soulx_f33_m2_a8.mp4`: SoulX 0.96 s
- `docs/lips-speed/soulx_f25_m2_a8.mp4`: SoulX 0.64 s
- `docs/lips-speed/soulx_f17_m2_a8.mp4`: SoulX 0.32 s, melting

Every other clip and the 67 s runs are in `/home/claude/work/lips-speed/` (soulx/, ditto/). All numbers are in `docs/lips-speed/data/`.

## ONE recommendation

**Use SoulX-FlashHead Lite with 0.64 s chunks (`frame_num` 25, 2 motion latents, 8 s voice window) for Nova's live lips.**
Delay her voice playback by about **770 ms** (D 829 ms minus the 60 ms allowance). This is the only setting that meets the 800 ms
budget with a clean face:
- the 4090 is only 30 % busy (real-time factor 0.30)
- no drift over 67 s
- lips and sharpness are about the same as today's 0.96 s

It cuts about 0.37 s from today's SoulX delay and about 0.65 s from today's Ditto live (1475 ms).

Not done in this test (next task): Nova's face server still uses Maya's renderer, which is fixed at 0.96 s (`CHUNK=24` in
`tools/pod/nova_face.py`). The change needs a Nova-owned copy of the renderer with `frame_num` 25 (16 frames). No Maya file can be edited.

## QUESTIONS for the founder
1. **Is 829 ms OK, played as about 770 ms of voice delay?** This is 29 ms over your 800 ms line before the lip-ahead allowance. At
   the very start of a line it is 871 ms.
2. **The voice-first rule holds:** only her voice playback waits D. The brain, turn-taking and script never wait for the lips.
   But at the start of every line her first sound now comes about 0.8 s later than voice-only. Please confirm that this extra
   delay on each reply is acceptable (CLOCK LAW: measure the reply time with lips on).
3. **The SoulX setup on Nova's volume could not run its own face-crop.** It logs `'SymbolDatabase' object has no attribute
   'GetPrototype'` (protobuf too new for mediapipe; see the soulx-flashhead-pro skill, step 6), and SoulX then uses the photo as it
   is. The live face server uses the same setup, so these numbers match live, but the face may be framed better once this is fixed.
4. **SoulX lip-follow is weak for every chunk size, today's included (0.26).** Ditto's is 0.62. If lips matter more than the
   0.4 s of extra delay, the only Ditto option is about 1.15 to 1.26 s (PRIME 20 or 26, 0.2 s chunks).

## Cost and pods
- Three pods, one at a time: Secure RTX 4090 on Nova's volume, $0.89/h each.
  - Pod 1, `yifxum2lm567o1`: SoulX grid. 14.2 min.
  - Pod 2, `sz9d65c5neck1c`: Ditto grid. 13.7 min.
  - Pod 3, `n340txz14xzohc`: 67 s SoulX drift and FP8 test. 7.6 min.
  - Each was terminated by its ID and confirmed gone (absent on 2 reads 10 s apart). The pod list now shows **0 pods**.
- **Spent: $0.48.** Balance was $2.74 before and $2.26 after. The launcher's estimate was $0.52. The spending cap was $3.
- **Pod 1's Ditto rows are not used.** `ditto_up.sh` reported "already ready" and kept the first server, so every row was really
  PRIME 26 / 0.4 s. The pod script was fixed (stop the server before each setting, check which PRIME it reports) and Ditto was rerun on pod 2.
- [CLI-FILL] The take timeout per chunk was set to 0.875 x the chunk length. No document gives a value for chunks other than 0.4 s
  (where it is 0.35 s, the same ratio).
- Bench code: `tools/pod/lips_speed/`
  - `lips_speed_go.py`: launcher with balance gate, spend cap and confirmed terminate
  - `lips_speed_pod.sh`: the pod script
  - `lips_speed_soulx.py` and `lips_speed_ditto.py`: the two benches
