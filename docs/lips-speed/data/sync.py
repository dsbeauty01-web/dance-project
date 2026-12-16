import sys, numpy as np
sys.path.insert(0, "/home/claude/dp-lips/tools/qa"); import lip_proof as LP
M = "/root/.nova/models/face_landmarker.task"
def sm(x, k=3): return np.convolve(np.nan_to_num(x, nan=np.nanmedian(x)), np.ones(k)/k, mode="same")
for p in sys.argv[1:]:
    d = LP.measure(p, M); g = sm(d["gap"]); r = sm(d["rms"])
    out = []
    for s in range(-12, 13):
        a = g[max(0,s):len(g)+min(0,s)]; b = r[max(0,-s):len(r)+min(0,-s)]
        out.append((float(np.corrcoef(a, b)[0,1]), s))
    c0 = [c for c, s in out if s == 0][0]; cb, sb = max(out)
    on = np.where(d["rms"] > 0.2 * np.percentile(d["rms"], 90))[0]; v0 = on[0] if len(on) else -1
    go = np.where(d["gap"] > np.nanmedian(d["gap"][:max(5, v0-3)]) + 0.01)[0]; g0 = go[0] if len(go) else -1
    print(p.split("/")[-1], f"corr@0={c0:.2f} best={cb:.2f} at {sb*40:+d} ms (+ = lips after voice) | voice onset f{v0}, first mouth open f{g0} ({(g0-v0)*40:+d} ms)")
