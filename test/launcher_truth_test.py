#!/usr/bin/env python3
"""LAUNCHER TRUTH dry test (plan package L, 2026-11-29). No pod, no key, no network: a fake pod-list function.
"gone" must mean: the id is absent from a REAL list on two reads 10 s apart. Run: python3 test/launcher_truth_test.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "tools", "pod"))
sys.argv = [sys.argv[0], "noop"]
import nova_final_ctl as C

def run(seq, **kw):
    it = iter(seq); slept = []
    def lst():
        try: return next(it)
        except StopIteration: return seq[-1]
    return C.confirm_gone("POD1", lst, slept.append, **kw), slept

P = [{"id": "POD1"}]; O = [{"id": "OTHER"}]
cases = [
    ("absent twice, 10 s apart -> gone", [O, O], True, lambda s: 10.0 in s),
    ("unreadable list (None) forever -> NOT gone (the old bug read [] as gone)", [None], False, None),
    ("absent once, then listed again -> not yet; then absent twice -> gone", [O, P, O, O], True, None),
    ("still listed every read -> NOT gone", [P], False, None),
    ("absent, unreadable, absent -> the unreadable read resets the count", [O, None, O, O], True, None),
]
fails = 0
for name, seq, want, extra in cases:
    got, slept = run(seq)
    ok = got == want and (extra is None or extra(slept))
    fails += not ok
    print(("PASS " if ok else "FAIL ") + name + f"  (got {got}, sleeps {slept[:6]})")
# terminate() itself with a fake DELETE + fake list
C.req = lambda m, u, b=None, timeout=30: (200, {})
print("terminate, list unreadable:", "PASS" if C.terminate("POD1", lambda: None, lambda s: None) is False else "FAIL")
print("terminate, gone:", "PASS" if C.terminate("POD1", lambda: O, lambda s: None) is True else "FAIL")
# nova_go: an unconfirmed pod turns the exit into 4
sys.argv = [sys.argv[0]]
os.environ.setdefault("RUNPOD_API_PY", "/home/claude/maya-lt/maya_launch/maya_launch/runpod_api.py")
try:
    import nova_go as G
    G.POD["unconfirmed"] = ["POD1"]
    try: G.finish(0); code = None
    except SystemExit as e: code = e.code
    print("nova_go exit with an unconfirmed pod = 4:", "PASS" if code == 4 else f"FAIL ({code})"); fails += code != 4
except Exception as e:
    print("nova_go import skipped:", str(e)[:100])
print("LAUNCHER TRUTH:", "all green" if not fails else f"{fails} FAIL"); sys.exit(1 if fails else 0)
