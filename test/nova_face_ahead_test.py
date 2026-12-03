#!/usr/bin/env python3
"""test/nova_face_ahead_test.py - tools/pod/nova_face.py, intro C finish (2026-12-03): FACE_NOSPIN, FACE_PIP_PREP, FACE_PIP_AHEAD.
Offline, in REAL time, stand-in renderer and a stand-in LiveKit whose voice source behaves like the SDK's (a queue that
plays at real time: what is handed over while something is still queued plays right after it). No GPU, no network, no key.

What it checks:
  1. THE CAUSE: while her voice is queued the render loop spins (process CPU per second of her line), and with FACE_NOSPIN it sleeps.
  2. VOICE DOES NOT DEPEND ON THE PICTURE LOOP: a renderer that holds the interpreter (the worst case, as SoulX inside the
     face server did) - her 6 s line is HEARD in 6 s with no gap inside it; pictures arrive late / are held, the voice is whole.
  3. LIPS: with a healthy loop each picture is sent within a few ms of the moment its own voice plays (and FACE_AHEAD_VIDEO_LAG_MS
     moves it by exactly that much); 25 pictures a second while she talks.
  4. the fast start still works voice-first: the hole after her opener word stays closed, no voice is lost, her first sound
     is not later than on the step-by-step path without a cushion.
  5. a default page (no intro face) on the same server is published step by step, as before.
  6. MERGE (NF_MULTI + NF_FACEFIX): a seat's SoulX-only face server (FACE_SOLO, slot scheduler on) gives an intro C page her
     close-up track and sends her voice first, at true speed.
Run: python3 -I test/nova_face_ahead_test.py"""
import asyncio, importlib.util, os, sys, time, types, threading
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
SR, STEP = 16000, 640


def fake_livekit(rec):
    class Enc:
        def __init__(self, **k): self.max_framerate = k.get("max_framerate", 0); self.max_bitrate = k.get("max_bitrate", 0)
        def CopyFrom(self, o): self.max_framerate, self.max_bitrate = o.max_framerate, o.max_bitrate
    class Opts:
        DESCRIPTOR = types.SimpleNamespace(fields_by_name={})
        def __init__(self, source=None): object.__setattr__(self, "video_encoding", Enc()); self.source = source; self.simulcast = True
        def __setattr__(self, k, v):
            if k == "video_encoding": raise AttributeError("Assignment not allowed to message field")
            object.__setattr__(self, k, v)
    class VSrc:
        def __init__(self, w, h): self.name = None
        def capture_frame(self, f, timestamp_us=None): rec["video"].setdefault(self.name, []).append((time.time(), f[0], timestamp_us))   # f = the picture's bytes; byte 0 = the stand-in's mark
    class ASrc:
        """the SDK's AudioSource as this file uses it: a queue played at real time (livekit 1.3.0 audio_source.py: queue_size_ms)"""
        def __init__(self, sr, ch, queue_size_ms=1000): self.end = 0.0; rec["queue_ms"] = queue_size_ms
        async def capture_frame(self, f):
            now = time.time(); a = np.frombuffer(f.data, np.int16).copy(); start = max(now, self.end); self.end = start + len(a) / SR
            if self.end - now > rec["queue_ms"] / 1000: rec["overflow"] = rec.get("overflow", 0) + 1; await asyncio.sleep(self.end - now - rec["queue_ms"] / 1000)
            rec["audio"].append((start, a, now))
        def clear_queue(self): self.end = 0.0
    class Track:
        @staticmethod
        def create_video_track(name, src): src.name = name; return types.SimpleNamespace(name=name)
        create_audio_track = create_video_track
    class LP:
        async def publish_track(self, tr, o): rec["tracks"][tr.name] = 1; return types.SimpleNamespace(sid="TR_" + tr.name)
        async def unpublish_track(self, sid): rec["tracks"].pop(sid[3:], None)
    class Room:
        local_participant = LP()
        async def connect(self, url, tok): pass
    rtc = types.ModuleType("livekit.rtc")
    rtc.Room, rtc.VideoSource, rtc.AudioSource, rtc.LocalVideoTrack, rtc.LocalAudioTrack = Room, VSrc, ASrc, Track, Track
    rtc.TrackPublishOptions, rtc.VideoEncoding = Opts, Enc
    rtc.TrackSource = types.SimpleNamespace(SOURCE_CAMERA=1, SOURCE_MICROPHONE=2, SOURCE_SCREENSHARE=3)
    rtc.VideoBufferType = types.SimpleNamespace(RGBA=0)
    rtc.VideoFrame = lambda w, h, t, b: b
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


