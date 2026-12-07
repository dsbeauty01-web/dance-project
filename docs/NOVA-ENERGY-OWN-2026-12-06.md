# Nova Energy Dance OWN - Refael's version (2026-12-06)

Brief (Refael, "go solo, surprise me"): a baked close-up intro with real lips that shows 1-2 moves the child copies (camera
checks, gold "got it"); a LIVE "Are you ready?" turn; the game with her small live face reacting; light scoring (the energy
meter is the score); a short, warm, true ending. Built ON Energy Dance 2 (`docs/NOVA-ENERGY-DANCE-2-2026-12-06.md`): body
check, song, lead-in count, layout, meter, combo, FIRE, stars and the result screen are unchanged.

## Files
| file | what |
|---|---|
| `beta/energy-own.html` | the page; the pod serves it at `/beta/energy-own` (`pod/rt_lk.py`). `?live=0` = offline test (no pod) |
| `audio/energy-own/*.mp3, *.wav, lines.json` | her 10 close-up lines, OpenAI gpt-4o-mini-tts **shimmer** + Energy Dance 2's excited style, word-checked (`tools/energy_own_voice.py`) |
| `media/energy-own/<key>.mp4`, `bake.json` | the close-up bakes (SoulX-FlashHead Lite on `tools/pod/assets/nova_face_ref.png`, 512x512, 25 fps) - made on the pod by `tools/pod/own_bake.py`, pulled and committed after a passing lip gate |
| `media/energy-own-room.jpg` | her studio wall (crop x 0-42 %, y 0-40 % of `media/energy2-poster.jpg`: the neon tubes, no dancer) behind the close-up |
| `tools/pod/own_bake.py` | the offline bake on the pod (before the face server takes the GPU) |
| `tools/pod/own_proof.py` | the pod's Chrome plays the whole page with her live brain + face, the test girl as camera, a recorded "Yes! I am ready!" into the mic |
| `tools/pod/nova_final_pod.sh`, `nova_go.py`, `nova_vast.py` | `NF_PROOF_PAGE=own`: deploy, bake, proof, pull, destroy |
| `pod/rt_lk.py` | lead mode also for `intro=page-energy`; lead step `READY` (prompt + the mic counts from that moment); route `/beta/energy-own` |
| `test/proof/energy_own.mjs` | headless Chrome run, no pod (`?live=0`) |

## Screens
1. START / camera / BODY CHECK - Energy Dance 2. The Play tap now asks ONE permission (camera + microphone) and starts her live side in the background.
2. CLOSE-UP (baked, real lips): her head and shoulders on the bottom edge of her own studio wall (blurred), no frame, edges feathered
   (Refael 2026-12-03 disliked the framed window). "Hiii! Ooh, this is OUR song! I'll show you two moves!"
3. SWING: "First, we swing! Swing your hands, like this!" -> a cut to her dancing in the song at 26.0-29.6 s (card SWING!) -> YOUR TURN:
   the child's camera big, 5 s ring, the music goes on; the energy2 detectors look for a swing -> GOT IT! (gold flash, chime, sparks)
   -> "Yes! You got it!" (no swing seen = "Woo! Okay, next one!" - claims nothing).
