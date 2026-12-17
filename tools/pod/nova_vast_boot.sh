#!/bin/bash
# tools/pod/nova_vast_boot.sh -- NOVA-VAST (2026-12-04): Nova on a Vast.ai RTX 4090, started by tools/pod/nova_vast.py.
# Why: RunPod under $5 and three slow 4090s in a row (docs/MACHINES.md 2026-12-04 07:53-08:07); Vast has credit.
# Vast has no RunPod network volume and the key-holder has no exportable ghcr token, so this machine:
#   1. boots the public nvidia/cuda:12.4.1-cudnn-devel-ubuntu22.04 (the base of Maya's own Dockerfile -> same libs the
#      Ditto pack was built on), installs python3 + the system packages
#   2. arms its own stop: at the deadline in /root/out/vast_deadline (NV_HARD_MIN after the first boot; the launcher moves
#      it to "link + 40 min" once the proof passed) it DESTROYS itself with the instance's own key ($CONTAINER_API_KEY)
#   3. opens cloudflared quick tunnels (https://*.trycloudflare.com): :8765 the page (camera/mic need HTTPS), :8099 the
#      proof files, :8098 the launcher's inbox (tools/pod/nova_vast_inbox.py, secret path). The tunnel hosts are written as
#      empty files /root/url/p<port>-<host> so the launcher can read them with `vastai execute <id> 'ls /root/url'`.
#   4. waits for the launcher's files in /root/in: maya-ops.tgz (Maya's maya-ops/lt *.py at the commit that built
#      soulx-wide-v2, read-only copy), ditto_urls.json (signed one-hour links to the ditto-pack-v2 shards), go
#   5. in parallel: /opt/ltenv rebuilt with pip exactly as maya-lt Dockerfile.soulx at 15324847 did (python3.10 venv,
#      torch 2.6.0 cu124 + the pinned SoulX set) | the Ditto pack (ditto_pack_get.py with the signed links) | SoulX weights
#      (soulx_fetch.py, Hugging Face, public)
#   6. runs tools/pod/nova_final_pod.sh UNCHANGED (speed line, on-pod proof A, the brain + face, the page on :8765)
# Keys come in as instance env; this script never echoes them. No `set -x`.
OUT=/root/out; mkdir -p $OUT /root/in /root/url
exec >>$OUT/vast_boot.log 2>&1
stage(){ echo "STAGE $(date -u +%H:%M:%S) $*"; echo "$(date -u +%H:%M:%S) $*" >> $OUT/STAGES; }
# Vast's onstart may run without the docker -e variables: take any missing one from PID 1's environment
while IFS= read -r -d '' kv; do k=${kv%%=*}; [ -z "${!k:-}" ] && export "$kv"; done < /proc/1/environ 2>/dev/null
SHA=${NV_SHA:?NV_SHA missing}; RAW=https://raw.githubusercontent.com/dsbeauty01-web/dance-project/$SHA
stage "vast boot: instance ${CONTAINER_ID:-?} commit ${SHA:0:8} nproc=$(nproc) gpu=$(nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>&1 | head -1)"

# 1) system packages (python3 first: everything below needs it)
export DEBIAN_FRONTEND=noninteractive
t=$(date +%s)
for i in 1 2 3; do
  timeout 600 bash -c "apt-get -o Acquire::Retries=5 update -qq && apt-get -o Acquire::Retries=5 install -y -qq --no-install-recommends python3 python3-pip python3.10-venv python3.10-dev git curl wget ca-certificates ffmpeg libgl1 libglib2.0-0 libsndfile1 xvfb pulseaudio fonts-noto-color-emoji fonts-dejavu-core procps util-linux psmisc" > $OUT/vast_apt.log 2>&1 && break
  sleep 5; done
stage "vast apt: rc $? in $(( $(date +%s) - t )) s python3=$(command -v python3) ffmpeg=$(command -v ffmpeg) xvfb=$(command -v Xvfb)"
python3 -m pip install -q --break-system-packages vastai > $OUT/vast_pip.log 2>&1 || python3 -m pip install -q vastai >> $OUT/vast_pip.log 2>&1