class Mark:
    """SoulX stand-in: 24 pictures per 0.96 s, 0.29 s to draw (pods: p50 289-297 ms). A picture is WHITE where its own 40 ms
    of sound is voiced and BLACK where it is silent, so the test can see which picture belongs to which sound.
    hog=True: it also holds the interpreter in two single calls of about 0.1 s while it draws a voiced piece."""
    def __init__(self, hog=False): self.hog = hog; self.n = 0
    def render(self, audio):
        t0 = time.time(); voiced = len(audio) and float(np.max(np.abs(audio))) > 1e-4
        if self.hog and voiced:
            if not self.n:
                t = time.time(); sum(range(1000000)); self.n = int(1000000 * 0.1 / max(1e-4, time.time() - t))
            for _ in range(2): sum(range(self.n)); time.sleep(0.002)
        time.sleep(max(0.0, 0.29 - (time.time() - t0)))
        return [np.full((512, 512, 3), 255 if float(np.max(np.abs(audio[k * STEP:(k + 1) * STEP]))) > 1e-4 else 0, np.uint8) for k in range(24)]


def heard(rec, t_from):
    """her voice as the child's side would hear it: 40 ms blocks [time, voiced] from what the source queue played"""
    out = []
    for start, a, _ in rec["audio"]:
        for j in range(0, len(a), STEP):
            if start + j / SR >= t_from: out.append((start + j / SR, bool(np.abs(a[j:j + STEP]).max() > 300)))
    return sorted(out)


def line_stats(rec, t_from, track):
    H = heard(rec, t_from); on = [t for t, v in H if v]
    if not on: return {"error": "no voice heard"}
    gaps = []; prev = None
    for t, v in H:
        if v:
            if prev is not None and t - prev > 0.045: gaps.append(round((t - prev - 0.04) * 1000))
            prev = t
    V = [(t, m) for t, m, _ in rec["video"].get(track, []) if t >= t_from]
    white = [t for t, m in V if m > 128]
    # lips: every white picture against the nearest voiced 40 ms block that it belongs to (same order)
    k = min(len(white), len(on)); d = np.array(white[:k]) - np.array(on[:k]) if k else np.array([0.0])
    inline = [t for t, m in V if on[0] <= t <= on[-1] + 0.04]
    return {"voiced_s": round(len(on) * 0.04, 2), "heard_span_s": round(on[-1] - on[0] + 0.04, 2), "ratio": round((on[-1] - on[0] + 0.04) / (len(on) * 0.04), 3),
            "gaps_ms": gaps, "first_voice_t": on[0], "white_pictures": len(white), "pictures_per_s_in_line": round(len(inline) / max(0.04, on[-1] - on[0] + 0.04), 1),
            "lips_ms_median": round(float(np.median(d)) * 1000), "lips_ms_min": round(float(d.min()) * 1000), "lips_ms_max": round(float(d.max()) * 1000)}


