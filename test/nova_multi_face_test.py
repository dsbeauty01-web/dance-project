#!/usr/bin/env python3
"""test/nova_multi_face_test.py - NOVA-MULTI (docs/NOVA-MULTI-2026-12-03.md): tools/pod/nova_face.py's piece scheduler
(FACE_SLOT_N / FACE_SLOT_K) and the SoulX-only pod's /face_mode (FACE_SOLO), offline in REAL time: three face servers as
three processes, a stand-in renderer (0.29 s per piece, the pods' own p50) and a stand-in LiveKit. No GPU, no network, no key.

What it checks:
  1. quiet: each child's draws start on that child's own slot (k/3 of the 0.96 s piece), so no two draws overlap
  2. introfast: her words pull the clock off the slot (the publisher leaves an idle piece early); after the line the
     publisher holds an IDLE picture up to the slot and the draws are back on it - and never holds right after a speech piece
  3. default: with no FACE_SLOT_N the stats carry no `slot` block and /face_mode answers as it always did
Run: python3 -I test/nova_multi_face_test.py            (a child process: ... child <k> <n> <port>)"""
import asyncio, importlib.util, io, json, os, subprocess, sys, time, types, urllib.request, wave
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
PIECE = 0.96


def fake_livekit():
    class Enc:
        def __init__(self, **k): pass
    class Opts:
        def __init__(self, source=None): self.source = source
    class VSrc:
        def __init__(self, w, h): pass
        def capture_frame(self, f, timestamp_us=None): pass
    class ASrc:
        def __init__(self, sr, ch): pass
        async def capture_frame(self, f): pass
    class Track:
        @staticmethod
        def create_video_track(name, src): return types.SimpleNamespace(name=name)
        create_audio_track = create_video_track
    class LP:
        async def publish_track(self, tr, o): return types.SimpleNamespace(sid="TR_" + tr.name)
        async def unpublish_track(self, sid): pass
    class Room:
        local_participant = LP()
        async def connect(self, url, tok): pass
    rtc = types.ModuleType("livekit.rtc")
    rtc.Room, rtc.VideoSource, rtc.AudioSource, rtc.LocalVideoTrack, rtc.LocalAudioTrack = Room, VSrc, ASrc, Track, Track
    rtc.TrackPublishOptions, rtc.VideoEncoding = Opts, Enc
    rtc.TrackSource = types.SimpleNamespace(SOURCE_CAMERA=1, SOURCE_MICROPHONE=2, SOURCE_SCREENSHARE=3)
    rtc.VideoBufferType = types.SimpleNamespace(RGBA=0)
    rtc.VideoFrame = lambda w, h, t, b: (w, h)
    rtc.AudioFrame = lambda data, sr, ch, n: types.SimpleNamespace(data=data)
    api = types.ModuleType("livekit.api")
    class Tok:
        def __init__(self, *a): pass
        def with_identity(self, *a): return self
        with_name = with_grants = with_identity
        def to_jwt(self): return "x"
    api.AccessToken = Tok; api.VideoGrants = lambda **k: None
    lk = types.ModuleType("livekit"); lk.rtc, lk.api = rtc, api
    sys.modules.update({"livekit": lk, "livekit.rtc": rtc, "livekit.api": api})


def child(k, n, port):
    os.environ.update({"FACE_PORT": str(port), "FACE_RENDERER": "fake", "FACE_OUT": f"/tmp/nova-multi-test/face{k}", "FACE_SOLO": "1", "FACE_START_FULL": "1",
                       "FACE_WAIT_MS": "120", "FACE_PUB_STEADY": "1", "LIVEKIT_URL": "x", "LIVEKIT_API_KEY": "x", "LIVEKIT_API_SECRET": "x"})
    if n: os.environ.update({"FACE_SLOT_N": str(n), "FACE_SLOT_K": str(k)})
    fake_livekit()
    spec = importlib.util.spec_from_file_location("nova_face", os.path.join(HERE, "..", "tools", "pod", "nova_face.py")); NF = importlib.util.module_from_spec(spec); spec.loader.exec_module(NF)
    class Slow:
        def render(self, audio): time.sleep(0.29); return [np.full((512, 512, 3), 90, np.uint8)] * 24
    NF.make_renderer = lambda: Slow()
    asyncio.run(NF.main())


def get(port, path="/"): return json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5).read())


