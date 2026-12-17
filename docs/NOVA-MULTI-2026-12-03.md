# Nova: one GPU pod, several children at once (2026-12-03)

Start: `docs/NOVA-CAPACITY-2026-12-03.md` ("still needed" list). Branch `nova-multi`. Everything is behind `NF_MULTI=<N>`
(default off): a normal one-child pod boots and behaves as before. Raw files: `/home/claude/work/multi-1203/`
(`go-<pod>/`, `report-<pod>.md`). Numbers are made by `tools/pod/nova_multi_report.py`.

## The answer

**One RTX 4090 pod served 3 simulated children at the same time. All three went from the Play tap through the intro, the
whole Freeze game and her goodbye, with 0 late pieces and no red banner.** It is not a clean pass of the rule that was set
("every child within about 0.3 s of one child alone"): her answers came 0.2 to 0.6 s later and the picture was held for a
moment (0.16 s) 16 to 27 times per session instead of once.

| pod 2d1ebsun58siam, same machine | 1 child alone | 3 children at once (seat 1 / 2 / 3) |
|---|---|---|
| reached her goodbye | yes | yes / yes / yes |
| child stops -> her first sound, median (min-max) | **2.52 s** (2.37-2.66), 3 turns | **2.75 s** (2.65-3.04) / **3.16 s** (2.69-3.22) / **2.81 s** (2.57-2.94), 3 turns each; all 9 turns: 2.81 s |
| difference from one child | - | +0.23 s / +0.64 s / +0.29 s |
| late pieces (a draw longer than its 0.96 s piece) | 0 of 219 | 0 of 216 / 0 of 214 / 0 of 216 |
| underruns (picture held 0.16 s because the next piece is not ready) | 1 | 21 / 27 / 16 |
| holes in the middle of her sentence | 1 | 0 / 0 / 1 |
| draw time per piece, p50 / p95 / max | 281 / 287 / 297 ms | 309 / 673 / 746 - 310 / 664 / 748 - 311 / 669 / 764 ms |
| face engine's own part (voice reaches it -> on air), median (max) | 0.36 s (0.39) | 0.66 s (0.79) / 0.74 s (0.83) / 0.63 s (0.81) |
| pictures per second sent by the pod | 24.2 | 24.5 / 24.4 / 24.4 |
| pictures per second shown in the pod's own browser (intro / game) | 19.1 / 19.9 | 19.3 / 19.9 - 19.6 / 19.8 - 19.5 / 19.8 |
| lips vs voice in the browser, intro (best-fit shift, fit) | -60 ms (0.43) | -160 ms (0.42) / -20 ms (0.45) / -120 ms (0.43) |
| intro length (she appears -> game) | 44.5 s | 46.3 / 44.2 / 42.3 s |
| GPU memory | 6.3 GB | 19.0 GB of 24.5 |
| GPU busy, mean (max) | 23 % (98) | 75 % (100) |
| CPU load, mean (max), 32 threads | 1.6 (2.3) | 7.1 (11.3) - this includes the three test browsers, which a real child runs at home |

Read it with care:
- 3 clean turns per child is a small sample (one session each). The third intro line and the game line were spoken while
  she was talking and are not counted (the rule of the intro A/B).
- Two children at once were **not** run with a talking Nova. With no voice (below) 2 faces talking drew in 365-380 ms p50.
- Lips vs voice: minus = lips first. All within the range the intro A/B saw for the SoulX face (-20 to -140 ms).
- 19-20 pictures a second in the browser is the same for 1 and 3 children; it is the known SoulX stream question of the
  intro A/B, not a sharing effect. The other agent's fix (`NF_FACEFIX=1`, commit b3ca4cb on nova-lead-fast) was not in these runs.

**Honest verdict.** 3 children per pod works and nobody's game broke, but each child waits a little longer for her answer
and her picture pauses briefly more often. Whether that is good enough is the founder's call by eye and ear; nobody has
looked at the three recordings with sound yet. What N passes the 0.3 s rule strictly is not proven: 3 did not (one seat
+0.64 s on 3 turns), 2 was not run with voice.

## Cost per child per hour (GPU only, 0.89 USD/h)

| children on the pod | GPU cost per child per hour |
|---|---|
| 1 (today) | 0.89 USD |
| 2 | 0.45 USD |
| 3 (measured here) | 0.30 USD |

