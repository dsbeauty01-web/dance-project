#!/usr/bin/env python3
"""tools/pod/bank_finish.py - 2026-12-14. After make_nova_bank.py + close_mouth_stable.py: add to bank.json
  rest_dist / rest_ok  per-frame distance to the key frame (frame 0), for the motion bank's MATCH CUT (motion_bank.py)
  and writes BANK.mp4.gate.json  {"no_paste": [...]}: frames whose head moves > NO_PASTE_PCT % of the face per frame - the lips are
  held there (ditto_server), never slipping (ditto-lips skill: Ditto needs a near-still face).
    python3 tools/pod/bank_finish.py BANK.json"""
import json, os, sys, cv2, numpy as np
NO_PASTE_PCT = float(os.environ.get("NO_PASTE_PCT", "3.0"))     # [CLI-FILL] the 2026-12-14 v1 bank used 3 % (make_nova_bank notes)
REST_PCTL = float(os.environ.get("REST_PCTL", "12"))            # [CLI-FILL] 2026-12-14: 30 % let a cut leave 3x farther off than the gesture start (flicker at 0:08, pod dtoqiy003z4m63)
def main(bj):
    b = json.load(open(bj)); vid = os.path.join(os.path.dirname(os.path.abspath(bj)), b["video"])
    import mediapipe as mp
    from mediapipe.tasks.python import vision, BaseOptions
    lm = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(
        model_asset_path=os.environ.get("FACE_TASK", "/root/.nova/models/face_landmarker.task")), running_mode=vision.RunningMode.VIDEO))
    c = cv2.VideoCapture(vid); key = None; dist, nose, fh = [], [], []; i = 0
    while True:
        ok, f = c.read()
        if not ok: break
        g = cv2.cvtColor(cv2.resize(f, (216, 216)), cv2.COLOR_BGR2GRAY).astype(np.float32)
        key = g if key is None else key; dist.append(round(float(np.mean(np.abs(g - key))), 2))
        r = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(f, cv2.COLOR_BGR2RGB)), i * 40)
        if r.face_landmarks:
            L = r.face_landmarks[0]; H = f.shape[0]; nose.append((L[1].x * H, L[1].y * H)); fh.append(abs(L[152].y - L[10].y) * H)
        else: nose.append(None); fh.append(None)
        i += 1
    F = float(np.median([x for x in fh if x]))
    no_paste = []
    for k in range(1, i):
        if nose[k] is None or nose[k - 1] is None: no_paste.append(k); continue
        sp = 100 * np.hypot(nose[k][0] - nose[k - 1][0], nose[k][1] - nose[k - 1][1]) / F
        if sp > NO_PASTE_PCT: no_paste.append(k)
    idle = [d for s in b["segments"] if s["kind"] == "idle" for d in dist[s["start"]:s["end"]]]
    b["rest_dist"] = dist; b["rest_ok"] = round(float(np.percentile(idle, REST_PCTL)), 2)
    json.dump(b, open(bj, "w"), indent=1)
    json.dump({"no_paste": no_paste, "why": f"2026-12-14 head speed > {NO_PASTE_PCT} % face/frame (tools/pod/bank_finish.py): lips held, never slipping"},
              open(vid + ".gate.json", "w"))
    per = {s["name"]: sum(1 for k in no_paste if s["start"] <= k < s["raw"][1]) for s in b["segments"]}
    print(json.dumps({"frames": i, "face_px": round(F), "rest_ok": b["rest_ok"], "no_paste_total": len(no_paste), "no_paste_per_segment": per}))
if __name__ == "__main__": main(sys.argv[1])
