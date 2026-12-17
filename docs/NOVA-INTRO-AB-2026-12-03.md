# Nova intro A/B: Ditto body vs big SoulX face (2026-12-03)

Plan: `docs/NOVA-SPEED-COST-PLAN-2026-12-03.md` Phase 2. Nothing here changes the default: every new thing is behind a
page flag that is OFF. The founder picks by eye (Phase 3).

| arm | link suffix | what the child sees in the intro and the ending |
|---|---|---|
| **A** (today, default) | `/beta/freeze4?lang=en` | her whole body in her room, Ditto lips |
| **B** | `/beta/freeze4?lang=en&introface=1` | a big head-and-shoulders window of her (SoulX, the same live face as the game's small tile); at the game start the window flies to the corner tile and her whole body is uncovered, with the entrance's sparkles and chime |
| **C** (experimental) | `/beta/freeze4?lang=en&introface=1&introfast=1` | B, and the face server stops waiting for its idle piece to end before her first word |

Commit to launch: see the end of this file. Pods: `7od0u7lx724bgf` (run 1) and `3hz6rxz24xvttj` (run 2), both RTX 4090,
both passed the launcher's speed gate (Ditto p95 72.8 / 64.5 ms, 0 late, 0 underruns).

## How it was measured

`tools/pod/nova_ab.py` (pod env `NF_AB=1`): the real page in the pod's own Chrome, the real brain (OpenAI voice), the real
face server. The child is a recording (`test/phrases/*.wav`, the hear rig's clips) played into the page's microphone by the
proof's stand-in, with the hear rig's scenario rules. 23 intro runs (A 8, B 8, C 7), each to a few seconds into the game,
plus 2 whole games per arm A and B with the unchanged proof. Numbers: `tools/pod/nova_ab_report.py` and
`tools/pod/nova_ab_lips.py`. Raw files and screenshots: `/home/claude/work/ab-1203/` (`ab_report.txt`, `go-<pod>/`).

- **child stops -> her first sound**: from the last loud sample of his clip to the first picture-frame where her live voice
  is really playing in the browser (the bridge's own analyser, read about 30 times a second).
- **pod clock**: the pod's own `[T]` lines, from the brain's voice detector (it fires about 0.45 s after his last word).
- **lips vs voice**: mouth-box motion against the voice level, as a best-fit shift (+ = lips after the voice), on what the
  pod published and again in the browser.
- A turn is counted only if she was silent while he spoke. In run 1 the stand-in child spoke 0.7 s after her voice
  stopped (the rig's rule) and that landed inside a pause of her own line in 6 of 6 B/C turns and 1 of 3 A turns - those
  are not counted. Run 2 waited 1.8 s [CLI-FILL: just over her longest pause measured, 1.76 s].

## Speed

| | A - Ditto body | B - SoulX face | C - SoulX face, fast start |
|---|---|---|---|
| child stops -> her first sound, median (min-max), browser | **2.91 s** (2.53-3.66), 16 turns | **3.19 s** (2.38-3.85), 13 turns | **2.41 s** (2.28-3.49), 11 turns |
| pod clock: detector -> her voice reaches the face server | 0.99 s | 0.89 s | 0.84 s |
| pod clock: detector -> first voiced picture on air | 1.63 s | 1.98 s | 1.22 s |
| pod clock: detector -> the browser plays her voice | 1.86 s (17 replies) | 2.12 s (14) | 1.42 s (13) |
| the face engine's own part (voice reaches it -> on air), median (min-max) | 0.64 s (0.62-0.64) | 0.95 s (0.35-1.76) | 0.36 s (0.34-0.42) |
| greeting asked -> her greeting is heard, median (range) | 1.87 s (1.77-2.06) | 2.08 s (1.46-2.46) | 1.46 s (1.27-2.37) |
| she appears after the Play tap | 10.7-11.6 s in 5 runs, 16.6-16.8 s in 3 | 16.6-16.7 s in 8 of 8 | 17.2-18.4 s in 7 of 7 |
| greeting -> game, median (range), runs with no backup line | 33.6 s (31.4-37.5), 6 runs | 40.6 s (37.8-41.3), 4 runs | 35.7 s (34.4-38.0), 5 runs |

In plain words:
- **First sound.** B answers about 0.3 s later than A and unevenly (its engine part swings from 0.35 to 1.76 s: her
  first word waits for the 0.96 s idle piece on air to end). C answers about 0.5 s sooner than A, and steadily.
  Most of the wait is not the face at all: about 1.0 s is the brain and OpenAI, about 0.45 s is the silence timer, and the
  rest is the microphone path and the browser.
- **She appears later with the SoulX face.** In the pod's own browser the SoulX stream showed 19-20 pictures a second,
  never the 22 the page's warm gate asks for, so the gate ran to its 8 s cap every time (15 of 15 runs). Ditto passed
  the gate in 2-3 s in 5 of 8 runs and then appeared about 5.5 s sooner. Not yet known: whether a real phone or laptop also sees 20.
- **The whole intro is longer in B** (about 7 s) and a little longer in C (about 2 s).

## Lips

| | A - Ditto body | B and C - SoulX face |
|---|---|---|
| mouth size on the 1280x720 proof screen | about 49 x 22 px | about 202 x 151 px (about 28 times the area) |
| mouth motion while she talks vs while she is quiet (published) | 1.9-2.6 times | 8.7-13.3 times |
| lips vs voice on what the pod published (best-fit shift) | median -0.20 s over 8 runs (0 to -0.44 s), weak fit (0.25-0.41) | 0 ms (-80 to +40 ms) over 15 runs, clear fit (0.60-0.72) |
| lips vs voice in the browser | -0.06 to -0.40 s, weak fit (0.18-0.30): **not measurable with confidence** | -80 to -100 ms (B), -20 to -140 ms (C), fit 0.35-0.49 |
| first moving-lip frame after the child stops | not measurable with confidence (the mouth is too small in the stream) | within about 0.1 s of her first sound: B about 3.1 s, C about 2.3 s |

- The plan's guess holds in numbers: the SoulX mouth is big and its movement tracks her voice exactly; the Ditto mouth
  is small and the measurement can barely see it. Minus means the lips move before the sound; for Ditto the best estimate
  is about 0.2 s early, but the fit is weak, so read it as "roughly in sync, not provable here".
- A per-turn "first lip frame" detector was tried and is not trusted (it missed small first words); the best-fit shift is.

## Late pieces, underruns, holes (the face server's own counters, all intro runs)

| | A (8 runs) | B (8 runs) | C (7 runs) |
|---|---|---|---|
| late pieces (draw longer than the piece) | 1 of 386 speech pieces | 0 of 164 | 0 of 141 |
| underruns (the picture is held because the next piece is not ready) | 38, each 0.16 s | 12, each 0.96 s | 33, each 0.16 s |
| holes in the middle of her sentence | 0 | 1 (in 29 lines) | 0 |
| SoulX draw time per 0.96 s piece, live | - | p50 289 ms, p95 299 ms, max 379 ms | same |
| pauses of 0.3-2 s inside her talk (run 1, published sound) | median 0.56 s, longest 1.56 s | median 0.68 s, longest 1.76 s | median 0.56 s, longest 1.20 s |

Her voice reached the face server 3 to 15 times faster than real time (for example 7.8 s of voice in 1.5 s), which is
why the 0.96 s SoulX pieces could be filled without gaps.

## What the screenshots show (looked at, not only saved)

- `docs/nova-intro-ab-1203/sheet-intro-A-vs-B.jpg` - A: her whole body stands in the room, the face is small and the
  mouth is a few pixels. B: a large rounded window with her head and shoulders, the mouth clearly open on a word, eyes
  and smile easy to read. Around the window the room is only a blur (wall and floor colours), so B reads more like a
  video-call picture laid over her room than like her standing in it. That is the visual trade.
- `docs/nova-intro-ab-1203/sheet-step-back.jpg` - B at the game start: the window shrinks toward the top-left corner with
  the gold sparkles while her whole body is already standing in the room behind it; 0.7 s later it is the small tile with
  the "Watching" badge. In A the tile is an empty dark square for a moment at the same point; in B it shows her face at
  once (it is the same stream).
- `docs/nova-intro-ab-1203/sheet-full-runs.jpg` - both whole games ran to the goodbye. Ending: A her body beside the
  medal, B the big window beside the medal. In the game both look the same.
- Full-size shots: `/home/claude/work/ab-1203/go-7od0u7lx724bgf/ab-<run>-*.png`, `A-*.png`, `B-*.png`; recordings with
  sound: `ab-<run>.mp4`, `nova-final-run.mp4` (A), `nova-final-run-B.mp4` (B).
- Nobody has judged B's lips or the step back by eye on a real screen yet. That is the founder's Phase 3.

## Listening sounds (commit dacab70) - checked on the same pods

27 page sessions (23 intros, 4 whole games), every `react hum ...` / `react no hum: ...` line read.

| check | result |
|---|---|
| fires on a long child turn in the intro | 20 hums in the 23 intro runs, 4 in the 4 whole-game intros; always on the first long turn that is not the name |
| never twice running | held: the 4-long-turn run gave hum, "no hum: hummed last turn", then a short turn, then hum. No session has two hums on turns in a row |
| never in the game | held: 7 child turns in the game, all `no hum: not wide` |
| never on the name turn | held: every name turn logged `waiting for the name` |
| which sound (28 hums) | mmhm 8, ah 5, ooh 5, mmm 4, hmm 3, uhhuh 3; never the same one twice in one session |
| when | 0.98-1.19 s after his last word (20 measured), so more than a second before her real answer |
| the ending | she also hums after the child's answer at the ending (4 of 4 whole games) - the ending is a talk stage, so the rule allows it |

Two things to know:
- "Roughly 1 long turn in 2-3" is not what a short intro gives. A normal intro has one long answer that is not the name,
  and she hummed on it every time. The rule only skips the turn right after a hum (and anything within 8 s). QUESTION for
  the founder's ear: is one hum per intro right, or should it be rarer.
- The brain cuts a child's sentence at small pauses ("Hi Nova! / My name is Shuki" = 0.29 s + 0.57 s), and a piece under
  1.2 s gets no hum. So a real child's long sentence can still count as short.
- 4 intro runs had no hum: in 3 the stand-in child spoke into her line (run 1, see above), in 1 the last piece was 0.76 s.

## What was built

- Page `beta/freeze4.html`: flag `introface` (and `introfast`), default off. The big window is the page's "talk picture":
  the ready reveal, the warm gate, the stall watchdog and the red banner (`shared/face-panel.js`) run on it unchanged.
  No lips, detection or lights are made in the page.
- `shared/nova-bridge.js` `introFace()` -> brain `pod/rt_lk.py` message `intro-face` -> face server
  `tools/pod/nova_face.py` `/face_mode?m=pip&intro=1[&fast=1]`. When that page leaves, the brain puts the face server
  back on the Ditto body, so the next (default) page finds the pod as it always was.
- Face server, only when the page asked for the intro face: the two speed trace lines, per-face arrival numbers, and the
  next 0.96 s of voice is taken just before it is needed (a local run with a stand-in renderer showed gaps in the middle
  of her sentence without it). `introfast`: leave the idle piece when her words are ready; an underrun holds 4 pictures.
- `NF_ROOM`: each pod can have its own LiveKit room (two pods on one account no longer meet in `nova-final`).
- Proof on the pod that the default still works: the unchanged proof (arm A whole game) passed on both pods.

## Not proven / open

- B and C by eye on a real phone or laptop; the founder's play.
- Why the SoulX stream shows 20 pictures a second in the browser when 25 are published (the Ditto track was fixed for
  this with `FACE_WIDE_SMOOTH`; the face track was not touched). Until then B and C appear about 5.5 s later.
- C cuts her idle picture mid-piece when her words are ready. No jump was looked for frame by frame.
- Hebrew, a noisy room, a child who talks over her, and barge-in were not run on B or C.
- Only the pod's own Chrome (a data-centre connection) - no real network between the child and the pod.
- The window's look (size, gold frame, blurred room around it) is a first cut.

## [CLI-FILL] list (gaps filled here, with why)

1. Window = square, min(88 % of her half's width, 70 % of its height), centre at 46 % of the height, 28 px corners, gold
   outline. No spec gives a closeup size.
2. Step back / step in = 700 ms. No spec gives a camera move.
3. Listening lean-in on the window = 1.03 (the body's is 1.045): a big face needs less zoom to read as leaning in.
4. `FACE_PIP_RESERVE_MS` 450 = SoulX draw p95 313 ms (capacity pod) + margin.
5. `introfast`: cut not before the 2nd picture of the idle piece; underrun hold 4 pictures (the body's own step).
6. A/B child rule: 1.8 s of her silence before he speaks (run 2).
7. Mouth boxes for the measurement: body 42-54 % x 19.5-22.5 % of the frame (measured on frame 0 of the talk clip);
   face 30-70 % x 55-85 % (the proof's own box).

## Commit to launch

`nova-lead-fast`, the commit that holds this file (the launcher runs the pod script from the commit it is given; the page,
brain and face server of both A/B pods were commits `ec7cfab` and `aad4890`, and nothing they run has changed since).

    NF_BRANCH=nova-lead-fast NF_PROOF_LANG=en NF_LIVE2=1 NF_LEAD=1 DITTO_PRIME=26 NF_MIN_BALANCE=<floor> NF_IDLE_MIN=<n> \
      python3 -u nova_go.py <full sha> <cap_min> <tries>

The launcher prints the A link. B is the same link with `&introface=1`; C with `&introface=1&introfast=1`.


---

# Intro C made commercial-grade (2026-12-03, second pass)

Founder's choice: C (`&introface=1&introfast=1`). Everything below is still behind flags; the default page is untouched.
Evidence: `/home/claude/work/c-1203/` (`go-<pod>/`, `look/`, `cut/`, `rig/`, tools `stretch.py lag.py summ.py gamelines.py cutscan.py`).
Screenshots looked at: `docs/nova-intro-c-1203/sheet-C-live.jpg` (live pod), `sheet-step-harness.jpg`, `strip-cut.png`.

## a. Why she appeared late, and a bigger fault found on the way

| what | before | after | how measured |
|---|---|---|---|
| pictures a second the browser gets on her SoulX picture | 19-20 flat (the track's 25 fps / 3 Mbit were never applied: the SDK refuses the assignment, `face.log` line 103; receiver saw 360-512 px, about 0.3 Mbit) | 25, 512 px, about 2.3 Mbit on the new close-up track `nova-intro-video` | pods ben1sbfdorv0ov, p46bxkedctf8u9, i0cxd03genskzn: the receiver's own numbers, same browser, same minute, both tracks |
| the page's warm gate (22 a second, 3 checks) on a light test page | never opens (8 s cap) | opens after 2.5-3.5 s (3 pods) | the gate's own rule replayed on the picture times |
| she appears after Play, on the full game page in the pod's Chrome | 17.2-18.4 s | **17.3-18.1 s - NOT improved there** | pod f0usr7fjoz9ucy, 4 C runs. On that pod the Ditto body (A) was also capped (16.7 s): the pod's Chrome, with the game page and the screen recorder, presented 16-21 pictures a second of ANY stream |
| her voice on the SoulX face, speed against what was published | **x1.22-1.28 too slow** (old B/C pods), x1.34-1.43 (ben1sbfdorv0ov); Ditto x1.02 | x1.01 with her live brain (f0usr7fjoz9ucy, 2 runs), x1.04-1.08 (2 pods) | `stretch.py`: each line's length in the browser / as published |
| lips against voice in the browser | lips 40-120 ms early | first fix: lips 320-420 ms EARLY (bad). With the 120 ms cushion: -20 .. +40 ms (pod b30vuxvwq5ladw) | `lag.py` |

- The slow voice was not in the A/B doc above ("slightly longer pauses" was this). Cause, proven in part: the SoulX renderer ran
  inside the face server and held its publish loop while she talked; the loop then moved its clock instead of catching up.
  Fix `NF_FACEFIX=1` (pod flag, default off): SoulX draws in its own process (Maya's file imported unchanged), late steps are
  caught up within a 120 ms voice cushion, her pictures are held back the same 120 ms.
- **Still open, honestly:** (1) with the cushion on a slower machine (b30vuxvwq5ladw, SoulX draw 342 ms instead of 253-290) her voice
  was again x1.18 slow; the x1.01 result was measured BEFORE the cushion (when the lips were 340 ms early). Speed and lip timing
  have not been measured good together on one pod. (2) While she talks the browser still shows 15-18 pictures a second (24 quiet):
  one publish step's picture hand-over takes 10 ms and its voice hand-over 7 ms on average while she talks, with 150 steps over
  40 ms (`pub_prof`); cause not found. (3) Time to appear on a real phone or laptop: unproven.

## b. The look (shared/face-closeup.js)

No window, no frame, no gold outline: her head and shoulders stand on the bottom edge of her half as a camera close-up, her own
room's wall (from the game's room clip) in soft focus behind, edges feathered into a glow of the picture's own edge colours,
no black. Step back / step in: one 650 ms eased move - her face travels to the corner tile while the wall dissolves into the
whole room where her body stands, with the entrance's sparkles and chime. Seen on the live pod sheet: close-up talking (mouth
open on a word), listening, mid step-back with sparkles, the tile with "Watching", the ending close-up beside the medal.
QUESTION for the founder's eye: she is very big (her face is about two thirds of her half's height).

## c. The cut in C

Frame by frame on what the pod published (`cutscan.py`, 23 cuts in C, 28 uncut starts in B): the picture step into her first
voiced frame is median 3.39 (max 9.58) with the cut and 3.99 (max 11.97) without; head shift at most 1.5 px of 512 in both.
No extra jump; nothing was softened.

## d. The hole in her sentence

Cause (ours): her opener word arrives first (0.30 / 0.68 s), the rest 298-353 ms later; a SoulX piece is always 0.96 s, so the
opener was padded with silence and the rest waited behind it. Fix (introfast): the silent tail is left when her next words are
ready. Offline: 640 ms -> 120 ms. Pods: 3 + 6 + 3 tail cuts logged, the tail cut after 3-6 silent pictures instead of 16.

## Live run with her real brain (pod f0usr7fjoz9ucy, C + `lines=1`, NF_FACEFIX=1)

Child stops -> her first sound 2.3-2.5 s (as before); greeting asked -> her voice 1.36-1.67 s (A on the same pod 2.77);
greeting -> game 33.0-35.9 s (A 35.2); late pieces 0; one whole game to the goodbye ("goodbye said", ending 31 s).

## [CLI-FILL] added here

Close-up: side min(100 %, 86 % of the height), feather 7 % / 2.4 %, wall region x 70-100 % y 15-52 %, blur 9 px, glow 16 % larger
blurred 8 %, step 650 ms, lean 1.03 · close-up track 3 Mbit (the value the old code meant to set) · tail keep 3 pictures ·
voice cushion 3 steps (120 ms) · game fast-start face latency 0.8 s.

## Launch for the founder

    NF_FACEFIX=1 NF_BRANCH=nova-lead-fast NF_PROOF_LANG=en NF_LIVE2=1 NF_LEAD=1 DITTO_PRIME=26 NF_MIN_BALANCE=<floor> NF_IDLE_MIN=<n> \
      python3 -u nova_go.py <full sha> <cap_min> <tries>

C = the printed link + `&introface=1&introfast=1&lines=1`. Without NF_FACEFIX the pod is exactly as before (C then has the slow voice).