OpenAI voice is per child on top and does not change. A seat that sits empty still costs: 3 seats with 1 child = 0.89.

## What was built

One child = one **seat**: a brain process, a LiveKit room, a live SoulX face process. The game itself still runs in each
child's own browser (pose detection is there), so no game engine was touched.

| piece | where | what it does |
|---|---|---|
| boot | `tools/pod/nova_final_pod.sh` (`NF_MULTI`), `tools/pod/nova_multi_pod.sh` | N brains on ports 8765.., rooms `<NF_ROOM>-s1..sN`. **Ditto is not started**: a SoulX-only pod. Page flags `introface` + `introfast` are switched on, so the intro and the ending are drawn by the SoulX face |
| faces | `tools/pod/nova_multi.py`, `tools/pod/nova_face.py` (`FACE_SOLO=1`) | **one face process per child**, started one after another (120-185 s each, 6.3 GB each). Why processes: the capacity test passed 3 separate processes (p95 339 ms) and failed 3 threads on one renderer (p95 870 ms), and nobody has checked that one renderer can draw two children correctly |
| scheduler | `tools/pod/nova_face.py` (`FACE_SLOT_N`, `FACE_SLOT_K`) | child k's quiet pieces start k/N of a piece after a shared clock, so the draws do not start in the same instant. A quiet piece always ends on the child's slot (pictures not yet shown are dropped, or the last quiet picture is held up to 0.52 s). A piece of her words is never cut or held |
| line tail | `tools/pod/nova_face.py` (`FACE_PIP_TAIL_IDLE_MS`) | the last piece of her line is drawn as soon as the line has stopped arriving (0.4 s), not 0.45 s before it is due - that was too late once a draw takes 0.5-0.8 s |
| router | `pod/rt_lk.py` (`/session`, `/sessions`), `shared/nova-session.js`, `beta/freeze4.html` | link `...-8765.proxy.runpod.net/beta/freeze4?lang=en&s=auto` gives the first free seat (the page moves to that seat's port); `s=1..N` asks for one seat. No accounts, no queue |
| red banner | same | full pod / taken seat: "Nova is dancing with other friends right now - Your turn is coming - try again in a little bit!"; missing seat / seat not ready / not a shared pod: "Nova is still getting her dance room ready - Ask a grown-up to check the link, then try again!" The real reason is written underneath for the operator. Never a silent fallback |
| proof | `tools/pod/nova_multi.py`, `nova_multi_child.py`, `nova_multi_report.py` | N simulated children at once: the pod's own Chrome per child (own screen, own sound), recorded child lines from `test/phrases`, the intro A/B's rules |
| launcher | `tools/pod/nova_go.py`, `nova_final_ctl.py` | waits for the pod's own proof, pulls the files, deletes the pod. `NF_MULTI_STAY=1` then prints one link for all children and keeps the pod up to the cap (this "stay" path was not run) |
| tests | `test/nova_multi_face_test.py`, `test/nova_session_test.mjs` | the scheduler offline with stand-ins; the seat picker |

**Does anything still need Ditto?** Only arm A of the intro (her whole body with Ditto lips). The multi pod does not offer
it: with `NF_MULTI` every child gets the SoulX intro. Her body in the game is the usual clips.

## The router on the pod (looked at)

- Free pod, `s=2` asked through seat 1's address: the page moved to seat 2's address, Play screen, no banner.
- 1 child playing (seats 2-3 not loaded) and 3 children playing: `s=auto` and `s=1` -> the "dancing with other friends" banner
  (`docs/nova-multi-1203/banner-full-pod.png`); `s=9` -> the "dance room" banner. 7 of 7 as expected.
- Checked on 127.0.0.1 inside the pod. The move between RunPod proxy addresses (`-8765.` -> `-8766.`) is covered by the unit
  test only; `/sessions` and `/session` did answer through the proxy on ports 8765 and 8767.

## What the screenshots show (looked at, not only saved)

`docs/nova-multi-1203/sheet-3-children.jpg` (rows = seats 1-3, pod 2d1ebsun58siam, the 3-at-once run):
- intro: the big gold-framed window with her head and shoulders on the left, the stand-in child on the right; in seat 1
  the caption "You: I have a dog, his name is Max, and he dances with me every day." (she heard him). Seat 3's picture is
  its listening shot (its talking shot was not taken).
- game: her whole body in the room, the small face tile top-left with "Watching", "Dance!".
- freeze: the frost frame, tile says "FREEZE!", "FREEZE like a star!", the child side shows "FROZEN" and the ring.
- ending: the big window again beside the medal, 2 / 2 / 3 stars, "Play again".
The three rows look the same as each other and as the one-child run. No red banner in any session. Recordings with sound:
`go-2d1ebsun58siam/m-r1n1-s1.mp4`, `m-r2n3-s1.mp4`, `-s2`, `-s3` - not watched by anyone yet.

## Runs without voice (pods 1 and 2: the OpenAI account was empty from about 10:25 to 11:10 UTC)

`MULTI_ENGINE_ONLY=1`: no child, no brain voice; her recorded arrival line is fed to each face server the way the brain
feeds it. It proves drawing, scheduler and LiveKit publishing, not a conversation.

| run | faces | late pieces | underruns per seat | draw p50 / p95 / max ms | voice reaches the face -> on air, first piece | GPU busy mean | GPU memory |
|---|---|---|---|---|---|---|---|
| pod 1 (48-thread host), all talk nearly all the time | 1 | 0 | 10 | 344 / 407 / 435 | 0.54-0.86 s | 14 % | 6.3 GB |
| | 2 | 0 | 20, 13 | 365-380 / 562 / 599 | 0.61-0.78 s (3 over 1.1) | 31 % | 12.7 GB |
| | 3 | 0 | 22, 29, 25 | 496-563 / 775 / 825 | 0.81-1.9 s | 61 % | 19.0 GB |
| pod 2 (32-thread host, with the slot and tail fixes), all talk | 1 | 0 | 2 | 289 / 292 / 296 | 0.44-0.60 s | 17 % | 6.3 GB |
| | 3 | 0 | 18, 9, 15 | 505-513 / 714 / 737 | 0.85-1.16 s | 67 % | 19.0 GB |
| pod 2, taking turns (4 s of voice, 6 s quiet) | 1 | 0 | 12 | 288 / 290 / 294 | 0.43-0.53 s | 22 % | 6.3 GB |
| | 3 | 0 | 11, 11, 9 | 481-494 / 682 / 749 | 0.44-1.09 s | 66 % | 19.0 GB |

- Memory: 6.3 GB per face, 19.0 GB for three, no Ditto. A fourth face would need 25.3 GB: it does not fit on this card.
- Found on pod 1 and passed to the lead: the SoulX face sends 25 pictures a second while quiet and about 20 while she
  talks, with one child alone (her line plays about 20 % slower). Not a sharing effect. The other agent has since pushed a
  fix (b3ca4cb, `NF_FACEFIX=1`); it is not in this branch's runs.
- The scheduler keeps quiet pieces on their slot (pod 1: 199 and 185 pieces in a row within 24 ms). While she talks her
  pieces leave the slot (introfast starts her words at once), so with three talking the draws overlap: that is where the
  0.5-0.75 s draws and the extra 0.3 s come from. In the real sessions 69-74 % of all draws started on the slot.

## How to launch

    cd tools/pod; set -a; . /root/.maya/host.env; set +a; export RUNPOD_API_PY=<maya-lt>/maya_launch/maya_launch/runpod_api.py
    NF_NAME=<unique> NF_ROOM=<unique> NF_BRANCH=nova-multi NF_PROOF_LANG=en NF_LIVE2=1 NF_LEAD=1 DITTO_PRIME=26 NF_MIN_BALANCE=<floor> \
      NF_MULTI=3 MULTI_PLAN=1,3 python3 -u nova_go.py <full sha> <cap_min> 1

`MULTI_PLAN=1,3` = one child, then three at once (about 15 minutes of pod). Add `NF_MULTI_STAY=1` to keep the 3 seats up
afterwards for real players (not run yet). `NF_MULTI_FAST=false` = introface without introfast (not run).

## Still missing for production

1. **A start button / orchestrator.** Today a person runs the launcher; there is no "pod is full, start another one", no
   list of pods for the link to choose from. `s=auto` only knows the one pod it was opened on.
2. **Autoscaling and idle stop per seat.** The idle stop is per pod (growth of the brain logs). Three seats with one child
   cost the full 0.89 USD/h. Loading a seat takes 2-3 minutes, so seats must be warm before children arrive.
3. **A real seat claim.** A seat is "taken" once the page's voice socket is open (after Play). Two children who tap in the
   same moment can pick the same seat; a browser that dies without closing may hold a seat. Needs a claim with a timeout.
4. **The Ditto full-body case.** Not built. The capacity test says at most 2 children, one Ditto server each, and a mix
   (one child in a Ditto intro, another in the game) was never measured.
5. **Speed with three.** The extra 0.2-0.6 s and the 16-27 short holds per session. Ideas, none tried: keep her words on
   the slot grid (`NF_MULTI_FAST=false`), the other agent's `NF_FACEFIX`, 2 children per pod, a stronger card.
6. **Real conditions.** Only the pod's own Chrome (no real network, no phone), English only, one session per child, one
   machine. Children who all start within seconds were run; children arriving minutes apart (one in the intro while two
   are in the game) happened only by accident of timing.
7. **Privacy housekeeping.** All brains append to one `/workspace/convo.log`; it should be one file per seat.
8. **Hebrew banner words** were written by the CLI and not read by a Hebrew speaker.

## [CLI-FILL] list

1. Slot offset = k/N of a piece (the even spread the capacity test measured; no spec gives a schedule).
2. `FACE_SLOT_MIN_MS` 520 (13 pictures): a quiet piece is not made shorter than one draw alone.
3. `FACE_PIP_TAIL_IDLE_MS` 400: no new voice for 0.4 s = her line has ended (her voice arrives 3-15x faster than real time).
4. `FACE_PIP_RESERVE_MS` 700 on a multi pod (450 before): between the draw p50 and p95 with three faces.
5. `NF_MULTI` at most 3: four faces do not fit in the card's memory.
6. Banner words, English and Hebrew: no spec has them.
7. Proof child: 3 intro lines after 1.8 s of her silence (the intro A/B's clean rule plus one more turn).
8. Proof: all children tap Play in the same instant (the hardest case); a repeat of the same size would be 3 s apart (not run).
9. Voice-free runs: 0.2 s pieces fed at 10x real time; "turns" = 4 s of voice, 6 s quiet.
10. A seat counts as ready after its face has drawn 3 pieces.

## Pods and money

| pod | minutes (created -> deleted) | cost USD | what it was |
|---|---|---|---|
| 3qcvqrqfacjz72 | 17.8 | 0.26 | voice-free: 1, 2, 3 faces talking |
| bmm0qe4031x83k | 16.5 | 0.24 | voice-free with the fixes: 1 and 3 faces, all-talk and turns |
| 2d1ebsun58siam | 17.7 | 0.26 | the real proof: 1 child, then 3 children at once |

Total about 0.77 USD (cap 3.50). Cost = minutes x 0.89 USD/h; other agents' pods ran on the account at the same time, so
the balance fell by more. All three were deleted by id and confirmed gone on two list reads. One earlier launch failed
before any pod existed (a bug in the create call, fixed) and cost nothing.

## 2026-12-04 merged proof (nova-lead-fast 7f3df75, NF_MULTI=3 + NF_FACEFIX=1, pod 6wmrqy9241bx8n, 17 min)

| | 1 child alone | 3 children at once (seat 1 / 2 / 3) | before the merge (pod 2d1ebsun58siam) |
|---|---|---|---|
| reached the goodbye | yes | yes / yes / yes | yes x3 |
| child stops -> her first sound, median | 2.50 s | 2.95 / 2.97 / 2.53 s (all 8 turns 2.67) | 2.81 s |
| late pieces | 0 of 214 | 0 / 0 / 0 | 0 |
| underruns | 9 | 16 / 10 / 11 | 21 / 27 / 16 |
| holes mid-sentence | 0 | 0 / 0 / 0 | 0 / 0 / 1 |
| her voice speed (1.00 = real time) | 0.997 | 0.993 / 0.995 / 0.996 | not measured |
| GPU memory | 6.3 GB | 19.0 GB | 19.0 GB |
| router banners (full / taken / missing seat) | right | right | right |

Full table: docs/nova-multi-merged-report-1204.md. Evidence: /home/claude/work/go-6wmrqy9241bx8n/.
Default single-child boot on the same commit, flags off (pod 21isrb5ey0crr6, 7.5 min): speed gate p95 69.9 ms, late 0/112;
on-pod proof A exit 0. Not yet: nobody has watched the recordings with sound; a real player on a real phone.
