# Nova Energy Dance v4 (2026-12-07)

Plan approved by Refael ("ok you can try to build it, include the cost, let's see"): `/home/claude/work/NOVA-ENERGY-DANCE-v4-PLAN.md`
(+ `nova-v4-plan.html`). His 3 open questions were not answered; the recommended defaults were used: (1) yes, bake her own drop
clip on fal, (2) 45-60 s from Play to dancing is OK, (3) her voice "in the air" in the dance.

## Files
| file | what |
|---|---|
| `beta/energy4.html` | the page. Pod route `/beta/energy4` (`pod/rt_lk.py`). `?live=0` = offline test with an in-page stand-in for her brain (yellow TEST tag, every stand-in line logged) |
| `beta/lib/low-beat.js` + `test/low_beat_test.mjs` | the level-drop beat (modelled on `shoulder-beat.js`), all tests pass |
| `shared/nova-lights.js` | `levelBar()` - the gold bar (off unless called; Freeze v4 never calls it) |
| `shared/nova-bridge.js` | `leadBaked(key)` |
| `pod/rt_lk.py` | `?intro=page-energy4`: LEAD_CORE_E4 / LEAD_STEP_E4 / LEAD_GEN_E4 (the Freeze v4 LEAD text with ONLY the shoulder sentences replaced by the gold bar - every replacement asserted at import, no "shoulder" left); `lead-baked` (a fixed line through the face server = her Ditto lips); route `/beta/energy4`. `intro=freeze4` unchanged (same functions, variant "") |
| `audio/energy4/` + `tools/energy4_voice.py` | `e4_lower` "Lower, lower!", `e4_woo` "Woo! Let's dance!" (OpenAI gpt-4o-mini-tts shimmer, Energy OWN v2 recipe, word-checked), `e4_yes` = Energy OWN `f_yes` "Yesss! Let's dance!". `.pcm` = 24 kHz s16le for the brain, `.mp3` for the offline page |
| `media/energy4/nova_idle.mp4` | her calm closed-mouth Ditto body (`tools/pod/assets/nova_talk_calm_closed.mp4`) at 720x1280, forward+reverse loop (20.2 s) = the idle under her live picture |
| `test/proof/energy4.mjs` | headless run of the whole flow (offline), screenshots + panel rectangles at every screen |
| `tools/pod/e4_proof.py`, `nova_final_pod.sh` (`NF_PROOF_PAGE=energy4`), `nova_go.py` | the pod proof with her live brain + live Ditto body |

## Layout (plan "one layout from start to end")
CSS only, never changed by the game: `#stage` flex; Nova's panel 60 % LEFT, the child's camera 40 % RIGHT (laptop); portrait screens
(`max-aspect-ratio: 1/1`) = Nova on top 50 %, the child below 50 %. Inside Nova's panel three pictures crossfade (`--xf` 300 ms):
idle body / live Ditto body (`nova-wide-video`) / the dance video. The start screen, the camera wait and the result live inside the
child's panel; the grown-up card, pause and camera-denied are full-screen overlays (the panels stay laid out underneath).
Measured (headless, every screenshot): panels moved 0 times at 1920x1080, 1536x770 dpr 1.25, 1366x768, 390x844; the child's camera =
0.400 of the width on the laptops.

## Flow (screens) and numbers
1. START - v3 kept: Play always tappable once loaded, one grown-up card if the box is not ticked, tracker prewarm, load bar.
2. CAMERA CHECK - Energy Dance 2 body check unchanged (`createBodyCheck`), drawn in the child's panel; her baked shimmer step-back line.
3. HELLO - beta/freeze4.html `leadIntro()` ported: GREET (written "Hiii! I'm Nova! What's your name?"), NAME (catchName, ladders
   6 / 12 / 18 s, "say that again?", over-talk steer, refusal), CHAT (one exchange). Same LEAD_T numbers (cited in freeze4.html).
   She is shown live only when her Ditto picture flows (>= 10 pictures / s), the brain + voice are connected and the brain took the
   lead intro; else the red banner after 45 s (freeze4 READY_WAIT_MS) - never a silent start.
4. LEVEL DROP (replaces LIGHT) - the bar is armed when her bar invitation STARTS (freeze4 rule). Bar = standing nose - 0.25 x standing
   torso, from the body check's own frames ([CLI-FILL] 0.25 = brief, equals energy2 MV.lowShrink; no hips = 1.6 x shoulder width,
   MV.torsoPerSw; clamped to 0.94 of the picture). Nose under the bar for 0.2 s = gold flash + pop + chime + "SO LOW!" + her own
   live cheer (LEAD_GEN_E4 win: 2-5 words with the name as she heard it). Ladder from her invitation played out: 8 s "Lower, lower!"
   (once), 16 s "Woo! Let's dance!" (the pass, claims nothing), hard cap = freeze4's 43 s clock. Never stuck, never negative.
   Her own drop demo ("Like this!") is NOT in this build - see "Not done".
