# Nova Energy Dance - first build (2026-12-05)

Plan: `docs/NOVA-ENERGY-DANCE-PLAN-v2-2026-12-05.md` (approved by Refael 2026-12-05, cap 4.00 USD). His decisions: the intro is
the regular Ditto intro in her room where she SAYS the 3 moves; no lips on the move clips; the clips are silent with a big
word card and her voice only over the card. Page: `beta/energy.html` (`?nopod=1` = the game alone, for offline checks).

**Music licence:** the song in the dance video may be commercial - private testing only (plan 11).

## What is in the repo
| file | what |
|---|---|
| `beta/energy.html` | the page = `beta/dance.html` (freeze4's live LEAD intro, ready gate, voice bridge, lights, ending) with the game swapped |
| `beta/lib/energy-game.js` | pure logic: energy, meter, the 3 detectors, bonuses, gap lines, the song judge (`createSong`), stars, the real moment |
| `beta/lib/move-school.js` | pure: the 3-move teaching sequence (name 2 s / show the clip / try 5 s / got 1.5 s or nice 1.5 s) + the calm and standing measures |
| `media/energy-{swing,low,sky}.mp4` | the move clips, cut from `media/nova-dance-along.mp4`: 28.0-32.0 s, 34.4-38.2 s, 102.8-105.8 s; full frame (the song's framing, plan 7), silent, normal speed |
| `audio/energy/*.mp3` | 17 pre-made lines in her voice (`tools/energy_voice.py`: gpt-realtime-2, shimmer 1.05, the LEAD_CORE young-girl voice line - as `audio/react/s_*`), each transcribed back and matched word for word |
| `test/energy_test.mjs` | offline checks on recorded keypoints, fake clock |
| `test/proof/energy.mjs` | headless page run (`?nopod=1`), screenshots to `docs/evidence/energy/` |
| `tools/energy_tune.mjs` | re-tune the detectors on a real recording (see below) |
| pod | `/beta/energy` route (`pod/rt_lk.py`), sparse checkout + copy of the clips and lines, `NF_PROOF_PAGE=energy` proof child = `own-right-up` (intro light) then the test girl (`tools/pod/nova_final_pod.sh`) |

## The flow (as built)
1. HELLO - unchanged LEAD intro (live, Ditto lips, her room). The GO line is now "Magic, I'll show you three moves, swing, go
   low, and sky!" (after her own "you got it" or the refusal line it follows as its own line).
2. THE WIPE - "Come to my studio!" (pre-made) and a 0.6 s eased sparkle wipe from her room to the studio (plan 4). The first
   move's still is laid under the wipe, so the studio is there when it opens.
3. MOVE SCHOOL - per move: word card + her word over a STILL of her in the pose; the silent clip with soft beat clicks (99.4
   BPM, WebAudio clock); the child's 5 s try (gold ring, gold glow round the picture, the move's light cue: lights running
   side to side for SWING, a ring over the head filling for GO LOW, the arms-up ghost for SKY; her clip loops as a copy
   guide); "Yes! SWING!" + gold flash, or "Ooh, nice try!" + a soft sparkle, both over a still.
4. THE DANCE - the whole video (the clock). Warm-up 0-22 s: "Show me your wiggle!", the meter dim, full effort measured.
   22-144 s: the meter (gold bar on the side of the child's picture; tiers warm / gold / sparkles; FIRE once per 40 s),
   bonus sparks + the move's word at its joint, "with Nova!" when she does the same move within 1.5 s, one fact-fed line
   per quiet gap (58, 74, 106 s) with the music ducked to 0.30, at most one tip per song.
5. THE WIPE back, then BYE - live: "Woohoo, <name>! <one real moment>, <n> stars!", "Did you have fun?", one answer, "Bye
   bye, <name>, dance with me again soon!" (a statement). Medal screen: 🔥 if a FIRE happened, else 💜, and the stars.

## Numbers ([CLI-FILL] = mine, QUESTION = needs a real child)
All detector and meter values are the plan's starting values and are QUESTIONS until a real child's recording exists
(section "Re-tune"). Mine: speed over ~0.2 s of frames, median of 3 (at 30 fps frame-to-frame MoveNet jitter reads ~0.5
sw/s); swing hysteresis 0.15 sw; GO LOW held 0.15 s, counted only while the child faces the camera (shoulders >= 0.75 x
their widest of 8 s) and standing samples <= 2.6 sw (both found on the test girl turning round: false GO LOW at 94-99 s);
meter fill 0.25/s at full effort, tiers 0.25/0.5/0.75/1.0, back to 0.6 after FIRE, full >= calm + 0.8 sw/s; defaults calm
0.25 / full 2.0 sw/s; stars = 1 + gold tier + FIRE (nobody gets 0); the wording of the ending lines; the card/meter sizes.

## Checks (no pod, this machine: 2 CPUs, headless Chrome)
`node test/energy_test.mjs` - all pass:
- Nova's own track: SWING fires at 30 and 33 s (her window 28-34), GO LOW at 34.8-40.4 s only, SKY at 104 s only; silent
  while she stands 0-6 s. (SWING also fires 28 more times in her dance: she sways a lot - those are the "with Nova!" moments.)
- Silent on `frozen-body` and `still-sway` (60 s loops). `pose-armsup`: SKY once. `dance-hype`: 3 swings, no low / sky.
- Energy (sw/s, p50): frozen 0.01, standing sway 0.46, the test girl 1.58, dance-hype 2.31; 24 vs 6 fps within 26 %.
- Meter: full effort -> FIRE in 4.1 s, then rests 40 s; still -> drains to 0, never below.
- Move school with Nova's moves as the child: 3 x "got it"; a still child: 3 x "Ooh, nice try!", it still ends.
- The song, test girl: 3 FIRE, 17 swing bonuses (15 with Nova), lines "You're on FIRE!" / "Big SWING!" / "Wow, so much
  energy!"; a still child: no FIRE, no bonus, ONE tip ("Now reach the SKY!"), 1 star, "you danced the whole song".

Headless page (`node test/proof/energy.mjs <tag> <clip>`, screenshots in `docs/evidence/energy/`, all looked at):
| run | move school | song | ending |
|---|---|---|---|
| `girl` (test girl, synced) | SWING got (0.77 s), GO LOW nice try, SKY nice try | calibrated calm 0.57 / full 1.37; FIRE at 28.4, 68.6, 110.2 s; 17 bonuses; 3 gap lines | 🔥 + 3 stars |
| `still` (frozen-body) | 3 x nice try | no FIRE, no bonus, one tip, 2 gaps quiet | 💜 + 1 star |

### Detector results per clip / what does not work yet
- **GO LOW misses the test girl's real hands-on-knees** (34.6-39.6 s, seen on the picture): with her standing torso measured
  as the page does (1.58 sw), her bend shrinks the torso only 13-32 % and her wrists stay 0.51-0.84 sw from the knees; the
  plan's 35 % / 0.5 sw do not see it. Nova bends deeper (62 %). `tools/energy_tune.mjs` on her track: 0.25-0.30 would catch
  it with 0 false fires on her song. Kept at the plan's 35 % (QUESTION for the real recording).
- SKY: never fires on the test girl - correct: at 1:44 she hugs herself (seen on the picture).
- One borderline GO LOW on the test girl at 136 s (rolling baseline, body cut by the frame edge) - only without calibration.
- No real child's recording exists, so none of these thresholds is tuned for a child.

## Re-tune on a real recording (plan 9 step 0)
    node tools/dance_extract.mjs rec.mp4 rec.json 15
    node tools/energy_tune.mjs rec.json "still:0-8,swing:8-18,low:20-30,sky:32-40"
It runs the page's own code, uses the "still" segments as the standing torso (as the page does under the word cards),
prints every fire (inside / outside its segment), energy per segment and a sweep of each detector's main threshold.

## Pod runs (2026-12-05, RunPod Secure RTX 4090, $0.89/h, name `nova-energy-1205`)
| pod | boot | what happened | time | USD |
|---|---|---|---|---|
| `e82c63h813r2tu` | image boot, no volume (Nova's volume `nova-vol` was held by `nova-play-1205`; one pod per volume; `nova-groove-vol` is production and lacks the fast-boot packs) | Ditto's environment failed 25 s into the boot ("FATAL env failed earlier", the setup log is not served on :8099) - no proof. Terminated, confirmed gone | 08:50:00-09:02:14 | ~0.18 |
| `owwra5o0h5x7bm` | fast boot on `nova-vol` (free again at 09:02), normal launcher `nova_go.py`, commit c535af4, `NF_PROOF_PAGE=energy` | READY 3.9 min, speed gate p95 126 ms / late 0 of 119 / 3 underruns (pass); on-pod proof A exit 0 (270 s); stopped by me after the proof (launcher's clean stop: evidence pulled, pod deleted, confirmed gone) | 09:02:50-~09:14:30 | ~0.17 |

Evidence: `/home/claude/work/go-owwra5o0h5x7bm/` (nova-final-run.mp4, play-*.mp4, rtlk.log, A.log, screenshots); contact sheets
and her lines in `docs/evidence/energy/pod-owwra5o0h5x7bm-*`; the recording also in `~/Downloads/nova-energy-1205-pod-run.mp4`.

What the recording and rtlk.log show (frames watched; page time):
- HELLO, live on Ditto in her room: "Hi, I'm Nova, what's your name?" - child "Hi Nova!" - "Hi hi! What's your name?" -
  "My name is Shuki." - "Shuki! Yay, hi! What's your favorite animal?" - "Yes, I love dancing." - "Dancing! Ooh, magic
  time - there's a little light on your sh(oulder)..." - the light, a real lift (own-right-up) - "Yes! You did it! Cool,
  let's dance!" - **"I'll show you three moves, swing, go low, and sky!"** (played out 54.4 s; greeting -> game 36.9 s, 0 backups).
- The wipe: **BUG seen** - the log said "wipe game -> game": the page muted the brain before handing her pane to the wipe,
  so her room was swapped for the studio at once and the recording cuts straight to the studio. Fixed after the run
  (the wipe takes the pane first; `?nopod=1` now runs the same stage call and shows "wipe wide -> game"). NOT re-run on a pod.
- MOVE SCHOOL: SWING card + "SWING!", the clip, try, **"Yes! SWING!"** (0.53 s into the try); GO LOW: **"Ooh, nice try!"**
  (the test girl's shallow bend, see above); SKY: **"Ooh, nice try!"** (she hugs herself). 32 s, all as designed.
- One frame at the song start showed a blurred copy of her pink ROOM behind the studio (the song video loading). Fixed
  after the run (the last picture is held over every source change; her room's backdrop is hidden in the studio). NOT re-run on a pod.
- THE DANCE: "Show me your wiggle!" at 1.5 s; calibrated calm 0.48 / full 1.28; tiers; **FIRE at 26.8, 66.8 and 108.8 s**
  (the "FIRE! 🔥" word, sparks, the bar's flame); 16 swing bonuses (15 "with Nova!"); gap lines **"You're on FIRE!"** (58 s),
  **"Big SWING!"** (74 s), **"Wow, so much energy!"** (106 s), each with the music ducked.
- The wipe back (gold band seen), BYE live on Ditto: "Woohoo, Shuki! You swung 16 times, three stars!" - "Did you have
  fun?" - child "Thank you, Nova. That was fun." - "Fun for me too, Shuki!" - "Bye bye, Shuki, dance with me again soon!"
  Ending 28 s. Medal: 🔥 + 3 stars. (After the run: numbers in her line are now words - "sixteen".)