# 2) self-stop: destroy (not stop: a stopped Vast machine still bills its disk, docs/GPU-PROVIDERS.md section 3)
DL=$OUT/vast_deadline; [ -f "$DL" ] || echo $(( $(date +%s) + ${NV_HARD_MIN:-75} * 60 )) > "$DL"
( while [ "$(date +%s)" -lt "$(cat $DL)" ]; do sleep 20; done
  echo "$(date -u +%H:%M:%S) VAST WATCHDOG fired (deadline file) - destroying instance ${CONTAINER_ID:-?}" >> $OUT/STAGES
  for i in 1 2 3 4 5 6; do vastai destroy instance "$CONTAINER_ID" -y --api-key "$CONTAINER_API_KEY" && break; sleep 15; done
  vastai stop instance "$CONTAINER_ID" --api-key "$CONTAINER_API_KEY"
  pkill -f rt_lk.py; pkill -f nova_face.py; pkill -f ditto_server.py; pkill -f cloudflared ) > $OUT/vast_selfstop.log 2>&1 &
stage "vast self-stop armed: destroy at $(date -u -d @$(cat $DL) +%H:%M:%S) UTC"

# 3) results server, inbox, tunnels
( cd $OUT && nohup python3 -m http.server 8099 >/dev/null 2>&1 & )
curl -fsSL "$RAW/tools/pod/nova_vast_inbox.py" -o /root/nova_vast_inbox.py && ( nohup python3 /root/nova_vast_inbox.py >/dev/null 2>&1 & )
# 2026-12-04 instance 64047038 (Maryland): all three tunnels came back empty -> download retried, and each tunnel is
# restarted up to 3 times (trycloudflare can refuse a first request) [CLI-FILL] 3 tries
for t in 1 2 3; do curl -fsSL -o /usr/local/bin/cloudflared https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 && chmod +x /usr/local/bin/cloudflared && break; sleep 5; done
cf(){ pkill -f "url http://localhost:$1" 2>/dev/null; ( nohup cloudflared tunnel --no-autoupdate --url http://localhost:$1 > /root/cf_$1.log 2>&1 & ); }
for p in 8099 8765 8098; do cf $p; sleep 3; done
for p in 8099 8765 8098; do
  for t in 1 2 3; do
    for i in $(seq 1 40); do h=$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' /root/cf_$p.log | head -1); [ -n "$h" ] && break; sleep 2; done
    [ -n "$h" ] && break; echo "tunnel :$p try $t failed: $(tail -2 /root/cf_$p.log | tr '\n' ' ' | cut -c1-200)" >> $OUT/STAGES; cf $p; sleep 5
  done
  h=${h#https://}; [ -n "$h" ] && touch /root/url/p$p-$h; echo "NV_TUNNEL_$p=$h"; echo "NV_TUNNEL_$p=$h" > /proc/1/fd/1 2>/dev/null
  [ $p = 8098 ] || stage "tunnel :$p ${h:-FAILED}"
done
[ -n "$(ls /root/url)" ] || stage "FAILED: no tunnel (cloudflared $(cloudflared --version 2>&1 | head -1))"

# 4) the launcher's files
for i in $(seq 1 450); do [ -f /root/in/go ] && break; sleep 2; done
[ -f /root/in/go ] || { stage "FAILED: the launcher never sent its files (15 min)"; sleep infinity; }
stage "vast inbox: $(cd /root/in && ls -la | awk 'NR>1{print $NF":"$5}' | tr '\n' ' ')"
mkdir -p /opt && tar -xzf /root/in/maya-ops.tgz -C /opt && stage "maya-ops: $(ls /opt/maya-ops/lt | wc -l) files (flashhead_renderer $(ls -la /opt/maya-ops/lt/flashhead_renderer.py | awk '{print $5}') bytes)"

# 5a) /opt/ltenv (maya-lt Dockerfile line 44 + Dockerfile.soulx steps 1-2 at 15324847; LiveTalking's own requirements and
#     /opt/mtenv are left out: MuseTalk is not in Nova's chain) + what nova_final_pod.sh would pip anyway.
#     [CLI-FILL] mediapipe 0.10.15, not the image's 0.10.9: 0.10.9 is no longer on PyPI (pip, 2026-12-04: "from versions:
#     0.10.15, ..."); 0.10.15 is the nearest that installs (Ditto has its own venv; this one is the SoulX face's).
( t=$(date +%s); L=$OUT/vast_ltenv.log; P=/opt/ltenv/bin/python
  python3.10 -m venv /opt/ltenv > $L 2>&1 && $P -m pip install -q -U pip wheel >> $L 2>&1
  $P -m pip install -q --progress-bar off "torch==2.6.0" "torchvision==0.21.0" "torchaudio==2.6.0" --index-url https://download.pytorch.org/whl/cu124 >> $L 2>&1
  $P -m pip install -q --progress-bar off "diffusers==0.34.0" "transformers==4.57.3" "tokenizers>=0.20.3" "accelerate>=1.8.1" "xfuser==0.7.0" \
     "loguru==0.7.3" "easydict==1.13" ftfy imageio imageio-ffmpeg scikit-image "pyloudnorm==0.2.0" librosa tqdm "opencv-python-headless<5" \
     "mediapipe==0.10.15" requests numpy soundfile livekit livekit-api aiohttp playwright >> $L 2>&1
  $P -m pip uninstall -y opencv-python opencv-contrib-python opencv-contrib-python-headless >> $L 2>&1
  $P -m pip install -q --progress-bar off --force-reinstall "opencv-python-headless<5" >> $L 2>&1
  echo "LTENV $($P -c 'import torch, diffusers, transformers, cv2, xfuser, livekit.rtc; print("torch", torch.__version__, "cuda", torch.cuda.is_available(), "diffusers", diffusers.__version__, "cv2", cv2.__version__)' 2>&1 | tail -1) in $(( $(date +%s) - t )) s" >> $L
) &
LPID=$!
# 5b) the Ditto pack, unpacked to /workspace/ditto (ditto_up.sh then only starts the server)
( mkdir -p /workspace; curl -fsSL "$RAW/tools/pod/ditto_take8/ditto_pack_get.py" -o /root/ditto_pack_get.py
  DITTO_PACK_URLS=/root/in/ditto_urls.json timeout 900 python3 /root/ditto_pack_get.py ditto-pack-v2 /workspace/.ditto_pack /workspace > $OUT/vast_ditto_pack.log 2>&1
  echo "rc=$?" >> $OUT/vast_ditto_pack.log; rm -rf /workspace/.ditto_pack ) &
DPID=$!
# 5c) SoulX weights (Hugging Face, public; the image route fetches them the same way at boot)
( timeout 1200 python3 /opt/maya-ops/lt/soulx_fetch.py --root /opt/soulxroot --jobs 4 > $OUT/vast_weights.log 2>&1; echo "rc=$?" >> $OUT/vast_weights.log ) &
WPID=$!
wait $LPID; stage "vast ltenv: $(grep LTENV $OUT/vast_ltenv.log | cut -c1-200)"
wait $DPID; stage "vast ditto pack: $(grep -E 'PACK_OK|PACK_FAIL|rc=' $OUT/vast_ditto_pack.log | tr '\n' ' ' | cut -c1-200) env_ok=$([ -s /workspace/ditto/.env_ok ] && echo yes || echo NO)"
wait $WPID; stage "vast weights: $(tail -2 $OUT/vast_weights.log | tr '\n' ' ' | cut -c1-200) activate=$([ -s /opt/soulxroot/ACTIVATE.sh ] && echo yes || echo NO)"

# 6) Nova's own boot, unchanged (it clones NF_BRANCH, starts Ditto + brain + face, measures speed, plays proof A)
curl -fsSL "$RAW/tools/pod/nova_final_pod.sh" -o /root/f4.sh || { stage "FAILED: could not fetch nova_final_pod.sh"; sleep infinity; }
export PY=/opt/ltenv/bin/python SOULX_ROOT=/opt/soulxroot
stage "vast: handing over to nova_final_pod.sh (branch ${NF_BRANCH:-?})"
bash /root/f4.sh
sleep infinity
