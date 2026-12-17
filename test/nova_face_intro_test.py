#!/usr/bin/env python3
"""test/nova_face_intro_test.py - tools/pod/nova_face.py, the SoulX face in the intro (page flags introface + introfast),
offline in REAL time with a stand-in renderer and a stand-in LiveKit (no GPU, no network, no key).

What it checks (2026-12-03 job 1):
  1. the close-up track `nova-intro-video` exists only while an intro-face page is on, gets every SoulX picture, 25 a second,
     and its options really carry 25 fps / the bitrate / one layer (the old assignment was refused by the SDK);
     a default page (/face_mode with no intro=) never gets that track.
  2. THE HOLE: her opener word (0.30 s) arrives, the rest of the sentence 0.35 s later (the two holes measured on the pods).
     Silence heard between the opener and the rest, on what the publisher sent: before (FACE_PIP_TAIL_KEEP=99 = never cut)
     and after (default).
  3. HER VOICE TOO SLOW: a renderer that holds the interpreter while it draws a talking piece, inside the face server
     against in its own process (FACE_PIP_PROC=1) - how long the publisher takes to send a 6 s line.
Run: python3 -I test/nova_face_intro_test.py"""
import asyncio, importlib.util, os, sys, time, types, threading
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))


def fake_livekit(rec):
    class Enc:
        def __init__(self, **k): self.max_framerate = k.get("max_framerate", 0); self.max_bitrate = k.get("max_bitrate", 0)
        def CopyFrom(self, o): self.max_framerate, self.max_bitrate = o.max_framerate, o.max_bitrate
    class Opts:
        DESCRIPTOR = types.SimpleNamespace(fields_by_name={})
        def __init__(self, source=None): object.__setattr__(self, "video_encoding", Enc()); self.source = source; self.simulcast = True
        def __setattr__(self, k, v):
            if k == "video_encoding": raise AttributeError('Assignment not allowed to message field "video_encoding" in protocol message object.')   # as the real SDK (livekit 1.3.0, checked)
            object.__setattr__(self, k, v)
    class VSrc:
        def __init__(self, w, h): self.name = None
        def capture_frame(self, f, timestamp_us=None): rec["video"].setdefault(self.name, []).append((time.time(), timestamp_us))
    class ASrc:
        def __init__(self, sr, ch): pass
        async def capture_frame(self, f): rec["audio"].append((time.time(), np.frombuffer(f.data, np.int16).copy()))
        def clear_queue(self): pass
    class Track:
        @staticmethod
        def create_video_track(name, src): src.name = name; return types.SimpleNamespace(name=name)
        create_audio_track = create_video_track
    class LP:
        async def publish_track(self, tr, o):
            rec["tracks"][tr.name] = {"fps": o.video_encoding.max_framerate, "bitrate": o.video_encoding.max_bitrate, "simulcast": o.simulcast}; rec["log"].append(("publish", tr.name))
            return types.SimpleNamespace(sid="TR_" + tr.name)
        async def unpublish_track(self, sid): rec["tracks"].pop(sid[3:], None); rec["log"].append(("unpublish", sid[3:]))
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


class SlowFake:
    """the SoulX stand-in: 24 pictures per 0.96 s of sound, 0.29 s to draw (pods: p50 289-297 ms)"""
    def render(self, audio):
        time.sleep(0.29); return [np.zeros((512, 512, 3), np.uint8)] * 24


class Dual2:
    pass


