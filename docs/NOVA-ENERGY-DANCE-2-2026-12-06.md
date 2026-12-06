# Nova Energy Dance 2 - the rebuild (2026-12-06)

Plan: `docs/NOVA-ENERGY-DANCE-REBUILD-PLAN-2026-12-06.md` (section 10 overrides 2-8). Why: Refael's play (pod r3wnvqqusrlbbh,
`/home/claude/work/energy-play/play5/`): he sat close in a café, head and shoulders only, every move "nice try", the live
voice sad and slow, his name misheard. Decisions taken for this build (brief 2026-12-06): no live AI talk or listening,
baked voice, English first, voice picked by measure and swappable in one line.

**Music licence:** the song in the dance video may be commercial - private testing only (plan 10 #8).

## Files
| file | what |
|---|---|
| `beta/energy2.html` | the page (all screens). The pod serves it at `/beta/energy` (`pod/rt_lk.py`); the first build `beta/energy.html` stays in the repo, not served |
| `beta/lib/energy2-game.js` | pure logic: body check, close mode, scoring, stars, move-card schedule, reaction director (reuses `energy-game.js` detectors/energy/meter) |
| `beta/lib/energy2-source.js` | the camera through MoveNet in the browser (same model/format as every beta game), preload, fps cap |
| `audio/energy2/*.mp3`, `lines.json` | 23 baked lines (body check 4, intro, 3 outros, 15 reactions), each transcribed back word for word |
| `audio/energy2/samples/` | the 3 voice samples of "Hiii! I'm Nova! Ready to dance with me?" + `samples.json` (measures) |
| `media/energy2-intro.mp4/.json`, `energy2-outro.mp4`, `energy2-poster.jpg` | baked intro (11.0 s), outro picture, start poster (`tools/energy2_media.sh`) |
| `tools/energy2_voice.py` | makes the samples and the lines. **Swap the voice: change `VOICE = "el_valf"` and run `build`** |
| `test/energy2_test.mjs` | offline checks (all pass) |
| `test/proof/energy2.mjs` | headless Chrome run of the whole flow, fake camera or recorded child |
| `test/clips/cafe-close.json` | his café screenshot as a pose track (keypoints only; his picture is not in the repo) |

## Screens (as built)
1. **START** - Nova poster, title, the setup picture (laptop on a chair, screen upright, 2 big steps back), the grown-up
   consent line ("A grown-up should read this..." + tick box, law-consent), PLAY (disabled until everything is loaded and
   the box is ticked), a progress bar: the dance video, intro, outro (as blobs - no blurry frames), 23 voice lines, the tracker.
   A missing file = red banner, no Play (law: no silent fallbacks).
2. **CAMERA DENIED** - "Nova needs the camera to see you dance" + how to allow + Try again / Home ("No camera was found" when
   there is none).
3. **BODY CHECK** - camera full screen, a dashed body outline, 5 chips (Head / Shoulders / Hips / Knees / Feet bonus) that turn
   gold as they are seen, a big label (STEP BACK / COME CLOSER / HOLD STILL + ring / I SEE YOU!) and her baked voice ("Step
   back, step back! I wanna see your knees!", at most every 7 s). Pass = head + shoulders + hips + knees inside the picture
   for 1.5 s. After 6 s of "step back" the setup picture appears. After 15 s without a pass (upper body seen) -> **close
   mode**: "Okay! Just dance with your arms!" and the game goes on with arms-only scoring.
4. **INTRO (baked, 11 s)** - her voice over her own dance clips: wave hello, then on each word the move clip + a giant card
   (SWING! / GO LOW! / SKY! / LET'S GO!).
5. **3-2-1-GO** with beeps.
6. **THE DANCE (2:30)** - Nova's video 70 % of the width; the child as a big picture-in-picture bottom right (41 % x 62 %,
   gold frame that glows with the meter, gold joint glow); the energy meter = a thick bar on the right edge; 3 stars that
   fill top right; move chips (SWING x6 ...; no "x0" shown); move cards bottom-left (NEXT -> NOW! flash, 2 beats ahead of
   Nova's move); bonus word + sparks + tick on each move; FIRE = flame on the bar, sparks, "FIRE!", the screen edge pulsing
   on the beat, a crackle sound; reactions from the baked bank; "Step back!" pill if the body is lost > 2 s (meter pauses).
   Pause / quit buttons top-left; switching tab pauses.
7. **OUTRO (baked)** - her waving clip + the line chosen by stars (3: "WOW! You were on FIRE! See you tomorrow!", 2: "So much
   energy! Again?", 1: "That was fun! Let's dance again!").
8. **RESULT** - the stars, one line, only true facts (FIRE x3, SWING x17, GO LOW x8, with Nova x7 - nothing shown is zero),
   Play again / Home.

## Voice (3 samples, `audio/energy2/samples/`)
| take | file | F0 median | F0 range p10-p90 | rate | length |
|---|---|---|---|---|---|
| ElevenLabs v3 Valf (young, cute) | `intro_line1_el_valf.mp3` | 533 Hz | 7.2 st | 3.83 syl/s | 2.61 s |
| ElevenLabs v3 Jessica (young, cute) | `intro_line1_el_jessica.mp3` | 229 Hz | 14.9 st | 3.11 syl/s | 3.22 s |
| OpenAI gpt-4o-mini-tts shimmer, excited instructions | `intro_line1_oai_shimmer.mp3` | 222 Hz | 12.5 st | 2.84 syl/s | 3.52 s |

Built with **Valf** [CLI-FILL]: the youngest (highest pitch) and fastest; Jessica has the widest melody. QUESTION for
Refael's ear (Valf may sound "anime"); swap = one line in `tools/energy2_voice.py`. Pitch: numpy autocorrelation, voiced
frames only (cross-checked with a first-peak method: same medians).

## Lips: not baked - why (pre-flight, $0, no pod started)
Knees-up body = `tools/pod/assets/nova_talk_calm_closed.mp4` zoomed 1.3x from the top (lanczos + unsharp 5:5:0.7). Gold gate
`body`: **PASS** (jitter 0.11, open 0.0 %). lipcheck: **FIX FIRST** - body motion **0.22** (statue line 1.0, "dead" 0.3: a
calm body under an excited voice = the reviewer's objection, plan 10 #7), face on a 1280x720 screen at full height **98 px**
(needs >= 200: chest-up framing), face sharpness 23 (warn). The body-motion fix needs new footage of her, so per the
ditto-lips skill no pod was spent. Instead the intro's voice is "in the air" over her own DANCING clips (CONTEXT phase
machine: game voice in the air over the dancing body) - no talking face is shown, so no fake lips anywhere.

## Numbers (cited, [CLI-FILL] = mine, QUESTION = needs a real child)
- Body check: confidence gates 0.30 / ankles 0.45 (kp.js Law 7); a joint counts only inside the picture (y <= 0.97, x 0.01-0.99)
  [CLI-FILL - MoveNet puts unseen hips on the bottom edge with conf 0.32-0.46: doc-too-close y 0.98, cafe-close y 1.05];
  hips >= 0.5 sw below the shoulders, knees >= 0.3 sw below the hips [CLI-FILL]; pass hold 1.5 s, close mode after 15 s
  (plan 10 #1); too far = shoulder width < 0.035 of the picture height [CLI-FILL, QUESTION]; voice repeat >= 7 s [CLI-FILL].
- Scoring: full effort fixed 2.0 sw/s (energy-game.js fullDefault = the clip-test medians), raised to the child's p90 after
  20 s of song [CLI-FILL]; calm = the child's energy while holding in the body check, clamped 0.1-0.8 [CLI-FILL]; meter
  maths unchanged (fill 0.25/s, drain 0.08/s, FIRE at the top, rests 40 s).
- **Close mode energy** (new, measured): whole-body energy is diluted by the still head - Refael's own fast wave at his
  laptop (`refael-wave2-fast`) reads p50 0.29 / p90 0.41 sw/s, so the meter could never fill. Close mode uses arms only
  (the faster side's elbow + wrist): sitting still (cafe-close) 0.12 / 0.27, refael-slow-wave 0.61 / 1.56, refael-wave2-fast
  0.53 / 1.16, Nova's arm routine (upperbody) 1.44 / 3.2; full 1.5 sw/s [CLI-FILL, QUESTION]. GO LOW in close mode =
  shoulders drop 0.5 sw [CLI-FILL] (sitting still: shoulder centre p5-p95 1.08-1.13 sw = 0.05 sw of breathing).
- Stars: share of the meter's song time at gold+ (level >= 0.5): 20 / 40 / 60 % (QUESTION) + 1 for 2+ FIREs, min 1, max 3.
- Move cards: Nova's onsets from her pose track, snapped to the beat grid (99.4 BPM, first beat 0.51 s), card 2 beats ahead,
  NOW at the move, gone 1.5 s after [CLI-FILL]; same move again only after 8 s, any two cards >= 3 s [CLI-FILL]. Result:
  SWING 28.3, LOW 34.9, SWING 38.5, 57.9, 68.7, 78.4, 92.3, SKY 103.7, SWING 117.0, 128.5, 136.9.
- Reactions: max 1 per 4 s (plan 10 #6), never the same line twice in a row; FIRE / star held up to 2 s if she was resting
  [CLI-FILL]; music ducked to 0.30 under a line (plan 5). `r_jump` is baked but not wired (no jump detector yet).
- fps check: a detection slower than 45 ms (EMA) caps the tracker at 15 fps (plan 10 #9) [CLI-FILL 45 ms].

## Tests
`node test/energy2_test.mjs` - ALL PASS:
- Body check PASS in 1.5-2 s on 9 full-body clips (frozen, sway, hype, the test girl, arms-up, off-side, too-far x2, dark).
- NO pass, "step back", close mode at 15 s on 6 close clips: **cafe-close (his café)**, **refael-freeze-round (his real
  camera, Oct)**, doc-too-close, doc-half-body, half-body, too-close. Empty room: nobody, no close mode.
- Cards at ~0:28 SWING, ~0:35 LOW, ~1:43 SKY; never closer than 3 s.
- Song: frozen / standing sway -> no FIRE, no move, 1 star; dance-hype and the test girl -> 3 stars (gold share 0.94-0.97 -
  **the thresholds are easy for real dancing; QUESTION**: no recording of a medium-effort child exists). Close mode: his
  real freeze round -> gold share 0.83, 3 stars; Nova's arm routine 0.98; sitting still -> 0, no false move.
- Close-mode GO LOW (shoulders drop 0.7 sw) and SKY fire on his café frame moved by hand.
- Reactions: 1 per 4 s, no repeats; all 18 needed lines present and word-checked; no negative words.

Headless Chrome (no pod; `docs/evidence/energy2/`, every picture looked at):
| run | camera | result |
|---|---|---|
| `girl` | fake camera = the test girl video (MoveNet WASM live) | pass in 1.5 s, intro, 3-2-1, pause+resume at 40 s, 3 FIRE, 3 stars at 60.7 / 85.2 / 112.9 s, 15 swings, 9 lows, outro_3, result |
| `replay` | recorded girl synced to the song | 3 stars, 18 swings (17 "with Nova"), 3 FIRE; screen recording -> `~/Downloads/nova-energy2-1206-headless-run.mp4` (sound re-added from the log, may be off by < 1 s) |
| `cafe`, `cafe2` | fake camera = his café picture | "STEP BACK" + her voice 3x, setup picture after 6 s, close mode at 15 s, the whole song in close mode, no false move, 1 star, outro_1 ("That was fun!"), no "nice try" anywhere. Screenshots kept OUT of the repo (his face): `/home/claude/work/energy2/ev/` |
| `laptop13` | 1440x900 | start, check, intro, dance with card + bonus |
| `denied` | no camera | the camera screen |

## What does not work yet / open
- No lips (above). No Hebrew bake yet (plan 10 #3: second step).
- Star thresholds and close-mode full are QUESTIONs until a real child (and Refael at 2 distances) is recorded (plan 10 #10).
- The test girl gets GO LOW 2-9x per song on her bends (the old detector); SKY never (she never raises both hands) - unchanged detectors.
- No jump detector (r_jump unused). The body outline is a fixed guide, not fitted to the child.
- The privacy link points at `../privacy.html` (exists on Pages; the pod route does not serve it).
- Headless MoveNet ran at 8-15 fps on WASM; a real laptop uses WebGL (not measured here).
- Mobile/portrait layout not done (plan: phone later).

Cost: ElevenLabs 558 characters of the monthly subscription quota (113,296 -> 113,854 of 130,000; no extra charge), OpenAI TTS + transcriptions < $0.05, RunPod $0.
