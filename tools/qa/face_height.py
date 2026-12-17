#!/usr/bin/env python3
"""plan 2026-11-29 package D: how tall is Nova's face on screen in the WIDE intro (Refael: lips "so-so").
usage: face_height.py SHOT.png [more.png ...]   -> per shot: face height (chin to brow+forehead estimate) in screen px, and as
a share of the screen height and of her pane (the left half). Uses the MediaPipe face landmarker (/home/claude/models).
Measurement only - the waist-up framing is NOT built (decision 2026-11-29)."""
import json, sys
import cv2, mediapipe as mp, numpy as np
from mediapipe.tasks.python import vision, BaseOptions
det = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path="/home/claude/models/face_landmarker.task"), num_faces=3, min_face_detection_confidence=0.15, min_face_presence_confidence=0.15))
for p in sys.argv[1:]:
    bgr = cv2.imread(p); H, W = bgr.shape[:2]; img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)))
    # her face is small on a full screen: look at her half (left), upscaled x3, and map back to screen pixels
    # the short-range face detector needs a face that fills its view: try tiles of her half, the first hit wins
    out = []
    for (y0, y1, x0, x1) in [(0, H * 2 // 5, W // 8, W * 3 // 8), (0, H * 2 // 5, 0, W // 2), (0, H // 2, 0, W // 2), (0, H, 0, W // 2)]:
        K = 3; crop = cv2.resize(bgr[y0:y1, x0:x1], None, fx=K, fy=K, interpolation=cv2.INTER_CUBIC); ch, cw = crop.shape[:2]
        r = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))))
        if r.face_landmarks: break
    for lm in r.face_landmarks:
        ys = y0 + np.array([q.y for q in lm]) * ch / K; xs = x0 + np.array([q.x for q in lm]) * cw / K
        mouth = (abs(lm[13].y - lm[14].y) * ch / K, abs(lm[61].x - lm[291].x) * cw / K)   # inner-lip gap, mouth width
        out.append({"x": round(float(xs.mean())), "face_h_px": round(float(ys.max() - ys.min()), 1), "face_w_px": round(float(xs.max() - xs.min()), 1),
                    "share_of_screen_h": round(float((ys.max() - ys.min()) / H), 3), "mouth_w_px": round(mouth[1], 1), "in_left_half": bool(xs.mean() < W / 2)})
    print(json.dumps({"shot": p, "screen": [W, H], "faces": out}))
