# Energy Dance - rebuild from scratch: full plan (2026-12-06) - PLAN ONLY, no build before Refael's go

## Why rebuild (Refael's play, pod r3wnvqqusrlbbh, 2026-12-06 03:58 UTC - logs in /home/claude/work/energy-play/play5/)
| # | what Refael saw | what the log shows |
|---|---|---|
| 1 | "she sounds depressed in the intro, needs to be faster" | first sound 3.3 s after Play; the live voice (OpenAI shimmer) stays calm whatever the prompt says |
| 2 | "she barely hears and is slow to respond" | his name: 1st try heard as "Kafi" and dropped as noise, 2nd try "Rafi" -> 2 turns for one name; she answered a noise ("Every word! What's your name?") and asked his name twice; café noise: 2 more pieces dropped |
| 3 | "you don't track anything, nothing works" | he sat close to the laptop: only head and shoulders in the camera, so SWING / GO LOW / SKY all "nice try"; the game started anyway - nothing checked that his body was visible |
| 4 | "the game is not set at all" | move school = 3 x "Ooh, nice try!"; no feedback that told him what to do |
| 5 | "the layout is bad" | screenshot: Nova video and his camera in two plain halves, small meter, "nice try" card over the middle |

Refael's decisions (chat, 2026-12-06): skip the live talk before the dance; a short BAKED intro (made in advance, Ditto or
SoulX) before the music; rebuild the whole game: UX/UI, intro, game, energy meter, scoring, colours; test it.

## 1. The new game in one breath
Tap Play -> "Step back!" body check -> Nova's baked 15 s intro (fast, excited, shows the 3 moves) -> the dance (2:30) with a
big energy meter, move bonuses and FIRE -> a baked outro picked by the score -> result screen with stars and Play again.
No live AI voice, no listening: nothing to mishear, nothing slow, and it runs in the browser alone (no GPU machine per play).

## 2. Flow and timing (about 3:15)
| # | screen | time | what happens |
|---|---|---|---|
| 0 | START | until tap | big Play button, Nova poster, "Stand where I can see your whole body" |
| 1 | BODY CHECK | 3-15 s | camera full screen with a glowing outline of a body; text + Nova voice (baked): "Step back so I can see your feet!"; turns green when shoulders, hips, knees and ankles are seen for 1.5 s; if the child is too close/far it says which ("A bit further!" / "Come closer!"). The game NEVER starts without this |
| 2 | BAKED INTRO | ~15 s | full-screen video of Nova, lips baked, high energy: "Hiii! I'm Nova! Let's DANCE! Three moves: SWING... GO LOW... and SKY! Ready? Go!" - each move word shows Nova doing it (cut from her dance video) |
| 3 | THE DANCE | 2:30 | the dance video + the child's camera + meter + bonuses (section 4) |
| 4 | BAKED OUTRO | ~6 s | one of 3 baked clips chosen by stars (1, 2 or 3 stars): "WOW, you're on FIRE! See you next time!" |
| 5 | RESULT | until tap | stars, FIRE count, best move counts, "Play again" and "Home" |

## 3. The baked intro and outros (made once, offline)
- Voice: ElevenLabs v3 expressive voice (tags like [excited]) - the live OpenAI voice cannot be made truly excited; the
  baked voice can, and Refael picks it by ear from 2-3 takes before anything else is made. QUESTION: which voice.
- Lips: Ditto offline on her calm talk body (the same clip the live intro uses), at knees-up framing (zoom <= 1.3x per the
  Ditto skill) so her face is ~200 px - full body gives so-so lips. Gold gate checked (lipcheck) before Refael sees it.
  SoulX is the fallback (face only) if Ditto knees-up fails the gate.
- Intro script (~15 s, Refael approves the words first): "Hiii! I'm Nova! Ready to dance with me? Three moves - SWING!
  GO LOW! And... SKY! Let's go!" with 1.5 s move clips cut in on each move word (voice continues over them - OK here
  because it is a produced video, not a live face).
- 3 outros (~5 s each): 3 stars "WOW! You were on FIRE! See you tomorrow!", 2 stars "So much energy! Again?", 1 star
  "That was fun! Let's dance again!". Never negative.
- Cost: TTS < $1, one pod for Ditto ~20 min ~$0.30. Files go in media/ and are served by the page.

## 4. The dance screen (layout, colours, meter, scoring)
Layout (landscape laptop/TV; phone later):
- Left 58 %: Nova's dance video (the two girls stay - party), full height, rounded corners.
- Right 42 %: the child's camera (mirrored), with the body glow on the joints (gold), full height.
- Between them: a tall ENERGY METER (vertical bar, 70 % of the height): warm orange -> gold -> white-gold; at 100 % the bar
  bursts into FIRE (flame animation, confetti over the child, screen pulse on the beat, "FIRE!" word).
- Top centre: 3 stars that fill during the song (star 1 at 40 % of the song spent in gold or better, etc.) - kids see
  progress, no numbers.
- Bonus pops: when a taught move is done, the move word (SWING! / LOW! / SKY!) pops over the child with sparks, +a
  count chip in the corner (SWING x6).
- Colours: Nova purple (her world) on the left; gold = the child's energy; orange/flame = FIRE; never red, never grey
  "fail" states. Fonts as Freeze (Baloo 2 / Nunito).
- Kept from today: the meter maths, calibration, the 3 detectors (tuned on a real recording first - section 6).

