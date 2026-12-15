#!/bin/bash
# tools/pod/nova_final_pod.sh — the ONE-SHOT proof pod for NOVA-FINAL (2026-11-12, Refael: "Nova: the new skill and full
# switch to Ditto"). Same shape as tools/pod/freeze4_pod.sh (Maya's SoulX image, no network volume, nothing of Maya's is
# changed). It:
#   1. arms a self-stop (NF_WATCH_MIN, default 55) and serves ONLY /root/out on :8099 (results, no keys)
#   2. clones this branch sparsely, starts the Ditto install (prebuilt pack) at once, then Chrome/Xvfb/Pulse + python deps
#   3. Ditto on her Ditto-Gold-gated talk body (tools/pod/assets/nova_talk_wide.mp4, gold_gate body PASS) with the Gold
#      recipe flags; the brain (pod/rt_lk.py, NOVA_FACE_SOULX=1 NOVA_FACE_DUAL=1); the face server FACE_RENDERER=dual
#   4. SPEED: 45 s of the live loop in wide mode (silence) -> Ditto ms per chunk, late chunks, underruns
#   5. W: her real voice (the two arrival lines, EN + HE) through the live face server in wide mode -> the Ditto cut the
#      gold gate reads (exactly the frames + voice that were published, 1080x1920)
#   6. A: the real run — beta/freeze4 in Chrome: intro WIDE (Ditto) -> game start with the PiP SoulX face -> ending WIDE,
#      recorded with sound (x11grab + PulseAudio)
#   7. writes /root/out/DONE and waits to be terminated
# Keys come in as pod env; this script never echoes them. No `set -x`.
OUT=/root/out; mkdir -p $OUT
exec >>$OUT/boot.log 2>&1
echo "===== NOVA-FINAL POD $(date -u) pod=${RUNPOD_POD_ID:-?} ====="
stage(){ echo "STAGE $(date -u +%H:%M:%S) $*"; echo "$(date -u +%H:%M:%S) $*" >> $OUT/STAGES; }

WATCH=${NF_WATCH_MIN:-55}
# 2026-11-29 (launcher hand-off, change 5): the self-stop deadline is written ONCE, at the first boot. A restart of this
# script (container restart) reads the same file, so the pod cannot outlive its deadline by restarting.
DL=$OUT/deadline; [ -f "$DL" ] || echo $(( $(date +%s) + WATCH * 60 )) > "$DL"
( while [ "$(date +%s)" -lt "$(cat $DL)" ]; do sleep 30; done
  echo "$(date -u +%H:%M:%S) WATCHDOG fired (deadline file, ${WATCH} min from the first boot)" >> $OUT/STAGES
  # 2026-12-05: pod 945qnlg68lj1jk ran ~9 h past this deadline (launcher died with the session; runpodctl remove did not
  # stop it - nova-live-check skill: "the pod's own watchdog uses runpodctl / REST v1 and may NOT fire"). Now three ways,
  # each tried in turn until one works: runpodctl, the GraphQL podTerminate with the pod's own RUNPOD_API_KEY, then
  # podStop (stops GPU billing even if terminate is refused).
  gq(){ curl -s -m 20 -H "Content-Type: application/json" "https://api.runpod.io/graphql?api_key=$RUNPOD_API_KEY" -d "$1"; }
  ok(){ echo "$1"; echo "$1" | grep -q '"data"' && ! echo "$1" | grep -q '"errors"'; }
  for i in 1 2 3 4 5 6 7 8 9 10; do
    runpodctl remove pod "$RUNPOD_POD_ID" && break
    ok "$(gq "{\"query\":\"mutation { podTerminate(input: {podId: \\\"$RUNPOD_POD_ID\\\"}) }\"}")" && break
    ok "$(gq "{\"query\":\"mutation { podStop(input: {podId: \\\"$RUNPOD_POD_ID\\\"}) { id desiredStatus } }\"}")" && break
    sleep 30
  done ) >$OUT/selfstop.log 2>&1 &
( cd $OUT && nohup python3 -m http.server 8099 >/dev/null 2>&1 & )
stage "boot (watchdog ${WATCH} min) nproc=$(nproc) $(cat /sys/fs/cgroup/cpu.max 2>/dev/null)"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader >> $OUT/STAGES 2>&1

# NOVA-MULTI (2026-12-03, docs/NOVA-MULTI-2026-12-03.md): NF_MULTI=<N> (default 0 = this boot unchanged) -> ONE pod, N children:
#   N brains (ports 8765..), N LiveKit rooms (<NF_ROOM>-s<k>), N SoulX face servers (ports 8010.., loaded one after another,
#   their 0.96 s pieces spread k/N by tools/pod/nova_face.py FACE_SLOT_N/K). A SoulX-ONLY pod: Ditto is NOT started (the
#   intro is drawn by the SoulX face, page flags introface + introfast). The rest is tools/pod/nova_multi_pod.sh.
NFM=${NF_MULTI:-0}; case "$NFM" in ''|*[!0-9]*) NFM=0;; esac
PY=${PY:-/opt/ltenv/bin/python}; [ -x "$PY" ] || PY=python3
export SOULX_ROOT=${SOULX_ROOT:-/opt/soulxroot}
MO=/opt/maya-ops/lt; [ -f $MO/flashhead_renderer.py ] || MO=/opt/maya/repo/maya-ops/lt
export FACE_RENDERER_DIR=$MO

# 1) this branch, sparse
BR=${NF_BRANCH:-nova-final}
git clone -q --depth 1 --filter=blob:none --no-checkout -b "$BR" https://github.com/dsbeauty01-web/dance-project /root/repo \
 && cd /root/repo && git sparse-checkout set --no-cone '/beta/*.html' '/beta/*.css' '/beta/*.js' '/beta/lib/' '/beta/freeze2/' '/shared/' \
      '/freezegame/' '/audio/freeze2/' '/audio/intro/*.mp4' '/test/clips/' '/test/phrases/' '/test/closeup_harness.html' '/pod/' '/tools/pod/' '/media/wave-ref.mp4' '/media/upperbody-ref.mp4' '/media/nova-dance-along.mp4' '/media/nova-dance-along-lite.mp4' '/media/nova-dance-ref.json' '/media/energy-*.mp4' '/media/energy2-*' '/audio/energy/' '/audio/energy2/' '/audio/energy-own/' '/media/energy-own/' '/audio/energy4/' '/media/energy4/' '/media/energy5/' '/audio/energy6/' '/media/energy6/' '/media/energy7/' '/media/energy-own-room.jpg' '/audio/says/' '/audio/react/' '/audio/energy7_coral/' '/audio/energy7_marin/' '/models/' '/nova-session-rec.js' '/nova-ending.js' '/pod-registry.js' '/nova-joined-small.mp4' && git checkout -q "$BR"
R=/root/repo; stage "repo $(cd $R && git rev-parse --short HEAD) body $(ls -la $R/tools/pod/assets/nova_talk_wide.mp4 | awk '{print $5}')"
# NOVA-FASTBOOT (NF_VOLUME_DIR set by the launcher's NF_VOLUME=<id>; unset = the old boot, unchanged): the heavy parts
# come from Nova's network volume, see tools/pod/nova_fastboot.sh and docs/NOVA-FASTBOOT.md
NFB=""; [ -n "${NF_VOLUME_DIR:-}" ] && { NFB=1; . $R/tools/pod/nova_fastboot.sh; }