5. READY? - "Are you ready to dance?" (written line, her live voice + lips), brain step READY. A yes (yes/yeah/yep/okay/ready/sure,
   no "no/not/wait") in the first recognised words, or the big READY button = her baked "Yesss! Let's dance!" through her lips
   (`lead-baked e4_yes`); other words = her own live answer; 5 s silence goes on ("Woo! Let's dance!" if the drop did not already
   say it). Then her ear is closed for the dance (holdMicFor).
6. 3-2-1 - Energy OWN LEAD (song from 19.1 s, 3 2 1 on the song's pulse, DANCE! on the drop at 21.87 s), crossfade to the dance video.
7. DANCE - Energy Dance 2 / OWN v2: energy bar along the bottom of her panel = the score, FIRE, small move cards at the top of her
   panel; no stars, no combo on screen. Her voice in the air (her Ditto body is rendered by the pod but not shown): max 1 line / 18 s
   (plan 15-20 s), only on FIRE, the first move seen, back in the picture.
8. GOODBYE - crossfade back to her live body; "Wooow, <name>! You hit FIRE 3 times! Bye bye!" (true counts only).
9. RESULT - in the child's panel: 1-3 stars (min 1) + 2 fact chips (FIRE x n, the most-counted move x n).

## Proof
- `node test/low_beat_test.mjs`: ALL PASS (the test girl's real drop = win at 34.8 s; frozen-body / still-sway = "lower" at 8 s, pass
  at 16 s, no win; the 0.2 s hold; close mode).
- `test/proof/energy4.mjs`, offline (`?live=0`, recorded test girl): all 9 screens at 1920x1080, 1536x770 dpr 1.25, 1366x768, 390x844,
  0 page errors, panels moved 0. Play -> DANCE! 27.4-31.0 s offline (the stand-in answers at once; live adds her real reply times).
  Ladder run (frozen-body, READY button): "Lower, lower!" at 8.0 s, "Woo! Let's dance!" at 16.0 s, button -> "Yesss!".
  Evidence: `/home/claude/work/e4/ev/`, contact sheet `/home/claude/work/e4/screens.jpg`.
- Pod run (RunPod balance 7.82 >= $5 -> RunPod; 4090 EU-RO-1 was sold out twice, the create was retried, no pod made by the
  failed tries): pod cnkof0ostihs8w, Ditto speed p95 63.7 ms / 0 late / 0 underruns, **VERDICT PASS**, 7.6 min, balance 7.82 -> 7.70
  = $0.13. All 9 screens; she greeted live, the child said "Hi Nova, my name is Shukey." -> her answer "Hi Shukie, I'm happy you're
  here!" (no question, so the page went straight to the bar - freeze4's own backup); her bar line "You see that gold bar shining under
  your head? Go low and squat under it."; the recorded girl's real drop 2.8 s after the bar (cheer held until her line played out)
  -> "Yes! Under it, Shukie!"; "Are you ready to dance?" -> child "Yes, I am ready" -> baked "Yesss!" through her lips; Play -> DANCE!
  40.0 s; 4 air lines (24, 55, 95, 135 s of the song); goodbye "Wooow, Shukey! You hit FIRE 3 times! Bye bye!"; 3 stars.
  Session energy4-20261207-091120-qg1bry: 174 lines, 0-186 s, ended "pagehide after end", audio_ok, fps median 5.5 (pod Chrome WASM), errors 0.
  Recording with sound: `~/Downloads/nova-energy4-1207-pod-run.mp4` (182 s, mean -17.1 dB); frame sheet + mouth strip in
  `/home/claude/work/e4/go-cnkof0ostihs8w/` (lips open on the greeting's words, closed after).
  Found and fixed after the run (not re-run on a pod): (a) her own extra answer "Awesome, let's do this together!" was said in the
  3-2-1 - the child's full turn arrived after the fast yes; now the page drops it (Energy OWN 'late' drop) and, energy4 only, the brain
  drops a queued answer to the child when the page takes the turn; (b) the "Talking" pill stuck on the energy bar in the dance - no pill
  in the dance now.

## Lip gate (skill ditto-lips)
The new drop clip was NOT made: there is no fal key in `~/.maya/host.env` (the only allowed place), so $0 was spent on fal. Done
instead ($0): `gold_gate.py pre` on the source frame (her calm body, frame at 2.64 s): PASS, face 249 px, lipcheck FIX FIRST on
face sharpness (Laplacian 17 @300 px). The talking body is the existing Freeze v4 one (`nova_talk_calm_closed.mp4`): `gold_gate.py body`
PASS, jitter 0.07, open 0.0 % (lipcheck FIX FIRST: her face is small in the full body). No take gate was run on the live cut: her
face in the 1280x720 proof is ~100 px (the tool's numbers are noise under 120 px) - judged by the mouth strip only.

## Not done / open
- Her own drop demo clip (fal Kling) - blocked by the missing fal key. The page and the brain need no change to add it later except
  the Ditto bank (DITTO_BANK motion bank exists in ditto_server.py) and one "Like this!" step.
- Not played by a real child or on a real laptop/phone yet.
