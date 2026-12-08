#!/usr/bin/env python3
# abrupt voice drop-outs in a recording: runs of near-silence (< -55 dBFS) 20-200 ms long whose both sides are loud speech
# (> -32 dBFS within 30 ms) = a cut in the middle of a sound, not a pause between words. usage: gaps.py VIDEO|WAV [from_s to_s]
import sys, subprocess, numpy as np
src = sys.argv[1]; a = float(sys.argv[2]) if len(sys.argv) > 2 else 0; b = float(sys.argv[3]) if len(sys.argv) > 3 else 1e9
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True).stdout
x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768; hop = 80                       # 5 ms
e = np.array([np.sqrt((x[i:i + hop] ** 2).mean() + 1e-12) for i in range(0, len(x) - hop, hop)]); db = 20 * np.log10(e)
t = np.arange(len(db)) * 0.005; m = (t >= a) & (t <= b); quiet = db < -55; out = []; i = 0
while i < len(db):
    if m[i] and quiet[i]:
        j = i
        while j < len(db) and quiet[j]: j += 1
        L = (j - i) * 5
        if 20 <= L <= 200 and i >= 6 and j + 6 < len(db) and db[i - 6:i].max() > -32 and db[j:j + 6].max() > -32: out.append((round(t[i], 2), L))
        i = j
    else: i += 1
sp = (db > -40) & m
print({'file': src.split('/')[-1], 'window_s': [a, min(b, round(t[-1], 1))], 'speech_s': round(sp.sum() * 0.005, 1), 'dropouts': len(out), 'list': out[:30]})