# 2a) Ditto: prebuilt pack (ditto_up.sh DITTO_PACK) — Ditto Gold recipe flags (ditto-lips skill §5.6, Nova values from
#     tools/pod/ditto_take8/nova_take8.env). [CLI-FILL] DITTO_CHUNK=10 / DITTO_TAKE_TIMEOUT=0.35: the co-host's live chunk
#     (ditto_up log 2026-11-10: chunk_frames 10), so the render thread can stay one chunk ahead in 0.4 s steps.
export MAYA_LOGS=$OUT/ditto DITTO_PACK=${DITTO_PACK:-ditto-pack-v2} DITTO_SRC=$R/tools/pod/assets/nova_talk_wide.mp4
# ── NOVA-AUDIT (2026-11-22, branch nova-audit; docs/NOVA-ERRORS-2026-11-22.md). Refael on nova_approve.mp4: "slow like shit,
#    not the correct intro (the ORIGINAL is with the LIGHT ON HER SHOULDER), she needs to be more calm, not move much".
#    Every fix is behind its own flag, default off in the code; THIS build turns them on here (NF_AUDIT=0 = the old build).
#    · NF_CALM=1   her wide talk body = tools/pod/assets/nova_talk_calm.mp4 (the calm full body, docs/nova-ditto/fullbody/
#                  nova_fullbody_calm.mp4 framed 1.3x like nova_talk_wide) — motion 0.17 vs 4.3 per frame (25x calmer)
#    · face server FACE_VOICE_PREBUF_MS / FACE_REC_THREAD / FACE_PUB_STEADY (tools/pod/nova_face.py) — voice holes, publish stalls
#    · page flags shoulder + fpsprobe (beta/freeze4-flags.js written below) · NF_REC_FIX=1 the proof recorder (freeze4_proof.py)
NF_AUDIT=${NF_AUDIT:-1}
if [ "$NF_AUDIT" = 1 ] && [ "${NF_CALM:-1}" = 1 ] && [ -s $R/tools/pod/assets/nova_talk_calm.mp4 ]; then export DITTO_SRC=$R/tools/pod/assets/nova_talk_calm.mp4; fi
# NOVA-GO5 (2026-11-24) · NF_CLOSED=1 (default on with NF_GO5): the same calm body with her mouth CLOSED on every frame
#   (maya-lt bench/lips_pro/close_mouth_stable.py, ref frame 66, sigma 2, face found in an upscaled crop: 252/252).
#   Ditto Gold: nova_talk_calm.mp4 body BLOCK (mouth open 3.6 % of frames) -> takes BLOCK (87 open frames in silence);
#   nova_talk_calm_closed.mp4 body PASS (open 0.0 %, jitter 0.07). The original file is kept.
if [ "${NF_GO5:-1}" = 1 ] && [ "${NF_CLOSED:-1}" = 1 ] && [ "$(basename "$DITTO_SRC")" = nova_talk_calm.mp4 ] && [ -s $R/tools/pod/assets/nova_talk_calm_closed.mp4 ]; then export DITTO_SRC=$R/tools/pod/assets/nova_talk_calm_closed.mp4; fi
# 2026-12-07 Energy Dance v5: NF_DITTO_SRC=<repo path> = her Ditto talk body for this boot (v5: tools/pod/assets/nova_v5_talk_close_1080.mp4 =
#   round-3 FlashTalk talk_idle_close_s42, silent, mouth closed, Lanczos 1080x1920 + unsharp; gold_gate body PASS jitter 0.48 open 0 %;
#   round-4 live take approved by Refael by eye 2026-12-07, release/lab-flashtalk/nova-v5-2026-12-07/round4/notes.md). Unset = unchanged.
# 2026-12-13 Energy Dance v7 sway body (Refael: "the sway is ok, make it fully live, no flicker, no edit"): NF_E7_SWAY=1 = her Ditto
#   talk body tools/pod/assets/nova_talk_sway40_closed.mp4 (39 s, Freeze room, framing of nova_talk_calm_closed; idle_sway re-timed, no cut;
#   motion 3.87 vs 0.14; gold_gate body PASS jitter 0.08 open 0 %; segments in the .json beside it). Energy7 boots only; default 0 =
#   unchanged (Freeze v4 keeps nova_talk_calm_closed). An explicit NF_DITTO_SRC wins.
[ "${NF_E7_SWAY:-0}" = 1 ] && [ -z "${NF_DITTO_SRC:-}" ] && NF_DITTO_SRC=tools/pod/assets/nova_talk_sway40_closed.mp4
# 2026-12-13 Energy v8 SOFT-CALM body (Kling 4 bake, head move p95 1.9 % of face vs sway40 4.2 %, gold_gate body PASS jitter 0.26):
#   NF_E7_SOFTCALM=1 = her Ditto talk body tools/pod/assets/nova_talk_softcalm_closed.mp4 (for the ?introface=0 Ditto test). Default 0.
[ "${NF_E7_SOFTCALM:-0}" = 1 ] && [ -z "${NF_DITTO_SRC:-}" ] && NF_DITTO_SRC=tools/pod/assets/nova_talk_softcalm_closed.mp4
[ -n "${NF_DITTO_SRC:-}" ] && [ -s "$R/$NF_DITTO_SRC" ] && export DITTO_SRC=$R/$NF_DITTO_SRC
# 2026-12-14 ALIVE BODY: NF_DITTO_BANK=<repo path to bank.json> = her talk body is a MOTION BANK (idle segments shuffled + wave /
#   listen / cheer clips on demand, all on one key frame; tools/pod/ditto_take8/motion_bank.py). The brain asks for the clips with
#   NOVA_GESTURES=1 (pod/rt_lk.py gesture()). Unset = the single looped DITTO_SRC exactly as before.
[ -n "${NF_DITTO_BANK:-}" ] && [ -s "$R/$NF_DITTO_BANK" ] && export DITTO_BANK=$R/$NF_DITTO_BANK NOVA_GESTURES=${NOVA_GESTURES:-1}
# NOVA-LIVE2 speed (Refael 2026-11-25 "how can you reduce it to 2 s"): the face voice cushion 400 -> 200 ms under NF_LIVE2. [CLI-FILL]
# NOVA-LIVE2 SPEED (2026-11-25, Refael "DO IT"): Zara's co-host face timing (maya-lt lane/cohost-live, 1.38 s median):
#   no cushion, start on one full chunk (FACE_START_FULL, 120 ms idle), wait 250 ms mid-line before padding (Zara 120; offline sim
#   2026-11-25: her v4 voice arrives near real time, 120 left 6-7 mid-line holes per 6 lines, 250 left 3), build the next
#   chunk 8 frames before it is due, voice resampled in-process (NOVA_HOP_FAST), Ditto delay 26 frames (Zara: 26).
[ "${NF_LIVE2:-0}" = 1 ] && export FACE_VOICE_PREBUF_MS=${FACE_VOICE_PREBUF_MS:-0} FACE_START_FULL=${FACE_START_FULL:-1} \
  FACE_START_IDLE_MS=${FACE_START_IDLE_MS:-120} FACE_WAIT_MS=${FACE_WAIT_MS:-250} FACE_LEAD_FRAMES=${FACE_LEAD_FRAMES:-8} \
  NOVA_HOP_FAST=${NOVA_HOP_FAST:-1} DITTO_PRIME=${DITTO_PRIME:-26}
# NOVA-LIVE2 GOLD FIX (2026-11-26, Zara-chat review; pods 24weaehvffedhi 3 / 6478ffe8j3nln5 14 open frames in silence):
#   DITTO_GATE=1 the lips are driven by a gated copy of her voice (breath/hum = silence; Zara runs it) · FACE_WAIT_MS 120
#   (Zara) and the mid-line wait is capped by the publisher's slack · FACE_UNDERRUN_CLOSED=1 an underrun after speech shows
#   her last closed-mouth frame, never a frozen talking frame.
[ "${NF_LIVE2:-0}" = 1 ] && export DITTO_GATE=${DITTO_GATE:-1} FACE_UNDERRUN_CLOSED=${FACE_UNDERRUN_CLOSED:-1} FACE_WAIT_MS=${FACE_WAIT_MS_GOLD:-120}
# NOVA-LIVE2 SPEED round 3 (Zara review 2026-11-26): FACE_BURST=1 the idle head of the Ditto delay line plays fast between
#   lines (keep 2 per chunk, lips locked) · NOVA_EL_FIRST_WORDS=4 first voice request at 4 words / any punctuation ·
#   NOVA_EL_PREV / NOVA_EL_ORDER clause seams and order · NOVA_EL_WARM warm TLS at session start · NOVA_EL_CACHE her written
#   lines from a PCM cache. Browser playout delay 0 is the page flag live2 (?pd=off for an A/B).
[ "${NF_LIVE2:-0}" = 1 ] && export FACE_BURST=${FACE_BURST:-1} NOVA_EL_FIRST_WORDS=${NOVA_EL_FIRST_WORDS:-4} NOVA_EL_FIRST_MIN=${NOVA_EL_FIRST_MIN:-2} NOVA_EL_PREV=${NOVA_EL_PREV:-1} \
  NOVA_EL_ORDER=${NOVA_EL_ORDER:-1} NOVA_EL_WARM=${NOVA_EL_WARM:-1} NOVA_EL_CACHE=${NOVA_EL_CACHE:-1}
# NOVA-LIVE2 round 5 (2026-11-26, Refael "hurry up"): NOVA_EL_OPENERS=1 her reaction word ("Ooh!") plays from memory at the
#   model's first text (v4's 0.6-0.75 s first byte no longer sits in front of every answer) · NOVA_BARGE=1 + FACE_CUT=1 +
#   page flag `barge`: the child talks over her -> she stops within a chunk and listens.
[ "${NF_LIVE2:-0}" = 1 ] && export NOVA_EL_OPENERS=${NOVA_EL_OPENERS:-1} NOVA_BARGE=${NOVA_BARGE:-1} FACE_CUT=${FACE_CUT:-1}
# NOVA-LIVE2 round 6 (2026-11-26): NOVA_EL_JOIN=1 a line's voice is one unbroken stream (opener clip timed to end where the
#   sentence starts + first words + ALL the rest in one request). Pod r4ec307 failed Gold on 4 open frames inside a 0.2 s
#   hole between two clauses of one line; that line was 5 separate voice requests.
[ "${NF_LIVE2:-0}" = 1 ] && export NOVA_EL_JOIN=${NOVA_EL_JOIN:-1}
# NOVA-LEAD: the face server logs each played-out line ([T] face.played_out); GET /played_out itself is always there (read-only)
[ "${NF_LEAD:-0}" = 1 ] && export FACE_PO_LOG=1
# NOVA-LEAD proof: the camera stand-in starts with a real lifted right shoulder (own-right-up), so the on-pod proof shows the
# LIGHT step's WIN path (greeting -> game on the happy path); NF_PROOF_REPLAY=frozen-body,... shows the ladder instead.
# Energy Dance proof (2026-12-05): own-right-up for the intro's shoulder light, then the test girl dancing the whole song (the page moves her to each move's time)
[ "${NF_PROOF_PAGE:-}" = energy ] && export NF_PROOF_REPLAY=${NF_PROOF_REPLAY:-own-right-up,dance-kid-mirrored}
[ "${NF_LEAD:-0}" = 1 ] && export NF_PROOF_REPLAY=${NF_PROOF_REPLAY:-own-right-up,frozen-body,dance-hype,still-sway}
[ "$NF_AUDIT" = 1 ] && export NF_PROOF_REPLAY=${NF_PROOF_REPLAY:-own-right-up,frozen-body,dance-hype,still-sway} NF_REC_FIX=${NF_REC_FIX:-1} FACE_VOICE_PREBUF_MS=${FACE_VOICE_PREBUF_MS:-400} FACE_REC_THREAD=${FACE_REC_THREAD:-1} FACE_PUB_STEADY=${FACE_PUB_STEADY:-1} FACE_WIDE_SOURCE=${FACE_WIDE_SOURCE:-camera} FACE_WIDE_TS=${FACE_WIDE_TS:-1}
# ── NOVA-GO2 (2026-11-23; docs/NOVA-FIX-2026-11-23.md): NF_GO2=1 (default on in this build; 0 = the nova-go build as it was)
#    · FACE_WIDE_SMOOTH=1  her wide track: one layer (no simulcast), keep the frame rate (tools/pod/nova_face.py)
#    · FACE_WIDE_PREP=1    wide frames resized/converted in the render thread, not in the 25 fps publish loop
#    · page flag ambstill  the blurred room behind her live body is held still (the page's own frame-rate cost)
#    · page flags warmgate (reveal only on a smooth stream) · matchcut (no size jump at the game hand-over) · heneutral (Hebrew plural)
NF_GO2=${NF_GO2:-1}
[ "$NF_AUDIT" = 1 ] && [ "$NF_GO2" = 1 ] && export FACE_WIDE_SMOOTH=${FACE_WIDE_SMOOTH:-1} FACE_WIDE_PREP=${FACE_WIDE_PREP:-1}
stage "audit flags: NF_AUDIT=$NF_AUDIT body=$(basename $DITTO_SRC) prebuf=${FACE_VOICE_PREBUF_MS:-0} start_full=${FACE_START_FULL:-0} wait=${FACE_WAIT_MS:-0} lead=${FACE_LEAD_FRAMES:-0} drive_gate=${DITTO_GATE:-0} underrun_closed=${FACE_UNDERRUN_CLOSED:-0} burst=${FACE_BURST:-0} el_first=${NOVA_EL_FIRST_WORDS:-0} el_cache=${NOVA_EL_CACHE:-0} hop_fast=${NOVA_HOP_FAST:-0} prime=${DITTO_PRIME:-} rec_thread=${FACE_REC_THREAD:-0} pub_steady=${FACE_PUB_STEADY:-0} wide_source=${FACE_WIDE_SOURCE:-screenshare} wide_ts=${FACE_WIDE_TS:-0} rec_fix=${NF_REC_FIX:-0} go2=${NF_GO2} wide_smooth=${FACE_WIDE_SMOOTH:-0} wide_prep=${FACE_WIDE_PREP:-0}"
# DITTO_FACE_ROBUST=1: her face is 205 px in a 1080x1920 frame -> the full-frame detector at 0.5 misses frame 0 (pod run
#   2026-11-12 #1: "mediapipe: no face in the first source frame"; the chef bank's same 205 px case, ditto_wide.py). Local: 118/121.
export DITTO_FACE_ROBUST=1 DITTO_AMP=${DITTO_AMP:-0.6} DITTO_GRAIN=0 DITTO_MASK=${DITTO_MASK:-lower} DITTO_PASTE_GATE=1 DITTO_PASTE_OFF_MS=80 DITTO_PASTE_XFADE_MS=120 \
       DITTO_ON_RMS=0.012 DITTO_FAST_CLOSE=1 DITTO_DEBT_FIX=1 DITTO_FAST_PRIME=1 DITTO_PRIME=${DITTO_PRIME:-35} DITTO_CHUNK=${DITTO_CHUNK:-10} \
       DITTO_TAKE_TIMEOUT=${DITTO_TAKE_TIMEOUT:-0.35} DITTO_VAD=1 DITTO_EYE_HOLD=${DITTO_EYE_HOLD:-1} DITTO_THREADS=${DITTO_THREADS:-6} DITTO_STATS_EVERY=25
