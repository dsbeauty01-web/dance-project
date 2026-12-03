# tools/pod/nova_multi_pod.sh -- NOVA-MULTI (2026-12-03, docs/NOVA-MULTI-2026-12-03.md). SOURCED by nova_final_pod.sh only when
# NF_MULTI=<N> (N >= 1); default (unset / 0) = that boot, unchanged. It never returns.
#
# At this point the boot has: the page deployed (flags + introface/introfast), N brains up (ports 8765.., rooms
# <NF_ROOM>-s<k>, engines :8010..), the SoulX weights ready, NO Ditto. This part:
#   1. one virtual screen (:101..) and one sound sink (rec1..) per simulated child, so each child's browser can be recorded alone
#   2. tools/pod/nova_multi.py: the face servers one after another, then the children at once (MULTI_PLAN), the router checks
#   3. small copies of what every face server published (for the lips-vs-voice measure)
#   4. "multi: done" + DONE. NF_MULTI_STAY=1 leaves the N seats up for real players (the launcher prints their links).
# Keys: only what the boot already has in its environment; nothing is echoed. No `set -x`.
for k in $(seq 1 $NFM); do
  Xvfb :$((100 + k)) -screen 0 1280x720x24 -nolisten tcp >/dev/null 2>&1 &
  pactl load-module module-null-sink sink_name=rec$k >/dev/null 2>&1
done
sleep 1
stage "multi: screens $(pgrep -c Xvfb) sinks $(pactl list short sinks 2>/dev/null | grep -c rec) brains $(for k in $(seq 1 $NFM); do curl -s -m3 -o /dev/null -w '%{http_code} ' http://127.0.0.1:$((8764 + k))/session; done)"
export OUT PY NF_MULTI=$NFM NF_ROOM=${NF_ROOM:-nova-multi}
cd $R/tools/pod && timeout ${NF_MULTI_TIMEOUT:-3300} $PY -u nova_multi.py > $OUT/multi.log 2>&1; stage "multi: exit $? | $(tail -1 $OUT/multi.log | cut -c1-160)"
for k in $(seq 1 $NFM); do
  for f in $OUT/face_s$k/face_published_*.mp4; do [ -s "$f" ] && ffmpeg -loglevel error -y -i "$f" -c:v libx264 -preset veryfast -crf 22 -c:a aac -b:a 96k -movflags +faststart "$OUT/m-pub-s$k-$(basename "$f")"; done
done
for k in $(seq 1 $NFM); do curl -s -m5 http://127.0.0.1:$((8764 + k))/session > $OUT/m-seat-end-s$k.json; done
ls -la $OUT/*.mp4 >> $OUT/STAGES 2>&1
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader >> $OUT/STAGES 2>&1
[ -n "$NFB" ] && nfb_save
stage "multi: done"
stage "DONE"; touch $OUT/DONE
sleep infinity
