#!/usr/bin/env python3
"""tools/pod/lip6_test.py - Energy Dance v6 STEP 1 (plan /home/claude/work/nova-ditto-plan.html, "1) $0.50 pod test of the Ditto
studio body: lip numbers + speed + why round 4 failed"). Runs ON the pod, called by nova_final_pod.sh (NF_PROOF_PAGE=lip6).

  offline   BEFORE the face server: for each Ditto config, (re)start ditto_server with that config, drive its /render with her
            real shimmer lines (audio/energy6/t6_*.wav) at real-time pace (one 0.4 s chunk every 0.4 s, exactly as the face
            server asks), write the frames + the matching delayed voice as $OUT/lip6-<cfg>.mp4 (1080x1920 / the body size),
            record ms per chunk. Last: restart Ditto with LIP6_LIVE (default A) for the live take.
  live      AFTER the face server is up: her lines through the live face server (/humanaudio, the W proof's way), then
            /finish?tag=L6 -> face/wide_published_L6.mp4 (the in-sync recording of what was PUBLISHED = the gold_gate take input).
Numbers are judged off the pod (tools/lipcheck jitter.py / lipcheck.py --mode result / gold_gate.py take)."""
import json, os, subprocess, sys, time, urllib.request, wave
import numpy as np

OUT = os.environ.get("OUT", "/root/out"); R = os.environ.get("R", "/root/repo")
URL = "http://127.0.0.1:8031"; SR = 16000; STEP = 640
LINES = [f"{R}/audio/energy6/t6_{k}.wav" for k in ("hello", "explain", "bar")]
BODY = os.environ.get("DITTO_SRC", "")
# configs (each = env overrides on top of the boot's Ditto Gold flags, nova_final_pod.sh):
#   A = exactly the round-4 / v5 boot (AMP 0.6, MASK lower, body nova_v5_talk_close_1080.mp4, face 532 px at 1920)
#   B = MASK lips (skill ditto-lips 5.6: lips or lower)       C = body scaled 0.87 -> face ~463 px (Ditto band <= 520 px; Zara gold 464)
#   D = AMP 0.45 (smaller mouth moves = less jitter?)         E = C + AMP 0.45
CFG = {"A": {}, "B": {"DITTO_MASK": "lips"}, "C": {"DITTO_SRC": "/root/body_s087.mp4"},
       "D": {"DITTO_AMP": "0.45"}, "E": {"DITTO_SRC": "/root/body_s087.mp4", "DITTO_AMP": "0.45"}}


def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)


def health():
    try: return json.loads(urllib.request.urlopen(URL + "/health", timeout=5).read())
    except Exception as e: return {"err": str(e)}


def restart(env):
    e = dict(os.environ); e.update(env)
    subprocess.run(["pkill", "-f", "ditto_server.py"])               # ditto_up.sh exits at once while a server answers ready (pod jk39vypp2mtuhl: configs B-E ran on A)
    for _ in range(50):
        if "err" in health(): break
        time.sleep(0.2)
    t = time.time(); r = subprocess.run(["bash", f"{R}/tools/pod/ditto_take8/ditto_up.sh"], env=e, capture_output=True, text=True, timeout=600)
    log("ditto restart", env, "rc", r.returncode, f"{time.time() - t:.0f} s", (r.stdout or "").strip().splitlines()[-1:])
    return health().get("ready")


def load16(f):
    w = wave.open(f); sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    if w.getnchannels() > 1: x = x.reshape(-1, w.getnchannels()).mean(1)
    if sr != SR: x = np.interp(np.arange(0, len(x), sr / SR), np.arange(len(x)), x).astype(np.float32)
    return x


def program():
    sil = lambda s: np.zeros(int(s * SR), np.float32)
    parts = [sil(2.0)]
    for f in LINES: parts += [load16(f), sil(1.6)]
    parts.append(sil(1.0))
    return np.concatenate(parts)


