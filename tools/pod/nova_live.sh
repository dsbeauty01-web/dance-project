#!/usr/bin/env bash
# nova_live.sh — ONE command for Nova's live game (Energy + Freeze, shared intro, game loop).  2026-12-15
#   tools/pod/nova_live.sh test "10,11"      robot test of the given scenarios, then the pod closes itself
#   tools/pod/nova_live.sh play              robot round 1 first; on PASS prints the HOST LINK and stays up (75 min cap, 15 min idle stop)
#   BAL=3.2 tools/pod/nova_live.sh play      the RunPod balance read on the site (the balance API answers 401 for this key)
# What it adds over calling nova_go.py by hand:
#   - every setting of the approved build in one place (lips: mask lower, eye hold, amp 0.8; bank v2; square 720)
#   - FAR-PLAYER video: her body 1.2 Mbit, small face 0.8 Mbit (was 4 + 3 Mbit; Thailand got 5-12 pictures a second)
#   - waits for a free GPU (6 tries, 2 min apart) and lets the launcher throw away slow machines (3 per try)
#   - refuses to start without a balance figure of at least $1.50 (a pod that dies mid-run costs more than it saves)
set -u
MODE="${1:-test}"; SCEN="${2:-1}"; BAL="${BAL:-}"
[ -z "$BAL" ] && { echo "REFUSED: give the RunPod balance, e.g. BAL=3.2 $0 $MODE  (read it on runpod.io/console/user/billing)"; exit 2; }
python3 -c "import sys; sys.exit(0 if float('$BAL') >= 1.5 else 1)" || { echo "REFUSED: balance $BAL is under \$1.50 - top up first"; exit 2; }
HERE="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$HERE/../.." && pwd)"; WORK="${WORK:-/home/claude/work}"; mkdir -p "$WORK"; cd "$WORK"
export NF_LIVE2=1 NF_LEAD=1 NF_PROOF_LANG=en DITTO_PRIME=26 NF_VOLUME_DC=EU-RO-1 NF_BALANCE_ASSUMED="$BAL" NF_MIN_BALANCE=1.0
export FREEZE4_ENV="${FREEZE4_ENV:-/root/.maya/nova.env}" RUNPOD_API_PY="${RUNPOD_API_PY:-/home/claude/flashtalk-state/wg/maya_launch/maya_launch/runpod_api.py}"
export NF_BRANCH="$(git -C "$REPO" branch --show-current)" NF_PROOF_PAGE=energy7 E7_EXTRA_Q="introface=0&e7voice=marin&square=1" NOVA_E7_VOICE=marin
export NF_DITTO_SRC=tools/pod/assets/nova_talk_square_closed.mp4 NF_DITTO_BANK=tools/pod/assets/nova_bank_v2/nova_bank_v2.json WIDE_W=720 WIDE_H=720
export DITTO_MASK=lower DITTO_EYE_HOLD=1 DITTO_AMP=0.8 E7_CAP_S=480 PYTHONUNBUFFERED=1
export WIDE_MAX_BITRATE="${WIDE_MAX_BITRATE:-1200000}" FACE_MAX_BITRATE="${FACE_MAX_BITRATE:-800000}" FACE_INTRO_BITRATE="${FACE_INTRO_BITRATE:-1000000}"
if [ "$MODE" = play ]; then export E7_SCEN=1 NF_E7_LIVE=1; CAP=75; else export E7_SCEN="$SCEN" NF_NOFACE_PULL="${NF_NOFACE_PULL:-1}"; CAP=50; fi
LOG="$WORK/nova_live_$(date -u +%m%d-%H%M).log"; echo "log: $LOG"
for i in 1 2 3 4 5 6; do
  python3 "$REPO/tools/pod/nova_go.py" "$(git -C "$REPO" rev-parse HEAD)" "$CAP" 3 > "$LOG" 2>&1; rc=$?
  grep -q "CREATE FAILED" "$LOG" || break; echo "no free GPU (try $i of 6), waiting 2 min"; sleep 120
done
grep -E "^VERDICT|e7: exit|HOST LINK|https://.*8765|DONE pod gone|WARNING|REFUSED" "$LOG" | tail -8; exit $rc
