#!/usr/bin/env python3
"""tools/edge_check.py - law 10 (2026-12-13): does any part of her body reach the outer band of a body clip?
    python3 tools/edge_check.py CLIP.mp4 [band=0.16 = the strip roomExt mirrors]
Her = what differs from the clip's own still room (the per-pixel median of 40 spread frames). FAIL when more than 2 % of the frames
put body pixels into the left/right outer band - those pixels are what roomExt / any margin would mirror back as a phantom hand."""
import sys, cv2, numpy as np

def main(path, band=0.16):
    cap = cv2.VideoCapture(path); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if n <= 0: print("cannot read", path); return 2
    idx = np.linspace(0, n - 1, min(40, n)).astype(int); room = []
    for i in idx:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(i)); ok, f = cap.read()
        if ok: room.append(cv2.resize(f, (270, 480)))
    room = np.median(np.stack(room), axis=0).astype(np.uint8)
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0); hits = frames = 0; worst = 0
    while True:
        ok, f = cap.read()
        if not ok: break
        frames += 1; d = cv2.absdiff(cv2.resize(f, (270, 480)), room).max(axis=2) > 40
        b = max(2, int(270 * band)); cnt = int(d[:, :b].sum() + d[:, -b:].sum()); worst = max(worst, cnt)
        if cnt > 30: hits += 1
    res = "FAIL" if hits > frames * 0.02 else "PASS"
    print(f"{path}: frames {frames}, edge-hit frames {hits} ({100 * hits / max(frames, 1):.1f} %), worst {worst} px, band {band:.0%} -> {res}")
    return 0 if res == "PASS" else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0.16))