def offline(name):
    sys.path.insert(0, f"{R}/tools/pod/ditto_take8"); import drive_gate as DG
    h = health(); ch = int(h["chunk_frames"]); n = ch * STEP; prime = int(h["prime"])
    a = program(); a = np.pad(a, (0, (-len(a)) % n)); frames = []; ms = []; t0 = time.time(); lvl = 0.0
    for k in range(len(a) // n):
        x = a[k * n:(k + 1) * n]
        if os.environ.get("DITTO_GATE", "0") == "1":                  # the face server's drive gate (nova_face.py _StreamGate), simplified
            r = DG.frame_rms(x); cl = DG.speech_level(r) if len(r) else 0
            if cl > 0 and r.max() >= 0.01: lvl = max(lvl * 0.97, cl) if lvl else cl
            if len(r) and r.max() < 0.003: pass
            x = DG.gate(x, SR, {}, lvl=lvl, trim_end=False) if lvl > 0 else x
        while time.time() < t0 + k * ch * 0.04: time.sleep(0.002)
        t = time.time(); m = json.loads(urllib.request.urlopen(urllib.request.Request(URL + "/render", data=np.ascontiguousarray(x, np.float32).tobytes(), method="POST"), timeout=30).read())
        ms.append((time.time() - t) * 1000); frames += list(np.load(m["path"]))
    voice = np.concatenate([np.zeros(prime * STEP, np.float32), a])[:len(frames) * STEP]   # the delay line: frame i shows the voice of i - prime
    hh, ww = frames[0].shape[:2]; wav = f"/root/lip6-{name}.wav"; mp4 = f"{OUT}/lip6-{name}.mp4"
    with wave.open(wav, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(voice, -1, 1) * 32767).astype(np.int16).tobytes())
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{ww}x{hh}", "-r", "25", "-i", "-", "-i", wav,
                          "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest", mp4], stdin=subprocess.PIPE)
    for f in frames: p.stdin.write(np.ascontiguousarray(f).tobytes())
    p.stdin.close(); p.wait()
    hh2 = health(); s = sorted(ms)
    res = {"cfg": name, "env": CFG[name], "chunk_frames": ch, "prime": prime, "chunks": len(ms), "ms_p50": round(s[len(s) // 2], 1), "ms_p95": round(s[int(.95 * (len(s) - 1))], 1),
           "ms_per_1s_p95": round(s[int(.95 * (len(s) - 1))] * 1000 / (ch * 40), 1), "late": hh2.get("late"), "server_ms_p95": hh2.get("ms_p95"), "mp4": os.path.basename(mp4)}
    log("offline", json.dumps(res)); return res


def post(f):
    b = open(f, "rb").read(); bnd = "L6"
    d = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.wav\"\r\nContent-Type: audio/wav\r\n\r\n").encode() + b + f"\r\n--{bnd}--\r\n".encode()
    urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8010/humanaudio", data=d, method="POST", headers={"Content-Type": f"multipart/form-data; boundary={bnd}"}), timeout=20).read()
    w = wave.open(f); return w.getnframes() / w.getframerate()


def main():
    if sys.argv[1:] == ["offline"]:
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", BODY, "-vf", "scale=940:1672:flags=lanczos", "-c:v", "libx264", "-crf", "12", "-an", "/root/body_s087.mp4"])
        res = []
        for k in [c for c in os.environ.get("LIP6_CFGS", "A,B,C,D,E").split(",") if c in CFG]:
            if k != "A" and not restart(CFG[k]): log("cfg", k, "Ditto not ready", health()); continue
            try: res.append(offline(k))
            except Exception as e: log("cfg", k, "FAILED", type(e).__name__, str(e)[:200])
        live = os.environ.get("LIP6_LIVE", "A"); restart(CFG.get(live, {}))
        json.dump(res, open(f"{OUT}/lip6_offline.json", "w"), indent=1); log("offline done; live config", live, health().get("info", {}).get("src"))
    else:
        time.sleep(2)
        for rep in range(2):
            for f in LINES: d = post(f); log("live line", os.path.basename(f), round(d, 2)); time.sleep(d + 1.6)
        time.sleep(3); log("live done", json.dumps({k: health().get(k) for k in ("renders", "late", "ms_p50", "ms_p95", "debt")}))


if __name__ == "__main__":
    main()
