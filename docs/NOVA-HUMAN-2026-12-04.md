# Nova faster and more human (2026-12-04)

Job: her voice answers faster and sounds more like a real girl, not an assistant. Branch `nova-lead-fast`.
Evidence and tools: `/home/claude/work/nova-human-1204/` (`bench.py` OpenAI direct, `lat.py` rig split, `agg.py`, `ban.py`,
`rig/<run>/`), pod files `/home/claude/work/go-5vlxc5b3jhzqu4/`.

## Where the time went (2a5bca5, intro C)

Rig (`test/hear_rig/lead_scenarios.sh`, the real page + the real brain, stand-in face 0.68 s = pod 6wmrqy9241bx8n first piece
to the face -> her voice in the browser), 12 child lines, medians:

| piece | before | after |
|---|---|---|
| his last word -> the brain's voice detector fires | 1.17 s | 0.94 s |
| detector -> her first audio from OpenAI | 0.87 s | 0.58 s |
| first audio -> sent to the face | 0.01 s | 0.04 s |
| sent to the face -> heard in the browser (stand-in) | 0.59 s | 0.64 s |
| **his last word -> her first sound** | **2.78 s (n 12 of 14)** | **2.34 s (n 32 of 44)** |

(n of m: lines where she answered him; the rest were spoken into her own line by the rig, or were not his last word.)

1. **The page held every microphone piece 170 ms** (`ECHO_LOOK` 2 x 4096 samples at 48 kHz, NOVA-GO4 echo look-ahead).
   New page flag **`fastmic`**: while the brain has the mic open and her own output has been quiet 2.0 s, pieces go straight
   out. Any sign of her (gate, playing, loud, ended < 2 s ago) = the look-ahead as before. 2.0 s = over her longest pause
   inside a line, 1.76 s (docs/NOVA-INTRO-AB-2026-12-03.md). Her voice cannot start in that state: the brain sends
   `speaking:true` before any of her audio leaves for the face, which needs >= 0.36 s more. Pod: 1009 of 1139 pieces went
   the fast way.
2. **Reasoning effort.** OpenAI direct, her intro prompt, clips streamed in real time: detector -> first audio median
   0.83 s at `minimal` (n 9) vs 0.54 s at `none` (n 9); `none` on one response of a minimal session 0.59 s (n 6); unset
   (= low) 4.2 s (n 1). With the whole session at `none`, 8 of 15 page-led lines (win, steer) came in two pieces, once the
   second piece was the child's own sentence said back in her voice; 0 of 38 answers to the child did. So:
   **`NOVA_RT_EFFORT_KID=none`** (default on with NOVA_LEAD; empty = off) - only her answer to the child in the intro
   steps (GREET NAME CHAT LIGHT GO). Game and ending keep the session's `minimal` (pod: at none her ending answer once
   broke LEAD_END: "That was awesome! Thanks for dancing with me! Wanna play again?").
