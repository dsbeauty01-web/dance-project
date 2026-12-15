# Machines Nova was given (nova_go.py)

| UTC | pod | boot line | speed | verdict |
|---|---|---|---|---|
| 2026-11-29 04:04 | yutxuli90o6amu | boot (watchdog 55 min) nproc=48  | p95 136.0 ms, late 0/118, underruns 0 | OK |
| 2026-11-29 07:49 | n0ghbu0vlmqjje | boot (watchdog 80 min) nproc=32  | p95 194.6 ms, late 0/111, underruns 3 | OK |
| 2026-11-29 10:16 | ucw7upqqdhq2u8 | boot (watchdog 55 min) nproc=48 1360000 100000 | p95 151.4 ms, late 1/104, underruns 18 | SLOW, thrown away |
| 2026-11-29 10:21 | psbsxil49llopn | boot (watchdog 55 min) nproc=48  | p95 272.4 ms, late 3/114, underruns 9 | SLOW, thrown away |
| 2026-11-29 10:29 | 5x1ynracd9oubv | boot (watchdog 55 min) nproc=32  | p95 73.1 ms, late 0/115, underruns 0 | OK |
| 2026-11-30 03:11 | 05w3kwmmgcmvdb | boot (watchdog 80 min) nproc=48  | p95 659.1 ms, late 13/97, underruns 34 | SLOW, thrown away |
| 2026-11-30 03:20 | xph6kot6t1tawy | boot (watchdog 80 min) nproc=48  | p95 130.1 ms, late 0/119, underruns 0 | OK |
| 2026-11-30 04:23 | ml6z9f3ol447en | boot (watchdog 50 min) nproc=32 1360000 100000 | p95 478.1 ms, late 6/104, underruns 25 | SLOW, thrown away |
| 2026-11-30 04:30 | 1a99nhakdxg05j | boot (watchdog 50 min) nproc=32  | p95 198.8 ms, late 0/118, underruns 3 | OK |
| 2026-11-30 06:58 | wcy9vurtaxcqav | boot (watchdog 75 min) nproc=32  | p95 388.9 ms, late 3/116, underruns 11 | SLOW, thrown away |
| 2026-11-30 07:03 | 8doej3c7x8vhmi | boot (watchdog 75 min) nproc=48  | p95 823.2 ms, late 13/98, underruns 31 | SLOW, thrown away |
| 2026-11-30 07:10 | t3btfj2idupvch | boot (watchdog 75 min) nproc=32  | p95 155.7 ms, late 0/111, underruns 3 | OK |
| 2026-12-02 09:30 | ic4we98lq9dsf8 | boot (watchdog 90 min) nproc=32  | p95 79.2 ms, late 0/115, underruns 0 | OK |
| 2026-12-02 11:08 | 6nnlp7fbmipcrp | ? | - | never ready (14 min) |
| 2026-12-02 11:16 | 3wsrrb1566m3jn | boot (watchdog 60 min) nproc=32  | p95 150.8 ms, late 0/114, underruns 3 | OK |
| 2026-12-03 08:13 | aljlctowvj7cxt | boot (watchdog 70 min) nproc=32  | see docs/NOVA-CAPACITY-2026-12-03.md | capacity test done |
| 2026-12-03 08:33 | cqyngh3jyuvmn9 | boot (watchdog 60 min) nproc=48 1360000 100000 | see docs/NOVA-CAPACITY-2026-12-03.md | capacity test done |
| 2026-12-03 08:55 | 7od0u7lx724bgf | boot (watchdog 75 min) nproc=32  | p95 72.8 ms, late 0/117, underruns 0 | OK (intro A/B done) |
| 2026-12-03 09:29 | 3hz6rxz24xvttj | boot (watchdog 70 min) nproc=32  | p95 64.5 ms, late 0/121, underruns 0 | OK (intro A/B done) |
| 2026-12-03 10:47 | 3qcvqrqfacjz72 | boot (watchdog 60 min) nproc=48  | see docs/NOVA-MULTI-2026-12-03.md | multi 3 children: proof done |
| 2026-12-03 11:10 | bmm0qe4031x83k | boot (watchdog 60 min) nproc=32  | see docs/NOVA-MULTI-2026-12-03.md | multi 3 children: proof done |
| 2026-12-03 11:37 | 2d1ebsun58siam | boot (watchdog 72 min) nproc=32  | see docs/NOVA-MULTI-2026-12-03.md | multi 3 children: proof done |

