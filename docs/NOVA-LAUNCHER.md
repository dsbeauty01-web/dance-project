# Nova launcher: one command owns the machine (2026-11-29)

> **GPU providers (Refael, 2026-12-04):** RunPod + Vast.ai share one budget. Check the balance before every pod; if RunPod is under $5 use Vast.ai, if both are under $5 stop and ask. Rules, keys and Vast commands: `docs/GPU-PROVIDERS.md`. `nova_go.py` is RunPod-only. **On Vast.ai use `tools/pod/nova_vast.py <full commit>`** (same env, same speed gate and on-pod proof; HTTPS through a cloudflared tunnel; the machine destroys itself 40 min after the link): `docs/GPU-PROVIDERS.md` section 6.

Source: the Maya / Zara launcher hand-off of 2026-11-29 (changes 1, 2, 3, 5; 4 in a simple form). File: `tools/pod/nova_go.py`.

    cd tools/pod; set -a; . /root/.maya/host.env; set +a; export RUNPOD_API_PY=<maya-lt>/maya_launch/maya_launch/runpod_api.py
    NF_BRANCH=nova-lead-fast NF_PROOF_LANG=en NF_LIVE2=1 NF_LEAD=1 DITTO_PRIME=26 NF_MIN_BALANCE=<floor> \
      python3 nova_go.py <full commit> [cap_minutes=45] [tries=3]        # run as a background task, never detached

What it does, in order: keys present -> OpenAI has credit -> RunPod balance over the floor -> create -> wait for the pod's
own speed line -> SPEED GATE -> wait for the on-pod proof (her own browser plays; a red banner = fail) -> `HOST LINK:` ->
wait (cap, or nobody on the page for NF_IDLE_MIN, or the balance under the floor) -> pull the evidence -> delete the pod by
id and confirm it is gone. A kill (TERM/INT/HUP) is a clean stop. A slow machine is deleted and another one is taken.

| exit | meaning |
|---|---|
| 0 | ended clean (cap / idle / money) |
| 2 | REFUSED: a key is missing, OpenAI has no credit, or the RunPod balance is under the floor (nothing was created) |
| 3 | never ready, or the on-pod proof failed |
| 5 | every machine was slow |
| 130 | stopped by a signal |

## Speed gate (limits from Nova's own boots, not Zara's)
| boot (UTC) | p95 ms | late | underruns | what happened |
|---|---|---|---|---|
| 2026-11-28 03:54 | 129 | 0/116 | 0 | good |
| 2026-11-22 | - (p50 131) | 1/110 | 1 | good |
| 2026-11-28 03:34 | 556 | 8/103 | 22 | not played |
| 2026-11-29 03:15 | 798 | 18/97 | 56 | Refael: her voice and lips flicker; picture stopped 3 s twice |
| 2026-11-29 03:03 | 4092 | 28/30 | 200 | greeting 8 s late, "Nova did not start talking" |

Limits: p95 <= 300 ms, late <= 3, underruns <= 4 [CLI-FILL: between the good and the grey boots]. Every machine gets a row
in `docs/MACHINES.md`. `NF_GPU=<RunPod gpu ids>` asks for a stronger card than the RTX 4090 (not tried yet).

## Pod self-stop (change 5)
`tools/pod/nova_final_pod.sh` writes its deadline once to `/root/out/deadline` (NF_WATCH_MIN after the FIRST boot; the
launcher sets it to cap + 30) and a loop removes the pod with `runpodctl` at that time. A container restart reads the same
file. The old line fell back to the retired REST v1 DELETE.

## Not done
Idle detection is the growth of the brain log, not a real "child in the room" signal. No button for the phone yet
(hand-off change 8). GraphQL fallback: creation already goes through maya-lt's `runpod_api.py`.

## 2026-12-05 incident: pod 945qnlg68lj1jk ran ~9 hours (about 8.60 USD)
- The launcher (nova_go.py) runs on the session machine and died with the session, so its cap/idle stop never fired.
- The pod's own watchdog (90 min) called `runpodctl remove pod`, which did not stop it (known: runpodctl / REST v1 may not fire).
- Fix (nova_final_pod.sh): the watchdog now tries runpodctl, then GraphQL `podTerminate`, then `podStop`, and only counts a
  reply with "data" and no "errors" as done. NOT PROVEN on a pod yet - prove it on the next start with NF_WATCH_MIN short.
- Rule for every launch: also schedule a check from the session side (send_later at cap + 5 min) that terminates the pod by
  id if it is still listed. Never rely on one stop.
