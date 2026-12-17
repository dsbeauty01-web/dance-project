# Nova Freeze: the commercial game. Build plan for agents (2026-11-29)

Author: the Nova chat (Fable), for Refael's approval. Builders: Opus agents, one work package each.
Branch: `nova-lead-fast` (worktree `/tmp/wt-fast`). `main` is read-only. Never touch Maya pods or files.
Read first: `CLAUDE.md`, `CONTEXT.md`, then the skills named in each package.

## 0. What Refael asked for (his words, 2026-11-29)
- "The music and game sync is the number one effort: the prepare-to-freeze, then the freeze itself. Then again."
- "The tick is fine" (he heard `nova-freeze-music-WITH-TICKS.mp3`).
- "We did not plan well the SoulX interaction during the game. She could make it feel alive, but wisely, not
  interfering with the game."
- Scope: "better intro, better sound and game sync, better interaction of Nova during the game, and ending."
- Funny moments: "in some parts, not all."
- Silver for "almost" and a story arc: yes. Lights on the body while dancing: "we do have it, not the most important."

## 1. Where the game stands (measured, his play on pod n0ghbu0vlmqjje)
| Part | State |
|---|---|
| Launcher `tools/pod/nova_go.py` | works: speed gate, proof, link. Bug: reported "pod gone" while it was still RUNNING |
| Intro | reveal + magic entrance work; greeting to game 44 s; hearing fixed on his clips, not yet proven live |
| Scoring | works: 3 stars of 4 judged. Judge untouched: 2.5 s hold, 0.6 s to settle, breaks on 0.25 s over 1.0 shoulder-widths/s |
| Music | WRONG: a looping `<audio>` paused at random times (`beta/freeze4.html` L272, L563-569). No beat, no build-up |
| Nova in the game | one short line after some freezes; no plan for when her face and voice act |
| Ending | never reached in his plays; untested with a real player |

## 2. The spine: ONE music clock
The approved engine already exists on `main`, `pod/pages/animal-freeze.html` (FREEZE-STRUCTURAL-FIX, 2026-08-26/27):
WebAudio on one AudioContext, every freeze scheduled sample-accurately, the melody strips to a bare beat at the freeze
(no silence), her "FREEZE!" sting at the cut, the melody slams back at hold-end. `Music.t()` drives every visual.

Timeline (ear-approved in August, beat-snapped, 129.2 BPM, beat 0.4644 s, beat-1 offset 0.151 s; song 132.4 s):

| # | cut at (s) | hold | note |
|---|---|---|---|
| 1 | 11.761 | 2.5 | |
| 2 | 23.835 | 2.5 | |
| 3 | 35.445 | 2.5 | |
| 4 | 48.448 | 2.5 | |
| 5 | 60.987 | 2.5 | |
| 6 | 64.702 | 2.5 | THE TRICK: 1.2 s of melody after #5, no warning |
| 7 | 77.705 | 2.5 | |
| 8 | 89.779 | 2.5 | |
| 9 | 101.854 | 2.5 | |
| 10 | 113.464 | 2.5 | |
| 11 | 125.074 | 5.0 | the final long freeze |

New, approved by ear today (render: `tools/render_freeze_ticks.py`): before every freeze except the trick, the melody
dips to 0.62 and five ticks play at -4, -3, -2, -1 and -0.5 beats (1400, 1570, 1760, 1980, 2220 Hz).

### One freeze, second by second (T = the cut)
| When | Sound | Screen, player side | Nova (clip + live face) |
|---|---|---|---|
| T - 8 beats (3.72 s) | melody | the animal card appears, silent | her dance clip goes on |
| T - 4 beats (1.86 s) | melody dips, tick 1 | card pulses on every tick; caption "Get ready…" | face: eyes wide, leans in. NO words |
| T - 0.6 s | tick-tick | | her freeze-pose clip starts (lands on the cut) |
| T | melody strips to the beat, "FREEZE!" sting, ice crack | ice starts on the body; the judge's ring starts | badge FREEZE!, face still. NO words |
| T + 0.6 s | bare beat | judging starts (grace over) | silent (law: holds mute) |
| T + hold | melody slams back | star: flash + ding + sparkles. almost: silver + soft chime | her dance clip resumes |
| T + hold + 0.3 s … next T - 8 beats - 1 s | melody | "Dance!" | THE SPEAK WINDOW: one line, 6 words or fewer |

Why the card comes 8 beats early: in his play of 2026-11-27 he needed 1.9 to 2.8 s to move into the pose. The ticks
alone (1.86 s) are too short for that; the card gives the pose, the ticks give the moment.

## 3. Work packages (one agent each; files do not overlap inside a wave)

### Wave 1
**A. Music engine + timeline game** (skills: game-cues-lights, movement-tracking)
- New shared engine `shared/music-engine.js`: port `Music` from main (song buffer, bare-beat buffer built as in
  `tools/render_freeze_preview.py`, sting, gain automation, pause = `ctx.suspend()`), plus the ticks and the 0.62 dip.
- `beta/lib/freeze-game.js`: a timeline mode. Phases come from `Music.t()` and the table above, not from random
  `danceS`. Events: `card` (T - 8 beats), `cue` (T - 4 beats), `tick` (each), `freeze` (T), `result` (T + hold),
  `trick`, `final`, `end` (131.6 s). The judge and its thresholds are NOT changed; hold length comes from the table.
