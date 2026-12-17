# Nova Energy Dance v6 "on Ditto" (2026-12-12)

Plan approved by Refael ("ok approve go"): `/home/claude/work/nova-ditto-plan.html`. Branch `nova-lead-fast`. Page `beta/energy6.html`,
pod route `/beta/energy6` (`pod/rt_lk.py`, `?intro=page-energy6`). `?live=0` = offline test with the in-page stand-in (yellow TEST tag).

## Step 1 - lip + speed test of the purple-studio chest-up Ditto body (pod jk39vypp2mtuhl, 8.2 min, $0.12)
Body = `tools/pod/assets/nova_v5_talk_close_1080.mp4` (v5 round-4 input, from branch nova-v5-game). Tool: `tools/pod/lip6_test.py`
(`NF_PROOF_PAGE=lip6`). Evidence `/home/claude/work/e6/step1/`, `/home/claude/work/e6/go-jk39vypp2mtuhl/`.
| check | number | limit |
|---|---|---|
| gold_gate body | PASS, jitter 0.48, open 0 % | <= 0.6 / <= 1 % |
| face in source / on screen (contain, 1536x770 / 1920x1080) | 532 px / 213 / 299 px | >= 200 |
| Ditto per 0.4 s chunk (pod) | p50 53.6 ms, p95 194 ms (cold first renders) -> 0.13-0.48 s per 1 s; boot speed p95 71 ms, 0 late | < 0.7 s per 1 s |
| live take (face server recording, 35 s) | corr 0.66, 0 open frames in silence, 0 pucker, core silence 1.05, speaking jitter 1.24 | corr >= 0.5, 0 open |
| gold_gate take | BLOCK on pause jitter only: 3.28 (gold 1.55) | |

Why round 4 "did not land": the gold gate blocked it on jitter (2.09 / 3.53). The PAUSE jitter is the body itself - the raw body video
with no Ditto at all measures lip_jerk_silent 3.03 (face/head micro-motion, 52 blinks/min); Ditto does not add it (offline 2.67, live
3.28). The SPEAKING jitter 2.09 matches a cold first take (our cold offline render 2.03, warm 1.57, live 1.24). Lips themselves pass
(corr, mouth closed in silence). gold.json unchanged (needs Refael's OK). Note: lip6 configs B-E did not run (ditto_up.sh returned
"already ready"; fixed) - they were repeats of A.

