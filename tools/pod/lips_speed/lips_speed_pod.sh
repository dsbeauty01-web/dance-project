#!/bin/bash
# tools/pod/lips_speed/lips_speed_pod.sh -- the LIPS-SPEED bench pod (2026-12-16, branch lips-speed-test).
# Question: can OUR GPU lip engines draw Nova's lips fast enough for a live kids app? (delay D = her voice arrives ->
# the matching lip frame is ready). Offline bench, no browser, no LiveKit, no brain, no keys needed on the pod.
#   1. self-stop watchdog (LS_WATCH_MIN, default 70) + serves ONLY /root/out on :8099
#   2. sparse clone of this branch; Nova's network volume gives the SoulX env/weights and the Ditto pack (nova_fastboot.sh)
#   3. SoulX-FlashHead Lite: chunk sizes via the model's own frame_num (lips_speed_soulx.py)
#   4. Ditto take-8 server on Nova's near-still square talk body: DITTO_PRIME x DITTO_CHUNK grid (lips_speed_ditto.py)
#   5. writes /root/out/DONE and waits for the launcher to terminate it
# Keys: none are echoed. No `set -x`.
OUT=/root/out; mkdir -p $OUT
exec >>$OUT/boot.log 2>&1
echo "===== LIPS-SPEED POD $(date -u) pod=${RUNPOD_POD_ID:-?} ====="
stage(){ echo "STAGE $(date -u +%H:%M:%S) $*"; echo "$(date -u +%H:%M:%S) $*" >> $OUT/STAGES; }
WATCH=${LS_WATCH_MIN:-70}
DL=$OUT/deadline; [ -f "$DL" ] || echo $(( $(date +%s) + WATCH * 60 )) > "$DL"
( while [ "$(date +%s)" -lt "$(cat $DL)" ]; do sleep 30; done
  echo "$(date -u +%H:%M:%S) WATCHDOG fired (${WATCH} min)" >> $OUT/STAGES
  for i in 1 2 3 4 5 6 7 8 9 10; do
    curl -s -m 20 -A lips-speed/1.0 -X DELETE -H "Authorization: Bearer $RUNPOD_API_KEY" "https://api.runpod.io/v2/pods/$RUNPOD_POD_ID" && sleep 20
    runpodctl remove pod "$RUNPOD_POD_ID" 2>/dev/null && break
    curl -s -m 20 -A lips-speed/1.0 -X POST -H "Content-Type: application/json" -H "Authorization: Bearer $RUNPOD_API_KEY" \
      -d '{"action":"stop"}' "https://api.runpod.io/v2/pods/$RUNPOD_POD_ID/action"
    sleep 30
  done ) >$OUT/selfstop.log 2>&1 &
( cd $OUT && nohup python3 -m http.server 8099 >/dev/null 2>&1 & )
stage "boot (watchdog ${WATCH} min) nproc=$(nproc) cpu.max=$(cat /sys/fs/cgroup/cpu.max 2>/dev/null)"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader >> $OUT/STAGES 2>&1

# apt (python3.10-dev for the SoulX torch.compile warm-up, libs for mediapipe/cv2) + a static ffmpeg in parallel
( timeout 400 bash -c "apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3.10 python3.10-dev wget libgl1 libglib2.0-0 libsndfile1 libgles2 libegl1" > $OUT/apt.log 2>&1
  echo "apt rc=$?" >> $OUT/apt.log ) &
APID=$!
( curl -fsSL -m 240 https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linux64-gpl.tar.xz \
   | tar -xJ --strip-components=2 -C /usr/local/bin --wildcards '*/bin/ffmpeg' '*/bin/ffprobe' ) > $OUT/ffmpeg_get.log 2>&1 &
FPID=$!

BR=${LS_BRANCH:-lips-speed-test}
git clone -q --depth 1 --filter=blob:none --no-checkout -b "$BR" https://github.com/dsbeauty01-web/dance-project /root/repo \
 && cd /root/repo && git sparse-checkout set --no-cone '/tools/pod/' '/media/light/her_voice_intro.wav' && git checkout -q "$BR"
R=/root/repo; stage "repo $(cd $R && git rev-parse --short HEAD)"
[ -s $R/media/light/her_voice_intro.wav ] || { stage "FAILED: her voice file missing in the clone"; touch $OUT/DONE; sleep infinity; }

# Nova's volume: SoulX env + weights + the Ditto pack (same parts every Nova fast boot uses)
[ -n "${NF_VOLUME_DIR:-}" ] || { stage "FAILED: no network volume mounted (NF_VOLUME_DIR unset)"; touch $OUT/DONE; sleep infinity; }
. $R/tools/pod/nova_fastboot.sh
export MAYA_LOGS=$OUT/ditto_logs DITTO_PACK=${DITTO_PACK:-ditto-pack-v2}; mkdir -p $MAYA_LOGS
( t=$(date +%s)
  if [ -s "$NFB_P/ditto.ok" ] && [ -s "$NFB_P/ditto.tar" ]; then
    mkdir -p /workspace && tar -xf "$NFB_P/ditto.tar" -C /workspace && stage "ditto pack from volume in $(( $(date +%s) - t )) s"
  else stage "VOLUME PART MISSING: ditto - GitHub pack"; touch /root/nfb_save_ditto; fi
  DITTO_SETUP_ONLY=1 bash $R/tools/pod/ditto_take8/ditto_up.sh > $OUT/ditto_setup.log 2>&1; echo "rc=$?" >> $OUT/ditto_setup.log ) &
