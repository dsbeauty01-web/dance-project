# Nova: how many children can one GPU draw for? (2026-12-03)

Plan: `docs/NOVA-SPEED-COST-PLAN-2026-12-03.md` Phase 1. Tool: `tools/pod/nova_cap_test.py` (run by
`tools/pod/nova_final_pod.sh` under `NF_CAP_TEST=1`). Raw files: `/home/claude/work/ab-1203/go-aljlctowvj7cxt/` (pod 1)
and `/home/claude/work/ab-1203/go-cqyngh3jyuvmn9/` (pod 2): `cap_soulx.json`, `cap_ditto.json`, `cap_nvsmi.csv`, `cap.log`.

## The answer

| engine | children per RTX 4090, by the plan's pass rule | what limits it | GPU cost per child per hour (0.89 USD/h) |
|---|---|---|---|
| **SoulX** (the talking face) | **2** when every child's piece is asked for in the same instant (the worst case). **3** (Ditto also loaded) or **4** (SoulX only) when the asks are spread over the 0.96 s piece | speed at 2-3, memory at 4 (23.2 of 24 GB used) | 2 = 0.45 USD · 3 = 0.30 USD · 4 = 0.22 USD |
| **Ditto** (lips on her whole body) | **1** as Nova runs it today (one server). **2** with one Ditto server per child | speed: the GPU is 86 % busy at 2 | 1 = 0.89 USD · 2 = 0.45 USD |

One child alone costs 0.89 USD per hour of GPU today. OpenAI voice is per child on top, whatever the GPU does.

Pass rule (the plan): p95 of the draw time <= 70 % of the piece length on every stream, and 0 late pieces.
SoulX piece = 0.96 s (24 pictures), limit 672 ms. Ditto piece = 0.4 s (10 pictures), limit 280 ms.

## What was run

- Machine: one RTX 4090 (24 564 MiB), RunPod Secure, EU-RO-1. Pod 1: 32 CPU threads, no CPU limit shown. Pod 2: 48
  threads but a CPU limit of 13.6 cores (its boot line reads `1360000 100000`) - the host type `docs/MACHINES.md` has
  seen run slow before. So the N=3 and N=4 rows (pod 2) are from the weaker kind of host; they were not repeated on pod 1's kind.
- Every stream was paced at real time: one piece per piece length, 60 s per row (30 s for the "spread" and "threads" rows
  [CLI-FILL: shorter side runs to stay inside the 1.50 USD cap]).
