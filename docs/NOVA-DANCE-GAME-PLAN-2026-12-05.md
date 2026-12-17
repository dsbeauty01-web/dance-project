# Nova dance game - plan (2026-12-05, for Refael's approval, nothing built yet)

Source: Refael's video `Nova_dance_full.mp4` - 2:30, 1920x1080, Nova in the middle with two kids, full body, still camera,
plain wall, with music.

## Two ways to play (Refael picks)

| | A. Learn then dance | B. Dance along |
|---|---|---|
| Flow | Nova teaches 3-4 key moves (slow, one by one, a gold flash when you got it) -> full song | Full song from the start, copy Nova |
| Length | about 1 min learn + 2:30 song + 15 s ending = ~4 min | 2:30 + intro/ending = ~3:15 |
| Feels like | a dance class with a friend | Just Dance |
| Best for | younger kids, first play | repeat plays, older kids |

Suggestion: build B first (simpler, uses the whole video as is), add A's learn part second.

## How it works

1. Intro: Nova live on Ditto (full body), same as Freeze, short: name -> "ready to dance?".
2. Song: the video plays big on her side; the child's camera on the other side (same layout as Freeze).
3. Scoring: Nova's poses are taken from the video ONCE offline (pose of every frame). Live, the child's pose is compared
   with hers on each beat (arm and leg angles, mirrored). Close = gold, partly = silver, miss = nothing shown (never
   negative). A move counts only if it lands within a short window around the beat.
4. Lights and sound: same gold light language as Freeze; streak fire at 3 in a row.
5. Her voice in the game: short lines in the music breaks only ("You're on fire!", "Big arms!"), never over the chorus.
6. Ending: live Nova, one short line with stars, "did you have fun?", goodbye.

## Open questions

- The music in the video: whose song is it? A commercial song is fine for a private test only; a product needs licensed
  or original music.
- Do the two kids stay in the video (makes it a group dance) or do we want Nova alone?
- Phone: full body needs the child 2-3 m from the camera; on a phone that is hard. Laptop/TV first.

## Effort and cost

- Build: about 2 days of my work (pose extraction, scoring, page, lines), then one pod check (~$0.20) and your play.
- Risk: pose matching on fast hip-hop moves is harder than Freeze; first version scores big arm/leg shapes only.
