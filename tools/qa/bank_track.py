#!/usr/bin/env python3
# per frame of each round-1 FlashTalk take: her head square (convention of the SoulX still: side = face-mesh height / 0.375,
# chin at 73 % of the side, centred on the mesh x-centre), roll (eye line), and the body's distance from its neutral first frame.
import sys, json, glob, os, numpy as np, cv2, mediapipe as mp
from mediapipe.tasks.python import vision, BaseOptions
D = '/home/claude/flashtalk-state/wg/release/lab-flashtalk/nova-v5-2026-12-07/renders'
det = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path='/root/.nova/models/face_landmarker.task'), running_mode=vision.RunningMode.IMAGE, num_faces=1))
out = {}
for f in sorted(glob.glob(D + '/ft_nova_full*.mp4')):
    cap = cv2.VideoCapture(f); fr = []
    while True:
        ok, im = cap.read()
        if not ok: break
        fr.append(im)
    H, W = fr[0].shape[:2]; ref = cv2.cvtColor(fr[0], cv2.COLOR_BGR2GRAY).astype(np.float32)
    rows = []; prev = None
    for k, im in enumerate(fr):
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
        body = np.abs(g[int(H * .28):, :] - ref[int(H * .28):, :]).mean()                       # below the head
        mot = float(np.abs(g - prev).mean()) if prev is not None else 0.0; prev = g
        c = im[0:int(H * 0.5), :]; c2 = cv2.resize(c, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        r = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(c2, cv2.COLOR_BGR2RGB)))
        if r.face_landmarks:
            P = np.array([[l.x * c2.shape[1] / 3, l.y * c2.shape[0] / 3] for l in r.face_landmarks[0]])
            fh = P[:, 1].max() - P[:, 1].min(); side = fh / 0.375; cx = (P[:, 0].min() + P[:, 0].max()) / 2; chin = P[152, 1]
            e = P[263] - P[33]; roll = float(np.degrees(np.arctan2(e[1], e[0])))
            rows.append([round(cx / W, 5), round((chin - 0.73 * side) / H, 5), round(side / W, 5), round(roll, 2), round(float(body), 2), round(mot, 2)])
        else: rows.append([None, None, None, None, round(float(body), 2), round(mot, 2)])
    out[os.path.basename(f)] = {'w': W, 'h': H, 'n': len(fr), 'rows': rows}
    ok = sum(1 for r in rows if r[0] is not None); print(os.path.basename(f), len(fr), 'face', ok, 'motion mean', round(np.mean([r[5] for r in rows[1:]]), 2), flush=True)
json.dump(out, open(sys.argv[1], 'w'))
