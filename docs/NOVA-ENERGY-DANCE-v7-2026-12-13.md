# Nova Energy Dance v7 + real-world hearing/picture + text input (2026-12-13)

Approved by Refael ("do all", "add text input to all games"). Branch `nova-lead-fast`.

## Job 1 - beta/energy7.html = the Freeze intro, kept simple
- The page IS `beta/freeze4.html` (same LEAD intro, Ditto wide body in her room, split screen, READY REVEAL, ladders, NF_LIVE2 path,
  `freeze4-flags.js`). Only changes: brain `?intro=page-energy7` (pod/rt_lk.py `LEAD_CORE_E7` / `LEAD_STEP_E7` / `LEAD_GEN_E7` = the energy4
  gold-bar text + the fact "you two dance a big, FAST dance together", said in her own words where Freeze brings the light); the shoulder
  light becomes GO LOW (`beta/lib/low-beat.js`, 0.2 s nose under the bar, close mode = shoulders, 8 s "Lower, lower!" + bar up, 16 s on);
  her own cheer with the name + "ready for our big fast dance?" (GEN win / pass); Ready = her ONE answer (yes, any clear word that is
  not a no - "Rabbi" included -, the READY button, or 5 s quiet); 3-2-1; the energy6 dance (bar, FIRE, cards, SoulX moments in Freeze's
  face tile, goodbye, result) inside Freeze's panels. Freeze's own game code is not on the page.
- No energy6 body-check screen: the energy6 body check runs silently on every frame from the camera's first frame (bar height, calm
  level, close mode). The Play -> dance clock no longer pays 15-20 s for it.
- Fixes for Refael's play energy6-20261213-060328: no page name line (Freeze: her own answer), no fixed "Let's go" after her own answer,
  no baked lines at all (the only written lines are Freeze's greet / reask / again / noname / refuse + energy6's "Lower, lower!", all in
  her live voice), reply time = kid-stopped (or a typed / tap turn) -> her first sound on the page, one line per turn (shared/kid-input.js).

## Job 2 - steady in the real world (energy7 + freeze4)
- `shared/live-steady.js`: her live wide picture under 10 new pictures a second, or none for 450 ms = her local idle clip of the same
  room (framed with the match-cut numbers) crossfades in (300 ms), her voice goes on; back after 3 s at >= 14 a second. In the game the
  same watch fades her SoulX tile. Every switch = a `steady` log line. [CLI-FILL] all numbers (cited in the file).