mkdir -p $MAYA_LOGS
if [ "$NFM" -ge 1 ]; then DPID=""; stage "multi: NF_MULTI=$NFM - a SoulX-only pod, Ditto is NOT started"
elif [ -n "$NFB" ]; then nfb_ditto_start; else
( t=$(date +%s); for i in 1 2; do bash $R/tools/pod/ditto_take8/ditto_up.sh > $OUT/ditto_up.log 2>&1 && break; sleep 5; done
  echo "rc=$? after $(( $(date +%s) - t )) s" >> $OUT/ditto_up.log ) &
DPID=$!
fi

# 2b) SoulX weights (baked into the image, else fetch)
[ -n "$NFB" ] || ( if [ -s "$SOULX_ROOT/ACTIVATE.sh" ] && [ -d "$SOULX_ROOT/models/SoulX-FlashHead-1_3B" ]; then echo "weights baked" > $OUT/weights.txt
  else echo "weights NOT baked - fetching" > $OUT/weights.txt; timeout 1200 $PY $MO/soulx_fetch.py --root "$SOULX_ROOT" --jobs 4 >> $OUT/weights.txt 2>&1; fi ) &
[ -n "$NFB" ] || WPID=$!

# 2c) system packages + Chrome + python deps
export DEBIAN_FRONTEND=noninteractive
# NOVA-FASTBOOT2 (2026-11-26): on the volume, apt's downloaded .debs + Chrome's .deb are kept under nova-fastboot/debcache
# (add-only, like the other parts) so a boot installs from local files instead of mirrors (apt + Chrome = 60-90 s,
# 3 tries on bad mirrors, pods 12-14). Mirrors are still used for anything not in the cache.
if [ -n "$NFB" ]; then mkdir -p "$NFB_V/debcache/archives/partial"
  echo "Dir::Cache::Archives \"$NFB_V/debcache/archives\";" > /etc/apt/apt.conf.d/99nova-debcache
  echo 'APT::Keep-Downloaded-Packages "true";' >> /etc/apt/apt.conf.d/99nova-debcache
  stage "nfb debcache: $(ls "$NFB_V/debcache/archives" | grep -c '\.deb$') debs cached"; fi
# fast boot (common image): also python3.10 for /opt/ltenv (+ -dev: triton compiles a C helper against Python.h at the
# SoulX warm-up; without it the face server dies with "Python.h: No such file", prep pod 2026-11-22), ffmpeg, libs
NFB_APT=""; [ -n "$NFB" ] && NFB_APT="python3.10 python3.10-dev ffmpeg wget libgl1 libglib2.0-0 libsndfile1"
timeout 400 bash -c "apt-get update -qq && apt-get install -y -qq xvfb pulseaudio ca-certificates fonts-noto-color-emoji fonts-dejavu-core $NFB_APT" > $OUT/apt1.log 2>&1; AE=$?; stage "apt done $AE"
# pod alkbue4ll59ugx 2026-11-23: apt timed out (124) on a slow mirror -> no Xvfb / ffmpeg, the proof and the recordings died. One more try.
if [ $AE != 0 ] || ! command -v Xvfb >/dev/null || ! command -v ffmpeg >/dev/null; then
  timeout 600 bash -c "dpkg --configure -a >/dev/null 2>&1; apt-get update -qq; apt-get install -y -qq xvfb pulseaudio ca-certificates fonts-noto-color-emoji fonts-dejavu-core $NFB_APT >/dev/null 2>&1"; stage "apt retry done $? xvfb=$(command -v Xvfb) ffmpeg=$(command -v ffmpeg)"; fi
