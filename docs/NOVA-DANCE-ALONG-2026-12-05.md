# Nova Dance Along - first build (2026-12-05, plan option B, built under a 1-hour deadline)

Plan: `docs/NOVA-DANCE-GAME-PLAN-2026-12-05.md` option B ("Dance along"). Page: `beta/dance.html`. Freeze is not changed.

**Music licence:** the song in Refael's video may be commercial. Fine for private testing only; a product needs licensed or
original music.

## What is in the repo
| file | what |
|---|---|
| `media/nova-dance-along.mp4` | the web copy of `Nova_dance_full.mp4` (original kept untouched outside the repo): 1280x720 H.264 CRF 27 + AAC 128k, faststart, 150.65 s, 17.5 MB |
| `media/nova-dance-ref.json` | Nova's pose, 5 frames a second, 753 frames, kp.js play-recording format. Centre crop only (`crop=800:1080:560:0` of the 1920x1080 video = Nova alone, the two girls cut away), extracted with `tools/dance_extract.mjs` = the page's own detector (MoveNet Lightning, tfjs 4.20.0, pose-detection 2.1.3, smoothing on; `beta/lib/play.js createSource`) |
| `beta/lib/dance-game.js` | the judge (pure, Node-testable): beat grid, mirror, segment angles, gold / silver / nothing |
| `beta/dance.html` | the page = a copy of `beta/freeze4.html` (6ac83f0) with the GAME swapped. Intro (live LEAD intro on Ditto), ready gate, voice bridge, lights, ending (`endingTL`) are Freeze's code, unchanged |
| `tools/dance_extract.mjs` | offline pose extractor |
| `test/dance_along_test.mjs` | judge test on real tracks (no browser) |
| `test/proof/dance_along.mjs` | headless page check, `?nopod=1`, Chrome fake camera = a video file |
| `docs/evidence/dance-along/` | screenshots + page logs of the checks |

## Beat grid (measured)
Spectral-flux onset strength of the video's own audio (22.05 kHz, hop 256), autocorrelation 70-180 BPM, then a comb search
over the whole track: **99.4 BPM, first beat 0.51 s**. Loudness per 2 s: song body rms 0.11-0.15; quiet blocks (rms < 0.10)
at 0-21 s (intro), 58-60, 74-78, 106-108 s, outro from 144 s.

## Game rules (all [CLI-FILL] unless marked measured - QUESTION for Refael's play)
- Scored part 22-143 s, every 2nd beat (1.21 s apart) = 101 beats, of which 83 have a big shape of Nova's (the other 18 are
  not scored and never break a streak).
- Compared: upper arm, forearm, thigh, shin, both sides, as angles; Nova mirrored (x -> 1-x, left <-> right), because the
  child copies her face-to-face. Big shape = a segment >= 55 deg (arm) / 30 deg (leg) from hanging down.
- Gold: every big segment within 30 deg and the mean within 28 deg. Silver: every big segment within 50 deg. Else nothing
  shown. The child's best frame from 0.15 s before to 0.45 s after the beat. The child must be moving (some segment turned
  >= 25 deg in the last 1.6 s): a still child gets nothing.
- Gold = Freeze's gold flash + burst above the head + a ding rising a semitone per gold in a row; 3 in a row = fire (Freeze).
  Silver = a soft cyan burst + soft chime. Nothing = nothing.
- Her voice: muted in the song; one short line per music break (14-20 "Big arms, ready?", 58-60 "Big arms!", 74-78
  "You're on fire!", 106-108 "Copy my legs!"), asked 2.3 s before the break (measured ask -> heard 1.85-2.69 s,
  NOVA-GAME-LINES-2026-12-03) with a deadline (`sayBy`), the video's music ducked to 35 % while she speaks. English only.
  "You're on fire!" is said whatever the score - QUESTION: make it fact-fed (truth-gate) in the next round.
- Ending: Freeze's `endingTL` (gold count line, "Did you have fun?", one answer, goodbye) + the medal screen with the gold
  and silver counts.

## Checks run (no pod, 2026-12-05 07:20-07:40 UTC, this machine: 2 CPUs, headless Chrome, software WebGL)
83 scored beats each (18 more not scored: no big shape of hers).

| check | child | gold | silver | nothing | fire (3 in a row) |
|---|---|---|---|---|---|
| judge only, `node test/dance_along_test.mjs` | the girl, mirrored, in time | 23 | 15 | 45 | best streak 3 |
| judge only | the girl's frame held still | 0 | 0 | 83 | - |
| judge only | Nova's own track mirrored (ceiling) | 82 | 0 | 1 | - |
| page `?nopod=1&replay=dance-kid-mirrored` (`replaykid-*`) | the girl's recorded track, started with the song | 19 | 13 | 51 | on at 74 s and 140 s |
| page `?nopod=1`, fake camera = a still picture of the girl (`still-*`) | live MoveNet on a still child | 0 | 0 | 83 | - |
| page `?nopod=1`, fake camera = the girl's video (`match2-*`) | live MoveNet | 1 | 5 | 77 | - |

The last row is NOT a fair match: Chrome's fake camera starts its file when the camera opens, not with the song, so the girl
ran 1-3 s off the music (seen on `match2-t95.png`: she claps while the video girl has her arm up), and on this 2-CPU machine
with software WebGL MoveNet gave about 3-4 pictures a second (15 beats had no child picture at all). The replay row is the
same girl, same detector (offline), on the song's clock: the page's judge, lights and counter work as the Node test says.
The page, the video with its music, the 4 break windows ("window open/close" in the log, one line each), the fire at 3 gold,
the medal screen (gold + silver count) were seen in the screenshots.

## Not done / known gaps
- No pod check (deadline). The intro and the ending on the live Nova are Freeze's code paths but were NOT run on this page.
  The pod boot (`tools/pod/nova_final_pod.sh`) does not yet deploy `beta/dance.html`, `beta/lib/dance-game.js` or the two
  media files, and the on-pod proof only opens freeze4.
- The intro/ending are copied, not shared: next step = move them out of freeze4.html into a shared module.
- The test "child" is the girl on the right of the same video; she does NOT copy Nova move for move (at 75 s Nova points,
  the girls rest hands on knees), so her score is a partial match, not a ceiling.
- Hebrew game lines; learn-first part (plan A); phone layout; the kids in the video (open question in the plan).