3. **Split answers.** At `none` an answer can still come as a "commentary" piece + the answer (rig: "Ooh! Since you love
   dance, I'll keep it snappy and fun." + "Dance! Ha! Lift that shoulder high."). The lead-in of HER ANSWER TO THE CHILD is now
   held; when the answer piece starts it is dropped (`[KID-SPLIT]`); no answer piece = it goes out at response.done. A
   commentary piece of any other line that talks about answering ("let me", "I'll keep it short", "here's a") is dropped
   (`[META-KILL]`). After the change: 0 commentary pieces in 10 rig runs and the pod's 3 games.
4. Not changed, measured: server VAD silence 450 ms (detector fires 0.83 s after the last loud 85 ms piece on OpenAI direct,
   the end it reports is 0.66 s after it); `semantic_vad` high was slower (1.17 / 2.19 s). Lower silence = she answers a
   child's mid-sentence pause, so it stays. Instructions length: not the lever (response.created 0.06-0.08 s in every case).

## More human (prompt, `pod/rt_lk.py` LEAD_CORE / LEAD_STEP / LEAD_GEN / LEAD_GAME / LEAD_END)

Approved intro content, flow, laws, never-negative, 2 pushes, holds mute: unchanged. Changed: the examples (she copied the
old ones on every run: "<name>! That name pops like a spark! What did you eat today?"), a "HOW YOU TALK" line (a 1-3 word
reaction first, contractions, not every turn a question), banned strings paired with replacements (awesome / love that
energy / that name pops / that sounds like / quoting the child / "Yep, I can hear you" / the same light line / talk about
talking), one word of theirs instead of their whole sentence, game and ending examples, a fresh "win" line.

Her own intro lines (rig + pod logs), counted with `ban.py`:

| | before (rig 2a5bca5 settings + pods 6wmrqy9241bx8n, c-1203) | after (rig + pod 5vlxc5b3jhzqu4) |
|---|---|---|
| lines, median words | 54, 12 | 42, 7 |
| awesome / amazing | 4 | 1 |
| "that name pops / sparkles / sounds" | 12 | 0 |
| "what did you eat today" | 11 | 0 |
| "that sounds like" / "love that energy" / quotes / "I can hear you" | 3 / 1 / 3 / 2 | 0 / 0 / 0 / 0 |

## Pod proof (5vlxc5b3jhzqu4, a886e04, NF_MULTI=1 MULTI_PLAN=1,1,1, NF_FACEFIX=1, page `&lines=1&fastmic=1`)

Same harness and child lines as the 2a5bca5 merged proof (6wmrqy9241bx8n run r1n1, 1 child): intro C on the SoulX face,
then the whole game and the ending, 3 times.

| | before (6wmrqy9241bx8n r1n1) | after (3 runs) |
|---|---|---|
| child stops -> her first sound, median | 2.50 s (3 of 4 turns, 2.37-2.68) | **2.35 s (9 of 12 turns, 2.08-3.30)**; per run 2.61 / 2.32 / 2.27 |
| OpenAI: her answer asked -> first audio (pod clock) | 0.70-0.73 s (n 3) | median 0.68 s (n 15, 0.56-1.31; run 1 0.80-1.31) |
| late pieces | 0 of 214 | 0 of 216 / 205 / 206 |
| her voice speed | x0.997 | x0.992 / 0.993 / 0.990 |
| reached the goodbye | yes | yes x3 |

The pod gain is smaller than the rig's: OpenAI's own time on the pod was slow in run 1 and only ~0.05-0.1 s faster in runs
2-3. The microphone part (fastmic) is the steady gain. Screenshots looked at: `m-r2n1-s1-1-intro-talking.png` (big face,
mouth open on a word, "You: I have a dog..." caption), `m-r3n1-s1-5-ending.png` (medal, face).

## Founder link

C = launcher link + `&introface=1&introfast=1&lines=1&fastmic=1` with `NF_FACEFIX=1`.

## [CLI-FILL]

1. `FASTMIC_QUIET_MS` 2000 (just over her longest measured pause, 1.76 s).
2. Effort `none` for intro answers only (measured above; the game/ending split is from one pod failure).
3. The rig stand-in face delay 0.68 s (`RIG_WIDE_DELAY`, pod 6wmrqy9241bx8n: first piece to the face -> browser).
4. The example lines and the banned-string list (from the transcripts above; no spec gives the words).

## Not proven

- fastmic on a real phone with no echo cancelling (the rig had echo 0.3; the reopen edge is guarded, not measured on a phone).
- Hebrew (LEAD is English); the founder's ear on the new lines; a real child.
- Pod speed with a normal (Ditto) boot - proof ran on the SoulX-only multi boot that 2a5bca5's numbers came from.
- One rig run lost the name when the second ear (whisper) took 2.6 s (> its 1.5 s wait): an existing race, not changed.
