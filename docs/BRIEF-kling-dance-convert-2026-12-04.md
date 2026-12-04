# BRIEF — Convert Refael's 2:30 dance video into a Nova + 3 little girls Kling Motion video (2026-12-04)

One bounded task for one agent. Repo: `dsbeauty01-web/dance-project` (Nova). Read `CLAUDE.md` + `CONTEXT.md` first. Work lands on branch **`beta`** only. Every value cited (this brief, fal docs, or measured) or marked `QUESTION:`. Show Refael the pilot before the full spend; HOLD for his yes.

## 1. What Refael wants
- Input: **his own mp4, ~2:30, one woman dancing with 3 kids** (he supplies it; look in this chat's attachments / uploads first, else ask him once for the file).
- Output: the **same dance, same music, same moves and timing**, but:
  - the woman → **Nova** (our character: Pixar-style 3D girl, pink wavy hair, black backwards cap, purple hoodie with spider logo, black tee, gold hoops + chain);
  - the 3 kids → **3 cute little girls** in the **same Pixar 3D style as Nova**, each clearly different (hair colour/style + outfit colour), age-appropriate, wholesome dance clothes.
- Made with **Kling Motion Control on fal.ai** (motion transfer from his video onto our characters). Full length 2:30, 9:16 or the source's aspect, with the original audio.

## 2. Hard facts (fal docs, checked 2026-12-04)
Endpoint (best): `fal-ai/kling-video/v3/pro/motion-control` (also `v3/standard/...`, `v2.6/pro/...`).
- Inputs: `image_url` (characters + background; each character > 5% of the frame, unoccluded), `video_url` (motion reference; full body or upper body + head visible), `character_orientation` `"video"` | `"image"`, `keep_original_sound` (default true), `prompt`, `elements` (ONE face element, only with orientation `"video"`, referenced as `@Element1`).
- **Max reference length: 30 s with `"video"` orientation, 10 s with `"image"`.** Use `"video"` (complex full-body dance).
- **Price: $0.168 per second (v3 Pro).** 150 s ≈ **$25.2** per full pass. Check v3 Standard's price on its llms.txt page; if much cheaper, use it for the pilot only.
- **Multi-character from one reference: NOT documented.** This is the #1 risk → the pilot must prove Kling moves all 4 characters from one image + one 4-dancer video. Alternative to pilot in parallel: `fal-ai/kling-video/o1/video-to-video/reference` (edits the source video using reference images; check its length limit and multi-reference support on its llms.txt).
Sources: https://fal.ai/models/fal-ai/kling-video/v3/pro/motion-control/llms.txt · https://fal.ai/kling-motion-control · https://fal.ai/models/fal-ai/kling-video/o1/video-to-video/reference

## 3. Nova assets (use these, don't redraw her)
- Branch `beta`: `docs/nova-ditto/fullbody/fullbody_kling_seed.jpg` (full-body Nova, the Kling seed used before) + its log `docs/nova-ditto/fullbody/logs/kling_seed_fullbody.json`, `docs/nova-ditto/kling_seed_face.jpg`.
- Repo root: `nova-alive.png` (832x1104, face/hoodie reference), `nova-face.png`.
- Pull a file: `git show origin/beta:<path> > file`. Upload to fal storage (fal client `upload_file`) to get URLs.
- Keys: fal key in the session env (`FAL_KEY`; on Refael's cloud box: `set -a; . ~/.maya/host.env; set +a`). Never print or commit keys.

## 4. Steps
1. **Analyse the source (free).** ffprobe (length, fps, aspect, audio). Scene-cut detection (ffmpeg `select='gt(scene,0.3)'`). Contact sheet every 2 s. Count dancers per scene, note overlaps/occlusion, camera moves, framing (full body?). Beat grid from the audio (librosa) so cuts land on beats.
2. **Split into ≤ 30 s segments** (6 × ~25 s for 2:30), cutting at scene cuts or on a beat, never mid-move. Keep the original audio separately for the final mux.
3. **Character sheet (fal nano-banana, ~$0.04 each, ≤ 8 images).**
   - Nova: from the seed above, full body, dance-ready (sneakers), same look.
   - 3 girls: generate in Nova's exact style, using Nova's image as the style reference. Prompt idea: "Pixar-style 3D little girl, about 6, [distinct hair: two puffs / long braids / short bob], [distinct outfit colour], sneakers, full body, standing, plain background, same render style as reference". Wholesome, fully dressed, kid-appropriate. No resemblance to the real kids in the video.
   - Save the 4 approved character images; get Refael's thumbs-up on the sheet (one image) before step 5.
4. **First frame per segment.** For each segment take its first frame and use nano-banana edit with the 4 character refs to **replace each real dancer in place** (same position, size, pose, background, lighting) → `seg_N_start.png`. Crop refs to only the characters in that shot (lesson: otherwise every character appears in every frame). This keeps the layout so Kling's motion maps person-to-person.
5. **Pilot (≤ $3, HOLD after).** One 5–8 s piece of the most crowded segment, two ways: (A) v3 Pro motion-control, image = `seg_start.png`, video = that piece, orientation `"video"`, prompt "Nova and three little girls dancing together, Pixar 3D style, same moves as the video", `@Element1` = Nova's face if useful; (B) o1 video-to-video reference with the 4 character images. Judge: do **all 4** move with their own dancer's moves? identities stable? kids' faces/hands not deformed? timing on the beat? Make a side-by-side (source | A | B) and send it to Refael. **Stop until he says go.**
6. **Full run (after his yes).** Run every segment with the winning method. Re-roll a bad segment at most once. Track spend per call.
7. **Assemble.** Concat segments (same fps/size; re-encode once), colour-match neighbours, short crossfade only where a cut isn't on a scene change, mux the **original audio** (keep timing; `-c:v copy -map 0:v -map 1:a`), -16 LUFS, 1080x1920 (or source aspect) H.264.
8. **Check before showing:** watch every segment boundary; frame sheet every 3 s; identities consistent across segments (Nova's hair/cap/hoodie, each girl's colours); no extra/missing dancer; no deformed hands/faces. Fix or re-roll before sending.

## 5. Fallbacks (only if the pilot fails)
- Kling moves only one character: (a) try the o1 video-to-video route; (b) per-dancer passes: track each dancer (crop box per frame), run motion-control per crop with that character, composite back over a generated background. Much harder (overlaps, occlusion): estimate the cost and ask Refael first.
- Dancers too small in frame (< 5% each): crop the source to a tighter 9:16 that keeps all 4 before converting.

## 6. Budget (QUESTION for Refael: confirm the cap)
Pilot ≤ $3 · full pass ≈ $25.2 (150 s × $0.168) · re-rolls ≤ $6 · stills ≤ $0.40 → **suggested cap $35**. Stop at the cap; report what's left undone.

## 7. Deliverables (branch `beta`, named-file adds)
- `media/kling-dance/nova_and_girls_dance_full.mp4` (final) + `..._pilot_compare.mp4`.
- `media/kling-dance/characters/` (Nova + 3 girls stills), `media/kling-dance/segments.json` (cut times, call ids, cost, re-rolls).
- `docs/KLING-DANCE-REPORT-2026-12-04.md`: method, cost table, what worked/failed, `[CLI-FILL]` for any gap you filled.
- Bakes are treasure: never delete outputs; register finished clips per the Bake Factory registry rules (`CONTEXT.md`).
- Evidence per repo rule: frame sheets + the final mp4 to Refael + 3 beeps. Report in 3 lines: result · cost · what he must do.

## 8. Rules
- Real kids in the source video: keep the source private (not committed, not uploaded anywhere public, delete fal uploads' public links after use if possible). The output must not resemble them.
- Never touch Maya pods/files. No GPU pods needed (fal only).
- One bounded task, then HOLD for the founder.