- `beta/freeze4.html`: use it under flag `music2` (default on, `?music2=0` = today's game). Remove the random pause.
- Her ears: the game music must never reach the brain's microphone path as speech. Keep the existing mic gates; add
  a log line per freeze `music {t, drift_ms}` (audio clock against the page clock).
- Accept: unit sim prints the 11 freezes at the table's times within 20 ms; `test/freeze2_hold_test.mjs`,
  `freeze2_realdata_test.mjs`, `freeze_live_judge_test.mjs`, `replay_all.mjs` stay green; a rendered capture of the
  page audio matches `tools/render_freeze_ticks.py` output within 30 ms at every cut.

**L. Launcher truth** (small, separate files: `tools/pod/nova_go.py`, `nova_final_ctl.py`)
- "Gone" only when the pod id is absent from the pod list on two checks 10 s apart; otherwise retry and print WARNING.
- Evidence is pulled BEFORE any delete. Exit code 4 = "could not confirm gone".
- Accept: a dry test with a fake list function; no pod needed.

### Wave 2 (after A is merged; B and C in separate worktrees)
**B. The freeze punch** (skills: game-vfx-juice, game-cues-lights). Files: `shared/light-engine.js`, `beta/play.css`,
the VFX calls in `freeze4.html` only.
- Ticks: card scale pulse per tick (easeOutCubic), gold only.
- Cut: ice-blue rim on the silhouette that deepens over the hold (easeInQuad), one 120 ms pulse at "frozen"; an ice
  crack sound within 30 ms of the cut (synthesized, no new asset).
- Star: 60 ms hit-stop, flash, sparkles, ding whose pitch rises with the streak. Almost: silver star, soft chime,
  never red, never a negative word.
- Streak of 3: fire mode on the lights until a miss.
- HUD: 11 dots, gold / silver / empty.
- Accept: a browser strip (5 frames per event) for cut, star, almost, fire; every effect within the skill's lifetimes.

**C. Nova live in the game + the ending** (skills: nova-lead-orchestra, performance-feedback-ai,
ai-companion-presence, nova-smart-reactions). Files: `pod/rt_lk.py` (game prompt, speak window), the brain hooks and
`finish()` in `freeze4.html`.
- A director on the music clock. She may START a line only inside the speak window; a line that is not out
  1.0 s before the next card is dropped, never played late. Ticks and holds: her voice is off (law: holds mute).
- What she says: one fact-fed line after a result, about that freeze. Stars: specific and event-anchored
  ("Not even a wobble!"). Almost: future-tense, external focus ("Next one: statue still!"). About 4 praise to 1 tip.
  Not after every freeze: lines after freezes 1, 2, 4, 6 (the trick), 8, 10, 11 [CLI-FILL]; the others get the
  sound and the star only.
- Her face without words: lean-in and wide eyes on the ticks, a still face in the hold, a smile burst on a star.
- Funny, in 3 of 11 freezes (3, 7, 9 [CLI-FILL]): during the hold a silent "don't laugh!" caption and her funny
  face. QUESTION for Refael: a spoken tease in the hold needs his OK, because the law says holds are mute.
- Before the trick she says nothing that gives it away; after it: "You survived the trick!"
- The player's microphone in the game: turns are accepted only inside the speak window.
- Ending (talk phase, wide body, lips): real numbers only (stars and silvers of 11), one best moment by name, then
  "Did you have fun?", one answer, a named goodbye and "play again?" as a button. 20 to 30 s.
- Accept: hear rig scenario `game` (to add): no voice of hers between any card and any hold-end; every spoken line
  starts inside a window; ending says the true numbers.

### Wave 3
**D. Intro polish** (skills: nova-lead-orchestra, voice-agent-presence, ditto-lips). Files: `pod/rt_lk.py` intro
steps, `leadIntro` in `freeze4.html`.
- Live check of the hearing fix (whisper as the second ear) with real speech; log both ears per turn.
- She reacts to the name once and never asks it again; greeting to game in 35 s or less with a responsive player.
- Lips "so-so" (Refael): measure the face height on screen in the wide intro. QUESTION: a waist-up framing
  (zoom up to 1.3x of the same body, the Ditto skill's limit) roughly doubles the lip pixels; it needs the Gold gate
  and his eye before it replaces the full-body intro.

**P. Integration and proof**
- Merge A, L, B, C, D on `nova-lead-fast`; all suites green; rig scenarios normal, silent, noise, late, game.
- One pod through `nova_go.py`. Proof must show: 11 freezes at the table's times, ticks before 10 of them, no voice
  of hers in ticks or holds, the ending with true numbers, Gold gate on the wide take.
- Then HOLD: Refael plays. His play is recorded; report freeze by freeze.

## 4. Order, time, money
A and L together, then B and C together, then D, then P. About 3 hours of agent work [estimate, not measured].
RunPod: nothing until P; P is one or two machines, about $0.30. Balance on 2026-11-29: $5.97.

## 5. Out of scope now (Refael: "forget all the other stuff")
Phone button, share clip, three users on one GPU, new bakes, more games, Hebrew for the new lines.

## 6. Laws that bind every package
Shared engines only (no detection or lights inside a page) · truth-gate (she praises only reported facts) · never
negative · holds mute · no silent fallbacks (a missing asset is a red banner) · every value cited or `[CLI-FILL]` ·
one bounded task per agent · evidence (logs, screenshots, a recording) · no key printed or committed.