# NOVA-LIVE2 pod ut59hiszu2jnsp 2026-11-25: both tries failed in 3 s (exit 100, not a timeout) -> no Xvfb, proof A never ran.
# A third try that logs the error, sets aside the image's extra apt sources (a broken third-party list fails the whole
# update), retries downloads, and asks only for what the proof needs.
if ! command -v Xvfb >/dev/null; then
  mkdir -p /root/apt-off; mv /etc/apt/sources.list.d/* /root/apt-off/ 2>/dev/null
  # pod cmey7h4nbq7wx9 2026-12-03: all three tries died in seconds on "Could not get lock /nfb/nova-fastboot/debcache/archives"
  # (the package cache lives on the shared volume; another pod on the account was installing at that moment) -> no Xvfb, no
  # ffmpeg, no Chrome, the check could not run. The third try now uses this machine's own package cache (mirrors, 60-90 s).
  rm -f /etc/apt/apt.conf.d/99nova-debcache
  timeout 600 bash -c "rm -f /var/lib/dpkg/lock* /var/lib/apt/lists/lock; dpkg --configure -a; apt-get -o Acquire::Retries=5 update; apt-get -o Acquire::Retries=5 install -y --no-install-recommends xvfb pulseaudio fonts-dejavu-core $NFB_APT" > $OUT/apt3.log 2>&1
  stage "apt try 3 done $? xvfb=$(command -v Xvfb) | $(grep -E '^(E:|W:)' $OUT/apt3.log | head -3 | tr '\n' ' ' | cut -c1-200)"
fi
CHROME_DEB=/root/chrome.deb; [ -n "$NFB" ] && CHROME_DEB="$NFB_V/debcache/chrome.deb"
[ -s "$CHROME_DEB" ] || { wget -q -O "$CHROME_DEB.tmp" https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb && mv "$CHROME_DEB.tmp" "$CHROME_DEB"; }
timeout 300 apt-get install -y -qq "$CHROME_DEB" >/dev/null 2>&1
stage "chrome: $(google-chrome --version 2>&1)"
stage "hw: gpu=$(nvidia-smi --query-gpu=name,clocks.max.sm,memory.total,driver_version --format=csv,noheader 2>&1 | head -1) cpu=$(lscpu 2>/dev/null | grep -m1 'Model name' | cut -d: -f2 | xargs) nproc=$(nproc) load=$(cut -d' ' -f1-3 /proc/loadavg)"
# NOVA-TRACE: GPU/CPU load every 2 s for the whole run (players-per-machine headroom)
( while true; do echo "$(date +%s) $(nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader,nounits 2>/dev/null | head -1) $(cut -d' ' -f1 /proc/loadavg)" >> $OUT/load.txt; sleep 2; done ) &
[ -n "$NFB" ] && nfb_wait_ltenv
$PY -m pip install -q --no-cache-dir livekit livekit-api aiohttp playwright >/dev/null 2>&1; stage "pip done $? ($($PY -c 'import livekit.rtc,livekit.api,aiohttp,playwright;print("ok")' 2>&1 | tail -1))"

P=/workspace/pages; mkdir -p $P/beta $P/test /workspace/audio
mkdir -p /workspace/media && cp $R/media/*.mp4 /workspace/media/ ; cp $R/beta/wave.html $R/beta/upperbody.html $R/beta/novasays.html $P/beta/; cp $R/beta/novasays*.js $P/beta/; cp -r $R/audio/says /workspace/audio/says
mkdir -p $P/models && cp $R/models/* $P/models/; cp $R/beta/upgroove.html $P/up-groove.html; cp $R/nova-session-rec.js $R/nova-ending.js $R/pod-registry.js $R/nova-joined-small.mp4 $P/
cp $R/beta/freeze4.html $R/beta/play.css $P/beta/ && { cp $R/beta/freeze4-flags.js $P/beta/ 2>/dev/null || echo 'window.__F4_FLAGS = {};' > $P/beta/freeze4-flags.js; } && cp -r $R/beta/lib $R/beta/freeze2 $P/beta/ && cp -r $R/shared $P/shared \
 && cp -r $R/freezegame $P/freezegame && cp -r $R/audio/freeze2 /workspace/audio/freeze2 && cp -r $R/audio/react /workspace/audio/react && cp -r $R/test/clips $P/test/clips \
 && cp $R/pod/rt_lk.py /workspace/rt_lk.py
cp $R/beta/dance.html $P/beta/ 2>/dev/null; cp $R/media/*.json /workspace/media/ 2>/dev/null   # 2026-12-05 dance-along page + its pose track (absent = no-op)
cp $R/beta/energy.html $P/beta/ 2>/dev/null; cp -r $R/audio/energy /workspace/audio/energy 2>/dev/null   # 2026-12-05 Energy Dance page + her pre-made lines (the move clips came with media/*.mp4 above)
cp $R/beta/energy2.html $P/beta/ 2>/dev/null; cp -r $R/audio/energy2 /workspace/audio/energy2 2>/dev/null; cp $R/media/energy2-poster.jpg /workspace/media/ 2>/dev/null   # 2026-12-06 Energy Dance 2 (served at /beta/energy) + its baked voice; intro/outro mp4 + json came with media/*.mp4 / *.json above
# 2026-12-06 Energy Dance OWN (served at /beta/energy-own; docs/NOVA-ENERGY-OWN-2026-12-06.md): the page, its studio wall, and her
# close-up bakes if the repo has them (else NF_PROOF_PAGE=own bakes them on this pod, tools/pod/own_bake.py)
cp $R/beta/energy-own.html $P/beta/ 2>/dev/null; cp $R/media/energy-own-room.jpg /workspace/media/ 2>/dev/null; mkdir -p /workspace/media/energy-own
cp -r $R/audio/energy-own /workspace/audio/energy-own 2>/dev/null   # v2: the page also loads her own line audio + lines.json (pod 78yk5gsjsjy221: missing -> the page never loaded)
[ -d $R/media/energy-own ] && cp $R/media/energy-own/*.mp4 $R/media/energy-own/*.json $R/media/energy-own/*.jpg /workspace/media/energy-own/ 2>/dev/null
# 2026-12-07 Nova Energy Dance v4 (served at /beta/energy4; docs/NOVA-ENERGY-DANCE-v4-2026-12-07.md): the page, her idle body, the
# baked lines the brain plays through her lips (pod/rt_lk.py lead-baked reads /workspace/audio/energy4/<key>.pcm)
cp $R/beta/energy4.html $P/beta/ 2>/dev/null; mkdir -p /workspace/media/energy4; cp $R/media/energy4/*.mp4 /workspace/media/energy4/ 2>/dev/null
cp -r $R/audio/energy4 /workspace/audio/energy4 2>/dev/null
# 2026-12-07 Nova Energy Dance v5 (served at /beta/energy5; docs/NOVA-ENERGY-DANCE-v5-2026-12-07.md): the page + her silent gesture clips + the studio plates
cp $R/beta/energy5.html $P/beta/ 2>/dev/null; mkdir -p /workspace/media/energy5; cp $R/media/energy5/*.mp4 $R/media/energy5/*.jpg $R/media/energy5/*.json /workspace/media/energy5/ 2>/dev/null
# 2026-12-12 Nova Energy Dance v6 "on Ditto" (served at /beta/energy6; docs/NOVA-ENERGY-DANCE-v6-2026-12-12.md): the page, her idle body
#   (= the Ditto body file, web encode), the SoulX face still, the studio plate (media/energy5), the shimmer fixed lines + hums (lead-baked)
cp $R/beta/energy6.html $P/beta/ 2>/dev/null; mkdir -p /workspace/media/energy6 /workspace/media/energy5; cp $R/media/energy6/* /workspace/media/energy6/ 2>/dev/null; mkdir -p /workspace/media/energy7; cp $R/media/energy7/* /workspace/media/energy7/ 2>/dev/null
cp $R/media/energy5/*.jpg /workspace/media/energy5/ 2>/dev/null; cp -r $R/audio/energy6 /workspace/audio/energy6 2>/dev/null
# 2026-12-13 Nova Energy Dance v7 (served at /beta/energy7; docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md): the Freeze v4 page + GO LOW + the
#   Energy Dance; it reads freeze4-flags.js (the same build flags) and the dance video + its pose track (copied with media/ above)
cp $R/beta/energy7.html $P/beta/ 2>/dev/null; cp -r $R/audio/energy7_coral /workspace/audio/energy7_coral 2>/dev/null; cp -r $R/audio/energy7_marin /workspace/audio/energy7_marin 2>/dev/null
stage "deployed $?"
# NOVA-AUDIT page flags for this build (the repo copy has them all off)
[ "$NF_AUDIT" = 1 ] && echo "window.__F4_FLAGS = { shoulder: ${NF_SHOULDER:-true}, fpsprobe: true, pipfresh: true };   // written by nova_final_pod.sh (NOVA-AUDIT build)" > $P/beta/freeze4-flags.js
[ "$NF_AUDIT" = 1 ] && [ "$NF_GO2" = 1 ] && echo "window.__F4_FLAGS = { shoulder: ${NF_SHOULDER:-true}, fpsprobe: true, pipfresh: true, warmgate: true, matchcut: true, heneutral: true, ambstill: true, noblink: true };   // written by nova_final_pod.sh (NOVA-GO2 build)" > $P/beta/freeze4-flags.js
# ── NOVA-GO4 (2026-11-23; docs/NOVA-FIX-2026-11-23b.md): NF_GO4=1 (default on in this build; 0 = the nova-go3 build as it was)
#    · page flag split  — split screen from the first second (his camera is no longer blown up over her half)
#    · page flag hear   — one microphone stream, audio unlocked in the Play tap, the microphone chip + watch, a tight echo
#                         guard, "Ready?" waits for his yes, his words outrank her game line, the page log goes to the brain
#    · NOVA_HEAR=1      — pod/rt_lk.py: she answers the child in the intro, in the game's gaps and at the ending
NF_GO4=${NF_GO4:-1}
[ "$NF_AUDIT" = 1 ] && [ "$NF_GO2" = 1 ] && [ "$NF_GO4" = 1 ] && echo "window.__F4_FLAGS = { shoulder: ${NF_SHOULDER:-true}, fpsprobe: true, pipfresh: true, warmgate: true, matchcut: true, heneutral: true, ambstill: true, noblink: true, split: true, hear: true, rec: ${NF_REC:-true} };   // written by nova_final_pod.sh (NOVA-GO4 build)" > $P/beta/freeze4-flags.js
#    · page flag rec + NOVA_REC=1 — the player's whole game as one mp4: the tab (both halves + sound + his voice) is recorded in
#      his browser, sent here in pieces, and served as https://<pod>-8099.proxy.runpod.net/play-<session>.mp4  (NF_REC=false = off)
[ "$NF_GO4" = 1 ] && export NOVA_HEAR=${NOVA_HEAR:-1}
[ "$NF_GO4" = 1 ] && [ "${NF_REC:-true}" = true ] && export NOVA_REC=1 NOVA_REC_DIR=$OUT NF_REC_PROOF=1
# ── NOVA-GO5 (2026-11-24; docs/NOVA-GO5-2026-11-24.md): NF_GO5=1 (default on in this build; 0 = the nova-go4 build as it was)
#    · page flag v2vintro + NOVA_V2V_INTRO=1 — her APPROVED live intro: she greets and asks the name, waits, gives the name
#      back and chats in her own words, and the NAME arms the shoulder light (origin/main INTRO-V2V, LAWS.md law-shoulder)
NF_GO5=${NF_GO5:-1}
[ "$NF_GO5" = 1 ] && [ "$NF_GO4" = 1 ] && grep -q 'hear: true' $P/beta/freeze4-flags.js && sed -i 's/ };/, v2vintro: true, react: true };/' $P/beta/freeze4-flags.js && export NOVA_V2V_INTRO=${NOVA_V2V_INTRO:-1} NOVA_FAST_KID=${NOVA_FAST_KID:-1} NOVA_UTT_MAP=${NOVA_UTT_MAP:-1} NOVA_TX_CONF=${NOVA_TX_CONF:-1} NOVA_RT_EFFORT=${NOVA_RT_EFFORT:-minimal} NOVA_TRACE=${NOVA_TRACE:-1}
# NOVA-LIVE2 (2026-11-25, docs/NOVA-LIVE2-2026-11-25.md): NF_LIVE2=1 -> early-start answers (held until the turn is validated),
#   smart listening sounds (page flag live2), her relaxed attitude, her ElevenLabs voice Kymmiee in English (page flag eleven,
#   brain NOVA_TTS=eleven), and the confidence cut OFF (-9, log only): Refael's own clear "Okay" scored -2.80 on his laptop mic 2026-11-25 = inside the noise range, so the cut drops real players.
[ "${NF_LIVE2:-0}" = 1 ] && grep -q 'react: true' $P/beta/freeze4-flags.js && sed -i 's/react: true };/react: true, live2: true, eleven: true, barge: true };/' $P/beta/freeze4-flags.js && export NOVA_LIVE2=1 NOVA_TTS=${NOVA_TTS:-eleven} NOVA_TX_CONF_MIN=${NOVA_TX_CONF_MIN:--9}
[ "${NF_LIVE2:-0}" = 1 ] && stage "live2: flags $(grep -o 'live2[^}]*' $P/beta/freeze4-flags.js) tts=${NOVA_TTS} eleven_key=$([ -n "$ELEVENLABS_API_KEY" ] && echo set || echo MISSING)"
# NOVA-LEAD (2026-11-26, docs/NOVA-LEAD-2026-11-26.md): NF_LEAD=1 (needs NF_LIVE2=1) -> she LEADS the intro in 4 steps (page flag
#   `lead`, brain NOVA_LEAD=1) in her native voice-to-voice voice: page flag `eleven` off and NOVA_TTS unset. Default off.
[ "${NF_LEAD:-0}" = 1 ] && [ "${NF_LIVE2:-0}" = 1 ] && grep -q 'live2: true' $P/beta/freeze4-flags.js && sed -i 's/ eleven: true,//; s/ };/, lead: true };/' $P/beta/freeze4-flags.js && export NOVA_LEAD=1 && unset NOVA_TTS
[ "${NF_LEAD:-0}" = 1 ] && stage "lead: NOVA_LEAD=${NOVA_LEAD:-0} tts=${NOVA_TTS:-native} flags $(grep -o 'live2[^}]*' $P/beta/freeze4-flags.js)"
# NOVA-MULTI: the intro and the ending talk on the SoulX face (this pod has no Ditto body). NF_MULTI_FAST=false = introface only.
[ "$NFM" -ge 1 ] && sed -i 's/ };/, introface: true, introfast: '"${NF_MULTI_FAST:-true}"' };/' $P/beta/freeze4-flags.js
stage "page flags: $(cat $P/beta/freeze4-flags.js | cut -c1-230) | NOVA_HEAR=${NOVA_HEAR:-0} NOVA_V2V_INTRO=${NOVA_V2V_INTRO:-0} NOVA_FAST_KID=${NOVA_FAST_KID:-0}"

# SESSION LOGS (2026-12-06): every game page sends its log to the brain (POST /slog, pod/rt_lk.py) -> NOVA_SESSIONS_DIR. On a
# fast-boot pod that is Nova's network volume (survives the pod: <volume>/nova-sessions/<YYYY-MM-DD>/); else the container disk.
# The results server (:8099) shows it as /sessions/; tools/pod/nova_sessions.py pulls it (also before every terminate).
if [ -n "$NFB" ]; then export NOVA_SESSIONS_DIR=$NF_VOLUME_DIR/nova-sessions; else export NOVA_SESSIONS_DIR=/workspace/sessions; fi
mkdir -p $NOVA_SESSIONS_DIR && ln -sfn $NOVA_SESSIONS_DIR $OUT/sessions; stage "sessions: $NOVA_SESSIONS_DIR ($(find $NOVA_SESSIONS_DIR -name '*.jsonl' 2>/dev/null | wc -l) earlier sessions on it)"

# 3) the brain — its own room; the face engine on :8010 (dual)
cd /workspace
# NOVA_KID_EVENTS=1 (2026-11-22, this build only; default off in pod/rt_lk.py): the brain tells the page when a heard
# utterance was not accepted, so the page's live "You: ..." line closes and the intro does not wait for words that never come.
# NOVA_INTRO_ANSWER=1 (same): in the intro she may answer the child in one short sentence (see pod/rt_lk.py INTRO_NOTE).
# NOVA-MULTI: the same start line as a function. No NFM_* set (the default) = exactly the line it was: room NF_ROOM, engine
# :8010, log rtlk.log, port 8765. NF_MULTI: called once per child with its own room / engine / port / log.
brain_up(){
LK_ROOM=${NFM_ROOM:-${NF_ROOM:-nova-final}} ENGINE_URL=${NFM_ENGINE:-http://127.0.0.1:8010} NOVA_FACE_SOULX=1 NOVA_FACE_DUAL=1 NOVA_TEST_CLIPS=1 NOVA_KID_EVENTS=${NOVA_KID_EVENTS:-1} NOVA_INTRO_ANSWER=${NOVA_INTRO_ANSWER:-1} NOVA_HEAR=${NOVA_HEAR:-0} NOVA_V2V_INTRO=${NOVA_V2V_INTRO:-0} NOVA_FAST_KID=${NOVA_FAST_KID:-0} NOVA_UTT_MAP=${NOVA_UTT_MAP:-0} NOVA_TX_CONF=${NOVA_TX_CONF:-0} NOVA_RT_EFFORT=${NOVA_RT_EFFORT:-} NOVA_TRACE=${NOVA_TRACE:-0} NOVA_LIVE2=${NOVA_LIVE2:-0} NOVA_LEAD=${NOVA_LEAD:-0} NOVA_TTS=${NOVA_TTS:-} NOVA_TX_CONF_MIN=${NOVA_TX_CONF_MIN:--1.6} NOVA_REC=${NOVA_REC:-0} NOVA_REC_DIR=$OUT \
  setsid nohup $PY -u rt_lk.py > $OUT/${NFM_LOG:-rtlk.log} 2>&1 < /dev/null &
}
if [ "$NFM" -ge 1 ]; then
  for k in $(seq 1 $NFM); do
    NFM_ROOM=${NF_ROOM:-nova-multi}-s$k NFM_ENGINE=http://127.0.0.1:$((8009 + k)) NFM_LOG=rtlk_s$k.log \
      NOVA_MULTI_N=$NFM NOVA_SESSION=$k NOVA_PORT=$((8764 + k)) NOVA_MULTI_PORT0=8765 brain_up
  done; stage "multi: $NFM brains started (ports 8765..$((8764 + NFM)), rooms ${NF_ROOM:-nova-multi}-s1..s$NFM)"
else brain_up; fi
Xvfb :99 -screen 0 1280x720x24 -nolisten tcp >/dev/null 2>&1 &
export DISPLAY=:99
pulseaudio -D --exit-idle-time=-1 --system=false --disallow-exit >/dev/null 2>&1 || pulseaudio -D --system --exit-idle-time=-1 --disallow-exit >/dev/null 2>&1
sleep 2; pactl load-module module-null-sink sink_name=rec >/dev/null 2>&1; pactl set-default-sink rec >/dev/null 2>&1
ffmpeg -loglevel error -y -f lavfi -i anullsrc=r=48000:cl=mono -t 10 /root/silence.wav
# her real voice for W: the two arrival lines (EN, HE) at 16 kHz mono
for l in en he; do f=$R/audio/intro/nova-arrival.mp4; [ $l = he ] && f=$R/audio/intro/nova-arrival-he.mp4
  ffmpeg -loglevel error -y -i $f -vn -ac 1 -ar 16000 /root/line_$l.wav; done
stage "screen+sound+lines: $(ls /root/line_*.wav | wc -l) lines"
# ENERGY DANCE PROOF (2026-12-06, NF_ENERGY_PROOF=1; default 0 = this boot unchanged): no face server, no Ditto wait, no voice model -
#   the pod's own Chrome plays /beta/energy start to result with the recorded test girl, recorded with sound, and the page's
#   session log must land on the volume (tools/pod/energy_proof.py). Then DONE.
if [ "${NF_ENERGY_PROOF:-0}" = 1 ]; then
  for i in $(seq 1 30); do curl -s -m3 -o /dev/null http://127.0.0.1:8765/health && break; sleep 2; done
  stage "energy: start (brain $(curl -s -m3 -o /dev/null -w '%{http_code}' http://127.0.0.1:8765/beta/energy))"
  cd $R/tools/pod && OUT=$OUT timeout ${NF_ENERGY_TIMEOUT:-600} $PY -u energy_proof.py > $OUT/energy-proof.log 2>&1; stage "energy: exit $? | $(tail -1 $OUT/energy-proof.log | cut -c1-300)"
  grep -a "SLOG" $OUT/rtlk.log | tail -4 >> $OUT/STAGES
  stage "energy: done"; stage "DONE"; touch $OUT/DONE; sleep infinity
fi
# the proof's CHILD line (2026-11-22): Refael's own first words to her, "Hi Nova, can you hear me?", as a recording the
# proof browser plays into the page's microphone after her intro. Made with the OpenAI speech API (the key is already
# this pod's env; it is never echoed), else espeak-ng. No line = the proof says so and runs without it.
curl -s -m 40 https://api.openai.com/v1/audio/speech -H "Authorization: Bearer $OPENAI_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o-mini-tts","voice":"ash","input":"Hi Nova, can you hear me?","response_format":"wav"}' -o /root/kid_raw.wav 2>/dev/null
ffmpeg -loglevel error -y -i /root/kid_raw.wav -ac 1 -ar 48000 /root/kid_line.wav 2>/dev/null
KIDSRC=openai-tts
if [ ! -s /root/kid_line.wav ]; then KIDSRC=espeak-ng
  timeout 120 apt-get install -y -qq espeak-ng >/dev/null 2>&1; espeak-ng -s 150 -w /root/kid_raw.wav "Hi Nova, can you hear me?" 2>/dev/null
  ffmpeg -loglevel error -y -i /root/kid_raw.wav -ac 1 -ar 48000 /root/kid_line.wav 2>/dev/null; fi
[ -s /root/kid_line.wav ] && cp /root/kid_line.wav $OUT/kid_line.wav
# NOVA-GO4: the child also speaks in the GAME and at the ENDING (same voice, same API; no file = that line is skipped)
if [ "${NF_GO4:-1}" = 1 ]; then
  # NOVA-GO5: + the NAME answer; NF_PROOF_LANG=he = the child speaks Hebrew
  if [ "${NF_PROOF_LANG:-en}" = he ]; then KL1="game|נובה, את שומעת אותי?"; KL2="end|תודה נובה, היה כיף!"; KL3="name|היי נובה! קוראים לי שוקי."
  else KL1="game|Nova, can you hear me?"; KL2="end|Thank you Nova, that was fun!"; KL3="name|Hi Nova! My name is Shuki."; fi
  KL4="chat|Yes! I love dancing."   # NOVA-LEAD v2: the proof child answers her one light question (English only)
  for kl in "$KL1" "$KL2" "$KL3" "$KL4"; do kn=${kl%%|*}; kt=${kl#*|}
    curl -s -m 40 https://api.openai.com/v1/audio/speech -H "Authorization: Bearer $OPENAI_API_KEY" -H "Content-Type: application/json" \
      -d "{\"model\":\"gpt-4o-mini-tts\",\"voice\":\"ash\",\"input\":\"$kt\",\"response_format\":\"wav\"}" -o /root/kid_raw_$kn.wav 2>/dev/null
    ffmpeg -loglevel error -y -i /root/kid_raw_$kn.wav -ac 1 -ar 48000 /root/kid_$kn.wav 2>/dev/null; done
  stage "kid game/end/name lines: $(ls -la /root/kid_game.wav /root/kid_end.wav /root/kid_name.wav 2>/dev/null | awk '{print $5}' | tr '\n' ' ') bytes"
fi
stage "kid line ($KIDSRC): $(ls -la /root/kid_line.wav 2>/dev/null | awk '{print $5}') bytes"

if [ "$NFM" -ge 1 ]; then     # NOVA-MULTI: no Ditto on this pod - straight to the SoulX weights, then the multi script (it never returns)
  wait $WPID; stage "weights: $(head -1 $OUT/weights.txt)"
  [ -s "$SOULX_ROOT/ACTIVATE.sh" ] && . "$SOULX_ROOT/ACTIVATE.sh"
  . $R/tools/pod/nova_multi_pod.sh
fi
wait $DPID; stage "ditto: $(tail -2 $OUT/ditto_up.log | tr '\n' ' ' | cut -c1-300)"
curl -s -m5 http://127.0.0.1:8031/health > $OUT/ditto_health_boot.json
grep -q '"ready": *true' $OUT/ditto_health_boot.json || { stage "FAILED: Ditto not ready ($(cut -c1-200 $OUT/ditto_health_boot.json))"; stage "DONE"; touch $OUT/DONE; sleep infinity; }
# NOVA-LIVE2 lip-engine speed gate (Zara's /ditto_burst rule: >= 41 fps, best of 4, the first burst is cold).
# Before the face server starts: 4 bursts of 10 chunks straight into Ditto's /render, frames per second of wall time.
python3 - > $OUT/ditto_burst.json 2>&1 <<'PYB'
import json, time, urllib.request
h = json.load(urllib.request.urlopen("http://127.0.0.1:8031/health", timeout=5)); n = int(h["chunk_samples"]); f = int(h["chunk_frames"])
z = bytes(4 * n); res = []
for b in range(4):
    t = time.time()
    for _ in range(10): urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8031/render", data=z, method="POST"), timeout=30).read()
    res.append(round(10 * f / (time.time() - t), 1))
print(json.dumps({"fps_bursts": res, "fps_best": max(res), "need": 41}))
PYB
stage "ditto burst: $(tail -1 $OUT/ditto_burst.json)"
grep -q '"fps_best"' $OUT/ditto_burst.json && python3 -c "import json,sys;d=json.load(open('$OUT/ditto_burst.json'));sys.exit(0 if d['fps_best']>=41 else 1)" || stage "WARNING: LIP ENGINE UNDER 41 FPS - this machine is too slow for Zara's timing"
# 2026-12-12 Energy Dance v6 STEP 1 (NF_PROOF_PAGE=lip6): Ditto configs on the studio body, offline at real-time pace, BEFORE the face
#   server holds Ditto (tools/pod/lip6_test.py restarts ditto_server per config; the last restart = LIP6_LIVE for the live take)
if [ "${NF_PROOF_PAGE:-}" = lip6 ]; then stage "lip6: offline start"; ( cd $R/tools/pod && OUT=$OUT R=$R timeout ${NF_LIP6_TIMEOUT:-900} $PY -u lip6_test.py offline > $OUT/lip6.log 2>&1 ); stage "lip6: offline exit $? | $(tail -1 $OUT/lip6.log | cut -c1-300)"; fi
wait $WPID; stage "weights: $(head -1 $OUT/weights.txt)"
[ -s "$SOULX_ROOT/ACTIVATE.sh" ] && . "$SOULX_ROOT/ACTIVATE.sh"
# ENERGY OWN (2026-12-06, NF_PROOF_PAGE=own; default = this boot unchanged): her intro close-up lines baked OFFLINE with real lips
# (SoulX on her close-up still, the live face's own renderer) BEFORE the face server takes the GPU. Skipped when the repo already
# carries the bakes (media/energy-own/bake.json) unless NF_OWN_REBAKE=1.
# v2 (review 2026-12-06): the sharper still for the OWN bake AND her live face on this pod (Freeze v4 pods keep nova_face_ref.png)
[ "${NF_PROOF_PAGE:-}" = own ] && export FACE_IMG=${NF_OWN_FACE:-$R/tools/pod/assets/nova_face_ref_1120.png} && stage "own: face still $FACE_IMG"
# v2: also when the page's v2 lines are not baked yet (f_hello.mp4) - the RunPod launcher does not pass NF_OWN_REBAKE (pod
# mac8r9hm74cp6u 2026-12-06: the v1 bake.json was there, nothing was baked, the page refused with the red banner)
if [ "${NF_PROOF_PAGE:-}" = own ] && { [ "${NF_OWN_REBAKE:-0}" = 1 ] || [ ! -s /workspace/media/energy-own/bake.json ] || [ ! -s /workspace/media/energy-own/f_hello.mp4 ] || [ ! -s /workspace/media/energy-own/h_hello.mp4 ]; }; then
  stage "own: bake start"
  cd $R/tools/pod && OUT=$OUT timeout ${NF_OWN_BAKE_TIMEOUT:-900} $PY -u own_bake.py > $OUT/own-bake.log 2>&1; stage "own: bake exit $? | $(tail -1 $OUT/own-bake.log | cut -c1-200)"
fi
# NOVA-CAPACITY (2026-12-03, docs/NOVA-SPEED-COST-PLAN-2026-12-03.md Phase 1): NF_CAP_TEST=1 (default 0 = this boot unchanged)
#   -> INSTEAD of the face server and the browser proofs (no LiveKit room is joined, no child, no OpenAI voice): how many
#   children can this one GPU draw for at once, per engine (tools/pod/nova_cap_test.py) -> $OUT/cap_soulx.json, cap_ditto.json
if [ "${NF_CAP_TEST:-0}" = 1 ]; then
  stage "cap: start (Ditto ready, SoulX weights ready)"
  cd $R/tools/pod && OUT=$OUT timeout ${NF_CAP_TIMEOUT:-2100} $PY -u nova_cap_test.py > $OUT/cap.log 2>&1; stage "cap: exit $? | $(tail -1 $OUT/cap.log | cut -c1-160)"
  nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader >> $OUT/STAGES 2>&1
  [ -n "$NFB" ] && nfb_save
  stage "cap: done"; stage "DONE"; touch $OUT/DONE; sleep infinity
fi
cd $R/tools/pod
# NF_FACEFIX=1 (2026-12-03 job 1, default 0 = this boot unchanged): the SoulX face is drawn in its own process
# (tools/pod/nova_face.py ProcRenderer). FINISH (same day): the cause of the slow publish while she talks was a waiting loop
# that never slept (FACE_NOSPIN), and her voice now goes to the SDK's real-time queue a piece at a time, ahead of the
# pictures (FACE_PIP_AHEAD) - its speed no longer depends on the picture loop. This replaces the catch-up + 120 ms cushion
# (FACE_PIP_CATCHUP, still in the file, no longer switched on). FACE_AHEAD_VIDEO_LAG_MS: her pictures follow their voice by
# this much. 60 ms MEASURED: 9 intro runs on pods oq2sab509aooma and ar0ctugv5fbpck at 40 / 80 / 120 ms - in the browser her
# lips came (lag - 70 ms) after her voice, median (from lag - 20 to lag - 180: the browser plays the two tracks on its own
# buffers). 60 puts the lips about 10 ms before the voice, the side the eye forgives. docs/NOVA-INTRO-AB-2026-12-03.md "finish". With NF_MULTI the same flags go to every
# seat's face server (tools/pod/nova_multi.py).
[ "${NF_FACEFIX:-0}" = 1 ] && export FACE_PIP_PROC=1 FACE_NOSPIN=1 FACE_PIP_PREP=1 FACE_PIP_AHEAD=1 FACE_AHEAD_VIDEO_LAG_MS=${FACE_AHEAD_VIDEO_LAG_MS:-60} && stage "facefix: SoulX in its own process, no spinning wait, voice ahead of the pictures (picture lag ${FACE_AHEAD_VIDEO_LAG_MS} ms)"
# 2026-12-08 Energy Dance v5 HALF: NF_FACE_IMG=<repo path> = her SoulX face still (v5: tools/pod/assets/nova_v5_halfbody_face_ref.png = the
#   square head of media/energy5/nova_halfbody.jpg, so the page pastes her live head back on that body). Unset = unchanged.
[ -n "${NF_FACE_IMG:-}" ] && [ -s "$R/$NF_FACE_IMG" ] && export FACE_IMG=$R/$NF_FACE_IMG && stage "face still: $FACE_IMG"
# ENERGY v8 (2026-12-13, law 12, error 6 "her SoulX face stream died after 2 runs"): the face server runs under a watchdog - when it
#   exits it is started again within 2 s (each restart logged in face_restarts.log); e7_proof.py checks :8010 before every scenario.
FACE_RENDERER=dual FACE_START_MODE=wide LK_ROOM=${NF_ROOM:-nova-final} FACE_OUT=$OUT/face FACE_RECORD=1 FACE_TEST_HOOKS=1 \
  setsid nohup bash -c 'while true; do "$0" -u nova_face.py >> "$1/face.log" 2>&1 < /dev/null; echo "FACE_RESTART $(date -u +%T) rc=$?" >> "$1/face_restarts.log"; sleep 2; done' "$PY" "$OUT" > /dev/null 2>&1 < /dev/null &
for i in $(seq 1 200); do c=$(curl -s -m4 -o /dev/null -w '%{http_code}' http://127.0.0.1:8010/); [ "$c" = "200" ] && break; sleep 5; done
stage "face :8010 http=$c $(curl -s -m4 http://127.0.0.1:8010/ | cut -c1-200)"

# 4) SPEED — the live loop in wide mode, silence (Ditto's cost does not depend on the words)
curl -s -m60 -X POST "http://127.0.0.1:8010/finish?tag=boot" > /dev/null; sleep 45
curl -s -m5 http://127.0.0.1:8010/ > $OUT/speed_face.json; curl -s -m5 http://127.0.0.1:8031/health > $OUT/speed_ditto.json
top -b -n1 | head -20 > $OUT/speed_top.txt; nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader >> $OUT/speed_top.txt
stage "speed: $(python3 -c "import json;d=json.load(open('$OUT/speed_face.json'));print({k:d.get(k) for k in ('wide_render_ms_p50','wide_render_ms_p95','wide_chunks_late','wide_chunks','underruns')})")"

# 5) W — her real voice through the live face server, wide (Ditto) — the cut for the gold gate
curl -s -m60 -X POST "http://127.0.0.1:8010/finish?tag=speed" > /dev/null
# ENERGY OWN PROOF (2026-12-06, NF_PROOF_PAGE=own): INSTEAD of the W / A / G proofs, the pod's Chrome plays /beta/energy-own start to
#   result with her live brain + live face: the recorded test girl as the camera, a recorded child's "Yes! I'm ready!" into the
#   microphone at the live turn (tools/pod/own_proof.py). Recorded with sound; the page's session log lands on the volume.
# ENERGY DANCE v4 PROOF (2026-12-07, NF_PROOF_PAGE=energy4): INSTEAD of the W / A / G proofs, the pod's Chrome plays /beta/energy4 start to
#   result with her live brain (LEAD intro, level-drop) + her live Ditto body: the recorded test girl as the camera, the recorded child's
#   name / chat answer / "Yes! I am ready!" into the microphone (tools/pod/e4_proof.py). Recorded with sound; the session log lands on
#   the volume. No face is ever asked for (no SoulX in this game).
# ENERGY DANCE v6 STEP 1 (2026-12-12, NF_PROOF_PAGE=lip6): her real shimmer lines through the LIVE face server (Ditto wide) -> the
#   in-sync recording of what was published (face/wide_published_L6.mp4) for gold_gate take. No browser, no brain session.
if [ "${NF_PROOF_PAGE:-}" = lip6 ]; then
  stage "lip6: live start"; ( cd $R/tools/pod && OUT=$OUT R=$R timeout 300 $PY -u lip6_test.py live >> $OUT/lip6.log 2>&1 ); stage "lip6: live exit $? | $(tail -1 $OUT/lip6.log | cut -c1-300)"
  curl -s -m5 http://127.0.0.1:8010/ > $OUT/lip6_face_end.json; curl -s -m5 http://127.0.0.1:8031/health > $OUT/lip6_ditto_end.json
  curl -s -m180 -X POST "http://127.0.0.1:8010/finish?tag=L6" > $OUT/lip6_finish.json
  [ -s $OUT/face/wide_published_L6.mp4 ] && ffmpeg -loglevel error -y -i $OUT/face/wide_published_L6.mp4 -c:v libx264 -preset medium -crf 18 -c:a aac -b:a 128k -movflags +faststart $OUT/lip6-live-1080.mp4
  stage "lip6: files $(ls $OUT/lip6-*.mp4 2>/dev/null | xargs -n1 basename | tr '\n' ' ')"
  [ -n "$NFB" ] && nfb_save
  stage "lip6: done"; stage "DONE"; touch $OUT/DONE; sleep infinity
fi
# ENERGY DANCE v6 PROOF (2026-12-12, NF_PROOF_PAGE=energy6): the page /beta/energy6 (tools/pod/e6_proof.py) with her live brain, her live
#   Ditto lips (talk) and her live SoulX face (dance moments); the child talks while she explains (kid_chat) - no answer allowed.
if [ "${NF_PROOF_PAGE:-}" = energy6 ]; then
  curl -s -m 40 https://api.openai.com/v1/audio/speech -H "Authorization: Bearer $OPENAI_API_KEY" -H "Content-Type: application/json" \
    -d '{"model":"gpt-4o-mini-tts","voice":"ash","input":"Yes! I am ready!","response_format":"wav"}' -o /root/kid_raw_ready.wav 2>/dev/null
  ffmpeg -loglevel error -y -i /root/kid_raw_ready.wav -ac 1 -ar 48000 /root/kid_ready.wav 2>/dev/null
  curl -s -m 40 https://api.openai.com/v1/audio/speech -H "Authorization: Bearer $OPENAI_API_KEY" -H "Content-Type: application/json" \
    -d '{"model":"gpt-4o-mini-tts","voice":"ash","input":"No, I am not ready.","response_format":"wav"}' -o /root/kid_raw_no.wav 2>/dev/null
  ffmpeg -loglevel error -y -i /root/kid_raw_no.wav -ac 1 -ar 48000 /root/kid_no.wav 2>/dev/null
  export OUT E6_SCEN=${E6_SCEN:-1}; stage "e6: start (scenarios $E6_SCEN) (kid lines name $(stat -c%s /root/kid_name.wav 2>/dev/null) chat $(stat -c%s /root/kid_chat.wav 2>/dev/null) ready $(stat -c%s /root/kid_ready.wav 2>/dev/null) bytes; fixed lines $(ls /workspace/audio/energy6/*.pcm 2>/dev/null | wc -l); turn silence ${NOVA_TURN_SILENCE_MS:-default})"
  cd $R/tools/pod && timeout ${NF_E6_TIMEOUT:-720} $PY -u e6_proof.py > $OUT/e6-proof.log 2>&1; stage "e6: exit $? | $(tail -1 $OUT/e6-proof.log | cut -c1-400)"
  curl -s -m5 http://127.0.0.1:8010/ > $OUT/e6_face_end.json; curl -s -m5 http://127.0.0.1:8031/health > $OUT/e6_ditto_end.json
  curl -s -m 180 -X POST "http://127.0.0.1:8010/finish?tag=e6proof" > $OUT/e6_finish.json
  cd $OUT/face && for f in wide_published_e6proof.mp4 face_published_e6proof.mp4; do [ -s "$f" ] && ffmpeg -loglevel error -y -i "$f" -c:v libx264 -preset veryfast -crf 20 -c:a aac -b:a 128k -movflags +faststart "$OUT/pub-$f"; done
  stage "e6: face $(python3 -c "import json;d=json.load(open('$OUT/e6_face_end.json'));print({k:d.get(k) for k in ('underruns','voice_holes','voice_holes_midline','wide_chunks_late','pip_chunks_late','pub_late_frames','pub_max_lag_ms')})" 2>&1 | cut -c1-300) | finish $(cut -c1-200 $OUT/e6_finish.json)"
  cp $OUT/rtlk.log $OUT/rtlk_copy.log 2>/dev/null; grep -a "SLOG" $OUT/rtlk.log | tail -4 >> $OUT/STAGES
  [ -n "$NFB" ] && nfb_save
  stage "e6: done"; stage "DONE"; touch $OUT/DONE; sleep infinity
fi
# ENERGY DANCE v7 PROOF (2026-12-13, NF_PROOF_PAGE=energy7): tools/pod/e7_proof.py plays /beta/energy7 and /beta/freeze4 with her live brain,
#   lips and face under real-world conditions (cafe noise -15 dB under the voice, a throttled network, typed turns) - E7_SCEN picks them.
if [ "${NF_PROOF_PAGE:-}" = energy7 ]; then
  curl -s -m 40 https://api.openai.com/v1/audio/speech -H "Authorization: Bearer $OPENAI_API_KEY" -H "Content-Type: application/json" \
    -d '{"model":"gpt-4o-mini-tts","voice":"ash","input":"Yes! I am ready!","response_format":"wav"}' -o /root/kid_raw_ready.wav 2>/dev/null
  ffmpeg -loglevel error -y -i /root/kid_raw_ready.wav -ac 1 -ar 48000 /root/kid_ready.wav 2>/dev/null
  ffmpeg -loglevel error -y -i $R/tools/pod/assets/cafe_bed.mp3 -ac 1 -ar 48000 /root/cafe.wav 2>/dev/null
  # 2026-12-13 fix 6: scenario 3 (weak network) shapes her WebRTC too with tc netem when the container allows it (e7_proof.py netem)
  case ",${E7_SCEN:-1,2,3,4,5}," in *,3,*) command -v tc >/dev/null || timeout 120 apt-get install -y -qq iproute2 >/dev/null 2>&1
    stage "e7: tc $(command -v tc || echo missing) | netem probe: $(tc qdisc replace dev $(ip route show default | awk '{print $5; exit}') root netem delay 1ms 2>&1 && tc qdisc del dev $(ip route show default | awk '{print $5; exit}') root 2>&1 && echo allowed)";; esac
  export OUT E7_SCEN=${E7_SCEN:-1,2,3,4,5}; stage "e7: start (scenarios $E7_SCEN) (kid lines name $(stat -c%s /root/kid_name.wav 2>/dev/null) chat $(stat -c%s /root/kid_chat.wav 2>/dev/null) ready $(stat -c%s /root/kid_ready.wav 2>/dev/null) cafe $(stat -c%s /root/cafe.wav 2>/dev/null) bytes; vad ${NOVA_VAD_THR:-0.35} loud ${NOVA_ROOM_VAD_LOUD:-0.5})"
  cd $R/tools/pod && timeout ${NF_E7_TIMEOUT:-2100} $PY -u e7_proof.py > $OUT/e7-proof.log 2>&1; stage "e7: exit $? | $(tail -1 $OUT/e7-proof.log | cut -c1-400)"
  curl -s -m5 http://127.0.0.1:8010/ > $OUT/e7_face_end.json; curl -s -m5 http://127.0.0.1:8031/health > $OUT/e7_ditto_end.json
  stage "e7: face $(python3 -c "import json;d=json.load(open('$OUT/e7_face_end.json'));print({k:d.get(k) for k in ('underruns','voice_holes','voice_holes_midline','wide_chunks_late','pip_chunks_late','pub_late_frames','pub_max_lag_ms')})" 2>&1 | cut -c1-300)"
  cp $OUT/rtlk.log $OUT/rtlk_copy.log 2>/dev/null; grep -a "SLOG" $OUT/rtlk.log | tail -6 >> $OUT/STAGES
  [ -n "$NFB" ] && nfb_save
  stage "e7: done"; stage "DONE"; touch $OUT/DONE; sleep infinity
fi
# ENERGY DANCE v5 PROOF (2026-12-07, NF_PROOF_PAGE=energy5): as energy4, the page /beta/energy5 (tools/pod/e5_proof.py). The child also talks
#   while it tries the squat (kid_chat "Yes! I love dancing.") - she must not answer it (v4 error 4).
if [ "${NF_PROOF_PAGE:-}" = energy5 ]; then
  curl -s -m 40 https://api.openai.com/v1/audio/speech -H "Authorization: Bearer $OPENAI_API_KEY" -H "Content-Type: application/json" \
    -d '{"model":"gpt-4o-mini-tts","voice":"ash","input":"Yes! I am ready!","response_format":"wav"}' -o /root/kid_raw_ready.wav 2>/dev/null
  ffmpeg -loglevel error -y -i /root/kid_raw_ready.wav -ac 1 -ar 48000 /root/kid_ready.wav 2>/dev/null
  export OUT; stage "e5: start (kid lines name $(stat -c%s /root/kid_name.wav 2>/dev/null) chat $(stat -c%s /root/kid_chat.wav 2>/dev/null) ready $(stat -c%s /root/kid_ready.wav 2>/dev/null) bytes; clips $(ls /workspace/media/energy5/*.mp4 2>/dev/null | wc -l))"
  cd $R/tools/pod && timeout ${NF_E5_TIMEOUT:-720} $PY -u e5_proof.py > $OUT/e5-proof.log 2>&1; stage "e5: exit $? | $(tail -1 $OUT/e5-proof.log | cut -c1-400)"
  # 2026-12-08: the face server's own numbers + its recording CLOSED (finished mp4 with her voice) for the proof run
  curl -s -m5 http://127.0.0.1:8010/ > $OUT/e5_face_end.json; curl -s -m 180 -X POST "http://127.0.0.1:8010/finish?tag=e5proof" > $OUT/e5_finish.json
  stage "e5: face $(python3 -c "import json;d=json.load(open('$OUT/e5_face_end.json'));print({k:d.get(k) for k in ('underruns','voice_holes','voice_holes_midline','pip_chunks_late','pub_late_frames','pub_max_lag_ms','pip_proc','pip_prep')})" 2>&1 | cut -c1-300) | finish $(cut -c1-200 $OUT/e5_finish.json)"
  # every LIVE visit after the proof: when its page log says ended, the face server's numbers and its recording are saved + closed
  ( k=0; seen=$(grep -l '"ended": true' $NOVA_SESSIONS_DIR/*/*.summary.json 2>/dev/null | wc -l)
    while true; do sleep 10; c=$(grep -l '"ended": true' $NOVA_SESSIONS_DIR/*/*.summary.json 2>/dev/null | wc -l)
      if [ "$c" -gt "$seen" ]; then seen=$c; k=$((k+1)); curl -s -m5 http://127.0.0.1:8010/ > $OUT/face_live$k.json
        curl -s -m 180 -X POST "http://127.0.0.1:8010/finish?tag=live$k" > $OUT/finish_live$k.json; stage "live $k: face recording closed $(cut -c1-160 $OUT/finish_live$k.json)"; fi; done ) &
  cp $OUT/rtlk.log $OUT/rtlk_copy.log 2>/dev/null; grep -a "SLOG" $OUT/rtlk.log | tail -4 >> $OUT/STAGES
  [ -n "$NFB" ] && nfb_save
  stage "e5: done"; stage "DONE"; touch $OUT/DONE; sleep infinity
fi
if [ "${NF_PROOF_PAGE:-}" = energy4 ]; then
  curl -s -m 40 https://api.openai.com/v1/audio/speech -H "Authorization: Bearer $OPENAI_API_KEY" -H "Content-Type: application/json" \
    -d '{"model":"gpt-4o-mini-tts","voice":"ash","input":"Yes! I am ready!","response_format":"wav"}' -o /root/kid_raw_ready.wav 2>/dev/null
  ffmpeg -loglevel error -y -i /root/kid_raw_ready.wav -ac 1 -ar 48000 /root/kid_ready.wav 2>/dev/null
  export OUT; stage "e4: start (kid lines name $(stat -c%s /root/kid_name.wav 2>/dev/null) chat $(stat -c%s /root/kid_chat.wav 2>/dev/null) ready $(stat -c%s /root/kid_ready.wav 2>/dev/null) bytes; baked $(ls /workspace/audio/energy4/*.pcm 2>/dev/null | wc -l))"
  cd $R/tools/pod && timeout ${NF_E4_TIMEOUT:-720} $PY -u e4_proof.py > $OUT/e4-proof.log 2>&1; stage "e4: exit $? | $(tail -1 $OUT/e4-proof.log | cut -c1-400)"
  curl -s -m5 http://127.0.0.1:8010/ > $OUT/e4_face_end.json; curl -s -m5 http://127.0.0.1:8031/health > $OUT/e4_ditto_end.json; cp $OUT/rtlk.log $OUT/rtlk_copy.log 2>/dev/null
  grep -a "SLOG" $OUT/rtlk.log | tail -4 >> $OUT/STAGES
  [ -n "$NFB" ] && nfb_save
  stage "e4: done"; stage "DONE"; touch $OUT/DONE; sleep infinity
fi
if [ "${NF_PROOF_PAGE:-}" = own ]; then
  curl -s -m 40 https://api.openai.com/v1/audio/speech -H "Authorization: Bearer $OPENAI_API_KEY" -H "Content-Type: application/json" \
    -d '{"model":"gpt-4o-mini-tts","voice":"ash","input":"Yes! I am ready!","response_format":"wav"}' -o /root/kid_raw_ready.wav 2>/dev/null
  ffmpeg -loglevel error -y -i /root/kid_raw_ready.wav -ac 1 -ar 48000 /root/kid_ready.wav 2>/dev/null
  export OUT; stage "own: start (kid line $(ls -la /root/kid_ready.wav 2>/dev/null | awk '{print $5}') bytes)"
  cd $R/tools/pod && timeout ${NF_OWN_TIMEOUT:-720} $PY -u own_proof.py > $OUT/own-proof.log 2>&1; stage "own: exit $? | $(tail -1 $OUT/own-proof.log | cut -c1-300)"
  curl -s -m5 http://127.0.0.1:8010/ > $OUT/own_face_end.json; cp $OUT/rtlk.log $OUT/rtlk_copy.log 2>/dev/null
  grep -a "SLOG" $OUT/rtlk.log | tail -4 >> $OUT/STAGES
  [ -n "$NFB" ] && nfb_save
  stage "own: done"; stage "DONE"; touch $OUT/DONE; sleep infinity
fi
# INTRO A/B (2026-12-03, docs/NOVA-SPEED-COST-PLAN-2026-12-03.md Phase 2): NF_AB=1 (default 0 = this boot unchanged) -> INSTEAD of
#   the W / A / G proofs: tools/pod/nova_ab.py plays the intro on both arms (A = Ditto body, B = ?introface=1 the big SoulX
#   face) with recorded child lines, then one whole game per arm with the unchanged proof. Results on :8099 (ab-*, B-*, A-*).
if [ "${NF_AB:-0}" = 1 ]; then
  export OUT; stage "ab: start"
  cd $R/tools/pod && timeout ${NF_AB_TIMEOUT:-2400} $PY -u nova_ab.py > $OUT/ab.log 2>&1; stage "ab: exit $? | $(tail -1 $OUT/ab.log | cut -c1-160)"
  curl -s -m5 http://127.0.0.1:8010/ > $OUT/ab_face_end.json; curl -s -m5 http://127.0.0.1:8031/health > $OUT/ab_ditto_end.json
  cd $OUT/face && for f in wide_published_ab*.mp4 face_published_ab*.mp4 wide_published_full*.mp4 face_published_full*.mp4; do [ -s "$f" ] && ffmpeg -loglevel error -y -i "$f" -vf "scale='min(540,iw)':-2" -c:v libx264 -preset veryfast -crf 22 -c:a aac -b:a 96k -movflags +faststart "$OUT/pub-$f"; done
  cp $OUT/rtlk.log $OUT/rtlk_copy.log 2>/dev/null; ls -la $OUT/*.mp4 >> $OUT/STAGES
  [ -n "$NFB" ] && nfb_save
  stage "ab: done"; stage "DONE"; touch $OUT/DONE; sleep infinity
fi
# INTRO C PICTURE CHECK (2026-12-03 job 1): NF_CFACE=1 (default 0 = this boot unchanged) -> INSTEAD of the W / A / G proofs:
#   tools/pod/nova_cface.py - the close-up track's pictures a second in the pod's Chrome against the game tile's track, the
#   hole after her opener word, lips vs voice, and the close-up look with the live picture. No brain session, no voice model.
if [ "${NF_CFACE:-0}" = 1 ]; then
  export OUT; stage "cface: start"
  cd $R/tools/pod && timeout ${NF_CFACE_TIMEOUT:-600} $PY -u nova_cface.py > $OUT/cface.log 2>&1; stage "cface: exit $? | $(tail -1 $OUT/cface.log | cut -c1-200)"
  cd $OUT/face && for f in face_published_cface.mp4; do [ -s "$f" ] && cp "$f" "$OUT/pub-$f"; done
  cp $OUT/rtlk.log $OUT/rtlk_copy.log 2>/dev/null; ls -la $OUT/*.mp4 >> $OUT/STAGES
  [ -n "$NFB" ] && nfb_save
  stage "cface: done"; stage "DONE"; touch $OUT/DONE; sleep infinity
fi
[ "${NF_SKIP_W:-0}" = 1 ] && echo skip > /root/skipw
[ -f /root/skipw ] || python3 - <<'PYW' >> $OUT/W.log 2>&1
import time, wave, urllib.request
def post(f):
    b = open(f, "rb").read(); bnd = "NFW"
    d = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.wav\"\r\nContent-Type: audio/wav\r\n\r\n").encode() + b + f"\r\n--{bnd}--\r\n".encode()
    urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8010/humanaudio", data=d, method="POST",
                           headers={"Content-Type": f"multipart/form-data; boundary={bnd}"}), timeout=20).read()
    w = wave.open(f); return w.getnframes() / w.getframerate()
time.sleep(2)
for f in ["/root/line_en.wav", "/root/line_he.wav", "/root/line_en.wav", "/root/line_he.wav"]:
    d = post(f); print(time.strftime("%H:%M:%S"), "line", f, round(d, 2), flush=True); time.sleep(d + 1.6)
time.sleep(3)
PYW
curl -s -m5 http://127.0.0.1:8010/ > $OUT/W_face.json; curl -s -m5 http://127.0.0.1:8031/health > $OUT/W_ditto.json
curl -s -m120 -X POST "http://127.0.0.1:8010/finish?tag=W" > $OUT/W_finish.json
stage "W: $(cut -c1-200 $OUT/W_finish.json)"

# 6) A — the real run in Chrome (intro wide -> game with PiP -> ending wide), recorded with sound
export OUT
[ "${NF_SKIP_A:-0}" = 1 ] || { cd $R/tools/pod && timeout 480 $PY nova_final_proof.py A > $OUT/A.log 2>&1; stage "A exit $?"; }
curl -s -m5 http://127.0.0.1:8010/ > $OUT/A_face.json; curl -s -m5 http://127.0.0.1:8031/health > $OUT/A_ditto.json
curl -s -m120 -X POST "http://127.0.0.1:8010/finish?tag=A" > $OUT/A_finish.json
stage "A finish: $(cut -c1-200 $OUT/A_finish.json)"
# NOVA-GO4 rec: the proof browser recorded its own tab like a player would; the brain closes the file 20 s after the last piece
if [ "${NOVA_REC:-0}" = 1 ] && [ "${NF_SKIP_A:-0}" != 1 ]; then
  for i in $(seq 1 30); do ls $OUT/play-*.mp4 >/dev/null 2>&1 && break; sleep 4; done; sleep 3
  PM=$(ls -t $OUT/play-*.mp4 2>/dev/null | head -1)
  stage "player recording: ${PM:-NONE} $(ls $OUT/play 2>/dev/null | tr '\n' ' ') $([ -n "$PM" ] && ffprobe -v error -show_entries stream=codec_type,codec_name,width,height:format=duration,size -of csv=p=0 $PM 2>&1 | tr '\n' ' ') | $(grep -a '\[REC\]' $OUT/rtlk.log | tail -2 | tr '\n' ' ' | cut -c1-200)"
  [ -n "$PM" ] && ffmpeg -loglevel error -y -i $PM -af volumedetect -vn -f null - 2> $OUT/play_volume.txt; ffmpeg -loglevel info -y -i $PM -af volumedetect -vn -f null - 2>&1 | grep -a "mean_volume\|max_volume" | tr '\n' ' ' > $OUT/play_volume.txt
  stage "player recording sound: $(cat $OUT/play_volume.txt | cut -c1-160)"
fi

# 6b) G — every other converted game: a short real run each (the child = her own reference clip as a fake camera)
for g in ${NF_GAMES:-wave upperbody}; do
  src=/workspace/media/$g-ref.mp4; [ $g = novasays ] && src=/workspace/media/wave-ref.mp4; [ $g = upgroove ] && src=$P/nova-joined-small.mp4
  ffmpeg -loglevel error -y -i $src -vf "scale=640:-2,fps=25" -t 90 -q:v 5 /root/kid_$g.mjpeg
  cd $R/tools/pod && timeout 240 $PY nova_final_proof.py $g /root/kid_$g.mjpeg > $OUT/G_$g.log 2>&1; stage "G $g exit $? $(grep recorded $OUT/G_$g.log)"
  curl -s -m5 http://127.0.0.1:8010/ > $OUT/G_${g}_face.json; curl -s -m120 -X POST "http://127.0.0.1:8010/finish?tag=$g" > $OUT/G_${g}_finish.json
done

# 7) small copies to pull (the 1080 Ditto cuts at CRF 18; the page recording as recorded)
cd $OUT/face
for t in W A ${NF_GAMES:-wave upperbody}; do [ -s wide_published_$t.mp4 ] && ffmpeg -loglevel error -y -i wide_published_$t.mp4 -c:v libx264 -preset medium -crf 18 -c:a aac -b:a 128k -movflags +faststart $OUT/nova-wide-ditto-$t-1080.mp4; done
[ -s face_published_A.mp4 ] && cp face_published_A.mp4 $OUT/nova-pip-soulx-A.mp4
# NOVA-AUDIT: a small copy of exactly what the pod PUBLISHED in the A run (repeats are measured on it vs the browser recording)
[ -s wide_published_A.mp4 ] && ffmpeg -loglevel error -y -i wide_published_A.mp4 -vf scale=540:-2 -c:v libx264 -preset medium -crf 20 -an $OUT/nova-wide-published-A-540.mp4
ls -la $OUT/*.mp4 >> $OUT/STAGES
cp $OUT/rtlk.log $OUT/rtlk_copy.log 2>/dev/null
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader >> $OUT/STAGES 2>&1
[ -n "$NFB" ] && nfb_save
stage "DONE"; touch $OUT/DONE
sleep infinity