## 2026-12-03 speed + cost work (docs/NOVA-SPEED-COST-PLAN-2026-12-03.md) - every pod of that work

RunPod Secure RTX 4090 at 0.89 USD/h. Minutes = the launcher's own count at "closing pod"; the pod lives 1-4 minutes
longer while its files are pulled, which is in the cost. Another agent's pods ran on the same account during pods 2 and
4, so the balance drop over those is not this work's alone; their cost is minutes x rate.

| pod | launcher minutes | cost USD | how the cost was read | what it proved |
|---|---|---|---|---|
| aljlctowvj7cxt | 20.9 | 0.32 | balance 15.48 -> 15.16, nothing else running | capacity run 1: SoulX N=1,2 (and threads 2-4), Ditto N=1-4 shared and as separate servers |
| cqyngh3jyuvmn9 | 17.3 | about 0.27 | 18.3 min x 0.89 (balance fell 0.76 with the other agent's pods) | capacity run 2: SoulX N=3 (Ditto loaded) and N=4 (Ditto stopped), same-instant and spread |
| 7od0u7lx724bgf | 21.1 | 0.42 | balance 14.39 -> 13.97, nothing else running | intro A/B run 1: 9 intro runs + a whole game on A and on B; the default (A) proof passed |
| 3hz6rxz24xvttj | 27.1 | about 0.46 | 31 min x 0.89 (balance fell 0.95 with the other agent's pods) | intro A/B run 2: 14 intro runs with clean turns + the 4-long-turn listening-sound run + a whole game on A and on B |

Total for this work: about 1.47 USD (cap 6.00; the account balance fell 15.48 -> 13.00 = 2.47 USD over the same time,
the rest is the other agent's pods and the volume's storage). All four pods were deleted by id and confirmed gone.

| 2026-12-03 10:27 | u35nb3jok9ognu | boot (watchdog 50 min) nproc=32  | p95 145.8 ms, late 0/117, underruns 1 | OK (intro C picture check done) |
| 2026-12-03 10:35 | cmey7h4nbq7wx9 | boot (watchdog 52 min) nproc=32  | p95 106.7 ms, late 0/15, underruns 0 | OK (intro C picture check done) |
| 2026-12-03 10:45 | ben1sbfdorv0ov | boot (watchdog 52 min) nproc=32  | p95 69.9 ms, late 0/116, underruns 0 | OK (intro C picture check done) |
| 2026-12-03 11:04 | p46bxkedctf8u9 | boot (watchdog 52 min) nproc=32 1360000 100000 | p95 50.9 ms, late 0/117, underruns 0 | OK (intro C picture check done) |
| 2026-12-03 11:12 | 69ir2p13mi6zdt | boot (watchdog 52 min) nproc=48  | p95 341.1 ms, late 5/115, underruns 15 | SLOW, thrown away |
| 2026-12-03 11:21 | i0cxd03genskzn | boot (watchdog 52 min) nproc=32 1360000 100000 | p95 115.4 ms, late 0/112, underruns 1 | OK (intro C picture check done) |
| 2026-12-03 11:39 | f0usr7fjoz9ucy | boot (watchdog 60 min) nproc=32  | p95 68.2 ms, late 0/124, underruns 0 | OK (intro A/B done) |
| 2026-12-03 11:54 | ysibo7ufdrlzby | boot (watchdog 52 min) nproc=128  | p95 4561.6 ms, late 8/12, underruns 248 | SLOW, thrown away |
| 2026-12-03 12:04 | b30vuxvwq5ladw | boot (watchdog 52 min) nproc=48 1360000 100000 | p95 133.1 ms, late 0/117, underruns 0 | OK (intro C picture check done) |

## 2026-12-03 intro C / game lines / hearing work - every pod (name nova-c-1203), 0.89 USD/h, cost = minutes alive x rate

| pod | minutes alive | cost USD | what it proved |
|---|---|---|---|
| u35nb3jok9ognu | 6.2 | 0.09 | nothing: the check page was not in the pod's checkout (my mistake) |
| cmey7h4nbq7wx9 | 4.3 | 0.06 | nothing: the boot lost Chrome and ffmpeg to a lock on the shared package cache (fixed in the boot script) |
| ben1sbfdorv0ov | 8.6 | 0.13 | close-up track 25 pictures a second vs 17-20; her voice x1.34-1.43 slow on SoulX (the fault) |
| p46bxkedctf8u9 | 9.0 | 0.13 | SoulX in its own process: voice x1.08; game lines fast start 0.39-0.50 s |
| 69ir2p13mi6zdt | 5.5 | 0.08 | slow host, thrown away by the speed gate |
| i0cxd03genskzn | 9.0 | 0.13 | step timing: hand-over of picture and voice slow while she talks; voice x1.04; lips 320 ms early |
| f0usr7fjoz9ucy | 15.6 | 0.23 | live brain: 4 C intros + 1 A, a whole C game to the goodbye, 5 of 5 game lines in their window |
| ysibo7ufdrlzby | 9.8 | 0.15 | slow host, thrown away |
| b30vuxvwq5ladw | 10.5 | 0.16 | 120 ms cushion: lips -20..+40 ms; voice x1.18 on this slower machine |

Total about 1.16 USD (cap 4.00). All nine deleted by id and confirmed gone on two reads.

## 2026-12-03 several children on one pod (docs/NOVA-MULTI-2026-12-03.md, branch nova-multi)

| pod | minutes | cost USD | what it proved |
|---|---|---|---|
| 3qcvqrqfacjz72 | 17.8 | 0.26 | no voice: 1, 2, 3 SoulX faces talking at once, no Ditto (48-thread host, draw alone 344 ms) |
| bmm0qe4031x83k | 16.5 | 0.24 | no voice, slot + tail fixes: 1 and 3 faces (32-thread host, draw alone 289 ms) |
| 2d1ebsun58siam | 17.7 | 0.26 | 1 child, then 3 children at once: intro -> whole game -> goodbye, 0 late pieces |

Total about 0.77 USD at 0.89 USD/h. All deleted by id and confirmed gone.
| 2026-12-03 15:05 | oq2sab509aooma | boot (watchdog 55 min) nproc=32  | p95 65.4 ms, late 0/118, underruns 0 | OK (intro A/B done) |
| 2026-12-03 15:17 | ar0ctugv5fbpck | boot (watchdog 55 min) nproc=32  | p95 68.5 ms, late 0/120, underruns 0 | OK (intro A/B done) |
| 2026-12-04 02:26 | 6wmrqy9241bx8n | boot (watchdog 72 min) nproc=32  | see docs/NOVA-MULTI-2026-12-03.md | multi 3 children: proof done |
| 2026-12-04 02:36 | 21isrb5ey0crr6 | boot (watchdog 42 min) nproc=32  | p95 69.9 ms, late 0/112, underruns 0 | OK |
| 2026-12-04 02:12 | 6wmrqy9241bx8n | merged 3-children proof (NF_MULTI=3, NF_FACEFIX=1) | 0 late x3, voice x0.99 | 17 min, about 0.25 USD |
| 2026-12-04 02:29 | 21isrb5ey0crr6 | default boot on 7f3df75 | p95 69.9 ms, late 0/112, A exit 0 | 7.5 min, about 0.11 USD |
| 2026-12-04 05:33 | 5vlxc5b3jhzqu4 | NOVA-HUMAN proof on a886e04 (NF_MULTI=1 MULTI_PLAN=1,1,1, NF_FACEFIX=1, page &lines=1&fastmic=1) | 3 whole games, 0 late, voice x0.99 | 13.4 min, about 0.20 USD, deleted, gone on 2 reads |
| 2026-12-04 07:53 | p9hg9zfikzgs0c | boot (watchdog 70 min) nproc=48 1360000 100000 | p95 961.0 ms, late 13/94, underruns 65 | SLOW, thrown away |
| 2026-12-04 07:59 | 1aizx3q7rwopit | boot (watchdog 70 min) nproc=48  | p95 610.0 ms, late 16/95, underruns 48 | SLOW, thrown away |
| 2026-12-04 08:07 | n2z6cb3l3116tt | boot (watchdog 70 min) nproc=32 1360000 100000 | p95 184.3 ms, late 1/114, underruns 5 | SLOW, thrown away |
| 2026-12-04 08:53 | vast 64036785 | vast boot: instance 64036785 commit 3c09838b nproc=128 gpu=NVIDIA GeForce RTX 4090, 24564  | p95 110.2 ms, late 0/115, underruns 0 | OK, link sent, left running (self-destroy 09:33:58 UTC) |

## 2026-12-04 first Vast.ai machine (tools/pod/nova_vast.py, provider `vast`)
| provider | instance | host | boot -> link | speed gate | proof A | cost |
|---|---|---|---|---|---|---|
| vast | 64036785 (label nova-vast-1204) | Hungary datacenter, AMD EPYC 7742 (64 cores offered, nproc 128), RTX 4090, 0.947 USD/h | created 08:31:38, READY 08:50:51 (19.2 min), link 08:55 | p95 110.2 ms, late 0/115, underruns 0; Ditto burst 52.5 fps (need 41) | code 0, no red banner, A-1..A-6 shots | left running for Refael; self-destroy 09:33:58 UTC (backstop scheduled task 09:38) = about 62 min, about 0.98 USD |
Boot time lost on this first machine: the image's `mediapipe==0.10.9` is gone from PyPI (ltenv retried with 0.10.15, about 3 min) and
the launcher was restarted once (`vastai execute` refuses running instances; now reads `vastai logs`). SoulX weights from HF took
11 min (08:34:57 -> 08:45:51, about 6-7 MB/s), the slowest step.
| 2026-12-14 09:47 | 335sd6ka2us3d2 | boot (watchdog 75 min) nproc=48  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
| 2026-12-14 09:55 | 3pr1mfdq74vw6i | boot (watchdog 75 min) nproc=48  | p95 2276.0 ms, late 5/63, underruns 245 | SLOW, thrown away |
| 2026-12-14 10:15 | finy23ehq23p9q | boot (watchdog 75 min) nproc=48  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
| 2026-12-14 11:07 | dtoqiy003z4m63 | boot (watchdog 70 min) nproc=32  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
| 2026-12-14 11:48 | yc4dp8fyng5hqr | boot (watchdog 90 min) nproc=32  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
| 2026-12-14 12:19 | dsgi50i0eg77yc | boot (watchdog 90 min) nproc=32  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
| 2026-12-14 12:33 | 9d996thbh1jpnl | boot (watchdog 80 min) nproc=32  | p95 284.7 ms, late 2/110, underruns 5 | SLOW, thrown away |
| 2026-12-14 12:55 | 5gwqxd196r28u0 | boot (watchdog 80 min) nproc=48  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
| 2026-12-14 13:12 | 256puz5um1tbuh | boot (watchdog 60 min) nproc=48  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
| 2026-12-14 13:21 | 2y2t5h6luqgj66 | boot (watchdog 60 min) nproc=32  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
| 2026-12-14 13:36 | rrhc66hdg8ipiw | boot (watchdog 75 min) nproc=32  | p95 223.6 ms, late 1/120, underruns 5 | SLOW, thrown away |
| 2026-12-14 13:45 | eqbjm9jet5y0bl | boot (watchdog 75 min) nproc=48 1360000 100000 | p95 658.9 ms, late 28/78, underruns 90 | SLOW, thrown away |
| 2026-12-14 14:01 | e0rbt51fqehvma | boot (watchdog 75 min) nproc=32  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
| 2026-12-14 14:09 | v1m3f8ust4fxjw | boot (watchdog 75 min) nproc=32  | p95 1370.2 ms, late 24/63, underruns 98 | SLOW, thrown away |
| 2026-12-14 14:22 | lh2uwyq4lyqb0g | boot (watchdog 75 min) nproc=32  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
| 2026-12-14 14:34 | kzi7enrohowxpy | boot (watchdog 80 min) nproc=32  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
| 2026-12-14 15:24 | 7msqjxmhwj8dve | boot (watchdog 80 min) nproc=32  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
| 2026-12-15 03:33 | va9qmb5tmvdtb8 | boot (watchdog 105 min) nproc=48  | p95 407.1 ms, late 6/109, underruns 13 | SLOW, thrown away |
| 2026-12-15 03:45 | tnptggyoeh3kal | boot (watchdog 105 min) nproc=32  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
| 2026-12-15 06:45 | dq6h0tyudndjzv | boot (watchdog 80 min) nproc=32  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
| 2026-12-15 06:54 | jcjhlm7xwtpddn | boot (watchdog 80 min) nproc=112 2380000 100000 | p95 60.1 ms, late 2/114, underruns 13 | SLOW, thrown away |
| 2026-12-15 07:13 | c34clw3cual0j2 | boot (watchdog 80 min) nproc=32  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
| 2026-12-15 07:31 | zfb6eu8wqfcpk0 | boot (watchdog 105 min) nproc=48  | see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md | e7 proof done |
