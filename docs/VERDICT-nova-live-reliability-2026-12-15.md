# Nova live: why it failed for Refael, what is fixed, and the plan (2026-12-15)

Written after Refael's own play on pod tnptggyoeh3kal ("failing to load or too slow... it should work 100 % of the time").
Evidence: the pod's rtlk.log of his two sessions (saved in /home/claude/work/live-tnpt/rtlk.log) and docs/MACHINES.md.

## 1. What really failed (measured)

| # | Failure | Evidence | Cause |
|---|---|---|---|
| 1 | Play button came after 45-108 s | his page clock at "ready": 107.9 s and 45.4 s; robot next to the pod: 1.2 s | The page waited for the whole 17.6 MB dance film + a 6.5 MB stand-by clip (twice) + the tracker, all through the pod's proxy in Romania |
| 2 | Her picture at 5-12 pictures a second | `lead reveal fps 10 / 12`, `steady: low 5 fps`; packet loss 0, delay 130-170 ms | The pod sends ONE video size at 4 Mbit (+ 3 Mbit small face). A slow link cannot take it, and with one size the server can only drop pictures |
| 3 | She did not understand him (4 of 4 turns dropped) | `[INPUT-LOCK] dropped: noise` x4; room floor -42 dBFS = "LOUD"; second ear heard nothing | Loud room + the strict two-ears rule. OPEN - his recording is on the pod volume (/nfb/nova-sessions/2026-12-15), not yet studied |
| 4 | Machines: 17 of 59 pods were slow and thrown away (29 %); 6 of the last 19 | docs/MACHINES.md | RunPod host lottery in the one data centre our volume lives in. Each miss costs 4-6 min and about $0.08 |
| 5 | Closing the pod hung for minutes | REST v1 calls timed out, GraphQL answered 401 | RunPod API routes; the list call (v2) worked. The pod was confirmed gone at the end |
| 6 | 4 robot tests died at once on 2026-12-14 | `insufficient_quota` in rtlk.log | OpenAI credit ran out. No balance check before a run |

## 2. Fixed today (code, tested without a pod)

- **Play no longer waits for the dance film.** The film loads in the background during her intro; the dance and the dance break
  show "Loading the dance N %" if it is still on its way. Stand-by clip starts only when Play is live (and is the 2.6 MB square one).
- **Lighter dance film** (960x540, 10.8 MB instead of 17.6 MB; `?hq=1` = the original, kept).
- **Slow-link test** `node test/far_player_load_test.mjs` (real Chrome, 2.5 Mbit, 150 ms):
  old page Play after **119.6 s** -> new page **21.9 s**; film ready 75.8 s (before the dance, which starts about 85 s in).
  Fast link: Play 2.6 s. The 21.9 s that is left is the body tracker (about 7 MB); under 15 s needs Play before the tracker (not built).
- **Smaller live video**: body 1.2 Mbit, small face 0.8 Mbit (was 4 + 3). Set in the new launcher. NOT yet proven on a pod.
- **One-command launcher** `tools/pod/nova_live.sh play|test`: all approved settings in one place, waits for a free GPU,
  throws away slow machines, refuses to start without a balance of $1.50.

## 3. Not proven yet (needs a pod = needs a RunPod top-up; balance now about $1, unreadable by API)

1. The 1.2 Mbit picture from far away. Proof = Refael's own play, plus a robot on a shaped link.
2. Hearing in a loud room (his recording must be pulled from the volume first).
3. The whole loop with these changes (last full PASS was before them).

## 4. Honest verdict on the technology

- **Keep:** the game pages, the tracker, the live voice brain, the game loop. They passed every robot run once the machine was good.
- **The weak part is "one rented GPU machine per child, started on demand".** 29 % bad machines, 8-12 min to start,
  one region (Romania), $0.89 an hour even when idle. Code cannot make that "100 % of the time". It is fine for a booked demo; it is not a product.
- **Live pasted lips are the most expensive 20 % of the magic.** They need that GPU. Everything else runs in the browser.

## 5. Commercial plan (3 steps, cheapest first)

| Step | What | Works on bad wifi | GPU | When |
|---|---|---|---|---|
| A. "Voice-live" Nova | Her baked body clips + live voice (voice in the air, mouth closed or the baked talking loop). No pod picture at all | yes | none (only the voice brain) | 2-3 days. This is the version that can be sold now |
| B. Booked live sessions | Today's full live-lips build, but the pod is started 15 min before a booked slot by the launcher, several children per pod (NF_MULTI exists) | medium | 1 pod per slot | after 1 and 3 above pass |
| C. Managed live face | Replace our pod with a hosted real-time avatar (LemonSlice: $0.10-0.22 a minute, vendor numbers, Sep-Oct 2026). No machines to run. Unknown: does it hold Nova's cartoon look and our lips bar | medium | theirs | 1-day test before deciding |

Recommendation: build A now and sell it; keep B for demos; test C for one day. If C holds her look, drop our own pods.
If Refael's next far-away play still fails after the fixes in section 2, stop work on B and ship A.

## 6. Launcher rules added by this review

- Balance first (RunPod AND OpenAI) - a run without a balance figure is refused.
- A robot round must pass before any link is sent (already so).
- The robot sits next to the pod, so a robot PASS says nothing about a far player: every release also needs the slow-link test
  and one play from the player's own country.
