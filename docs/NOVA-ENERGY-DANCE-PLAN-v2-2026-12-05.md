# Nova Energy Dance - full plan v2 (2026-12-05) - PLAN ONLY, no build before Refael's go

Base: Refael's plan "Energy Dance" (2026-12-05) + his ask: a better intro on **Ditto** where Nova shows the moves first
(swing, go low, hands on knees ...), short, before the big dance. This doc adds what his plan did not cover: the intro,
the move teaching, where each move comes from, the studio transition, timing, risks, tests and cost.
A second agent reviewed v1 of this doc and tried to break it; its objections and the answers are in section 12.

---

## 1. The game in one breath
Nova greets the kid live in her room (Ditto, full body), takes them to "the studio", shows 3 moves for a few seconds
each, the kid tries each once, then they dance her full song together. The camera rewards **energy and big shapes**,
never exact steps. Nobody can lose. About 4 minutes.

## 2. Flow and timing (target 4:30, hard cap 5:00; HELLO needs ~40 s because her live answer takes 3.7-4.8 s per turn, freeze4.html lines 586-587)
| # | phase | time | screen | Nova | kid |
|---|---|---|---|---|---|
| 1 | HELLO | 0:00-0:40 | her room, Ditto full body, lips live | name, 1 reaction, "ready to dance?" | talks |
| 2 | TO THE STUDIO | 0:40-0:44 | magic wipe from her room to the purple studio (the dance video's set) | "Come to my studio!" (voice in the air) | - |
| 3 | MOVE SCHOOL | 0:44-1:24 | 3 moves x ~13 s each (see 3) | voice only over the move card, never over a moving body | copies each once |
| 4 | WARM-UP (calibration) | first 22 s of the song (its intro) | free dancing measures the kid's full effort; no score yet | one line: "Show me your wiggle!" | dances |
| 5 | THE DANCE | 1:24-3:54 | full dance video 2:30, energy meter, bonus sparks for the 3 moves | short cheers in the air, never over the chorus | dances |
| 6 | BYE | 3:54-4:30 | back to her room, Ditto lips live | Freeze's ending: 1 real moment + stars, "did you have fun?", one answer, then goodbye (a statement, not a question) | talks |

Refael's original 40 s + break + 40 s + YOUR MOVE flow is kept as **version 2** (section 10): the first build plays
the dance once, start to end, because the video is one continuous song and cutting it mid-song sounds broken.

## 3. MOVE SCHOOL - how Nova shows the moves (the new part)
Three moves only (more is too much for a kid before a song). Each move:

| step | time | what |
|---|---|---|
| name it | 2 s | big word card ("GO LOW!") over a still frame of Nova in the pose + her voice says the word |
| show it | 3-4 s | the clip of Nova doing it, normal speed, silent (no voice while her body moves - a talking voice over a non-talking face looks dubbed), the song's beat as a soft click |
| your turn | 5 s | kid's camera big, gold ring, the move's light cue on the kid's body |
| got it | 1-2 s | detector fires -> gold flash + "Yes! LOW!"; if not seen in 5 s -> soft sparkle, "Ooh, nice try!" and move on (never "no") |

**Where the 3 moves come from** - Nova's own dance video (Nova_dance_full.mp4), centre crop (the two girls cut away),
times read from a 2-second contact sheet of the video:

| move (Refael's words) | in the video at (checked on the pose track) | detector (loose, never pass/fail) | Nova's word |
|---|---|---|---|
| SWING (side to side, knees soft) | 0:28-0:34 (hip centre slides x 0.40-0.63) | shoulder-and-hip centre sways >= 0.35 shoulder-width each way, 2 full sways inside 2.5 s (QUESTION: tune on a recording) | "SWING!" |
| GO LOW / HANDS ON KNEES (bend down) | 0:35-0:40 (wrists level with knees, torso shortens 0.24 -> 0.105) | torso length (shoulder centre to hip centre) shrinks >= 35 % vs the kid's standing torso, OR both wrists within 0.5 shoulder-width of the knees | "Go LOW!" |
| ARMS UP (hands to the sky) | 1:43-1:45 (both wrists above the nose 103.6-105.0 s) | both wrists above the nose for >= 0.3 s | "SKY!" |

The reviewer found the v1 times wrong (0:28-0:37 was the swing, not the bend; arms up is only 1:43-1:45) and the v1
GO LOW rule ("hips drop 25 %") matched 0 of 753 frames of Nova herself - both fixed above. HIPS (hands on hips) was
dropped: "wrists near hips" also matches a kid standing with arms down.

QUESTION for Refael: these are his 3 (swing, go low / hands on knees) + arms up. Spare: CLAP (2:02-2:10, wrists together - easy to detect) or KNEE UP (1:18). No spin (MoveNet loses a turned body).

Why clips from the dance video and not new bakes: $0, same Nova, same clothes, and the kid then SEES the same move again
in the song (recognition = fun). No new Kling job.

Why not Ditto lips on these clips: Ditto paints lips on a body video, but a dancing body with a small face gives bad lips
(Ditto skill: face < 200 px = NO-GO; full body face is ~105-160 px). Repo law: lips only on the calm body; game voice
"in the air". So in MOVE SCHOOL her voice plays without lips, while her body shows the move.

## 4. The studio transition (room -> studio -> room)
Her room (pink, Ditto) and the dance video's set (purple studio with light tubes) do not match. Showing them back to back
looks like a cut to another place, so it is made a story beat: "Come to my studio!" + a sparkle wipe (0.6 s, eased, the
magic-reveal look Freeze already has). At BYE the same wipe goes back to her room. QUESTION for Refael: or re-bake her
room to look like the studio (costs a Kling job; not in this plan).

## 5. The energy meter and bonuses
As Refael's plan sections 3-4, with these choices:
- **Energy** = mean joint speed of visible joints / shoulder width, EMA 0.6/0.4, visibility gate as kp.js.
- **Calibration:** calm level = the kid standing during the 3 "name it" cards (~6 s total); full effort = p90 of energy in
  the WARM-UP (song intro, 0-22 s, free dancing) x 1.2 (QUESTION). Speed is per second using the real time between pose
  frames (the page runs 3-30 fps depending on the machine), median-filtered to kill jitter at 2-3 m.
- Meter fills above calm, drains ~8 %/s (QUESTION), tiers warm / gold / sparkles / FIRE. FIRE once per ~40 s max.
- **Bonuses during the song:** the 3 taught moves count at ANY time in the song (each max once per 4 s), with sparks on
  the kid's body. If the kid does it while Nova does the same move in the video (pose track, +-1.5 s), an extra
  "with Nova!" sparkle. The counts feed BYE ("you went LOW 6 times!").

## 6. Nova's voice (performance-feedback-ai + repo laws)
- Live brain (OpenAI realtime, lips) only in HELLO and BYE.
- MOVE SCHOOL: only the move word on the card. THE DANCE: pre-made lines in her voice (shimmer), only in the song's 3
  real quiet gaps (58-60, 74-78, 106-108 s; loudness is flat elsewhere, NOVA-DANCE-ALONG line 22), one line per gap,
  music ducked to 0.30, the line names what the kid really did ("You went LOW!"). Between gaps: sparks and the meter only.
- Cheers name the real move ("You went LOW!"), never "great job", never negative words. ~4 cheers : 1 tip, tips are
  future and target-focused ("Next time, hands to the SKY!").
- BYE uses the real numbers: one real moment + stars, one live answer, then a goodbye statement (no open question).

## 7. Screen layout
- HELLO / BYE: Freeze layout (her room left ~66 %, kid right).
- MOVE SCHOOL: the move clip big on her side, the kid's camera big on the other side, the move word top centre.
- MOVE SCHOOL and THE DANCE use the SAME framing of the video (full frame, the two girls stay - a party), so Nova does not jump in size between scenes; THE DANCE: dance video on her side, kid on the other side with
  the meter as a gold bar on the side of the kid's picture, sparks on the kid's joints. Never red.

## 8. Build (on the shared engines, repo law 3)
- Page `beta/energy.html` from the Freeze page (LEAD intro, ready gate, Ditto, ending). The dance-along page
  (beta/dance.html) is the same copy, but it is NOT proven yet: its first pod run (kvizsltt9rusdg) showed the red
  "dance video is missing" banner (pod checkout lacked the media; fixed in e71378f, not re-run).
- `beta/lib/energy-game.js`: pure logic - energy, meter, calibration, 3 detectors, bonus timing, events (lib/events.js).
- `beta/lib/move-school.js`: the 3-move teaching sequence (clip, try window, detector, outcome event).
- Media: 3 move clips cut from the video (centre crop, 720p, 0.8x), the dance video (already media/nova-dance-along.mp4),
  pre-made voice lines (shimmer).
- Pod: same launcher; /beta/energy route + copy step (the same 3 changes done for /beta/dance).

## 9. How we know it works (before Refael sees it)
1. Unit tests on recorded keypoints, fake clock: each detector fires on its move clip and stays silent on a still clip
   and on a random-wiggle clip; the meter goes up with movement, down when still, never below 0.
0. FIRST, before any code: a 60 s laptop-camera recording at 2.5 m of a person doing swing, go low, arms up and
   standing still (Refael or anyone) - the detectors are tuned on it, not on Nova's video.
2. Headless page run with a fake camera of that recording (synced to the song start): all 3 "got it" in MOVE SCHOOL; FIRE reached
   in the song; a still camera: no FIRE, no "got it", still a kind ending.
3. One pod run (~$0.20): live HELLO and BYE on Ditto, the wipe, MOVE SCHOOL, the song; recording watched by me frame by
   frame, her lines read from the log. Only then a link to Refael.

## 10. Later (not in the first build)
- Refael's 2-round version with a BREAK (strength + "faster or slower?") and YOUR MOVE round.
- Hebrew lines. Phone layout (full body needs 2-3 m; laptop/TV first).
- A real kid test (Noam) - the only way to tune calibration and detectors.

## 11. Cost and time
- Build: about 1 day of my work. No GPU while building.
- Checks: 1-2 pod runs, ~$0.20 each. No Kling, no new bakes.
- Music: the song in the video may be commercial -> private testing only until the music is licensed or replaced.

## 12. Review by a second agent (objections and answers)
| # | objection | answer in this plan |
|---|---|---|
| 1 | v1 move times wrong; v1 GO LOW rule never fires on Nova | fixed: 0:28-0:34 swing, 0:35-0:40 go low, 1:43-1:45 arms up; GO LOW = torso shrinks or wrists at knees |
| 2 | HIPS fires on a kid standing still; HIPS ~ GO LOW | HIPS dropped; SWING needs 2 real sways |
| 3 | bonus only near Nova's timing gives ~2 bonuses all song | moves count at any time; Nova's timing = extra sparkle only |
| 4 | HELLO in 20 s impossible (3.7-4.8 s per live answer); BYE ends on a question | HELLO 40 s, total 4:30; BYE = Freeze ending, ends on a statement |
| 5 | voice over a non-talking dancing face looks dubbed; 0.8x looks floaty; clip has the song audio | voice only over the still card; clip silent, normal speed |
| 6 | calibration from holds and 5 frames is wrong | calm from the cards, full effort from 22 s of free dancing; per-second speed, median filter |
| 7 | loudness is flat, so "never over the chorus" leaves no room | lines only in the 3 real quiet gaps |
| 8 | dance.html "proven" was not true; no test recording exists | corrected; a real person's recording is step 0 |
| 9 | scenes jump in size and place | one wipe in, one out; same video framing in move school and dance |
| 10 | music likely commercial, game timed to one video | private test only; replacing the music = new times (pose track and gaps re-measured by script) |