- Hearing: noise suppression always on (freeze4 askPermissions); server VAD threshold `NOVA_VAD_THR` (default 0.35 = every earlier
  build; the e7 pods run 0.28, loud room `NOVA_ROOM_VAD_LOUD` 0.42 with the ROOM GATE); the turn's raw mic peak in every `kid_stopped`
  (page `kid-level` line); "🎤 Tap and talk" (pod `tap-talk`: the slice is transcribed if the voice detector made no turn of it); the
  READY button at Ready and a "👍 Yes!" chip under any yes/no question of hers; "You: <what she heard>" (freeze4's line).

## Job 3 - text input in every game (freeze4, energy7, energy6)
- `shared/kid-input.js` "⌨️ Type" under the camera -> `kidType` -> pod `kid-type` -> the same `you_text` / `nova:kid` and the same lead
  verdict path as a spoken turn; never a turn before her greeting; hidden (and blurred) in the dance; every typed turn logged (`typed`).

## Proof
- Offline: `python3 test/energy7_brain_test.py`, `node test/kid_input_test.mjs`, `node test/low_beat_test.mjs`, pages load headless with
  0 errors. Pod: `tools/pod/e7_proof.py` (E7_SCEN 1 normal, 2 cafe -15 dB + tap-and-talk, 3 weak network 1.5 Mbps/150 ms/2 % + a 6 s dip,
  4 typed, 5 freeze4 typed + cafe). Results: see the section below (filled after the pod run).

## Pod run 347hbacwsjde0j (2026-12-13, commit b96e05a, Ryzen host speed p95 136 ms, 23 min, $0.38) - then STOP (founder)
| # | condition | result |
|---|---|---|
| 1 | normal | PASS: name heard, bar win, Ready by voice, dance, goodbye, 3 stars. Reply NAME 1.76 s, READY 1.85 s. Play -> DANCE 55.3 s |
| 2 | cafe -15 dB | PASS: name heard through the cafe bed, Ready via Tap and talk (the voice detector also caught it). Reply 1.78 / 2.08 s. Play -> DANCE 52.0 s |
| 3 | weak network | NOT RUN: harness bug (throttle set before the page loaded, the 17 MB preload never ended, Play was clicked on a not-ready page). Fixed after the run, not re-run |
| 4 | typed name + yes | PASS: both typed turns took the spoken path. Reply 1.88 / 2.60 s. Play -> DANCE 43.4 s. Her picture froze once (pod host): fallback to her clip at 22.4 s, live again 14.4 s later (2 logged switches) |
| 5 | freeze4 typed + cafe | PASS: typed name, chat by voice through the cafe, shoulder win, game. Reply 1.65 / 1.95 s. Face tile fallback 3.8 s. One cafe phrase taken as a child turn in the game |
- Her words (live): the NAME and CHAT answers react to the child ("Shuki! No way, hi!", "Dancing! Ha! A magic light's on your shoulder"), but in runs 2 and 4 her LED lines (gold bar / win) ignored the stage note and repeated a hello ("Hi Shuki, I'm happy you're here." twice, "Nice to meet you, Shuki."); run 1 was right. Fixed after the run (out-of-band led lines with the caught name + the child's words; the yes answer = one led "let's go!" line) - NOT re-run on a pod.
- Recording vs log: her voice in the recording sits within 0.05 s of the page log (no recording lag). The logged reply time counts from the voice detector's end of turn; from the child's real last word to her first sound the recording shows ~2.8 s (run 1 READY: log 1.85 s).
- Talk body motion (frame diff, 10 fps, lower 60 % of her pane): 0.09-0.26 vs 9.2 for the dance video = a near-still body; only the lips move (Freeze calm Ditto body). Not changed.
- Play -> DANCE includes the pod Chrome's 8 s warm-gate cap (it shows her at 13-16 fps); Refael's laptop passed the same gate in 2.5 s (freeze4-20261213-055223).
- Recordings: ~/Downloads/nova-e7-1-normal.mp4, -2-cafe, -4-typed, -5-freeze4-typed-cafe; sheets /home/claude/work/e7/sheet-*.jpg.

## Fix round 2-6 after "it's shit" (2026-12-13, offline only - NO pod; fix 1 = her moving idle body waits for Refael's pick)
- 2 Alive answers (pod/rt_lk.py, energy7 only): LEAD_E7_STYLE / LEAD_E7_NEVER / LEAD_E7_EXAMPLES replace the energy4 style, NEVER-SAY and
  example blocks (intro arc + WAIT/TRUTH/NAME/DIRECTOR laws word for word): 1-2 short sentences (6-16 words), never one word, echo the
  child's own word, excitement in the text, 6 examples at that length, every banned praise paired with a replacement. Led lines: out of
  band + "NEVER greet again" (the repeated "Hi Shuki, I'm happy you're here"), checked in test/energy7_brain_test.py. Freeze v4 prompt
  byte-identical to 1c41a13 (sha pinned in the test). No shoulder line left on the energy7 page / step-line fallback.
- 3 Speed: her instant reaction at the child's REAL last word - nova-bridge watches the mic level (nova:kid-quiet, 0.34 s after the last
  word) and shared/smart-react.js decides by the nova-smart-reactions rules (>= 1.2 s of voice, not the name turn, not Ready, not twice
  running, >= 8 s apart; shimmer s_ooh/s_mmhm/s_uhhuh/s_mmm + a nod); energy7 turn silence 450 -> 350 ms (NOVA_E7_TURN_SILENCE_MS);
  reply-time now from the last voiced mic buffer (clock 'last-word', serverLagMs, msFromServer). test/kid_voice_test.mjs.
- 4 Voice pick: /home/claude/work/voice-pick/A.mp3 shimmer, B.mp3 coral, C.mp3 marin (tools/e7_voice_pick.py; all three are realtime voices).
- 5 Start: attach with the camera step, clip check from Play, camera beat 0.8 s, warm cap 3.5 s from her live body's arrival, reveal flow
  0.3 s, greeting asked as the entrance starts. Offline (?live=0 stand-in with pod-measured delays, `node test/proof/energy7.mjs`):
  Play -> reveal 7.5 s (pod 12.4 s), Play -> dance 54.3 s WITH a full chat exchange (~10 s) that pod run 1 skipped (~44 s like-for-like vs
  55.3 s). ~30 s needs a design choice (QUESTION for Refael): cut her bar line short when the child is already under (pod run 1 held the
  praise 6.5 s), and/or start the 3-2-1 on the yes with her "let's go" inside it (~4.7 s).
- 6 Weak wifi (not run): tools/pod/e7_proof.py throttles a loaded page only, shapes WebRTC with tc netem when allowed, always restores.
- Needs the pod proof: her real answer length/energy with the new prompt, no hello on the bar/win lines, the 350 ms turn end (no split
  names), the instant sound on a real mic (kid-quiet thresholds), the real reply time (last-word clock), Play -> dance live, scenario 3.

## Voice pick: coral (2026-12-13, Refael by ear - /home/claude/work/voice-pick/B.mp3; offline only, NO pod)
- Live: pod/rt_lk.py `lead_voice(variant)` - energy7 = `NOVA_E7_VOICE` (default coral), same LEAD_CORE_E7 excited "Voice:" line, same
  LEAD_SPEED 1.05. Freeze v4 and energy4/5/6 keep LEAD_VOICE (shimmer). ?voice= still overrides. Test: test/energy7_brain_test.py.
- Fixed sounds energy7 plays: only her 4 instant listening sounds (shared/smart-react.js REACT.clips: s_ooh, s_mmhm, s_uhhuh, s_mmm);
  the page bakes no line through her lips (no leadBaked), the hum1-3 path is off under lead, the freeze2 sting is never called.
  Re-made in coral with B.mp3's style (tools/e7_coral_voice.py, gpt-4o-mini-tts, peak -6.8 dB like the originals) into
  audio/energy7_coral/ (same names; audio/react/s_* kept for the other games); checked from Play with the body clips (red banner if
  missing). Lengths 0.60-0.86 s, s_ooh 1.10 s (shimmer 0.37-0.68 s) - the mic is held for the clip's length. QUESTION: the realtime
  coral on the pod sounds close to, not identical with, the gpt-4o-mini-tts coral of B.mp3 and these clips.

## Camera check after the intro (2026-12-13, Refael: "the camera check isn't needed before the intro, it's needed for the game"; offline)
- New order: Play -> camera + mic (one question, pose runs) -> Nova (no camera beat, READY_BEAT_MS 800 -> 0) -> hello / name / chat (the
  standing height measured silently for the gold bar; no good frames = close bar under the shoulders, as before) -> gold bar -> her
  cheer ONLY (LEAD_GEN_E7 win / pass, no question, never cut) -> CAMERA CHECK (screen 6-check, cameraCheck(): energy6 createBodyCheck,
  knees held 1.5 s = pass, close mode after 15 s; hint on the camera; her live "step back so I see your knees" = LEAD_GEN_E7 back, at most
  2, 8 s apart, only after the cheer played out; 30 s cap = close mode [CLI-FILL]) -> her Ready question (ready / readyclose) -> Ready ->
  3-2-1 (not on the yes) -> dance. The dance's calm / base frames / close mode come from this check.
- Offline headless (?live=0): Play -> Nova speaks 6.6 s; check 4.9 s (pass, 0 nudges; mostly waiting for her cheer to play out);
  Play -> dance 57.6 s (pod lead-in). Tests: energy7_brain_test (GEN lines + page order), kid_voice, kid_input, low_beat ALL PASS;
  test/proof/energy7.mjs now fails on a wrong order. Not run: the nudge / close-mode path (the recorded kid is fully in frame).
