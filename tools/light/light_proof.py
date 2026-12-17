#!/usr/bin/env python3
"""NOVA LIGHT - offline proof: the same mouth drawing the browser does, rendered to a file so it can be judged frame by frame.
  python3 tools/light/light_proof.py KITDIR BODY.mp4 VOICE(.wav/.mp4) OUT.mp4 [--start S --dur D]
The level rule here and in beta/lib/light-mouth.js is the same: loudness (dB) -> level 0..N-1, fast open, slower close."""
import argparse, json, subprocess, math, os
import cv2, numpy as np

# v2 SYLLABLE RULE - same numbers and steps as makeRule2() in beta/lib/light-mouth.js (2026-12-16)
R2 = dict(gateDb=-42, absLo=-42, absHi=-16, relSpan=10, relOffset=2, wRel=0.8, gamma=1.1, tauSlow=0.35, tauAttack=0.025, tauRelease=0.06,
          holdMs=70, cLo=900, cHi=3200, wMin=0.84, wMax=1.16, tauWidth=0.08, openBoost=0.35)
def rule2_from_audio(path, fps, start, dur, n, sub=4):
    """-> list of (level, width) per video frame; runs the rule `sub` times per frame (like a 60-100 fps browser), keeps the last."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(start), "-t", str(dur), "-i", path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768; R = R2; ease = lambda tau, dt: 1 - math.exp(-dt / tau)
    slow, lv, level, last, width = -40.0, 0.0, 0, -1e9, 1.0; out = []; dt = 1.0 / (fps * sub); W = 1024; hz = 16000 / W
    for k in range(int(len(a) / (16000 / fps))):
        for s_ in range(sub):
            c = int((k + (s_ + 1) / sub) * 16000 / fps); seg = a[max(0, c - W):c]
            if len(seg) < 64: continue
            db = 20 * math.log10(max(float(np.sqrt(np.mean(seg ** 2))), 1e-6))
            sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), W)) ** 2; f = np.arange(len(sp)) * hz; den = sp[2:].sum()
            cen = float((sp[2:] * f[2:]).sum() / den) if den > 0 else 0.0
            slow += (db - slow) * ease(R["tauSlow"], dt); tgt = 0.0
            if db > R["gateDb"]:
                rel = min(max((db - slow + R["relOffset"]) / R["relSpan"], 0), 1); ab = min(max((db - R["absLo"]) / (R["absHi"] - R["absLo"]), 0), 1)
                tgt = (R["wRel"] * rel + (1 - R["wRel"]) * ab) ** R["gamma"] * (n - 1)
            lv += (tgt - lv) * ease(R["tauAttack"] if tgt > lv else R["tauRelease"], dt)
            now = (k + (s_ + 1) / sub) * 1000 / fps; want = int(round(lv))
            if want != level and (now - last >= R["holdMs"] or (want == 0 and db <= R["gateDb"])): level, last = want, now
            wt = R["wMin"] + (R["wMax"] - R["wMin"]) * min(max((cen - R["cLo"]) / (R["cHi"] - R["cLo"]), 0), 1) if cen > 0 else 1
            width += (wt - width) * ease(R["tauWidth"], dt)
        out.append((level, width if level > 0 else 1.0))
    return out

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
    ap.add_argument("--start", type=float, default=0); ap.add_argument("--dur", type=float, default=15)
    ap.add_argument("--rule", type=int, default=2, help="2 = syllable rule (browser default), 1 = old loudness rule"); a = ap.parse_args()
    kit = json.load(open(os.path.join(a.kit, "mouth_kit.json"))); sheet = cv2.imread(os.path.join(a.kit, "mouth_sprites.png"), cv2.IMREAD_UNCHANGED)
    S, N, P = kit["sprite"], kit["levels"], kit["patch"]; fps = kit["fps"]
    spr = [sheet[:, j * S:(j + 1) * S] for j in range(N)]
    LW = rule2_from_audio(a.voice, fps, a.start, a.dur, N) if a.rule == 2 else [(int(round(v)), 1.0) for v in levels_from_audio(a.voice, fps, a.start, a.dur, N)]
    L = [l for l, _ in LW]
    json.dump({'rule': a.rule, 'levels': L, 'widths': [round(w, 3) for _, w in LW]}, open(a.out + '.levels.json', 'w'))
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
            M = cv2.getRotationMatrix2D(((S - 1) / 2, (S - 1) / 2), -roll, sc)
            wsc = LW[k][1]; M[:, 0] *= wsc                             # v2 vowel width (x scale before rotation, like ctx.scale)
            if a.rule == 2: M[:, 1] *= 1 + R2['openBoost'] * (j / (N - 1)) ** 2   # v2 taller when wide open (like ctx.scale y)
            M[0, 2] = x - (M[0, 0] * (S - 1) / 2 + M[0, 1] * (S - 1) / 2); M[1, 2] = y - (M[1, 0] * (S - 1) / 2 + M[1, 1] * (S - 1) / 2)
            pt = cv2.warpAffine(spr[j], M, (w, h), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
            al = pt[:, :, 3:4].astype(np.float32) / 255; f = (pt[:, :, :3] * al + f * (1 - al)).astype(np.uint8)
        vw.write(f)
    vw.release()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-ss", str(a.start), "-t", str(a.dur), "-i", a.voice, "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", a.out], check=True)
    os.remove(tmp); print("wrote", a.out)

if __name__ == "__main__":
    main()
