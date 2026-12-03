# Nova speed + cost plan (2026-12-03)

Founder decisions in chat 2026-12-03 (Refael), one item at a time:

| # | Item | Decision |
|---|---|---|
| 1 | Intro face: SoulX talking face instead of Ditto full body | **A/B** - he picks by eye |
| 2 | 0.6 s silence timer -> turn model | **SKIP** (timer is already 0.45 s under LIVE2; OpenAI docs: one turn_detection setting, no avatar mode; semantic_vad is built to interrupt less, not to answer faster) |
| 3 | Browser cushion 0.4 -> 0.15 s | **SKIP** ("I can not count 0.4 sec anyway") |
| 4 | React first (mm-hm) | **DONE in code** dacab70: six sounds in her shimmer voice, random, about 1 turn in 2-3. Not yet heard on a pod |
| 5 | Cost: children per GPU | **TEST** - the most important unknown |

Budget: **6 USD RunPod, hard**. Stop all pod work at 5 USD spent. Another agent is running its own tests on the same
RunPod account: never touch a pod this work did not create.

## Phase 1 - GPU capacity (cap 1.50 USD, one pod, no child, no OpenAI)

Question: on one RTX 4090, how many children can each engine draw for at the same time, in real time?

- SoulX (flashhead_renderer.Renderer, Maya's file imported unchanged, read-only): render(15360 samples @16 kHz) -> 24 frames
  = 0.96 s of picture. N = 1, 2, 3, 4 streams, each paced at real time (one chunk per 0.96 s) for 60 s.
- Ditto (:8031 /render, chunk size from /health): same, N = 1, 2, 3, 4.
- Per N record: ms per chunk p50 / p95 / max, chunks late (render > chunk length), frames per second per stream, GPU memory
  (nvidia-smi) and GPU utilisation, CPU load. Say how the N streams were run (N processes / N threads / one shared server)
  and what that means for a real multi-child pod.
- PASS for N: p95 <= 70 % of the chunk length on every stream and 0 late chunks. QUESTION anything else.
- Output: $OUT/cap_soulx.json, $OUT/cap_ditto.json, a table in docs/NOVA-CAPACITY-2026-12-03.md with the cost per child per
  hour at 0.89 USD/h (GPU part only - OpenAI voice is per child regardless).

## Phase 2 - Intro A/B + where the seconds go (cap 2.00 USD)

- Flag `introface` (default OFF = today's Ditto full-body intro, nothing changes for the keep version).
  `?introface=1`: intro and ending talk are drawn by SoulX as a big head-and-shoulders face in her room; when the game
  starts she "steps back" to the full-body room clips (the magic-reveal language already in the page). Engines stay shared
  (FACE_RENDERER=dual already holds both); no detection or light code in the page.
- Measure both arms with the hear rig (test/hear_rig), same kid clips: child stops talking -> her first sound, -> her first
  lip frame, lips-vs-voice offset, late chunks. Table in docs/NOVA-INTRO-AB-2026-12-03.md. Screenshots of both intros.
- Check the listening sounds on the same pod: page log `react hum ...` on roughly 1 long turn in 2-3, never twice running,
  never in the game.

## Phase 3 - Refael plays (he asks for the link; about 1.00 USD)

Two links on one pod: A = today, B = `&introface=1`. He picks. Nothing is promoted to default without his word.

## Not in this plan (priced after Phase 1)

Serving several children from one pod (one brain + one room per child), her body watching the child during talk,
servers near the child, phone start button.
