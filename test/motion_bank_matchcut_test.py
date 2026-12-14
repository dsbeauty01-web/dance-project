"""2026-12-14: a gesture starts only on an idle frame near the rest pose (match cut), or after DITTO_GESTURE_MAXWAIT_S."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "pod", "ditto_take8"))
from motion_bank import Bank, Scheduler
bad = 0
def eq(a, b, what):
    global bad; ok = a == b; bad += not ok; print(("PASS " if ok else "FAIL ") + what + ("" if ok else f" (got {a!r}, want {b!r})"))
# idle 0-49 (far from rest at 10-39), wave 50-69
rest = [0.0] * 10 + [5.0] * 30 + [0.2] * 10 + [0.0] * 20
spec = {"fps": 25, "frames": 70, "segments": [{"name": "idle", "kind": "idle", "start": 0, "end": 50}, {"name": "wave", "kind": "gesture", "start": 50, "end": 70}],
        "rest_dist": rest, "rest_ok": 1.0}
t = [0.0]; S = Scheduler(Bank(spec), xfade=0, seed=1, clock=lambda: t[0])
for _ in range(15): S.next_index(); t[0] += 0.04          # now inside the far part (frame 15)
S.request({"clip": "wave"})
first_wave = None
for k in range(40):
    i = S.next_index(); t[0] += 0.04
    if i >= 50 and first_wave is None: first_wave = k
eq(first_wave is not None and first_wave <= 50, True, "the wave starts at last (max wait 2.0 s = 50 frames)")
# with a long max wait it must wait for the rest frames (40+)
os.environ["DITTO_GESTURE_MAXWAIT_S"] = "9"
t = [0.0]; S = Scheduler(Bank(spec), xfade=0, seed=1, clock=lambda: t[0])
for _ in range(15): S.next_index(); t[0] += 0.04
S.request({"clip": "wave"}); seen = []
for k in range(40):
    i = S.next_index(); t[0] += 0.04; seen.append(i)
start = next(n for n, i in enumerate(seen) if i >= 50)
eq(seen[start - 1] >= 40, True, f"the wave waited for a rest frame (cut after idle frame {seen[start - 1]})")
# no rest data = old behaviour: starts on the next frame
spec2 = dict(spec); spec2.pop("rest_dist"); t = [0.0]; S = Scheduler(Bank(spec2), xfade=0, seed=1, clock=lambda: t[0])
for _ in range(15): S.next_index(); t[0] += 0.04
S.request({"clip": "wave"}); eq(S.next_index() >= 50, True, "no rest data: the gesture starts at once (unchanged)")
print(bad and f"{bad} FAILED" or "ALL PASS"); sys.exit(1 if bad else 0)