4. GO LOW: the same, song 32.6-36.0 s, turn from 36.0 s, "Whoa, so low! Yes!".
5. LIVE: "Okay... are you ready to dance?" (baked) -> her LIVE face (the same still, live SoulX) listens ("I'm listening..." chip, the
   child's words appear). Any clear words -> her own live answer (READY prompt: tiny reaction to their word + "let's dance!"). Nothing
   in 6 s (10 s if a voice started) -> her baked "I think you're ready! Let's dance!" and the game starts (never stalls).
6. DANCE: Energy Dance 2 + her live round face on the corner of her video; she says a short line on real events (a move, FIRE, a star,
   back in the picture, combo) - max 1 per 6 s, never while a move card is up, never over her own line. The child's mic is closed in the dance.
7. ENDING: her live close-up, one line of true facts ("Wooow! You hit FIRE 3 times! And 17 swings! Bye bye, see you next time!").
   No live voice -> Energy Dance 2's baked outro (logged).
8. RESULT - Energy Dance 2.

## Numbers ([CLI-FILL] = mine, QUESTION = needs a child / Refael)
- Turn 5 s (brief 4-5 s); GOT IT shown 0.7 s before her line. Detector warmed from the demo start (at the turn start it missed the
  test child's GO LOW at 36.2 s; warmed: caught at 37.8 s). [CLI-FILL]
- Demo windows from Nova's measured onsets (SWING 28.3, LOW 34.9 s, energy2 doc "Move cards"); the test girl's own detections
  (swing 29.8, low 36.2/38.0 s) fall inside the turns. [CLI-FILL]
- Ready wait 6 s (brief "~6 s"), 10 s once a voice started, her answer cap 9 s. [CLI-FILL]
- Tile lines: 6 s gap (brief), not while a card is up (2 beats before her move to 1.5 s after). The song has no measured chorus:
  2 s loudness is flat -17..-20 dB from 22 to 144 s - **QUESTION: which part is "the chorus"?**
- Close-up: face side min(64vw, 94vh) at x 36 %, feather 16 % sides / 12 % top, wall blur 12 px. [CLI-FILL, QUESTION for his eye]
- Bake input: 0.4 s silence before each line, 0.6 s after (closed mouth in and out). [CLI-FILL]

## Fixed on the way (Energy Dance 2 bug)
`beta/energy2.html` uses `CLOSE` in `comboBeat()` but never imports it: in close mode every beat threw a ReferenceError (combo dead).
Fixed in the new page (import added); `energy2.html` itself left as it is (not this task) - QUESTION: patch it too?

## Lip gate (skill ditto-lips, lipcheck --mode result on the bakes, canvas 1280x720)
SoulX on her close-up still (her face 248-252 px in the 512 picture, 330 px on screen: size gate OK). Verdict **FIX FIRST** on all 4
lines checked: lips follow the voice corr 0.50 (i_ready), 0.53 (i_swing), 0.66 (g_swing) but **0.33 on i_hello** (< 0.5); the mouth
stays a little open in short pauses (17-33 frames counted "open in silence"); the picture is soft (sharpness 9 - the 560 px still
itself) and 512 px (SoulX's own size). Ditto on a close-up crop was not possible (her body clips carry a ~150 px face; a crop adds
no pixels). So these are REAL lips from the same engine and still as her live face (Refael chose that face, intro C), the best
honest option - not gold. Mouth strips looked at: open on her words, closed at the start and the end of each line.

## Pod runs (RunPod balance was $2.31 -> Vast, docs/GPU-PROVIDERS.md)
| run | what | result | cost |
|---|---|---|---|
| RunPod lpq8zcyw77ys05 | started, then stopped (balance rule) | terminated, confirmed gone | ~$0.05 |
| Vast 64402169 | the pod's sparse checkout had no `audio/energy-own` -> nothing to bake | page refused with the red banner (no silent fallback); fixed the checkout | ~$0.35 |
| Vast 64405846 | bake (235 s, all 11 OK) + full proof | PASS, but her live face was a GREEN box: the page took the empty tile track and never asked the pod for her SoulX face | ~$0.27 |
| Vast 64408696 | bakes from the repo + full proof | **PASS**: GOT IT swing (29.8 s) and low (36.2 s), child "Yes, I am ready." -> her live answer 1.1 s after the transcript, 12 live tile lines, live ending "Wooow! You hit FIRE 3 times! And 17 swings! Bye bye, see you next time!", 3 stars | ~$0.27 |
Session log (Vast 64408696, `energy-own-20261206-135940-4uqm2u`): 207 lines, ended "pagehide after end", screens check > sClose >
sDance > sClose > sResult, audio_ok true, fps median 5.0 (WASM replay in the pod's Chrome), errors none.
Recording with sound: `~/Downloads/nova-energy-own-1206-pod-run.mp4` (mean -17.2 dB). Evidence: `/home/claude/work/energy-own/vast-6440*`.

## Weak / open
- Lip gate FIX FIRST (above); the live ending's lips move clearly at its start and weakly in its second half (mouth strip).
- Her live answer comes ~3.5 s after the child stops (the brain split "Yes! I am ready!" into two turns and held its answer).
- The child's 2 s pause between the intro lines and the demo cut; the close-up still shows a faint lighter square around her face.
- Not played by a real child or on a real laptop/phone yet; star / combo thresholds unchanged (QUESTION, Energy Dance 2).

## v2 - Refael's review (2026-12-06, "go solo"; plan approved by him before any change)
| # | fix | what changed (file) | evidence |
|---|---|---|---|
| 1 | READY prompt, no false promise | "Aww, I'll go easy!" -> "Aww, okay! Just wiggle with me!" (`pod/rt_lk.py` LEAD_STEP READY) | commit 622e3cd |
| 2 | fast yes | yes / yeah / yep / okay / ready (no no / not / don't / wait / later) in the child's words (kid-delta, else the full turn) -> her live answer dropped (`leadDrop`), her baked "Yesss! Let's dance!" (f_yes) on her tile as the music starts. Other words = her live answer as before. Logged `fast-yes` {wordsMs, lineMs, voiceMs} | offline 1884x922: voice 475 ms after the words |
| 3 | effort by seen time | `createScore({effortBy:'seen'})` = effortS / max(30 s [CLI-FILL, Refael OK], seen s). OWN only; Energy Dance 2 unchanged | `test/energy2_test.mjs` section 5: danced all 0.613 3*, left at 60 s 0.583 3*, 8 s then gone 0.165 2*; ED2 song-average left at 60 s 0.191 2*. No existing expectation changed (ED2's default path untouched) |
| 4 | light HUD | the dance shows her video, the child's camera, the meter, FIRE, her tile + a small move card. Stars only on the result; combo badge + COMBO word + move chips + move words gone (still logged) | contact sheets in `/home/claude/work/own2/` |
| 5 | tile talks less | TALK_GAP_S 18; only FIRE (also during a card - her FIREs come on her moves), the first move seen (retried 6 s for a quiet moment), back in the picture | |
| 6 | shorter intro, 1 move | hello -> SWING demo (27.5-29.6 s, her line over it) -> the child's turn -> "Yes! You got it!" cuts in the moment the camera sees it -> "Are you ready to dance?" -> the dance (3-2-1 from 19.1 s; no "I see you! Yay!", no "Get ready") ; GO LOW = a card in the dance. Logged `intro-time` | offline clean run 1884x922: 14.55 s body check -> DANCE! (16.3 s from Play) |
| 7 | faster voice | 8 new lines `f_*` (`tools/energy_own_voice.py`): shorter text, a "talk FAST" style, best of 3 takes, inner pauses cut to 0.12 s, then a pitch-kept speed-up <= x1.2 if under 3 syl/s | syl/s (lines.json's own measure): hello 2.99, swing 2.98, got 3.26, ready 3.85, start 2.85, go 2.84, turn 2.17, yes 2.09 (v1 1.54-3.27, most < 2.5). Turn / yes are long cheer words ("swiiing", "yesss"): under 3 |
| 8 | tile face >= 200 px | her face = 49 % of the SoulX picture -> the tile grows to >= 409 px while she talks; where it cannot (phones) = her idle face + her voice, no lip claim. Logged `tile-size`, `tile-talk` | 1884x922 185 -> 409 px (face 200); 1280x720 125 -> 409; 390x844 62 px, no lip claim |
| 9 | fps | `fps` every second of the dance; < 10 fps for 2 s -> GO LOW hold 0.3 s (`FPS_RELAX`), back at >= 12 fps for 5 s | offline headless: median 9-10 fps -> relaxed |
| 10 | energy2.html CLOSE import | added | commit eb049bf |
| B | sharper still, no square | `tools/pod/assets/nova_face_ref_1120.png`: Real-ESRGAN x4plus_anime_6B x4 -> 1120 px, 80/20 with the original, her pink backdrop replaced by her wall's lavender (MediaPipe selfie mask) = the "lighter square" (the pink backdrop + the page's pink glow, both gone). Page: room plate `media/energy-own/room2.jpg` (the old wall crop had a dancer's head in it) | lipcheck pre: face 527 px, PASS |
| B | bake | pads 0.15 s in and out (were 0.4 / 0.6), lines 1.1-2.7 s (no line long enough to split), `f_idle` separate (v1 bakes kept). RunPod 78yk5gsjsjy221, all 9 OK, 123 s | `media/energy-own/bake.json` |

Polish (Refael: "professional, commercial kids'-game level"): turn banner = a pill above the child's camera ("YOUR TURN! / SWING!"),
the listening chip beside her head, her face slightly grows while she talks, the card sits just above the child's camera, a
portrait layout for phones (her video on top, meter, camera; close-up centred). The sound check no longer raises a false red
banner on short or cut lines.

### v2 lip gate (skill ditto-lips, `lipcheck.py --mode result --canvas 1280x720`, maya-lt tools) - NOT GOLD
| | v1 (still 560 px, pads 0.4/0.6) | v2 (still 1120 px wall-matched, pads 0.15) |
|---|---|---|
| lips follow the voice (corr) | i_hello 0.33, i_swing 0.53*, g_swing 0.66*, i_ready 0.50* | f_hello 0.41, f_swing 0.67, f_turn 0.64, f_start 0.24; f_ready / f_yes / f_got / f_go too short for the tool (no corr / "no speech") |
| open frames in silence (gate: 0) | i_swing 33/82, g_swing 2/31, i_ready 21/52 | f_turn 0/23 (pass), f_yes 3/9, f_ready 11/11, f_hello 12/29, f_swing 12/30, f_start 26/26 - mostly the first 0.16 s (SoulX starts mouth-open) |
| core silence lip motion (<= 1.2) | i_hello 1.35 | f_turn 0.34, f_start 0.55, f_hello 1.04, f_swing 1.09 (ok); f_yes 1.29, f_ready 2.39 (FIX) |
| face sharpness @300 px (>= 80) | 9 (FIX) | 26-37 (WARN) |
| resolution | 512 (SoulX's own size) - FIX by the tool's rule (>= 720) | same: not fixable with SoulX-FlashHead |
(* = v1 numbers from the first build doc above.) Verdict: **FIX FIRST on every line - the gold gate FAILS.** What is better:
sharpness x3-4, corr up on the swing lines, the lighter square gone. What is not: the mouth is open in the first ~0.16 s of a line
(the shorter pad shows it), and SoulX delivers 512 px. QUESTION for Refael: keep 0.15 s pads (faster) or go back to 0.4 s (mouth
closed at the start)?

### v2 pod runs (RunPod balance $9.45 >= $5 -> RunPod, docs/GPU-PROVIDERS.md; cap $1.50)
| run | what | result |
|---|---|---|
| RunPod mac8r9hm74cp6u | bake skipped (the RunPod launcher does not pass NF_OWN_REBAKE; v1 bake.json present) | page refused: red banner "not baked" (no silent fallback). Fixed: bake when f_hello.mp4 is missing |
| RunPod 78yk5gsjsjy221 | bake 9 lines OK in 123 s (pulled, committed) | proof: the page never loaded - a JS syntax error of mine (portrait tile) + audio/energy-own not deployed. Both fixed |
| RunPod gnhr8ra4k1mwu2 | full proof, live brain + live face | **PASS**: GOT IT swing (30.65 s), kid "Yes, I am ready." -> fast yes, her live answer dropped, 5 live lines, live ending, 3 stars |
Spend: balance 9.45 -> 9.07 = about $0.38 + a few cents of OpenAI TTS. Every pod: logs + sessions pulled, terminated by id,
confirmed gone on 2 reads.
Session log (gnhr8ra4k1mwu2, `energy-own-20261206-151706-la0bhx`): 322 lines, 0-170 s, ended "pagehide after end", screens check >
sClose > sDance > sClose > sResult, audio_ok true, fps median 5.5 (the pod's Chrome, WASM) -> GO LOW hold relaxed, errors 0,
3 stars, FIRE x3. intro-time 18.65 s from the body check (20.5 s from Play): the brain's transcript of "Yes" came 4.6 s after the
listening opened (her fast yes then 0.22 s after the words). Target 15 s missed by the speech-to-text delay; offline (words at once)
14.6 s. Recording with sound: `~/Downloads/nova-energy-own-v2-1206-pod-run.mp4` (166 s, mean -17.7 dB).

## v3 - "make it START" + sizes + the intro about the game (2026-12-07, plan approved by Refael)
Why his try "didn't work" (his session logs `energy-own-20261207-03*`, Windows Chrome 1536x770 dpr 1.25):
- try 1: 115 s on the start screen - Play stayed greyed until a small "grown-up" box was ticked; he never found the box (no `consent`, no `play` in the log).
- try 2 + 3: the FIRST pose detection took 21.5 s (fps 0.5, WebGL shader compile) with nothing on screen; then switching to the
  chat paused the game silently ("tab hidden"); he believed it was broken.

| # | fix | file |
|---|---|---|
| 0a | Play is always tappable once loaded (shows the load % until then); without the tick it opens ONE card "Hi grown-up! ... OK - let's dance!" whose tap starts the game (consent gate kept; the tap is the sound unlock) | `beta/energy-own.html` |
| 0b | tracker PREWARM: 3 detections on a blank 640x480 canvas inside the progress bar, before Play (`createPose().load(p, {warm:true})`, logged `preload.warmMs`) | `beta/lib/energy2-source.js` |
| 0c | "Getting the camera ready..." full screen from the Play tap (after 2.5 s: "Tap Allow at the top"); a spinner on the child's camera until the first pose (`first-pose` logged) | page |
| 0d | tab hidden = "Nova is waiting for you! / Tap to keep dancing!" and it resumes BY ITSELF when the tab is back; every element that was playing restarts | page |
| 1 | one layout engine `placeClose(phase)` (250 ms ease-out): hello/meter/bye her picture 58 % of the height (her face ~28 %), the child's camera medium on the right; demo her face 22 % circle; check/turn/ready her face 30 % circle + the child's camera BIG (~79 % of the height); dance: the camera column 36 % (was 30), her tile top-right 20 % -> 30 % of the height while she talks. Lips only where her face >= 200 px (round pictures are zoomed x1.35 on her face: face = 0.66 of the circle), else her idle face + voice (`layout` / `bake.lips` logged) | page |
| 2 | intro: h_hello "Hi! I'm Nova! Today we DANCE together!" (the body check runs at the same time on the side camera) -> h_meter + the meter fills to FIRE under the child's camera -> GO LOW demo (song 32.6-36.0) + turn 5 s -> h_got / f_go -> f_ready live, listening 5 s -> f_yes / h_start "I think you're ready!" -> 3-2-1. SWING = a card in the dance | page, `tools/energy_own_voice.py` (6 new shimmer lines, all word-checked) |
| 3 | her state badge (Watching / Listening / Thinking / Talking) on her picture; the child's words echoed under her face in the ready step only; Pause top-left / Exit top-right, 44 px | page |

### v3 proof
- Headless cold starts (no consent tick: Play -> the grown-up card -> OK), Chrome fake camera = the test girl: **5/5 reached the
  dance** (1536x770 dpr 1.25 x3, 1366x768, 1920x1080), + 1280x720, 1024x768, 844x390 to the dance, + 4 full runs to the result
  (1536x770 with the tab hidden 4 s mid-intro -> paused with the card, resumed by itself on return; 1366x768; 1920x1080; 390x844).
  Page errors 0. First pose 0.25-0.34 s after Play (prewarm; headless WASM). Evidence `/home/claude/work/own3/` (batch/, sizes-*.jpg).
- Pod RunPod ecf1b5147a6o2f (balance 12.41 -> 12.27 = $0.14): bake of the 6 h_* lines + f_idle (all OK), then the full proof with
  her live brain + face: **VERDICT PASS** - GOT IT on GO LOW at 36.26 s (0.23 s into the turn), the child's "Yes" -> fast yes,
  4 live lines, live ending "Wooow! You hit FIRE 2 times! And 18 swings! Bye bye, see you next time!", 3 stars, errors 0.
  Session `energy-own-20261207-061807-uwypdo`: 327 lines, 0-174 s, ended "pagehide after end", sClose > sDance > sClose > sResult,
  audio_ok true. **Play -> DANCE 24.2 s** (the speech-to-text gave "Yes" 3.4 s after the listening opened; offline with words at
  once ~21-22 s). Recording with sound `~/Downloads/nova-energy-own-v3-1207-pod-run.mp4` (170 s, mean -17.8 dB).
- Lip gate (lipcheck --mode result, 1280x720) on the new SoulX bakes - NOT GOLD (same engine / still as v2): lips follow the voice
  corr h_hello 0.51, h_meter 0.30, h_low 0.63; open frames in silence 4 / 3 / 0 (the first 0.16 s); verdict FIX FIRST. Shown with
  lips only where her face is >= 200 px: hello / meter / bye at >= ~700 px height; elsewhere her idle face + voice.
- QUESTION for Refael: the sizes (her face 28 % in the hello, 30 % circle in the turn / ready, tile 20 -> 30 %).