DSPID=$!
nfb_wait_ltenv
wait $WPID; stage "soulx weights: $(head -1 $OUT/weights.txt)"
[ -s "$SOULX_ROOT/ACTIVATE.sh" ] && . "$SOULX_ROOT/ACTIVATE.sh"
wait $APID; wait $FPID; stage "apt: $(tail -1 $OUT/apt.log) ffmpeg: $(command -v ffmpeg) $(ffmpeg -version 2>/dev/null | head -1 | cut -c1-40)"

# her voice, 16 kHz mono (the file is 24 kHz, OpenAI voice marin, 15.4 s)
ffmpeg -loglevel error -y -i $R/media/light/her_voice_intro.wav -ac 1 -ar 16000 /root/voice16k.wav
stage "voice16k $(ffprobe -v error -show_entries format=duration -of csv=p=0 /root/voice16k.wav) s"

# 3) SoulX-FlashHead Lite
mkdir -p $OUT/soulx
SD=${SOULX_DIR:-$SOULX_ROOT/SoulX-FlashHead}
stage "soulx start (dir $SD, lossy_accel=${FLASHHEAD_LOSSY_ACCEL:-unset})"
if [ "${LS_SKIP_SOULX:-0}" = 1 ]; then stage "soulx skipped (LS_SKIP_SOULX=1)"; else
  for LA in ${LS_LOSSY_PASSES:-0}; do     # LS_LOSSY_PASSES="0 1": a second pass with FLASHHEAD_LOSSY_ACCEL=1 (FP8)
    if [ "$LA" = 1 ]; then export FLASHHEAD_LOSSY_ACCEL=1; else unset FLASHHEAD_LOSSY_ACCEL; fi
    ( cd $SD && timeout ${LS_SOULX_TIMEOUT:-1500} $PY $R/tools/pod/lips_speed/lips_speed_soulx.py /root/voice16k.wav $R/tools/pod/assets/nova_face_ref.png $OUT/soulx ) > $OUT/soulx/run_lossy$LA.log 2>&1
    stage "soulx lossy=$LA done rc=$? : $(grep -c '^RESULT' $OUT/soulx/run_lossy$LA.log) results; $(grep '^RESULT' $OUT/soulx/run_lossy$LA.log | cut -c1-330 | tr '\n' ' ')"
  done; unset FLASHHEAD_LOSSY_ACCEL; fi

# 4) Ditto grid (one server at a time on this GPU; SoulX has exited)
wait $DSPID; stage "ditto setup: $(tail -2 $OUT/ditto_setup.log | tr '\n' ' ' | cut -c1-200)"
mkdir -p $OUT/ditto
export DITTO_SRC=$R/tools/pod/assets/nova_talk_square_closed.mp4 DITTO_FACE_ROBUST=1 DITTO_AMP=${DITTO_AMP:-0.8} DITTO_GRAIN=0 DITTO_MASK=lower \
       DITTO_PASTE_GATE=1 DITTO_PASTE_OFF_MS=80 DITTO_PASTE_XFADE_MS=120 DITTO_ON_RMS=0.012 DITTO_FAST_CLOSE=1 DITTO_DEBT_FIX=1 \
       DITTO_FAST_PRIME=1 DITTO_VAD=1 DITTO_EYE_HOLD=1 DITTO_THREADS=6 DITTO_STATS_EVERY=25 DITTO_GATE=1
[ "${LS_SKIP_DITTO:-0}" = 1 ] && LS_DITTO_CFGS=" "
for cfg in ${LS_DITTO_CFGS:-26:10 35:25 26:25 20:25 15:25 10:25 5:25 35:12 26:12 20:12 15:12 10:12 5:12 26:5 20:5 15:5 10:5 5:5}; do
  P=${cfg%%:*}; C=${cfg##*:}; tag=p${P}_c${C}
  export DITTO_PRIME=$P DITTO_CHUNK=$C DITTO_TAKE_TIMEOUT=$(python3 -c "print(round($C*0.04*0.875,3))")
  pkill -f ditto_server.py; for i in $(seq 1 20); do pgrep -f ditto_server.py >/dev/null || break; sleep 0.5; done   # ditto_up.sh exits "already ready" on a live server
  t=$(date +%s); bash $R/tools/pod/ditto_take8/ditto_up.sh > $OUT/ditto/up_$tag.log 2>&1; rc=$?
  grep -q '"prime": *'$P'[,}]' <(curl -fsS -m3 http://127.0.0.1:8031/health) || { stage "ditto $tag: server reports another prime - SKIPPED"; continue; }
  stage "ditto $tag server rc=$rc in $(( $(date +%s) - t )) s"
  [ $rc = 0 ] || { tail -5 $OUT/ditto/up_$tag.log >> $OUT/STAGES; continue; }
  timeout 300 python3 $R/tools/pod/lips_speed/lips_speed_ditto.py /root/voice16k.wav $OUT/ditto $tag > $OUT/ditto/run_$tag.log 2>&1
  stage "ditto $tag bench rc=$?: $(grep '^RESULT' $OUT/ditto/run_$tag.log | cut -c1-220)"
done
pkill -f ditto_server.py
cp $MAYA_LOGS/ditto_server.log $OUT/ditto/ditto_server.log 2>/dev/null
nfb_save
( cd $OUT && find . -type f \( -name '*.json' -o -name '*.mp4' -o -name '*.log' -o -name STAGES \) | sed 's|^\./||' | sort > FILES )
stage "DONE"; touch $OUT/DONE
sleep infinity
