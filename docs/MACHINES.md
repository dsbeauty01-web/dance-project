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
