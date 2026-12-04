# Kling dance conversion — report (2026-12-04)

**Result:** full 2:30 conversion done, 6 of 6 pieces. The woman is now Nova and the two girls are two Pixar-style little girls. It keeps the same moves, the same timing and the original music, under one purple studio light.
**File:** `media/kling-dance/nova_and_girls_dance_full.mp4`: 1920x1080, H.264, 29.97 fps, 150.65 s, AAC 192k, -16.1 LUFS, 43 MB (CRF 26). The CRF 20 master was 103 MB, which is over the 90 MB limit, so the CRF 26 file is the one committed.
**Cost:** **$26.43 fal** out of the $30 cap. No re-rolls. No RunPod.

## Source (measured)
`APT-Dance-Follow-Along` mp4: 150.67 s, 1920x1080, 59.94 fps, AAC 44.1 kHz. It has 3 dancers: a woman in the centre and two girls on the left and right. The camera is static and wide. The light colour cycles (red, blue, green, orange, cyan). The video opens with a 0.45 s fade from grey (measured: YAVG 200 → 151 over frames 0–26).
The source and the real kids' frames are **not** committed and were not published anywhere. Only the motion-reference pieces were uploaded to fal's CDN for the calls.

## Method
1. **Characters** (fal `nano-banana/edit`, 3 calls, $0.117). `characters/char_nova.png` comes from `fullbody_kling_seed.jpg` + `nova-alive.png`. `char_girl_left.png` (afro puffs with yellow ties, yellow star tee, orange joggers) and `char_girl_right.png` (auburn double braids, green eyes, freckles, lime long-sleeve top, navy track pants with white stripes) were made in Nova's style from Nova's still. Both girls are wholesome and do not resemble the real kids.
2. **Master at 29.97 fps** (`fps=30000/1001`), cut at the beat-aligned plan **0.45 · 27.9 · 51.3 · 74.2 · 97.6 · 126.5 · 150.67 s**. Piece 1 starts at 0.45 s to skip the grey fade-in.
3. **First frame per piece**: a nano-banana edit of that piece's real first frame, with each dancer replaced in place by their character and the whole studio lit **purple**. The first try used `nano-banana/edit` (6 × $0.039). It did **not** keep positions or scale: the characters were bunched together and the rooms differed. Those frames were rejected. The used frames come from **`nano-banana-pro/edit`** at 2K, 16:9 ($0.15 each). It kept every dancer's position, scale and pose almost exactly. Frame 3 was made a second time because the first version had a wood floor (+$0.15). Files: `first-frames/start_N.jpg`.
4. **Kling** `fal-ai/kling-video/v3/pro/motion-control` with `character_orientation: "video"`, `keep_original_sound: false` and the prompt in `segments.json`. It ran 6 calls, one after another. Output is 1920x1088 at 30 fps with **the same number of frames as the reference** (pieces 3 and 6 came back 1 frame short; the last frame is held). Billing used the `x-fal-billable-units` header: 27 + 23 + 23 + 23 + 29 + 24 = **149 s × $0.168 = $25.03**.
5. **Assembly** (`kd_assemble.py`):
   - crop to 1080 and retime each piece frame-for-frame onto the 29.97 fps grid, so every piece starts exactly at its source time;
   - colour-match with one RGB gain per piece toward the mean of all pieces (clamped ±10 %);
   - concat;
   - add a 0.45 s fade-from-grey pre-roll, as in the original;
   - lay the **original audio** from 0 s, normalise it with loudnorm and a -1.2 dB trim (measured -16.1 LUFS, peak -2.3 dBFS).
   Sync was spot-checked against the source at 13.3, 60.2, 112.7 and 145.0 s: the poses match.

## Cost table
| Item | Calls | USD |
|---|---|---|
| Character stills (nano-banana) | 3 | 0.117 |
| First frames, try 1 (nano-banana, rejected) | 6 | 0.234 |
| First frames (nano-banana-pro 2K), incl. the frame 3 redo | 7 | 1.050 |
| Kling v3 Pro motion-control, pieces 1–6 (149 billed s) | 6 | 25.032 |
| **Total** | 22 | **26.433** |

## Checks (evidence: `check_joins.jpg`, `check_framesheet_every3s.jpg`)
- There are exactly 3 characters in every frame-sheet frame (one every 3 s). Identities stay the same across all pieces (Nova's pink hair, cap and hoodie; each girl's colours). The light stays purple throughout.
- All three characters follow their own dancer's moves in every piece, including the turn-around and back-view moves in pieces 4 and 5.

## Issues and known flaws
- **Joins**: each piece starts from its own generated first frame, so at the 5 joins there is a small **pose and position snap**. Characters shift a few pixels and their pose changes slightly. These read like edit cuts on the beat. No crossfade was used, because it would blur three dancers into each other. **[CLI-FILL]**: I left the joins as hard cuts.
- **Pieces 1 and 5 came out pinker** than the bluish-purple of pieces 2, 3, 4 and 6 (mean blue: 167 and 181, against 200–217). The ±10 % gain only partly evens this out, so the tint shift is visible at the 27.9 s and 97.6 s / 126.5 s joins. Each piece's colour is steady within the piece.
- **Piece 5 (97.6–126.5 s)**: in some moments the right girl moves less than her source dancer. Around 8 s into the piece there is a brief dark patch on Nova's leg. It is not broken enough to re-roll, and a re-roll (29 s = $4.87) would have gone over the $30 cap ($3.57 was left).
- Disk: the root disk was full (34 MB to 500 MB free while this ran). Because of that, delivery used a shallow clone of `beta` in /dev/shm instead of a worktree, so no git objects landed on the root disk.

## Music rights
**"APT." is a commercial song** (ROSÉ & Bruno Mars). This file is fine as a private demo only. Any public, marketing or client use needs other music (licensed or royalty-free) dubbed over it. The moves are timed to 149 BPM, so pick a track at a similar tempo.

## Resume / re-roll
Everything is in `/home/claude/kd-state/`:
- `segments.json`: every paid call's request id, result URL and cost;
- `kdfal.py`, `kd_kling.py N`, `kd_assemble.py`;
- the pieces, the stills and the first frames.
A re-roll of one piece costs about its length × $0.168.