Scoring:
- Energy = joint speed of visible joints / shoulder width, per second (real frame times), median-filtered (from v2 plan).
- Calibration: calm from the body check (child standing), full effort from the first 15 s of the song.
- Stars: share of the song the meter spent >= gold (1 star 20 %, 2 stars 40 %, 3 stars 60 % - QUESTION, tune on recordings)
  + 1 bonus star chance from FIRE x2. Max 3 stars.
- If the body is lost for > 2 s during the song (child walked too close/out): the meter pauses and a small "Step back!"
  hint shows - no score lost, no voice nagging.

## 5. Sound
- The song from the video (private testing only - commercial music, see the dance-along doc).
- Short baked cheers in Nova's baked voice in the 3 quiet gaps (58-60, 74-78, 106-108 s), chosen by what the child did
  ("Big SWING!", "So LOW!", "FIRE!"); ducking the song to 0.30.
- A tick on each bonus, a whoosh on FIRE.

## 6. How it gets tested BEFORE Refael sees it
1. A real recording first: Refael (or anyone) 60 s at 2.5 m on a laptop camera: stand, swing, go low, arms up, dance,
   then sit close to the laptop (like his play). All thresholds are tuned on it; the body check must refuse the "sitting
   close" part.
2. Offline tests: detectors, meter, stars, body-check gate on that recording + Nova's own track + still clips.
3. Headless page run with the recording as the camera, synced to the song: screenshots of every screen, looked at.
4. Refael plays it on a private link (no public Pages while the song is commercial); no GPU machine needed per play.

## 7. Hearing and speed problems in the live Nova (Freeze) - separate list, not part of this build
From this log: name needed 2 turns ("Kafi" dropped), she answered a noise, first sound 3.3 s. Proposed for Freeze
(separate approval): accept a name when either ear hears a name-shaped word; do not answer a turn the gate marked as noise;
café test with a real recording. Not in this plan's budget.

## 8. Build order and effort
| step | what | time | cost |
|---|---|---|---|
| A | voice takes for the intro (3 voices x 1 line) -> Refael picks | 30 min | < $0.50 |
| B | the real recording (Refael) + detector/body-check tuning | 1 h after the recording | $0 |
| C | page rebuild: screens 0-5, layout, meter, colours, scoring, cues, reaction bank, error screens | 2-3 days | $0 |
| D | 5 s test bake -> Refael's ear -> intro + 3 outros + ~15 reactions (TTS + Ditto knees-up), lipcheck gate | 3 h | ~$1-1.50 |
| E | tests (offline + headless), then Refael's link | 2 h | $0 |

## 9. Open questions for Refael
1. OK to drop the live talk entirely in this game (Nova does not hear the child here)? Live talk stays in Freeze.
2. Voice: ElevenLabs expressive (new) or keep OpenAI shimmer for the baked clips?
3. Keep the two girls in the dance video, or crop to Nova alone?
4. Can he record the 60 s test video (section 6.1)?

## 10. Review by a second agent -> changes (these override sections 2-8 where they differ)
| # | reviewer's objection | change |
|---|---|---|
| 1 | ankles-in-frame gate blocks most homes (laptop on a table, small rooms) and Refael himself | pass line = KNEES visible (ankles = bonus). After 15 s without it: "close mode" (arms-only scoring: SWING by shoulders, SKY, LOW = shoulder drop). Start screen shows a picture: laptop on a chair/floor, screen upright, stand 2 big steps back. Refael gets a one-line setup note with his link |
| 2 | still no cue WHEN to do a move during the song | upcoming-move cards (Just Dance style) slide in 2 beats before Nova does the move in the video (from her pose track: SWING ~0:28, LOW ~0:35, SKY ~1:43 and every later repeat found on the track), with a bright NOW flash |
| 3 | 4-6 year olds can't read; Hebrew audience | every hint is voice + picture, text is only a label; bake in English first (Refael tests in English), Hebrew bake = second step |
| 4 | "full effort" from the first 15 s is unfair and gameable | full effort = a fixed amount of movement per shoulder width (same for every child), raised only if a child goes past it; calm from the body check |
| 5 | 13" laptop from 2.5 m: halves too small | Nova video ~70 % of the width, the child as a large picture-in-picture (bottom right) with the gold glow, the meter as a thick bar along the screen edge, giant move words and stars. Mock-up photographed on a real 13" screen from 2.5 m before coding |
| 6 | no listening = "YouTube with a meter" | a bank of ~15 baked reaction lines triggered by what the camera sees (move done, FIRE, came back into frame, big jump), max 1 per 4 s, in the gaps and on events - she reacts to the child, she just doesn't hear. QUESTION 1 to Refael stays |
| 7 | excited voice on a calm body won't match; v3 varies | first bake ONE 5 s test line (2-3 voice takes), lipcheck gold gate + Refael's ear before all clips; budget 2-3 pod runs (~$1); SoulX fallback ready |
| 8 | public GitHub Pages = publishing the song | test on the Nova pod link or an unlisted private host, not public Pages, until the music is licensed/replaced |
| 9 | missing: consent, camera denied, preloading, pause/quit, tab switch, slow laptops, mobile, sound design | added to the build: consent gate (law 4), camera-denied screen, preload with progress (no blurry frames), pause/quit button, auto-pause on tab switch, fps check (drop pose to 15 fps if slow), sounds: countdown, bonus tick, star chime, FIRE loop; phone = later |
| 10 | one adult recording, too thin; 1 day too optimistic | recordings: Refael at 2 distances + a child 4-7 at home if possible (laptop on a table, one dim room); one run on a real cheap laptop; build estimate 2-3 days |
