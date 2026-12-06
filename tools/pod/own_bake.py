#!/usr/bin/env python3
"""tools/pod/own_bake.py -- runs ON THE POD (NF_OWN=1, tools/pod/nova_final_pod.sh), BEFORE the face server takes the GPU:
Nova's intro CLOSE-UP lines for Energy Dance "own" (docs/NOVA-ENERGY-OWN-2026-12-06.md), baked OFFLINE with real lips.

Engine: SoulX-FlashHead Lite on her close-up still (tools/pod/assets/nova_face_ref.png) - the SAME renderer and the SAME
still as her live face (tools/pod/nova_face.py FACE_IMG; Maya's flashhead_renderer.py, unchanged). So the baked close-up and
the live close-up / game tile are one face, and the page can cut from a baked line to her live face without a jump.
Why not Ditto on a close-up crop of her body video (skill ditto-lips table 2/3): her body clips (tools/pod/assets/
nova_talk_calm*.mp4, 1080x1920 full body) carry a face of about 150 px - a crop adds no pixels (gate: >= 200 px in the
source). Her still's face is about 270 px of 560 (measured on the picture), so SoulX on the still is the honest source.

Input: audio/energy-own/<key>.wav (16 kHz mono, 0.4 s silence before, 0.6 s after - tools/energy_own_voice.py) + idle (4 s of
silence). Each line is rendered chunk by chunk exactly as the live server does (0.96 s = 15360 samples -> 24 frames at 25 fps,
the renderer's own 8 s rolling audio context), a fresh renderer context per line (the deque is cleared), then muxed with
the line's own mp3 (same 0.4 s delay) -> h264 512x512 25 fps CRF 18 + AAC.
Out: $OUT/own-bake/<key>.mp4 (pulled) and /workspace/media/energy-own/<key>.mp4 (served to the page on this pod) +
bake.json (per line: chunks, render ms p50/p95, seconds). A line that fails = said in bake.json and the log; the page's preload
then shows the red banner (no silent fallback). Never reads or prints a key."""
import json, os, subprocess, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(os.environ.get("OUT", "/root/out"), "own-bake"); SERVE = os.environ.get("OWN_SERVE", "/workspace/media/energy-own")
SRC = os.path.join(REPO, "audio", "energy-own")
FACE = os.environ.get("FACE_IMG", os.path.join(HERE, "assets", "nova_face_ref.png"))
SR, N, FPS = 16000, 15360, 25


def say(*a): print(time.strftime("%H:%M:%S"), "[OWN-BAKE]", *a, flush=True)


def wav16(path):
    b = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(b, np.int16).astype(np.float32) / 32768


def main():
    os.makedirs(OUT, exist_ok=True); os.makedirs(SERVE, exist_ok=True)
    meta = json.load(open(os.path.join(SRC, "lines.json")))["lines"]
    keys = list(meta) + ["idle"]
    os.environ.setdefault("SHIM_FACE", FACE)
    sys.path.insert(0, os.environ.get("FACE_RENDERER_DIR", "/opt/maya-ops/lt"))
    t0 = time.time()
    from flashhead_renderer import Renderer
    R = Renderer(); say("renderer ready (warm-up incl.) in", round(time.time() - t0, 1), "s; face", FACE)
    rep = {"face": FACE, "warm_s": round(time.time() - t0, 1), "lines": {}}
    for k in keys:
        try:
            a = np.zeros(SR * 4, np.float32) if k == "idle" else wav16(os.path.join(SRC, k + ".wav"))
            n = int(np.ceil(len(a) / N)); a = np.concatenate([a, np.zeros(n * N - len(a), np.float32)])
            R.dq.extend([0.0] * R.dq.maxlen)                                  # a fresh 8 s context: silence (= her live idle start)
            frames, ms = [], []
            for i in range(n):
                t = time.time(); frames += R.render(a[i * N:(i + 1) * N]); ms.append((time.time() - t) * 1000)
            h, w = frames[0].shape[:2]; vid = os.path.join(OUT, k + ".v.mp4"); out = os.path.join(OUT, k + ".mp4")
            p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
                                  "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", vid], stdin=subprocess.PIPE)
            for f in frames: p.stdin.write(np.ascontiguousarray(f).tobytes())
            p.stdin.close(); p.wait()
            dur = len(frames) / FPS
            if k == "idle":
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", vid, "-c", "copy", "-movflags", "+faststart", out], check=True)
            else:                                                             # her own mp3 (the quality the page plays), same 0.4 s delay as the bake input
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", vid, "-i", os.path.join(SRC, k + ".mp3"), "-filter_complex",
                                f"[1:a]adelay=400,apad,atrim=0:{dur:.3f}[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                                "-ar", "44100", "-movflags", "+faststart", out], check=True)
            os.remove(vid); subprocess.run(["cp", out, os.path.join(SERVE, k + ".mp4")], check=True)
            rep["lines"][k] = {"ok": True, "chunks": n, "dur_s": round(dur, 2), "size": [w, h], "ms_p50": round(float(np.median(ms)), 1), "ms_p95": round(float(np.percentile(ms, 95)), 1)}
            say(k, rep["lines"][k])
        except Exception as e:
            rep["lines"][k] = {"ok": False, "error": repr(e)[:300]}; say("FAILED", k, repr(e)[:300])
    rep["all_ok"] = all(v.get("ok") for v in rep["lines"].values()); rep["total_s"] = round(time.time() - t0, 1)
    json.dump(rep, open(os.path.join(OUT, "bake.json"), "w"), indent=1); subprocess.run(["cp", os.path.join(OUT, "bake.json"), os.path.join(SERVE, "bake.json")])
    say("done all_ok=%s in %.0f s" % (rep["all_ok"], rep["total_s"]))
    return 0 if rep["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