async def scenario(tail_keep):
    rec = {"video": {}, "audio": [], "tracks": {}, "log": []}
    fake_livekit(rec)
    os.environ.update({"FACE_OUT": "/tmp/nf_intro_test", "FACE_START_FULL": "1", "FACE_WAIT_MS": "120", "FACE_PUB_STEADY": "1", "FACE_PIP_TAIL_KEEP": str(tail_keep), "FACE_RENDERER": "dual"})
    spec = importlib.util.spec_from_file_location("nova_face_t%d" % tail_keep, os.path.join(HERE, "..", "tools", "pod", "nova_face.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    D = m.Dual(SlowFake(), types.SimpleNamespace(reset=lambda: None, samples=6400, chunk=10)); D.mode = "pip"      # this test never draws the wide face
    threading.Thread(target=m.render_loop, args=(D,), daemon=True).start()
    pub = asyncio.ensure_future(m.publisher())
    q = lambda **k: types.SimpleNamespace(query=k)
    await asyncio.sleep(1.5)
    out = {}
    await m.face_mode(q(m="pip")); await asyncio.sleep(1.0)                    # a DEFAULT page in the game: no intro= -> no close-up track
    out["default_page_tracks"] = sorted(rec["tracks"]); out["default_intro_frames"] = len(rec["video"].get("nova-intro-video", []))
    await m.face_mode(q(m="pip", intro="1", fast="1")); await asyncio.sleep(2.2)
    out["intro_page_tracks"] = sorted(rec["tracks"]); out["intro_opts"] = rec["tracks"].get("nova-intro-video"); out["face_opts"] = rec["tracks"].get("nova-face-video")
    v = rec["video"].get("nova-intro-video", []); span = v[-1][0] - v[0][0] if len(v) > 1 else 0
    out["intro_fps"] = round((len(v) - 1) / span, 1) if span else 0; out["intro_ts"] = v[0][1] is not None if v else None
    # THE HOLE: opener 0.30 s, the rest of the sentence (3 s, arriving 5 x real time in 0.2 s pieces) 0.35 s later
    tone = lambda s: (0.2 * np.sin(np.arange(int(s * m.SR)) * 0.2)).astype(np.float32)
    def put(a):
        t = time.time()
        with m.lock:
            m.voice_arrived(t, len(a)); m.pending.append([a, t])
        m.have_speech.set()
    n0 = len(rec["audio"]); put(tone(0.30)); await asyncio.sleep(0.35)
    for _ in range(15): put(tone(0.2)); await asyncio.sleep(0.04)
    await asyncio.sleep(5.0)
    lv = np.array([np.abs(a).max() for _, a in rec["audio"][n0:]]) > 300
    on = np.where(lv)[0]; gaps = []
    if len(on):
        run = 0
        for x in lv[on[0]:on[-1] + 1]:
            if x:
                if run: gaps.append(run * 40)
                run = 0
            else: run += 1
    out["voiced_ms"] = int(lv.sum()) * 40; out["silences_inside_her_line_ms"] = gaps
    st = m.stats(); out["tail_cuts"] = st["pip_tail_cuts"]; out["tail_log"] = st["pip_tail_log"]; out["holes_counter"] = st["voice_holes"]
    await m.face_mode(q(m="pip", intro="0")); await asyncio.sleep(0.3); out["game_tracks"] = sorted(rec["tracks"])           # the game of an intro-face page: still fed
    out["error"] = m.S["error"]                                                # (read before the wide face, which this test does not draw)
    await m.face_mode(q(m="wide")); await asyncio.sleep(0.3); out["after_page_left_tracks"] = sorted(rec["tracks"])
    pub.cancel()
    return out


async def speed(proc, catchup):
    """job 1 (her voice played too slowly): a renderer that holds the interpreter while it draws a talking piece - inside the
    face server (as SoulX ran) or in its own process (FACE_PIP_PROC=1). Her 6 s line: how long does the publisher take to send it?"""
    rec = {"video": {}, "audio": [], "tracks": {}, "log": []}
    fake_livekit(rec)
    os.environ.update({"FACE_OUT": "/tmp/nf_intro_test", "FACE_START_FULL": "1", "FACE_WAIT_MS": "120", "FACE_PUB_STEADY": "1", "FACE_PIP_TAIL_KEEP": "3", "FACE_RENDERER": "dual",
                       "FACE_PIP_PROC": "1" if proc else "0", "FACE_PIP_CATCHUP": "1" if catchup else "0", "FACE_PIP_RENDERER": "gilhog"})
    if proc:                                                         # the child process imports the face server by its own name
        sys.path.insert(0, os.path.join(HERE, "..", "tools", "pod")); sys.modules.pop("nova_face", None); m = importlib.import_module("nova_face")
    else:
        spec = importlib.util.spec_from_file_location("nova_face_s%d%d" % (proc, catchup), os.path.join(HERE, "..", "tools", "pod", "nova_face.py"))
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    soulx = m.ProcRenderer("gilhog") if proc else m._GilHog()
    D = m.Dual(soulx, types.SimpleNamespace(reset=lambda: None, samples=6400, chunk=10)); D.mode = "pip"
    threading.Thread(target=m.render_loop, args=(D,), daemon=True).start()
    pub = asyncio.ensure_future(m.publisher()); q = lambda **k: types.SimpleNamespace(query=k)
    await asyncio.sleep(1.5); await m.face_mode(q(m="pip", intro="1", fast="1")); await asyncio.sleep(2.0)
    n0 = len(rec["audio"]); line = (0.2 * np.sin(np.arange(6 * m.SR) * 0.2)).astype(np.float32); t = time.time()
    with m.lock: m.voice_arrived(t, len(line)); m.pending.append([line, t])
    m.have_speech.set(); await asyncio.sleep(10.5)
    A = rec["audio"][n0:]; on = [k for k, (_, a) in enumerate(A) if np.abs(a).max() > 300]
    span = A[on[-1]][0] - A[on[0]][0] + 0.04; st = m.stats(); pub.cancel()
    if proc: soulx.close()
    return {"published_s": round(len(on) * 0.04, 2), "took_s": round(span, 2), "ratio": round(span / (len(on) * 0.04), 2), "late_steps": st["pub_by_face"].get("pip", {}).get("late"),
            "max_lag_ms": st["pub_by_face"].get("pip", {}).get("max_lag_ms"), "reanchors": st["pub_reanchors"], "catchups": st["pip_catchups"], "error": st["error"]}


def main():
    fail = 0
    before = asyncio.run(scenario(99)); after = asyncio.run(scenario(3))
    for name, r in (("before (the silent tail is never left)", before), ("after (default)", after)):
        print(name); [print("   ", k, "=", v) for k, v in r.items()]
    def check(ok, what):
        nonlocal fail; print("PASS" if ok else "FAIL", what); fail += 0 if ok else 1
    a = after
    check("nova-intro-video" not in a["default_page_tracks"] and a["default_intro_frames"] == 0, "a default page gets no close-up track")
    check(a["intro_opts"] == {"fps": 25, "bitrate": 3000000, "simulcast": False}, "close-up track: 25 fps, 3 Mbit, one layer really set: %s" % a["intro_opts"])
    check(a["face_opts"] == {"fps": 0, "bitrate": 0, "simulcast": True}, "the game's face track is published as before (its encoding assignment is still refused): %s" % a["face_opts"])
    check(24.0 <= a["intro_fps"] <= 25.6 and a["intro_ts"], "close-up track fed at 25 a second (%s), stamped on the publish clock" % a["intro_fps"])
    check("nova-intro-video" in a["game_tracks"] and "nova-intro-video" not in a["after_page_left_tracks"], "kept in that page's game, removed when the page leaves")
    worst_b = max(before["silences_inside_her_line_ms"] or [0]); worst_a = max(a["silences_inside_her_line_ms"] or [0])
    check(worst_b >= 500, "before: the hole is there (%d ms of silence after the opener)" % worst_b)
    check(worst_a <= 320 and a["tail_cuts"] >= 1, "after: the longest silence inside her line is %d ms (tail cuts %d)" % (worst_a, a["tail_cuts"]))
    check(abs(a["voiced_ms"] - before["voiced_ms"]) <= 40, "no voice lost by the cut (%d ms vs %d ms)" % (a["voiced_ms"], before["voiced_ms"]))
    check(not a["error"], "no face server error: %r" % a["error"])
    s_in = asyncio.run(speed(False, False)); s_cu = asyncio.run(speed(False, True)); s_pr = asyncio.run(speed(True, True))
    for name, r in (("renderer inside the face server (as SoulX ran)", s_in), ("inside + catch-up", s_cu), ("renderer in its own process + catch-up (FACE_PIP_PROC=1 FACE_PIP_CATCHUP=1)", s_pr)): print(name, r)
    check(s_in["ratio"] >= 1.04 and s_in["reanchors"] >= 3, "the stand-in shows the fault: her 6 s line takes x%.2f as long to send" % s_in["ratio"])
    check(s_cu["ratio"] <= 1.03, "catch-up alone: x%.2f (true speed on average, the stalls remain: max lag %s ms)" % (s_cu["ratio"], s_cu["max_lag_ms"]))
    check(s_pr["ratio"] <= 1.02 and (s_pr["max_lag_ms"] or 0) <= 60 and not s_pr["error"], "own process: x%.2f, max lag %s ms, late steps %s" % (s_pr["ratio"], s_pr["max_lag_ms"], s_pr["late_steps"]))
    print("RESULT", "FAIL" if fail else "PASS"); sys.exit(1 if fail else 0)


if __name__ == "__main__": main()
