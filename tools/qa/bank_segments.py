#!/usr/bin/env python3
# cut the takes into segments that start and end at her neutral pose; label gesture (talk) / calm (listen); drop squats.
import json, numpy as np, sys
T = json.load(open('track.json')); segs = []
for name, d in T.items():
    R = d['rows']; n = len(R); body = np.array([r[4] for r in R]); y = np.array([r[1] if r[1] is not None else np.nan for r in R])
    ok = np.array([r[0] is not None for r in R]); y0 = np.nanmedian(y[:40])
    neu = (body < 2.2) & ok
    runs = []; i = 0
    while i < n:
        if neu[i]:
            j = i
            while j < n and neu[j]: j += 1
            if j - i >= 3: runs.append((i, j - 1))
            i = j
        else: i += 1
    cuts = [0] + [(a + b) // 2 for a, b in runs[1:-1]] + [n - 1]
    # long neutral runs -> calm segments of their own (cut them into <= 3 s pieces)
    for a, b in runs:
        L = b - a + 1
        if L >= 30:
            k = a
            while b - k + 1 >= 30: e = min(b, k + 74); segs.append({'take': name, 'a': k, 'b': e, 'type': 'calm'}); k = e + 1
    for a, b in zip(cuts, cuts[1:]):
        if b - a < 30 or b - a > 175: continue
        seg = body[a:b + 1]; squat = np.nanmax(y[a:b + 1] - y0) > 0.03 if np.isfinite(y[a:b + 1]).any() else True
        if squat or not ok[a:b + 1].all(): continue
        t = 'gesture' if seg.max() >= 6 else ('calm' if seg.max() < 4 else 'mid')
        segs.append({'take': name, 'a': int(a), 'b': int(b), 'type': t, 'peak': round(float(seg.max()), 1), 'mot': round(float(np.mean([R[k][5] for k in range(a + 1, b + 1)])), 2)})
for s in segs: print(s)
json.dump(segs, open('segments.json', 'w'))
print({t: round(sum((s['b'] - s['a'] + 1) for s in segs if s['type'] == t) / 25, 1) for t in ('gesture', 'mid', 'calm')})
