#!/usr/bin/env python3
"""plan 2026-11-29 package D: how tall is Nova's face on screen in the WIDE intro (Refael: lips "so-so").
usage: face_height.py SHOT.png [more.png ...]   -> per shot: face height (chin to brow+forehead estimate) in screen px, and as
a share of the screen height and of her pane (the left half). Uses the MediaPipe face landmarker (/home/claude/models).
Measurement only - the waist-up framing is NOT built (decision 2026-11-29)."""
import json, sys
import mediapipe as mp, numpy as np
from mediapipe.tasks.python import vision, BaseOptions
det = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path="/home/claude/models/face_landmarker.task"), num_faces=3))
for p in sys.argv[1:]:
    img = mp.Image.create_from_file(p); H, W = img.height, img.width
    r = det.detect(img); out = []
    for lm in r.face_landmarks:
        ys = np.array([q.y for q in lm]) * H; xs = np.array([q.x for q in lm]) * W
        mouth = (abs(lm[13].y - lm[14].y) * H, abs(lm[61].x - lm[291].x) * W)   # inner-lip gap, mouth width
        out.append({"x": round(float(xs.mean())), "face_h_px": round(float(ys.max() - ys.min()), 1), "face_w_px": round(float(xs.max() - xs.min()), 1),
                    "share_of_screen_h": round(float((ys.max() - ys.min()) / H), 3), "mouth_w_px": round(mouth[1], 1), "in_left_half": bool(xs.mean() < W / 2)})
    print(json.dumps({"shot": p, "screen": [W, H], "faces": out}))
