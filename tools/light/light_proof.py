#!/usr/bin/env python3
"""NOVA LIGHT - offline proof: the same mouth drawing the browser does, rendered to a file so it can be judged frame by frame.
  python3 tools/light/light_proof.py KITDIR BODY.mp4 VOICE(.wav/.mp4) OUT.mp4 [--start S --dur D]
The level rule here and in beta/lib/light-mouth.js is the same: loudness (dB) -> level 0..N-1, fast open, slower close."""
import argparse, json, subprocess, math, os
import cv2, numpy as np

def levels_from_audio(path, fps, start, dur, n):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(start), "-t", str(dur), "-i", path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768; hop = int(16000 / fps); out = []; lv = 0.0
    for k in range(int(len(a) / hop)):
        seg = a[k * hop:(k + 1) * hop]; db = 20 * math.log10(max(float(np.sqrt(np.mean(seg ** 2))), 1e-6))
        tgt = min(max((db - FLOOR_DB) / (TOP_DB - FLOOR_DB), 0), 1) * (n - 1)
        lv = lv + (tgt - lv) * (ATTACK if tgt > lv else RELEASE); out.append(lv)
    return out

FLOOR_DB, TOP_DB, ATTACK, RELEASE = -42.0, -14.0, 0.75, 0.35   # [CLI-FILL] same numbers as beta/lib/light-mouth.js

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("kit"); ap.add_argument("body"); ap.add_argument("voice"); ap.add_argument("out")
    ap.add_argument("--start", type=float, default=0); ap.add_argument("--dur", type=float, default=15); a = ap.parse_args()
    kit = json.load(open(os.path.join(a.kit, "mouth_kit.json"))); sheet = cv2.imread(os.path.join(a.kit, "mouth_sprites.png"), cv2.IMREAD_UNCHANGED)
    S, N, P = kit["sprite"], kit["levels"], kit["patch"]; fps = kit["fps"]
    spr = [sheet[:, j * S:(j + 1) * S] for j in range(N)]
    L = levels_from_audio(a.voice, fps, a.start, a.dur, N)
    cap = cv2.VideoCapture(a.body); frames = []
    while True:
        ok, f = cap.read()
        if not ok: break
        frames.append(f)
    h, w = frames[0].shape[:2]; tmp = a.out + ".v.mp4"
    vw = cv2.VideoWriter(tmp, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    for k, lv in enumerate(L):
        bi = k % len(frames); f = frames[bi].copy(); x, y, fh, roll = kit["track"][bi]
        j = int(round(lv))
        if j > 0:                                   # level 0 = her own closed mouth on the body: nothing drawn
            side = P * fh; sc = side / S
            M = cv2.getRotationMatrix2D(((S - 1) / 2, (S - 1) / 2), -roll, sc); M[0, 2] += x - (S - 1) / 2; M[1, 2] += y - (S - 1) / 2
            pt = cv2.warpAffine(spr[j], M, (w, h), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
            al = pt[:, :, 3:4].astype(np.float32) / 255; f = (pt[:, :, :3] * al + f * (1 - al)).astype(np.uint8)
        vw.write(f)
    vw.release()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-ss", str(a.start), "-t", str(a.dur), "-i", a.voice, "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", a.out], check=True)
    os.remove(tmp); print("wrote", a.out)

if __name__ == "__main__":
    main()
