# GPU providers: RunPod + Vast.ai (shared by Maya, Nova and every Refael session)

Refael's rule, 2026-12-04: **two GPU accounts, one shared budget. Check the balance before every pod. If one account is under $5, use the other.** Never stop work just because one account is low, as long as the other has money.

## 1. Accounts and keys
| Provider | Key (env var in `~/.maya/host.env`) | Balance check | Top-up link for Refael |
|---|---|---|---|
| RunPod | `RUNPOD_API_KEY` (marketing: `RUNPOD_API_KEY__MARKETING`) | automatic in `tools/pod_up.py` (`check_balance`) | https://www.runpod.io/console/user/billing |
| Vast.ai | `VAST_API_KEY` | **the key cannot read the balance** (Vast requires a 2-step-verified login). Ask Refael for the number, or read it in his Chrome at the link (Claude in Chrome) | https://cloud.vast.ai/billing/ |

Load keys only with `set -a; . ~/.maya/host.env; set +a`. Never print, echo or commit a key. `set -x` around keys is forbidden.
The Vast key CAN list, create and destroy machines (checked 2026-12-04: list works, 0 running).

## 2. Which provider to use
1. Check RunPod balance (`pod_up.py` does it). If it is **$5 or more**, use RunPod as usual (Secure Cloud, RTX 4090, cap $1.50/h).
2. If RunPod is **under $5**, use Vast.ai, provided Vast has $5 or more (ask Refael for the Vast number if you don't have it from today).
3. If **both** are under $5: stop, tell Refael in one line with both top-up links. Do not start a pod.
4. Log every pod in `release/PRESS-TABLE.md` with the provider name (`runpod` / `vast`), id, minutes and cost, and update the pod column in `release/SESSIONS.md`.

## 3. Vast.ai quick use (REST, base `https://console.vast.ai/api/v0`, header `Authorization: Bearer $VAST_API_KEY`)
Easiest: the CLI. `pip install --break-system-packages vastai`, then `vastai set api-key "$VAST_API_KEY"` (stores it in `~/.config/vastai`, not in the repo).
- **Find a machine (closest to our RunPod "Secure 4090")**:
  `vastai search offers 'gpu_name=RTX_4090 num_gpus=1 verified=true datacenter=true reliability>0.98 inet_down>300 disk_space>=60' -o 'dph+'`
  Pick the cheapest offer under **$1.50/h** (`dph_total`). Prefer `datacenter=true` (the Secure Cloud equivalent).
- **Create**: `vastai create instance <OFFER_ID> --image <same docker image you use on RunPod> --disk 60 --ssh --direct --env '-p 8000:8000 -e KEY=VALUE' --onstart-cmd 'bash /start.sh' --label <LANE>-<job>`
  (label = your lane prefix, same naming rule as RunPod).
- **See yours**: `vastai show instances` (GET `/instances/`).
- **Stop billing / delete**: `vastai destroy instance <ID>` (DELETE `/instances/<ID>/`). **Destroy, don't just stop**: a stopped Vast machine still bills for disk.
- **Reach it**: Vast gives a public IP and **mapped ports** (container 8000 → some host port). Read them from `vastai show instance <ID> --raw` (`public_ipaddr`, `ports`). There is **no `*.proxy.runpod.net`**: code that builds RunPod proxy URLs must take the Vast IP:port instead. Plain HTTP unless you add TLS; for a browser mic/camera page you still need HTTPS (put it behind our Render gateway as today).

## 4. Differences that bite (read before porting a RunPod script)
- Volumes: RunPod network volumes do not exist on Vast. Weights download again on each machine (our boots pull 10-50 GB: budget ~2-5 min).
- Machines are other people's hosts unless `datacenter=true`; never put client data on a non-datacenter host.
- Boot can fail or a host can vanish: same one-retry rule as RunPod, then report.
- Billing is per second while running, plus disk storage until destroyed.
- The Maya pod tools (`pod_up.py`, …) are **RunPod-only today**. **Nova has a Vast launcher: `tools/pod/nova_vast.py`** (section 6).
- Measured 2026-12-04: `vastai execute` works **only on stopped instances** (error 400 on a running one). Read a running
  machine through `vastai logs <id>` (the container's own output) or a tunnel.
- No SSH from the Claude sandbox (HTTPS only). Everything reaches the machine through cloudflared quick tunnels.
- The private image `ghcr.io/dsbeauty01-web/maya-lt:*` cannot be pulled on Vast from here: RunPod keeps the ghcr password
  (registry credential `ghcr-2026-11-21`, write-only) and `host.env` has no GitHub token (`MAYA_ASSETS_TOKEN` is empty).
- HuggingFace weights on a Hungarian host came at about 6-7 MB/s per file (xet CDN in the US): the SoulX 7.8 GB is the slow step.

## 6. Nova on Vast (2026-12-04): `tools/pod/nova_vast.py`
    cd tools/pod; NF_BRANCH=nova-lead-fast NF_PROOF_LANG=en NF_LIVE2=1 NF_LEAD=1 DITTO_PRIME=26 python3 nova_vast.py <full commit> [tries=2]
- Picks the cheapest offer of the query in section 3 with >= 24 CPU cores (`NV_MIN_CORES`) under 1.50 USD/h; money cap
  `NV_CAP_USD` (default 3.00) counted as dph x minutes of its own machines; label `nova-vast-<mmdd>`.
- Image: public `nvidia/cuda:12.4.1-cudnn-devel-ubuntu22.04` (the base of maya-lt's Dockerfile = what the Ditto pack was built on).
- The machine (`tools/pod/nova_vast_boot.sh`): apt -> self-destroy armed -> tunnels -> waits for the launcher's files ->
  in parallel /opt/ltenv by pip (maya-lt Dockerfile.soulx at 15324847, the commit that pushed soulx-wide-v2, run 37286298602),
  the Ditto pack from **signed one-hour GitHub links** made by the launcher (no token on the machine), SoulX weights from HF
  -> `nova_final_pod.sh` unchanged (speed line, proof A, brain, face, page on :8765).
- Same speed gate and proof check as `nova_go.py`. Pass -> `HOST LINK: https://<x>.trycloudflare.com/beta/freeze4?lang=en`,
  the machine stays up and destroys itself `NV_STAY_MIN` (40) min later with its own `$CONTAINER_API_KEY`. Fail -> destroyed
  by id and confirmed gone on two reads. Every machine gets a `vast <id>` row in `docs/MACHINES.md`.

## 5. Hard rules (unchanged, both providers)
Never touch another session's machines · Maya and Nova never touch each other's pods · 0 of your machines running or stopped after every stage · terminate/destroy by ID · one machine per job · log cost.