- The sound fed was her real voice (`/root/line_en.wav`, her arrival line, looped), not silence.
- SoulX = `flashhead_renderer.Renderer` (Maya's file on the image, imported unchanged, read-only), exactly the import
  `tools/pod/nova_face.py` uses: `render(15360 samples @16 kHz)` -> 24 pictures of 512x512.
- No child, no OpenAI voice, no LiveKit room, no browser: this is the drawing cost only.

### SoulX

| how the streams were run | N | p50 ms (per stream, min-max) | p95 ms (worst stream) | max ms | late pieces | pictures/s per stream (lowest) | GPU memory used | GPU busy (mean) | CPU load (max) | pass | pod |
|---|---|---|---|---|---|---|---|---|---|---|---|
| N processes, all ask in the same instant | 1 | 297 | 313 | 314 | 0 of 63 | 25.0 | 8.9 GB | 18 % | 2.4 | PASS | 1 |
| N processes, all ask in the same instant | 2 | 541-544 | 562 | 569 | 0 of 126 | 25.0 | 14.7 GB | 53 % | 3.9 | PASS | 1 |
| N processes, all ask in the same instant | 3 | 736-787 | 795 | 807 | 0 of 189 | 25.0 | 20.5 GB | 97 % | 8.6 | no (p95 over 672) | 2 |
| N processes, all ask in the same instant | 4 (Ditto stopped) | 912-960 | 965 | 1032 | 68 of 252 | 25.0 | 23.2 GB | 92 % | 3.6 | no | 2 |
| N processes, asks spread over the piece | 2 | 307-308 | 322 | 323 | 0 of 64 | 25.0 | 14.7 GB | 39 % | 3.9 | PASS | 1 |
| N processes, asks spread over the piece | 3 | 277-334 | 339 | 341 | 0 of 96 | 25.0 | 20.5 GB | 66 % | 5.2 | PASS | 2 |
| N processes, asks spread over the piece | 4 (Ditto stopped) | 278-332 | 335 | 342 | 0 of 128 | 25.0 | 23.2 GB | 88 % | 3.5 | PASS | 2 |
| N threads on ONE renderer (one copy of the model) | 2 | 550-570 | 593 | 605 | 0 of 64 | 25.0 | 9.9 GB | 62 % | 4.0 | PASS (speed only) | 1 |
| N threads on ONE renderer | 3 | 804-809 | 870 | 876 | 0 of 96 | 25.0 | 10.8 GB | 73 % | 4.7 | no | 1 |
| N threads on ONE renderer | 4 | 1043-1058 | 1186 | 1238 | 128 of 128 | 22.7 | 10.8 GB | 89 % | 6.3 | no | 1 |

- Memory: the Ditto server holds 3.1 GB; each SoulX process adds 5.8 GB (9 128 -> 15 068 -> 21 007 MiB measured). Four
  SoulX processes fit only with Ditto stopped (23 762 MiB of 24 564: no room to spare).
- Loading: one renderer takes 91-125 s to load on pod 1 and 161-174 s on pod 2. Three loading at the same time ran out
  of memory while loading (pod 1) - they must be loaded one after another.
- "Same instant" is the worst case: N draws fight for the GPU at once, so each takes about N x 280 ms. "Spread" is what a
  server that owns the clock can do (child k's piece starts k/N of a piece later): each draw then runs nearly alone
  (277-341 ms), and 4 children pass with the GPU 88 % busy.
- Threads on one renderer use one copy of the model (about 1 GB more per extra stream instead of 5.8 GB) and were as
  fast as processes at N=2. This is a speed and memory probe only: the renderer keeps its own state from piece to piece,
  so whether two children drawn by one renderer LOOK right was not checked. QUESTION.

### Ditto

| how the streams were run | N | p50 ms (per stream) | p95 ms (worst stream) | max ms | late pieces | pictures/s per stream (lowest) | GPU memory used | GPU busy (mean) | CPU load (max) | pass | pod |
|---|---|---|---|---|---|---|---|---|---|---|---|
| N clients on the ONE server (as Nova runs today) | 1 | 83 | 105 | 131 | 0 of 150 | 25.0 | 3.1 GB | 42 % | 6.6 | PASS | 1 |
| N clients on the ONE server | 2 | 411-412 | 450 | 530 | 221 of 300 | 24.1 | 3.1 GB | 84 % | 6.9 | no | 1 |
| N clients on the ONE server | 3 | 611-614 | 655 | 678 | 447 of 450 | 16.4 | 3.1 GB | 85 % | 6.6 | no | 1 |
| N clients on the ONE server | 4 | 822-823 | 876 | 956 | 598 of 600 | 12.2 | 3.1 GB | 83 % | 6.0 | no | 1 |
| N separate servers, one client each | 2 | 116-117 | 140 | 211 | 0 of 300 | 25.0 | 6.2 GB | 86 % | 7.1 | PASS | 1 |
| N separate servers, one client each | 3 | 534-540 | 640 | 1037 | 432 of 450, +15 held | 18.6 | 9.3 GB | 98 % | 7.9 | no | 1 |
| N separate servers, one client each | 4 | 697-744 | 874 | 1092 | 590 of 600, +318 held | 13.9 | 12.4 GB | 99 % | 8.0 | no | 1 |

- The running Ditto server is ONE stream behind a lock (one body, one delay line). "N clients on one server" is therefore
  a throughput probe, not N children: it shows one server cannot carry two.
- Separate servers are real separate children (each has its own body and lips). A second, third and fourth server each
  started in 12-16 s and each holds 3.1-3.2 GB. Memory is not the limit for Ditto; the GPU's speed is.
- Ditto's own burst speed on these machines, one stream: 51.6 pictures a second best of 4 (the boot's own check, need 41).
  That is just over 2 x 25, which fits the result: 2 pass (GPU 86 % busy, worst piece 211 ms of 400), 3 do not.
- "held" = the server's own count of pieces where the pictures were not ready in time and it showed the last picture again.

## What this means

- **A SoulX-only Nova (intro B, if the founder picks it) is the cheap one to share**: 2 children per GPU with no care
  at all, 3-4 if the server spreads the children's pieces. Ditto tops out at 2, and only with one server per child.
- **Today's Nova (Ditto intro + SoulX game) on a shared GPU was NOT measured as a mix.** One child's Ditto stream keeps
  the GPU 42 % busy and one SoulX stream 18 %; whether 2 children pass when one is in the intro and one in the game has to
  be run, not added up.
- The 70 % rule leaves headroom on purpose. At SoulX N=3 "same instant" no piece was late and every stream held 25
  pictures a second, but the worst piece took 807 of 960 ms: one slow moment and a child's picture stutters.

## What a real multi-child pod still needs (not built, not priced here)

1. One **brain per child** (`pod/rt_lk.py` is one OpenAI voice session, one child) - N processes on N ports, or one
   process holding N sessions.
2. One **LiveKit room per child** and one face publisher per child (`nova_face.py` joins one room as `nova-face`). This
   work added `NF_ROOM` so two pods no longer share the room name `nova-final`; N rooms on one pod is the next step.
3. One **face renderer per child**, loaded one after another (5.8 GB each for SoulX), and a **scheduler that spreads the
   children's pieces** over the piece length - that is what turns 2 children into 3-4 for SoulX.
4. For Ditto: one **Ditto server per child** (own port, 3.1 GB each), at most 2.
5. A **router**: which child goes to which pod and which room, start a second pod when the first is full, and never
   leave a pod running for nobody (the launcher's idle stop is per pod today).
6. CPU: the page server, N brains, N publishers and the video encoders ran alone here. CPU load reached 8.6 on 48
   threads in the draw test, with nothing else running; the encoders for N children were not part of this test.
7. A repeat on more than two machines. RunPod 4090 hosts differ (see `docs/MACHINES.md`: some boots are thrown away as
   slow); these numbers are from two good ones.

## Not measured / open

- Mixed load (child A in the Ditto intro while child B is in the SoulX game).
- Picture quality with several children on one renderer (threads).
- More than 60 s per row; more than two machines; a stronger card (`NF_GPU`).
- [CLI-FILL] "spread" offset = k/N of a piece: the even spread; no spec gives a schedule.
- [CLI-FILL] side runs (spread, threads) are 30 s, not 60 s, to stay inside the money cap.