async def run(tag, env, hog=False, opener=False, default_page=False, vlag=None, solo=False):
    rec = {"video": {}, "audio": [], "tracks": {}}
    fake_livekit(rec)
    base = {"FACE_OUT": "/tmp/nf_ahead_test", "FACE_START_FULL": "1", "FACE_WAIT_MS": "120", "FACE_PUB_STEADY": "1", "FACE_PIP_TAIL_KEEP": "3", "FACE_RENDERER": "dual", "FACE_TEST_HOOKS": "1",
            "FACE_NOSPIN": "0", "FACE_PIP_PREP": "0", "FACE_PIP_AHEAD": "0", "FACE_PIP_CATCHUP": "0", "FACE_PIP_PROC": "0", "FACE_AHEAD_VIDEO_LAG_MS": "0"}
    base.update({"FACE_SOLO": "0", "FACE_SLOT_N": "0", "FACE_SLOT_K": "0"}); base.update(env); os.environ.update(base)
    spec = importlib.util.spec_from_file_location("nova_face_ah_" + tag, os.path.join(HERE, "..", "tools", "pod", "nova_face.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    D = m.Dual(Mark(hog), types.SimpleNamespace(reset=lambda: None, samples=6400, chunk=10)); D.mode = "pip"
    if solo: D = Mark(hog)                                    # a seat of a multi pod: one SoulX face, no Ditto body
    threading.Thread(target=m.render_loop, args=(D,), daemon=True).start()
    pub = asyncio.ensure_future(m.publisher()); q = lambda **k: types.SimpleNamespace(query=k)
    await asyncio.sleep(1.5)
    if default_page: await m.face_mode(q(m="pip"))
    else: await m.face_mode(q(m="pip", intro="1", fast="1"))
    if vlag is not None: await m.tune(q(vlag=str(vlag)))
    await asyncio.sleep(2.2)
    tone = lambda s: (0.2 * np.sin(np.arange(int(s * SR)) * 0.2)).astype(np.float32)
    def put(a):
        t = time.time()
        with m.lock: m.voice_arrived(t, len(a)); m.pending.append([a, t])
        m.have_speech.set(); m.KICK.set()
    t_put = time.time(); cpu0 = time.process_time()
    if opener:                                                # her opener word, then the rest 0.35 s later (the hole measured on the pods)
        put(tone(0.30)); await asyncio.sleep(0.35)
        for _ in range(15): put(tone(0.2)); await asyncio.sleep(0.04)
        await asyncio.sleep(5.0)
    else:                                                     # a 6 s line arriving 5 x faster than real time, in 0.2 s pieces
        for _ in range(30): put(tone(0.2)); await asyncio.sleep(0.04)
        await asyncio.sleep(6.3)
    cpu = time.process_time() - cpu0; span = time.time() - t_put
    await asyncio.sleep(1.5)
    st = m.stats(); pub.cancel()
    r = line_stats(rec, t_put, "nova-face-video" if default_page else "nova-intro-video")
    r.update({"first_sound_ms": round((r.get("first_voice_t", t_put) - t_put) * 1000), "cpu_per_s": round(cpu / span, 2), "ahead": st["ahead"], "tail_cuts": st["pip_tail_cuts"],
              "late_steps": st["pub_by_face"].get("pip", {}).get("late"), "max_lag_ms": st["pub_by_face"].get("pip", {}).get("max_lag_ms"), "overflow": rec.get("overflow", 0),
              "audio_frames_over_40ms": sum(1 for s_, a, _ in rec["audio"] if s_ >= t_put and len(a) > STEP), "error": st["error"]})
    r.pop("first_voice_t", None); r["tracks_during"] = sorted(rec["tracks"]); r["slot"] = bool(st.get("slot"))
    return r


def main():
    fail = 0
    def check(ok, what):
        nonlocal fail; print("PASS" if ok else "FAIL", what); fail += 0 if ok else 1
    FIX = {"FACE_NOSPIN": "1", "FACE_PIP_PREP": "1", "FACE_PIP_AHEAD": "1"}
    R = {}
    for tag, kw in (("old", dict(env={})), ("nospin", dict(env={"FACE_NOSPIN": "1"})), ("fix", dict(env=FIX)), ("fix_lag80", dict(env=FIX, vlag=80)),
                    ("old_hog", dict(env={}, hog=True)), ("catchup_hog", dict(env={"FACE_PIP_CATCHUP": "1"}, hog=True)), ("fix_hog", dict(env=FIX, hog=True)),
                    ("old_opener", dict(env={}, opener=True)), ("fix_opener", dict(env=FIX, opener=True)), ("fix_default_page", dict(env=FIX, default_page=True)),
                    ("fix_seat", dict(env=dict(FIX, FACE_SOLO="1", FACE_SLOT_N="3", FACE_SLOT_K="1", FACE_RENDERER="flashhead", FACE_PIP_TAIL_IDLE_MS="400", FACE_PIP_RESERVE_MS="700"), solo=True))):
        R[tag] = asyncio.run(run(tag, **kw)); print(tag, R[tag], flush=True)
    o, n, f, fl, oh, ch, fh, oo, fo, fd = (R[k] for k in ("old", "nospin", "fix", "fix_lag80", "old_hog", "catchup_hog", "fix_hog", "old_opener", "fix_opener", "fix_default_page"))
    check(o["cpu_per_s"] >= 0.3 and n["cpu_per_s"] <= 0.2 and n["cpu_per_s"] <= o["cpu_per_s"] / 3, "1. the render loop spins while her voice is queued: %.2f CPU-s per second of her line; with FACE_NOSPIN %.2f" % (o["cpu_per_s"], n["cpu_per_s"]))
    check(abs(n["voiced_s"] - o["voiced_s"]) <= 0.04 and not n["error"], "1. FACE_NOSPIN alone changes nothing that is sent (%.2f s of voice both ways)" % n["voiced_s"])
    check(oh["ratio"] >= 1.04, "2. before, a busy interpreter slows her voice: a %.2f s line heard in %.2f s (x%.2f)" % (oh["voiced_s"], oh["heard_span_s"], oh["ratio"]))
    check(fh["ratio"] <= 1.005 and not fh["gaps_ms"] and abs(fh["voiced_s"] - 6.0) <= 0.04, "2. voice-first, same busy interpreter: x%.3f, gaps inside her line %s, %.2f s of voice (pictures late %s, held %s, worst %s ms)"
          % (fh["ratio"], fh["gaps_ms"], fh["voiced_s"], fh["ahead"]["ahead_pic_late"], fh["ahead"]["ahead_pic_dropped"], fh["ahead"]["ahead_pic_max_late_ms"]))
    check(fh["ahead"]["ahead_prefetched"] >= 4 and fh["audio_frames_over_40ms"] >= 5 and not fh["overflow"], "2. her words are handed over a piece at a time, the next piece before it is due (%d pieces, %d ahead of time)" % (fh["ahead"]["ahead_pieces"], fh["ahead"]["ahead_prefetched"]))
    check(f["ratio"] <= 1.005 and not f["gaps_ms"], "3. healthy loop: x%.3f, no gap" % f["ratio"])
    check(abs(f["lips_ms_median"]) <= 10 and f["lips_ms_min"] >= -15 and f["lips_ms_max"] <= 40, "3. each picture goes out when its own voice plays: median %+d ms (%+d .. %+d)" % (f["lips_ms_median"], f["lips_ms_min"], f["lips_ms_max"]))
    check(70 <= fl["lips_ms_median"] <= 90, "3. FACE_AHEAD_VIDEO_LAG_MS / POST /tune?vlag=80 moves the pictures by that much: median %+d ms" % fl["lips_ms_median"])
    check(24.0 <= f["pictures_per_s_in_line"] <= 25.6 and f["ahead"]["ahead_pic_dropped"] == 0, "3. 25 pictures a second while she talks (%.1f), none held" % f["pictures_per_s_in_line"])
    check(f["first_sound_ms"] <= o["first_sound_ms"] + 60, "4. her first sound is not later than before: %d ms (step by step, no cushion: %d ms)" % (f["first_sound_ms"], o["first_sound_ms"]))
    wo = max(oo["gaps_ms"] or [0]); wf = max(fo["gaps_ms"] or [0])
    check(wf <= 320 and fo["tail_cuts"] >= 1 and abs(fo["voiced_s"] - oo["voiced_s"]) <= 0.04, "4. the opener hole stays closed voice-first: longest silence inside her line %d ms (step by step %d ms), tail cuts %d, voice %.2f s vs %.2f s"
          % (wf, wo, fo["tail_cuts"], fo["voiced_s"], oo["voiced_s"]))
    check(fd["ahead"]["ahead_steps"] == 0 and fd["audio_frames_over_40ms"] == 0 and abs(fd["voiced_s"] - 6.0) <= 0.04, "5. a default page on the same server: step by step as before (voice-first steps %d)" % fd["ahead"]["ahead_steps"])
    fs = R["fix_seat"]
    check("nova-intro-video" in fs["tracks_during"] and fs["slot"] and fs["white_pictures"] >= 145, "6. a multi seat (SoulX only, slot scheduler on) gives the intro C page her close-up track: %s, %d talking pictures on it" % (fs["tracks_during"], fs["white_pictures"]))
    check(fs["ratio"] <= 1.005 and not fs["gaps_ms"] and abs(fs["lips_ms_median"]) <= 10 and fs["ahead"]["ahead_steps"] > 100, "6. the seat sends her voice first: x%.3f, gaps %s, pictures %+d ms from their voice" % (fs["ratio"], fs["gaps_ms"], fs["lips_ms_median"]))
    check(not any(R[k]["error"] for k in R), "no face server error")
    print("RESULT", "FAIL" if fail else "PASS"); sys.exit(1 if fail else 0)


if __name__ == "__main__": main()
