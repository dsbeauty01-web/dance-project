#!/usr/bin/env python3
"""lips_speed_ditto.py VOICE16K.wav OUTDIR TAG -- one Ditto setting (DITTO_PRIME x DITTO_CHUNK), her real voice, real time.

Client of ditto_server.py (take-8 recipe, already started by ditto_up.sh with DITTO_PRIME / DITTO_CHUNK). Feeds it the
way Nova's live face server does (tools/pod/nova_face.py DittoRenderer): one chunk of C frames (C x 40 ms) is POSTed the
moment its voice has fully arrived (wall clock), the drive copy of the voice goes through the same stream gate
(DITTO_GATE=1, drive_gate.py), and the voice that is HEARD is delayed by PRIME frames so it lines up with the frames.

Delay D, per chunk k (frames returned cover her voice frames kC-P .. kC+C-P-1):
    D_k = (time the response arrived) - (time the FIRST voice frame those pictures show arrived)
        = (P + C) x 40 ms + response_ms_k   (+ any wall lag if an earlier response came back late)
"late" = the server had fewer than C fresh frames and padded with the held last frame (frozen lips; DITTO_DEBT_FIX later
drops the owed frames so the sync stays fixed). The mp4 is the engine's own frames at the body's size, her voice muxed with
-c:v copy (TRUE-LOOK law).  Writes OUTDIR/ditto_TAG.json + ditto_TAG.mp4, prints one RESULT line.
"""
import json, os, subprocess, sys, time, urllib.request, wave
import numpy as np

voice, out, tag = sys.argv[1:4]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "ditto_take8"))
import drive_gate as DG
URL = os.environ.get("DITTO_URL", "http://127.0.0.1:8031"); STEP = 640


class Gate:                                   # = nova_face._StreamGate (DITTO_GATE=1), without the stats dict
    def __init__(self): self.lvl, self.quiet = 0.0, 0
    def __call__(self, x):
        r = DG.frame_rms(x)
        if not len(r): return x
        self.quiet = self.quiet + len(r) if r.max() < 0.003 else 0
        if self.quiet >= 100: self.lvl = 0.0
        cl = DG.speech_level(r)
        if cl > 0 and r.max() >= 0.01: self.lvl = max(self.lvl * 0.97, cl) if self.lvl else cl
        if self.lvl <= 0: return x
        return DG.gate(x, 16000, {}, lvl=self.lvl, trim_end=False)


h = json.loads(urllib.request.urlopen(URL + "/health", timeout=10).read())
C, P = int(h["chunk_frames"]), int(h["prime"]); W, H = h["info"]["out_wh"]
w = wave.open(voice); v = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0
track = np.concatenate([np.zeros(16000, np.float32), v, np.zeros(2 * 16000 + P * STEP, np.float32)])
n = int(np.ceil(len(track) / (C * STEP))); track = np.pad(track, (0, n * C * STEP - len(track)))
gate = Gate(); delay = np.zeros(P * STEP, np.float32); heard = []
vid = f"{out}/ditto_{tag}.v.mp4"
ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", "25", "-i", "-",
                       "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", vid], stdin=subprocess.PIPE)
h0 = h; resp, D, wall_lag = [], [], []
t0 = time.time()
for k in range(n):
    due = t0 + (k + 1) * C * 0.04                       # the chunk's last voice sample has arrived
    while time.time() < due: time.sleep(0.001)
    ts = time.time(); wall_lag.append((ts - due) * 1000)
    a = track[k * C * STEP:(k + 1) * C * STEP]
    rq = urllib.request.Request(URL + "/render", data=np.ascontiguousarray(gate(a), np.float32).tobytes(), method="POST")
    m = json.loads(urllib.request.urlopen(rq, timeout=30).read())
    tr = time.time(); resp.append((tr - ts) * 1000)
    f = np.load(m["path"])
    first_voice_frame = k * C - P                      # voice frame index the first returned picture shows
    if first_voice_frame >= 0: D.append((tr - (t0 + first_voice_frame * 0.04)) * 1000)
    ff.stdin.write(np.ascontiguousarray(f).tobytes())
    line = np.concatenate([delay, a]); delay = line[len(a):]; heard.append(line[:len(a)])
ff.stdin.close(); ff.wait()
h1 = json.loads(urllib.request.urlopen(URL + "/health", timeout=10).read())
wav = f"{out}/ditto_{tag}.wav"; mp4 = f"{out}/ditto_{tag}.mp4"
with wave.open(wav, "wb") as ww:
    ww.setnchannels(1); ww.setsampwidth(2); ww.setframerate(16000)
    ww.writeframes((np.clip(np.concatenate(heard), -1, 1) * 32767).astype(np.int16).tobytes())
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", wav, "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", mp4])
os.remove(vid)
s = sorted(resp); d = sorted(D)
q = lambda a, p: round(a[int(p * (len(a) - 1))], 1)
res = {"tag": tag, "prime": P, "chunk_frames": C, "chunk_ms": C * 40, "chunks": n, "resp_ms_p50": q(s, .5), "resp_ms_p95": q(s, .95),
       "resp_ms_max": round(s[-1], 1), "rtf_p95": round(q(s, .95) / (C * 40), 3), "D_ms_p50": q(d, .5), "D_ms_p95": q(d, .95), "D_ms_max": round(d[-1], 1),
       "D_floor_ms": (P + C) * 40, "wall_lag_ms_max": round(max(wall_lag), 1),
       "late_chunks": h1.get("late"), "debt_end": h1.get("debt"), "repaid": h1.get("repaid"), "server_ms_p95": h1.get("ms_p95"),
       "setup_s": h0["info"].get("setup_s"), "prime_s": h0["info"].get("prime_s"), "prime_frames_out": h0["info"].get("prime_frames_out"),
       "out_wh": [W, H], "mp4": os.path.basename(mp4), "resp_all": [round(x) for x in resp]}
json.dump(res, open(f"{out}/ditto_{tag}.json", "w"), indent=1)
print("RESULT", json.dumps({k: res[k] for k in res if k != "resp_all"}), flush=True)
