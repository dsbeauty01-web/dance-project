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

## Evidence
See the section "Pod run" below (added after the run).
