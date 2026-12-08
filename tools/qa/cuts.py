#!/usr/bin/env python3
# HARD voice cuts: the level falls >= 35 dB within 10 ms from speech (> -25 dBFS) to near silence (< -60), stays down 20-300 ms
# and comes back (natural word pauses fade over 30-80 ms; a transport hole drops at once). usage: cuts.py MEDIA [from to]
import sys, subprocess, numpy as np
src = sys.argv[1]; a = float(sys.argv[2]) if len(sys.argv) > 2 else 0; b = float(sys.argv[3]) if len(sys.argv) > 3 else 1e9
x = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True).stdout, np.int16).astype(np.float32) / 32768
hop = 80; db = np.array([20 * np.log10(np.sqrt((x[i:i + hop] ** 2).mean()) + 1e-9) for i in range(0, len(x) - hop, hop)]); t = np.arange(len(db)) * 0.005
out = []
for i in range(2, len(db) - 2):
    if not (a <= t[i] <= b): continue
    if db[i - 2] > -25 and db[i] < -60:
        j = i
        while j < len(db) and db[j] < -45: j += 1
        L = (j - i) * 5
        if 20 <= L <= 300 and j < len(db) and db[j:j + 4].max() > -30: out.append((round(t[i], 2), L))
print({'file': src.split('/')[-1], 'window': [a, round(min(b, t[-1]), 1)], 'hard_cuts': len(out), 'list': out[:30]})
