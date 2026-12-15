#!/usr/bin/env python3
"""NOVA LIGHT - mouth kit (2026-12-15).

The light Nova runs with NO GPU picture: her baked body clip plays in the browser and her mouth is drawn on top of it,
opened by the loudness of her live voice (cartoon style). This tool makes the kit the page needs, once, offline:

  1. MOUTH SPRITES: from a real Ditto take of the same face (the pod's true video), N mouth pictures from closed to wide open,
     each cut as a square patch around the mouth, normalised to one size (in face-height units).
  2. BODY TRACK: for the body clip the page plays, the mouth centre, face height and head roll of every frame, so the page can put
     the sprite on the moving face.

  python3 tools/light/make_mouth_kit.py TAKE.mp4 BODY.mp4 OUTDIR [--levels 8]

Out: OUTDIR/mouth_sprites.png (one row, N patches), OUTDIR/mouth_kit.json (sprite size, levels, per-frame body track).
Uses mediapipe face_landmarker (LIPCHECK_MODELS or /root/.nova/models/face_landmarker.task).
"""
import argparse, json, math, os, sys
import cv2, numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mpp
from mediapipe.tasks.python import vision as mpv

MODEL = os.path.join(os.environ.get("LIPCHECK_MODELS", "/root/.nova/models"), "face_landmarker.task")
UP, LO = 13, 14            # inner lip, top / bottom
LC, RC = 78, 308           # inner mouth corners
FOREHEAD, CHIN = 10, 152
LEYE, REYE = 33, 263


def landmarker():
    o = mpv.FaceLandmarkerOptions(base_options=mpp.BaseOptions(model_asset_path=MODEL), running_mode=mpv.RunningMode.VIDEO, num_faces=1)
    return mpv.FaceLandmarker.create_from_options(o)


def track(path, keep_frames=False):
    cap = cv2.VideoCapture(path); fps = cap.get(cv2.CAP_PROP_FPS) or 25; lm = landmarker(); out = []; frames = []; i = 0
    while True:
        ok, f = cap.read()
        if not ok: break
        h, w = f.shape[:2]
        r = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(f, cv2.COLOR_BGR2RGB)), int(i * 1000 / fps))
        if r.face_landmarks:
            P = r.face_landmarks[0]; pt = lambda k: np.array([P[k].x * w, P[k].y * h])
            fh = float(np.linalg.norm(pt(FOREHEAD) - pt(CHIN)))
            c = (pt(UP) + pt(LO) + pt(LC) + pt(RC)) / 4
            ey = pt(REYE) - pt(LEYE); roll = math.degrees(math.atan2(ey[1], ey[0]))
            open_ = float(np.linalg.norm(pt(UP) - pt(LO))) / fh
            out.append(dict(i=i, x=round(float(c[0]), 1), y=round(float(c[1]), 1), fh=round(fh, 1), roll=round(roll, 2), open=round(open_, 4)))
        else:
            out.append(dict(i=i, miss=1))
        if keep_frames: frames.append(f)
        i += 1
    return fps, (w, h), out, frames


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("take"); ap.add_argument("body"); ap.add_argument("outdir"); ap.add_argument("--levels", type=int, default=8)
    a = ap.parse_args(); os.makedirs(a.outdir, exist_ok=True)
    # 1. sprites from the take
    fps, size, T, F = track(a.take, keep_frames=True)
    good = [t for t in T if not t.get("miss")]
    if len(good) < 50: sys.exit("too few faces in the take")
    fh_med = float(np.median([t["fh"] for t in good])); rmed = float(np.median([t["roll"] for t in good]))
    # steady frames only (no fast head move, near-level head), so a patch never carries motion blur or a tilt
    steady = []
    for k in range(1, len(T) - 1):
        t, p, n = T[k], T[k - 1], T[k + 1]
        if t.get("miss") or p.get("miss") or n.get("miss"): continue
        mv = math.hypot(n["x"] - p["x"], n["y"] - p["y"]) / t["fh"]
        if mv < 0.012 and abs(t["roll"] - rmed) < 3 and abs(t["fh"] / fh_med - 1) < 0.08: steady.append(t)
    opens = np.array([t["open"] for t in steady]); lo, hi = float(np.percentile(opens, 3)), float(np.percentile(opens, 97))
    targets = np.linspace(lo, hi, a.levels)
    S = 96                                     # sprite side in px; the patch covers PATCH x face height
    PATCH = 0.42
    sheet = np.zeros((S, S * a.levels, 4), np.uint8); used = []
    yy, xx = np.mgrid[0:S, 0:S]; cx = cy = (S - 1) / 2
    # soft oval alpha: full in the middle, feathered to 0 at the edge (no hard seam on the body)
    d = np.sqrt(((xx - cx) / (S * 0.46)) ** 2 + ((yy - cy) / (S * 0.36)) ** 2)
    alpha = np.clip((1.0 - d) / 0.28, 0, 1); alpha = (alpha ** 1.5 * 255).astype(np.uint8)
    for j, tg in enumerate(targets):
        t = min(steady, key=lambda q: abs(q["open"] - tg)); used.append(dict(level=j, open=t["open"], frame=t["i"]))
        f = F[t["i"]]; half = PATCH * t["fh"] / 2
        M = cv2.getRotationMatrix2D((t["x"], t["y"]), t["roll"], S / (2 * half))
        M[0, 2] += cx - t["x"]; M[1, 2] += cy - t["y"]
        patch = cv2.warpAffine(f, M, (S, S), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
        sheet[:, j * S:(j + 1) * S, :3] = patch; sheet[:, j * S:(j + 1) * S, 3] = alpha
    cv2.imwrite(os.path.join(a.outdir, "mouth_sprites.png"), sheet)
    # 2. the body track
    bfps, bsize, B, _ = track(a.body)
    # fill misses with the last good value, then smooth lightly (the detector shakes on a cartoon face)
    last = None; arr = []
    for b in B:
        if b.get("miss") and last: b = dict(last, i=b["i"], filled=1)
        if not b.get("miss"): last = b
        arr.append(b)
    for key in ("x", "y", "fh", "roll"):
        v = np.array([b.get(key, np.nan) for b in arr], float); k = np.ones(5) / 5
        sm = np.convolve(np.pad(v, 2, mode="edge"), k, mode="valid")
        for b, s in zip(arr, sm): b[key] = round(float(s), 2)
    kit = dict(made="tools/light/make_mouth_kit.py", take=os.path.basename(a.take), body=os.path.basename(a.body), sprite=S, patch=PATCH,
               levels=a.levels, sprite_open=used, fps=bfps, size=list(bsize),
               track=[[b["x"], b["y"], b["fh"], b["roll"]] for b in arr], misses=sum(1 for b in B if b.get("miss")))
    json.dump(kit, open(os.path.join(a.outdir, "mouth_kit.json"), "w"))
    print(json.dumps({k: v for k, v in kit.items() if k != "track"}, indent=1)); print("body frames", len(arr))


if __name__ == "__main__":
    main()