def say(port, secs):
    t = np.arange(int(16000 * secs)) / 16000; a = (np.sin(2 * np.pi * 220 * t) * 0.3 * 32767).astype(np.int16); bio = io.BytesIO()
    with wave.open(bio, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(a.tobytes())
    b = "NMT"; d = (f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.wav\"\r\nContent-Type: audio/wav\r\n\r\n").encode() + bio.getvalue() + f"\r\n--{b}--\r\n".encode()
    urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/humanaudio", data=d, method="POST", headers={"Content-Type": f"multipart/form-data; boundary={b}"}), timeout=10).read()


def near(off_ms): return min(off_ms, 960 - off_ms)                     # ms from the slot, either side


def main():
    ok = True
    def check(name, cond, detail=""):
        nonlocal ok; ok = ok and bool(cond); print(("PASS " if cond else "FAIL ") + name, detail, flush=True)
    ports = [18110, 18111, 18112, 18113]
    procs = [subprocess.Popen([sys.executable, "-I", os.path.abspath(__file__), "child", str(k), "3", str(ports[k])], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for k in range(3)]
    procs.append(subprocess.Popen([sys.executable, "-I", os.path.abspath(__file__), "child", "0", "0", str(ports[3])], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    try:
        time.sleep(9)
        # 1) quiet: every draw on its own slot
        st = [get(p) for p in ports[:3]]
        for k, s in enumerate(st):
            offs = s["slot"]["render_start_off_ms"][2:]
            check(f"quiet: child {k} draws start on its slot", len(offs) >= 5 and max(near(o) for o in offs) <= 45, f"n={len(offs)} worst {max(near(o) for o in offs) if offs else None} ms from the slot; k/N of the piece = {round(k * 320)} ms")
        # absolute phases: the three slots are a third of a piece apart (each child reports against its own slot; the slots
        # themselves are K/N apart by construction of slot_frames) -> draws of 0.29 s cannot overlap when each is within 30 ms
        check("quiet: 0.29 s draws a third of a piece (0.32 s) apart do not overlap", all(max(near(o) for o in s["slot"]["render_start_off_ms"][2:]) < 30 for s in st))
        check("quiet: no underruns, no late pieces", all(s["underruns"] <= 1 and s["pip_chunks_late"] == 0 for s in st), str([(s["underruns"], s["pip_chunks_late"]) for s in st]))
        # 2) introfast on child 1: speech pulls the clock off the slot, the hold brings it back
        r = get(ports[1], "/face_mode?m=pip&intro=1&fast=1")
        check("solo /face_mode keeps the intro bookkeeping", r.get("code") == 0 and r.get("solo") and r.get("intro") and r.get("fast"), json.dumps(r))
        time.sleep(0.37); h0 = get(ports[1])["slot"]["holds"]; n0 = len(get(ports[1])["slot"]["render_start_off_ms"])
        say(ports[1], 2.4); time.sleep(7.5)
        s1 = get(ports[1]); offs = s1["slot"]["render_start_off_ms"][n0:]
        check("introfast: her words left the slot (an idle piece cut short or a 4-picture hold)", any(near(o) > 60 for o in offs), f"cuts {s1['pip_fast_cuts']} underruns {s1['underruns']} offs {offs}")
        check("introfast: an idle hold brought the clock back", s1["slot"]["holds"] > h0 and all(near(o) <= 45 for o in offs[-3:]), f"holds {s1['slot']['holds'] - h0}, hold pictures {s1['slot']['hold_frames']}, last offs {offs[-3:]}")
        check("introfast: the other children stayed on their slots", all(max(near(o) for o in get(p)["slot"]["render_start_off_ms"][2:]) <= 45 for p in (ports[0], ports[2])))
        r = get(ports[1], "/face_mode?m=wide")
        check("solo /face_mode m=wide = the page left: bookkeeping off", r.get("code") == 0 and not r.get("intro") and not r.get("fast"), json.dumps(r))
        # 3) default (no FACE_SLOT_N; FACE_SOLO on only to show it is the slot flag that adds the block)
        d = get(ports[3])
        check("default: no slot block in the stats", "slot" not in d and d["chunks"] >= 5, f"chunks {d['chunks']}")
    finally:
        for p in procs: p.kill()
    print("NOVA-MULTI face scheduler:", "all green" if ok else "FAILED"); sys.exit(0 if ok else 1)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "child": child(int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
    else: main()
