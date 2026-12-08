# Nova Energy Dance v5 (2026-12-07)

Base: branch `nova-lead-fast` (Energy Dance v4, pod proof PASS). Branch: `nova-v5-game`. Page: `beta/energy5.html`, pod route `/beta/energy5`.
Inputs: Refael's verdict + the 11 v4 errors (`flashtalk-state/wg/release/lab-flashtalk/BRIEF-nova-agent-v5-real-2026-12-07.md`), the split-screen brief
(`/home/claude/BRIEF-nova-energy-dance-v4-2026-12-07.md`), the new silent FlashTalk clips (`.../nova-v5-2026-12-07/round2|3/best`), round 4 (live Ditto lips on
the talk body). Refael's decisions: voice stays LIVE (V2V law); moves = silent full-body clips with her live voice in the air; talking to the child = the
close talk body with **live Ditto lips** (round-4 take: gold gate BLOCK on jitter 2.09 / 3.53, **Refael approved by eye 2026-12-07** - "her lips nice,
perfect"; `tools/lipcheck/gold.json` unchanged).

## Files
| file | what |
|---|---|
| `beta/energy5.html` | the page (copy of energy4 + the v5 changes below). `?live=0` = offline stand-in brain (yellow TEST tag) |
| `media/energy5/nova_{talk,hi,low,up,ready,listen}.mp4` | the gesture clips, web encodes (720x1280, crf 21). Sources, hashes, verdicts: `media/energy5/REGISTRY.json` (sources never deleted) |
| `media/energy5/studio_plate.jpg`, `studio_plate_close.jpg` | her studio around the portrait clips (from her own clip's empty wall/floor; no blurred copy of her) |
| `tools/pod/assets/nova_v5_talk_close_1080.mp4` | her Ditto talk body (round-4 input, gold_gate body PASS jitter 0.48, open 0 %). Boot: `NF_DITTO_SRC=tools/pod/assets/nova_v5_talk_close_1080.mp4` |
| `pod/rt_lk.py` | `?intro=page-energy5` = the v4 LEAD prompt + `LEAD_V5_RULES` (banned words, no "I love dancing", no claims); `lead-say` `noname` (the line said when the name is not confirmed - before, the Freeze shoulder line); route `/beta/energy5` |
| `shared/nova-bridge.js` | `leadSay(..., { noname })` (additive) |
| `tools/pod/nova_final_pod.sh` | deploys energy5 + media/energy5; `NF_DITTO_SRC`; `NF_PROOF_PAGE=energy5` runs `tools/pod/e5_proof.py` |
| `tools/pod/nova_go.py` | `NF_PROOF_PAGE=energy5`: wait the proof, pull it; `NF_E5_STAY=1` + PASS = the pod stays up with the HOST LINK (cap / idle rule); `NF_BALANCE_ASSUMED` when the GraphQL balance read fails (said in the log) |
| `test/proof/energy5.mjs` | headless run of the whole game (recorded child + written words), screenshots, panel rectangles, checks for the v4 errors |

## The 11 v4 errors -> v5
| # | v4 error | v5 |
|---|---|---|
| 1 | statue while talking | new FlashTalk clips that move (wave, squat, arms up, lean-in); the talk body has its own nods/blinks. Talk body motion is still low (0.71) - see open items |
| 2 | says "go low" but does not | `demo`: the low clip starts, the line "Can you go LOW? Like this!" is asked at 0.35 s of it, she is down in the squat at 2.56 s and holds; the gold bar is armed while she is down. One re-demo ("Watch me again! Go LOW!") at 8 s |
| 3 | flat voice | not changed here: her live voice is the native OpenAI V2V voice (law). QUESTION for Refael: the excited eleven_v3 voice only exists as pre-rendered audio |
| 4 | "Yes. I love dancing." after the squat | while she explains/demos and while the child tries, the child's words get NO chat answer (`L_DROP`); what she says comes from the camera fact only (win = "YESSS! So low, <name>!"); brain rules forbid the phrase |
| 5 | name repeated unchecked | ONE written confirmation "Shuki? Hi Shuki!", said only when both transcripts agree (pod NAME SAFETY), else "Hi! I'm so happy you're here!"; the name is used later only if confirmed; bubble "You: Shuki 👋" |
| 6 | "Awesome" | `clean()` on every page line (banned list of her persona) + `LEAD_V5_RULES` for her own answers; heard banned words are logged `BANNED-HEARD` |
| 7 | sleepy eyes | new clips (eyes open, approved look) |
| 8 | small 3-dancer video with blurred copies | the dance video COVERS her panel (Nova = the big centre dancer); portrait clips sit on the studio plate; no blurred copy anywhere |
| 9 | "Talking" badge with no mouth | no Talking/Thinking pill at all; only "Listening" (her ear is open) and "Watching" (the camera checks the squat) |
| 10 | two rooms | one purple neon studio: every clip, the plates and the dance video |
| 11 | one line then 14 s silence | dance: one short line every 4-8 s of the song (aim 4.5-7 s [CLI-FILL]), one per gap, never the same line twice in a row (not one of the last 3); priority card cue > real event (FIRE / move seen / back) > true meter fact > neutral invitation |

## Flow
start - camera check (v4) - HELLO (wave clip from 1.4 s, greeting asked at 2.4 s, the rest on her live lips) - NAME (v4 ladder; confirmation once) -
EXPLAIN (arms-up clip, "When the music plays, we dance and fill the ENERGY bar!") - DEMO (low clip) + gold bar on the child's camera (v4 low-beat) -
win = flash + "SO LOW!" + her cheer on the arms-up clip / 8 s re-demo / 19 s on (nothing claimed) - READY (lean-in clip from 1.2 s, "Are you ready to
dance?" on her lips; yes / READY button = "Yesss! Let's dance!" on the arms-up clip) - 3-2-1 - DANCE (meter at the top of her panel, move card at the top
of the child's panel, cues every 4-8 s) - BYE (her lips: a true fact + "And you went SO low!" when the camera saw it; then the wave) - result.

## Juice added (skill game-vfx-juice)
Meter: anticipation (a shiver + brighter rim at >= 85 %), impact (squash-and-stretch pop + two-note chime when it crosses the gold tick), follow-through
(a light sweep through the fill on gold and on FIRE). FIRE stays beat-synced (v4). The GO LOW moment keeps v4's flash + burst + "SO LOW!".

## Not done / open
- Lips on the full-body clips (Refael's extra ask): not tried. Her face in the full-body clips is ~187 px at 1080x1920 (< Ditto's 200 px band) and the
  pod's Ditto runs one source body per boot; switching bodies live is a new engine feature. During gestures her voice is in the air.
- Talk body is chest-up with the cap top cut in the source; it stands 92 % high with the studio above it and a soft top edge.
- listen clip is a statue (round-3 FAIL); used only as the still "watching" pose.

## Proof (2026-12-07)
- Headless, offline stand-in brain (`test/proof/energy5.mjs`), recorded child + written words, every screen at 1920x1080, 1366x768, 1280x720,
  1024x768, 390x844 (dpr 2), 844x390 (dpr 2) + frozen child (no squat: re-demo at 8.1 s, on at 19.0 s, READY button) + cold start (grown-up card):
  all 9 screens, 0 page errors, panels moved 0, child's camera 40 % (laptop/tablet/phone landscape) / 50 % (phone portrait); checks e2/e4/e5/e6/e9/e11
  true at every size (22-27 dance lines, gaps 4.0-7.0 s, never the same line twice). Contact sheet: `~/Downloads/nova-v5-contact-all-sizes.jpg`
  (per size: `/home/claude/work/e5/contact/`).
- Pod run 1 `l9aqc6ennysmt4` (4090 EU-RO-1, fast boot on nova-vol, 10.5 min, ~$0.16): VERDICT PASS, Ditto on the v5 talk body p95 68 ms / 0 late /
  0 underruns. Found: the two-transcript name gate said "ear" for a clear "Shuki" (she said the no-name line); the child's words said during the
  squat arrived late and were answered at READY ("Yay, that makes me smile!"); "Watching" pill in the goodbye. All fixed (commit ef6394c).
- Pod run 2 `45ptpduicnhtxf` (same machine type): VERDICT PASS - "Shuki? Hi Shuki!", demo squat, real drop 3.0 s after the bar -> "YESSS! So low,
  Shuki!", the late "Yes" dropped, "Are you ready to dance?" -> "Yes, I am ready." -> "Yesss! Let's dance!", Play -> DANCE! 54.1 s, 26 dance lines
  (gaps 4.0-6.9 s, never twice the same), meter gold pops, 3 FIRE, goodbye "Wooow, Shuki! You hit FIRE 3 times! And you went SO low! Bye bye!",
  no banned word heard. Recording with sound: `~/Downloads/nova-energy5-1207-pod-run.mp4` (200 s, mean -15.6 dB).
- Launcher notes: this RunPod key answers 401 on GraphQL (balance, volumes) - `NF_BALANCE_ASSUMED` (the $9.70 read by the round-4 lab at 16:45Z)
  and `NF_VOLUME_DC=EU-RO-1` were passed and said in the log; `MAYA_RUNPOD_FALLBACK=0`. LiveKit keys are not in host.env; the launcher env was
  built from host.env + the LiveKit values in `maya-ops/tester/fullboot_min.sh` (a secret committed in plain text - rotate it).

## v5 HALF (2026-12-08, Refael after his play: no close-up, no model switch, lips on every intro line)
- Before the game ONE picture: `media/energy5/nova_halfbody.jpg` (round-2 `nova_waist.png`, waist up, whole cap, Lanczos 1080 + unsharp) drawn
  on a canvas with a gentle breathing scale/sway, and her LIVE SoulX-FlashHead head (`nova-intro-video`, 512) pasted back on its head square
  every frame (soft radial edge). The pod's face still = exactly that square (`NF_FACE_IMG=tools/pod/assets/nova_v5_halfbody_face_ref.png`).
  The page asks `introFace(true, fast)`; the reveal waits for her head >= 10 pictures/s. No gesture clips before the game (they were the
  "switch"); the body check is silent (text only); the demo line is "Can you go LOW? Squat down under the gold bar!". `?half=0` = previous v5.
- Pod `72xinx61p6k11x`: VERDICT PASS; head arrived 4.5 s after Play-to-hello, greeting first sound 1.8 s, Play -> DANCE! 48.9 s.
  Seam: none visible at 1:1. Measured on the pod's screen recording (head crop, 41 s of intro): lipcheck corr 0.286 at lag 8 frames;
  silent lip motion = speaking (1.49 vs 1.40); chin (round-4 metric) stretch frames 0, chin->nose over bar 42 (max 29 %), pump 4, shake 6.
  The SAME recorder + tool on the Ditto close-up that Refael approved by eye gives corr 0.169 at lag 8 -> the recording carries its own
  A/V offset; these numbers compare the two engines, not the engine against round 4's file-based 0.725.
  Evidence: `logs/half-intro-1208/`, `~/Downloads/nova-energy5-half-intro-60s.mp4`, `~/Downloads/nova-energy5-half-pod-run.mp4`.

## v5 FINAL (2026-12-08): moving body tied to her words + live SoulX head, whole-game proof
- Body bank v2 (`media/energy5/nova_body_bank.*`, `tools/qa/bank_build2.py`): wave (hello, bye) = round-3 hi_wave; low = round-2 demo_low (her own
  squat on "Can you go LOW?", the line asked at 0.35 s of it, the gold bar armed at 2.6 s = she is down); lean = round-3 ready_lean ("ready?");
  up = 5 round-1 arms-out/up pieces (explain, cheer, yes); talk = 2 round-1 hello/fists pieces; listen = round-1 sway/bounce pieces + a gentle
  sway/nod from her feet. Round-2/3 clips are mapped into the round-1 framing (scale 1030/1080, the margin from the round-1 first frame). A piece
  is left only at her neutral pose (per-frame flag) or at its end. Her live SoulX head is drawn on the body's tracked head every frame.
- Proof pod `vklt57ha12ntqp` (whole game, recorded kid): PASS, 9 screens, 0 errors/red banners; voice holes 0 (mid-line 0), head pictures
  4963 sent / 0 late; 24 underruns, all "after-silence" (her queue empty between lines); hard voice cuts in the page recording 0.
  Motion on her (page recording): intro 1.58, listening 1.36-1.79, bye 1.11. Lips from the face server's own recording: corr 0.642 at lag
  1 frame (40 ms), lips in silence 0.32 vs speaking 3.50 (open-in-silence frames 36 of ~3800 silent, pucker 22). Chin (round-4 metric):
  stretch frames 28, chin-nose 121, pump 14, shake 5 of 4963 (round-4 Ditto take: 0 / 0 / 0 / 9). Evidence: `logs/final-proof-1208/`.

## Bake test 2026-12-08 (Option 1: scripted lines as ONE FlashTalk video each)
DECIDED by Refael 2026-12-08: bake her SCRIPTED lines (hello, explain, LOW/UP demo, ready, countdown, dance cues, bye) as one FlashTalk video each (voice + lips + body from one model). This knowingly bends the "live voice only" law for scripted lines; answers to the kid stay live.
Test (logs/bake-test-1208/): 4 lines x 2 seeds, eleven_v3 excited (stability not settable via the connector), H100 NVL, 720x416, 1 pod ~35 min (about $1.9).
- PASS: hello (wave/fist pumps while talking), ready (open hands while talking), mouth closed in silence (0.5-1.2 % vs 6-7 % speaking), chin stable (chin-nose p95/p5 1.18-1.35, one 42 % jump in low_s7), body motion 0.8-1.4 (voice windows 1.4-2.3).
- FAIL: LOW (she never squats) and UP (arms never held up) once the real voice is the drive, also with a pause before the key word (lowB/upB). With voice on the model only produces talking gestures; big moves only worked on silent drives (round 2/3).
- Lips-voice corr 0.42-0.82 (ready 0.82/0.63, hello 0.42/0.46, low 0.56/0.53, up 0.52/0.56). Face 71 px (full body at 416x720), lips small.
Sheets: sheet_lowup.png, sheet_hello_ready.png, sheet_B.png. Full bake NOT started (HOLD for Refael).

## Option A built 2026-12-08 (DECIDED by Refael): baked talking lines
- 7 FlashTalk clips WITH audio (media/energy5/nova_bk_{hello,explain,ready,bye,yes,whoa,go}.mp4, registry in REGISTRY.json, sources in logs/bake-1208/src, never deleted). Used on the page: hello (greeting + name question), explain, ready, go ("Yes! Let's go!"), bye. yes/whoa baked but not wired (their moments are live/truth-gated).
- Page (beta/energy5.html, default now): baked clips for scripted lines; her answers = LIVE voice over the calm silent `listen` clip; squat demo = silent `low` clip + live voice; dance = video + voice in the air. 200 ms cross-fade between pictures. `?half=1` = old live-head mode, `?baked=0` = silent-clip mode.
- Brain: `lead-step ... greeted` (pod/rt_lk.py) tells the brain the recorded hello is out (else it drops the child's name as "before the greeting").
- Measured per clip (lip-voice corr 0.55-0.87, mouth open in silence 0-6 frames, motion 0.97-1.2, chin jump max 7-22 %). Proof: pod run 46awu4punzkmfg, VERDICT PASS, name Shuki confirmed once, 0 FATAL / 0 banned / 0 backups.
- Still bad: face is 71 px (full body), so lips are small; `listen` clip is nearly still between lines (motion ~0.47); lip-voice corr 0.55 on "explain"; one hello end pose not fully neutral; the clips come from one still so the 3-2-1 / dance cut is the page's flash, not a new zoom.