## What the page does (plan screens)
1 start (v3 fixes kept) - 2 camera check - 3 hello (live, Ditto lips) - 4 name: "<name>? Hi <name>!" only when both transcripts agree
(brain NAME SAFETY, `leadSay(name, noname)`), else "Hi! I'm so happy you're here!"; the name in gold letters + sparkles only when
confirmed - 5 explain: the ENERGY bar slides in + fills 0.15 with a whoosh 2.6 s into her line ('energy' at 0.83 of the shimmer take,
whisper word times) - 6 gold bar: no demo, "See the gold bar? Get your head under it!" (close mode: under the shoulders, "Duck under
it!"), slides down onto the camera, real nose-under-bar 0.2 s = flash + pop + chime + SO LOW! + her live cheer; 8 s "Lower, lower!"
+ the bar slides up 30 %; 16 s "Woo! Let's dance!" - 7 Ready? (lean-in, READY button, yes/button/silence -> "Yesss! Let's go!") -
lights dim, her picture zooms into the dance video, 3-2-1 on the beats - 9 dance (energy bar, FIRE, cards, joint glow, sparks, SoulX
face moments) - confetti -> her body in 0.5 s - 10 live goodbye (true facts) with the stars filling - 11 result.
ONE ROOM: studio plate `media/energy5/studio_plate_close.jpg`, idle = the Ditto body itself (`media/energy6/nova_idle.mp4`), SoulX face
still `tools/pod/assets/nova_v5_halfbody_face_ref.png` (`NF_FACE_IMG`), dance video `media/nova-dance-along.mp4`.
ONE VOICE: shimmer everywhere; fixed lines `audio/energy6` (`tools/energy6_voice.py`) through her lips (`lead-baked`, keys e6_*).
Smart hums (h6_*): >= 1.2 s turns, not on the name turn, not twice running, >= 8 s apart, in the air (closed-mouth sounds).

SoulX moments (max 5, >= 20 s apart, never over a card [card on screen = showAt .. at + 1.5 s], 3-4 s): first move, first FIRE that
fits, FAST at 80.2 s (fastest 8 s window of her dance, joint speed from `media/nova-dance-ref.json`: 0.443 vs 0.17-0.27 in 60-76 s;
asked 70.25-71.6 s), back in frame, LAST asked 145.1-145.9 s (the only free stretch in the last 15 s). Fixed moments keep their slot.

Errors fixed: name safety back; pause mutes her voice (bridge curtain) + freezes her body/face/idle + stops the intro clocks;
picture-flow check before the reveal (red banner); amber "Nova is reconnecting..." when her live body stops (goodbye waits 2.5 s);
reply time logged every turn (`reply-time`, kid-stopped -> her first sound).

Reply-time cuts: server turn silence 450 -> 400 ms (`NOVA_TURN_SILENCE_MS`, rt_lk.py; earlier builds 450 with LIVE2 / 600);
browser playout delay 0 (live2 flag, kept); minimal reasoning (NOVA_RT_EFFORT=minimal, kept). Ditto prime NOT lowered (26):
docs/NOVA-LAUNCHER measured 35 -> 27 = ~0.1 s gain with late chunks / underruns and a Gold pause-jitter BLOCK.

## Proof
- `node test/low_beat_test.mjs`: ALL PASS (new: close mode under the shoulders, bar raise).
- `test/proof/energy6.mjs` offline at 1920x1080, 1536x770 dpr 1.25, 390x844 dpr 2 (+ pause, frozen child + READY button, close
  child): all 11 screens, panels moved 0, child camera 40 % (laptops) / 50 % (phone), 0 page errors after the fix.
- Pod run 1 `lh2k19moiliaom` (8 min, ~$0.12): VERDICT PASS but found: the brain refused the e6_ keys ("Yesss! Let's go!" silent),
  cheer used an unconfirmed name ("Shooky"), goodbye showed the amber line 0.7 s - all fixed (d9e8041). Ditto in-game take corr 0.72, jitter 1.65.
- Pod run 2 `zad7t43eybof6b` (8 min, ~$0.12), commit d9e8041: VERDICT PASS, all 11 screens, 0 errors, wide-lost 0. Name "Shuki" heard as
  "Shooky" by the 2nd transcript -> not confirmed -> "Hi! I'm so happy you're here!", no gold name, nameless cheer "YESSS! So low!";
  gold bar: real win 0.4 s after her line; "Yesss! Let's go!" through her lips; Play -> DANCE! 45.5 s; reply time NAME 2.68 s, READY 1.65 s;
  SoulX moments: first move (40.0 s), fast part (70.3 s), last one (145.1 s) - face on 1.6-2.6 s after asking, 0 over a card; goodbye
  "Wooow! You hit FIRE 3 times! And you went SO low! Bye bye!", 3 stars. Ditto in-game take: corr 0.70, jitter 1.76, 0 open frames;
  pause jitter 2.92 (body). Face server: 0 voice holes, 15 underruns, 0 late wide chunks.
  Recording: `~/Downloads/nova-energy6-1212-pod-run.mp4` (192 s, -17.1 dB). Sheets: `/home/claude/work/e6/screens.jpg`, `pod_recording_sheet.jpg`.

## Open
- Pause jitter (gold gate) = the body's own motion; a calmer body would need a new bake + Refael's OK.
- Name safety is strict: "Shuki" vs "Shooky" (two transcripts) = not confirmed -> no name in the whole game (pod lh2k19moiliaom).
- Face moments: 4 of 5 fit in a typical game (20 s gap + cards).

## Fix round (founder "FIX IT", 2026-12-12)
1. SoulX face: was a 460-480 px box top-left (face ~210 px) over her dance -> 29 % of the panel height, TOP-RIGHT (the emptier corner,
   measured), soft edges: box 223 / 313 px, face 102 / 143 px at 1536x770 / 1920x1080. Never over a card on screen (measured overlap:
   none on laptops, so the card time rule only applies on phones) -> the FIRE moment now fits (offline 4 of 5, pod run 4: 4 of 5 incl. FIRE).
2. Talk body: 100 % -> 94 % of the panel height (studio above). lipcheck face on screen 214 -> 201 px (1536x770), 300 -> 282 px
   (1920x1080); gold_gate pre PASS. 94 % is the floor of the >= 200 px law with this chest-up body; a real waist-up needs a new body.
3. Name: two ears that SOUND the same agree (pod/rt_lk.py name_sound / lead_name_match; test/name_sound_test.py ALL PASS); the
   spelling comes from the clearer ear (higher transcript confidence). Pod run 4: "Shuki" / "Shooky" -> confirmed, gold SHUKI, "Yes Shuki!
   I see you!", goodbye with the name.
Pod runs: bla1v910s5ny3o (EPYC 7352 host, Ditto p50 8.7 s per chunk - void; the launcher now has a speed gate for this proof),
wkol8wmn4z51ze (same slow host class, speed p95 183 ms at boot but 728 underruns in the game): VERDICT PASS, but reply 4.7-10 s and her
own early answer "Hi Shooky, I love that name!" leaked before the written name line - host load; run 2 (Ryzen 7950X) had 1.7-2.7 s.
Recording: ~/Downloads/nova-energy6-1212-fix-pod-run.mp4.

## "Fix her" round (2026-12-13)
- Talk body: the same Ditto body zoomed out to 72 % of the panel on the studio plate, one shared floor gradient (no box seam). Face on
  screen 201 -> 154 px at 1536x770, 282 -> 216 px at 1920x1080 (= 20 % of the panel; lipcheck FIX band 150-200, gold_gate pre PASS).
  No waist-up studio VIDEO exists and there is no fal key in host.env: option (b) would be a frozen still.
- Name: in GREET / NAME the brain never answers the child's turn by itself (lead_e6_hold: waits up to 4 s for the page, else drops it);
  her cheer and prompt use the confirmed spelling or no name (lead_e6_win). test/name_sound_test.py ALL PASS.
- Pod tidf5vstyieyp3 (Ryzen 7950X, speed gate p95 <= 120 ms: 65 ms, 9 min, ~$0.13): VERDICT PASS, 11 screens, wide-lost 0, 13 underruns,
  0 voice holes. Reply: NAME 3.34 s, READY 1.49 s. SoulX moments 4 (first 24.1 s, FIRE 44.1 s, fast 70.3 s, last 145.1 s), 0 over a card.
  Name: the 2nd ear gave no transcript for "My name is Shuki." in 0.52 s -> not confirmed -> no name anywhere (no "Shooky", no early
  answer). In-game Ditto take: corr 0.69, 0 open frames, core silence 1.06, jitter 1.80, pause jitter 3.15 (body). Session
  20261213-024803-yxzb9m (208 lines, ended). Recording ~/Downloads/nova-energy6-1213-fixher-pod-run.mp4.

## QA with 6 mock children (2026-12-13)
Pod cg7a82nn8l1na4 (p95 139 ms; 3 slower hosts rejected by the speed gate first), E6_SCEN=1-6 + offline harness (+ phone 390x844).
| # | child | live | offline |
|---|---|---|---|
| 1 | happy (name, under the bar, yes) | PASS: "Shuki" confirmed by both ears, used all game, 4 face moments | PASS |
| 2 | silent | PASS: re-ask at 6 s, quiet wait, "Hi! I'm so happy you're here!", Ready goes on after 5 s | PASS |
| 3 | never goes low | PASS: "Lower, lower!" + bar up at 8 s, "Woo! Let's dance!" at 16 s, 1+ star | PASS |
| 4 | too close | PASS: close mode, bar under the shoulders, "Duck under it!", arm dance | PASS |
| 5 | "No" then READY | PASS: her kind answer, button kept 12 s, button = go | PASS (after the fix) |
| 6 | tab hidden x2 + 5 s out of frame | PASS: pause/resume x2, "There you are!", 3 stars | PASS |
| 7 | phone 390x844 | - | PASS |
Fixed: name check waits for the 2nd ear (2.2 s max); "no / not ready" keeps the READY button 12 s; 0.4 s amber flash after a resume
-> 2.5 s grace (offline only, not re-run on a pod). Live reply times: NAME 3.0-3.7 s, READY 1.9-2.6 s (median 2.8 s).
Recordings ~/Downloads/nova-e6-qa-1..6.mp4 (sound), nova-e6-qa-7-phone-offline-nosound.mp4; sheet /home/claude/work/e6/qa_sheet.jpg.
