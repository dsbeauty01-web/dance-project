#!/usr/bin/env python3
"""lips.py <video with sound> <x0,y0,x1,y1 as fractions> [t0 t1]  -> voice-vs-mouth timing from a recording.
motion = mean abs change of the mouth box between pictures; voice = RMS of the sound per picture.
Prints: xcorr lag (ms, + = mouth after voice) with its peak, and per voice onset the first mouth motion."""
import subprocess, sys, wave, os, tempfile, json
import numpy as np, cv2
src = sys.argv[1]; fx0, fy0, fx1, fy1 = [float(v) for v in sys.argv[2].split(",")]
t0 = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0; t1 = float(sys.argv[4]) if len(sys.argv) > 4 else 1e9
tmp = tempfile.mkdtemp(); wav = os.path.join(tmp, "a.wav")
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-ac", "1", "-ar", "16000", wav], check=True)
with wave.open(wav) as f: a = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float32) / 32768
cap = cv2.VideoCapture(src); fps = cap.get(cv2.CAP_PROP_FPS) or 25; W = int(cap.get(3)); H = int(cap.get(4))
x0, y0, x1, y1 = int(fx0 * W), int(fy0 * H), int(fx1 * W), int(fy1 * H)
m, prev, i = [], None, 0
while True:
    ok, fr = cap.read()
    if not ok: break
    g = cv2.cvtColor(fr[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32)
    m.append(float(np.abs(g - prev).mean()) if prev is not None else 0.0); prev = g; i += 1
m = np.array(m); n = len(m); spf = 16000 / fps
v = np.array([np.sqrt(np.mean(a[int(k * spf):int((k + 1) * spf)] ** 2)) if int((k + 1) * spf) <= len(a) else 0 for k in range(n)])
t = np.arange(n) / fps; sel = (t >= t0) & (t <= t1); v, m, t = v[sel], m[sel], t[sel]
def xc(a_, b_, span=25):
    a_ = a_ - a_.mean(); b_ = b_ - b_.mean(); best, lag = -9, 0
    for k in range(-span, span + 1):
        x = a_[max(0, -k):len(a_) - max(0, k)]; y = b_[max(0, k):len(b_) - max(0, -k)]
        c = float((x * y).mean() / (a_.std() * b_.std() + 1e-12))
        if c > best: best, lag = c, k
    return round(lag * 1000 / fps), round(best, 2)
sil = v < 0.004; thr = float(np.percentile(m[sil], 95)) * 1.5 if sil.sum() > 20 else float(np.percentile(m, 50))
ons, last = [], -1e9
for k in range(len(v)):
    if v[k] > 0.01 and t[k] - last >= 0.6: ons.append(k)
    if v[k] > 0.008: last = t[k]
d = []
for k in ons:
    for j in range(max(0, k - 12), min(len(m) - 2, k + 50)):
        if m[j] > thr and (m[j:j + 3] > thr).sum() >= 2: d.append(round((t[j] - t[k]) * 1000)); break
print(json.dumps({"file": os.path.basename(src), "box_px": [x0, y0, x1, y1], "fps": fps, "frames": int(n), "voiced_frac": round(float((v > 0.01).mean()), 2), "xcorr_lag_ms": xc(v, m)[0], "xcorr_peak": xc(v, m)[1],
                  "quiet_thr": round(thr, 3), "motion_voiced_over_quiet": round(float(m[v > 0.01].mean() / (m[sil].mean() + 1e-9)), 1) if (v > 0.01).sum() and sil.sum() else None,
                  "onset_lips_minus_voice_ms": d, "onset_median": (sorted(d)[len(d) // 2] if d else None)}))
