#!/usr/bin/env python3
"""tools/pod/nova_face.py — Nova's live SoulX face as the LiveKit participant `nova-face` (b0.27 FREEZE4).

What it is: an ENGINE for pod/rt_lk.py (same two calls the brain makes on LiveTalking today:
  POST /humanaudio  multipart "file" = wav 16 kHz mono — her voice, one line at a time (rt_lk feed_engine)
  GET  /set_avatar  no-op 200 (the brain calls it for gestures; a face has none)
) that renders her face with SoulX-FlashHead Lite and publishes, from ONE participant `nova-face`:
  · a video track  = her talking face (512x512, 25 fps)      → shared/face-panel.js shows it in the side panel
  · an audio track = the same voice samples the face was rendered from → shared/nova-bridge.js plays it
Face and voice leave in the same 40 ms step (frame k of a chunk + samples k*640..(k+1)*640), so they start in sync.

The renderer is Maya's, imported UNCHANGED from the image (ghcr.io/dsbeauty01-web/maya-lt:soulx-wide-v2,
/opt/maya-ops/lt/flashhead_renderer.py: render(15360 samples f32 @16 kHz) -> 24 BGR frames). No Maya file is copied
or edited. FACE_RENDERER=fake swaps in a CPU stand-in (the reference image + a mouth that opens with the audio) so
this file can be tested without a GPU — a fake run proves the plumbing only, never the lips.

Silence is rendered too (the model's own idle), so the face never freezes while she is quiet.
Latency: one chunk is 0.96 s. When speech arrives, a queued silence chunk that has not started is thrown away,
so her first word starts on the next chunk boundary (the measured arrival→publish delay is in GET /).

Env:  FACE_PORT 8010 · LIVEKIT_URL/LIVEKIT_API_KEY/LIVEKIT_API_SECRET · LK_ROOM (nova-freeze4) · FACE_IDENTITY (nova-face)
      FACE_IMG (tools/pod/assets/nova_face_ref.png) · FACE_RENDERER flashhead|fake · FACE_RENDERER_DIR (/opt/maya-ops/lt)
      FACE_OUT dir for stats/frames/recording (/root/out/face) · FACE_RECORD 1 = keep an mp4 of exactly what was published
      FACE_TEST_HOOKS 1 = POST /pause?s=N stops the video for N s (proof of the page's red banner; never on a tester pod)

NOVA-FINAL (2026-11-12, Refael's approved spec "the new skill and full switch to Ditto"): FACE_RENDERER=dual runs BOTH
faces in this one process, ONE AT A TIME (the other one renders nothing, so it never steals CPU/GPU from the live one):
  · mode "wide" = Ditto (tools/pod/ditto_take8/ditto_server.py on DITTO_URL) on her talk body in her room
    (tools/pod/assets/nova_talk_wide.mp4, Ditto Gold body gate PASS) -> video track `nova-wide-video`
    -- INTRO / ENDING ("before the music/game starts she talks WIDE")
  · mode "pip"  = SoulX-FlashHead (as before) -> video track `nova-face-video` -- the small in-game face (PiP, top-left)
  The voice track `nova-face-voice` carries whichever face is talking. GET /face_mode?m=wide|pip switches (pod/rt_lk.py
  calls it when the page's speak-gate changes: gate off = wide, gate on = pip). Default for FACE_RENDERER=flashhead|fake:
  unchanged (one face, mode "pip" only).
  Ditto returns every frame DITTO_PRIME frames behind the audio fed (a constant delay line, ditto-for-nova skill), so the
  voice published with a Ditto chunk is delayed by the same amount here: picture and sound leave together.
  Real time (Nova live 2026-11-11: 1.1-1.2 s per 1 s, FAIL): the render thread stays one chunk ahead of the publisher
  (pipelined, it never waits for a publish), the idle face is not rendered at all, and the wide frames are published at
  WIDE_W x WIDE_H (720x1280 default; the 1080 frames are what FACE_RECORD keeps for the gate).
"""
import asyncio, io, json, os, subprocess, sys, threading, time, wave, collections

import numpy as np
from aiohttp import web

E = os.environ.get
PORT = int(E("FACE_PORT", "8010"))
ROOM = E("LK_ROOM", "nova-freeze4")
IDENT = E("FACE_IDENTITY", "nova-face")
HERE = os.path.dirname(os.path.abspath(__file__))
FACE_IMG = E("FACE_IMG", os.path.join(HERE, "assets", "nova_face_ref.png"))
OUT = E("FACE_OUT", "/root/out/face")
FPS, SR, CHUNK = 25, 16000, 24                      # flashhead_renderer.py: 24 frames @25 fps = 0.96 s
SAMPLES = CHUNK * SR // FPS                         # 15360
STEP = SR // FPS                                    # 640 samples per frame (40 ms)
os.makedirs(OUT, exist_ok=True)


def log(*a):
    print(time.strftime("%H:%M:%S"), "[FACE]", *a, flush=True)


# ───────────────────────── renderers ─────────────────────────
class FakeRenderer:
    """CPU stand-in: the reference picture with a dark mouth whose height follows the audio level."""
    def __init__(self):
        import cv2
        self.cv2 = cv2
        im = cv2.imread(FACE_IMG)
        if im is None: raise RuntimeError("fake renderer: FACE_IMG missing: " + FACE_IMG)
        self.base = cv2.resize(im, (512, 512))

    def render(self, audio):
        out = []
        for k in range(CHUNK):
            a = audio[k * STEP:(k + 1) * STEP]
            lvl = float(np.sqrt(np.mean(a * a))) if len(a) else 0.0
            f = self.base.copy()
            h = int(min(40, lvl * 400))
            if h > 1: self.cv2.ellipse(f, (256, 372), (34, h), 0, 0, 360, (40, 20, 60), -1)
            out.append(f)
        return out


# NOVA-LIVE2 GOLD FIX (2026-11-26, Zara-chat review of the e59f299 Gold BLOCK): DITTO_GATE=1 - the copy of her voice that
# DRIVES the lips is gated (tools/pod/ditto_take8/drive_gate.py: noise gate under 20 % of the line's speech level + low tail
# trimmed before each quiet gap), so ElevenLabs' breath / hum after a word reads as silence and the server's paste gate
# (DITTO_PASTE_GATE, 80 ms off + 120 ms cross-fade) shows her own closed mouth. Zara runs DITTO_GATE=1 (shows/cohost-zara-
# sell-en.json); Nova never did. Streaming: the speech level is carried across chunks of one line (reset after 1 s of
# silence). The voice the child HEARS is not touched (the delay line keeps the original).
DRIVE_GATE = E("DITTO_GATE", "0") == "1"
class _StreamGate:
    def __init__(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ditto_take8"))
        import drive_gate as DG
        self.DG, self.lvl, self.quiet = DG, 0.0, 0
        S.update({"gate_chunks": 0, "gate_frac_sum": 0.0})
    def __call__(self, x):
        r = self.DG.frame_rms(x)
        if not len(r): return x
        if r.max() < 0.003: self.quiet += len(r)
        else: self.quiet = 0
        if self.quiet >= 100: self.lvl = 0.0                    # 1 s quiet = a new line
        cl = self.DG.speech_level(r)
        if cl > 0 and r.max() >= 0.01: self.lvl = max(self.lvl * 0.97, cl) if self.lvl else cl
        if self.lvl <= 0: return x
        st = {}
        y = self.DG.gate(x, 16000, st, lvl=self.lvl, trim_end=False)
        S["gate_chunks"] += 1; S["gate_frac_sum"] += st.get("gated_frac", 0)
        return y


class DittoRenderer:
    """client of ditto_server.py: render(audio of self.samples) -> (frames BGR at the body's size, the voice delayed by prime)"""
    def __init__(self):
        import urllib.request
        self.U = urllib.request; self.url = E("DITTO_URL", "http://127.0.0.1:8031")
        t_end = time.time() + float(E("DITTO_WAIT_SEC", "900")); h = {}
        while time.time() < t_end:
            try:
                h = json.loads(self.U.urlopen(self.url + "/health", timeout=5).read())
                if h.get("ready"): break
                if h.get("error"): raise RuntimeError("ditto_server: " + str(h["error"])[:300])
            except RuntimeError: raise
            except Exception: pass
            time.sleep(2)
        if not h.get("ready"): raise RuntimeError("ditto_server not ready on " + self.url)
        self.chunk, self.samples, self.prime = int(h["chunk_frames"]), int(h["chunk_samples"]), int(h["prime"])
        self.delay = np.zeros(self.prime * STEP, np.float32)
        self.info = h.get("info", {}); log("ditto ready:", json.dumps({k: h.get(k) for k in ("chunk_frames", "prime")}), self.info.get("src"))
        self.gate = _StreamGate() if DRIVE_GATE else None
        if self.gate: log("drive gate ON (DITTO_GATE=1): the lips are driven by a gated copy of her voice")

    def reset(self):
        self.delay = np.zeros(self.prime * STEP, np.float32)

    def burst_ok(self):
        """NOVA-LIVE2 BURST (Zara _sync_skip_ok): the head of the delay line is idle silence AND voice is already behind it."""
        d = self.delay
        if not len(d) or np.max(np.abs(d[:STEP])) >= SILENT: return False
        return bool(np.max(np.abs(d)) >= SILENT)

    def burst_behind(self):
        """after a render: voice is still in the delay line (a line is on its way) - the idle head pairs just returned may go."""
        return bool(len(self.delay) and np.max(np.abs(self.delay)) >= SILENT)

    def render(self, audio):
        drive = self.gate(audio) if self.gate is not None else audio
        r = self.U.Request(self.url + "/render", data=np.ascontiguousarray(drive, np.float32).tobytes(), method="POST")
        m = json.loads(self.U.urlopen(r, timeout=30).read())
        if "path" not in m: raise RuntimeError("ditto render: " + str(m)[:200])
        frames = list(np.load(m["path"]))
        line = np.concatenate([self.delay, audio]); self.delay = line[len(audio):]
        return frames, line[:len(audio)]


# INTRO C (2026-12-03 job 1) · HER VOICE WAS PLAYED 22-43 % TOO SLOWLY ON THE SOULX FACE. Measured in the browser against
# what this server published (work/c-1203/stretch.py): a line that is 10.6 s long as published took 13.3-13.8 s to play on
# the SoulX face (pods 3hz6rxz24xvttj B and C: x1.22-1.28; pod ben1sbfdorv0ov: x1.34-1.43, the picture fell from 25 to 14-19
# a second while she talked) and 10.9 s on the Ditto body (x1.02). The pauses in her sentence grew and small holes appeared.
# The publisher below sends picture and voice together, one 40 ms step at a time, on this process's one Python thread of
# control at a time; the SoulX renderer ran INSIDE this process and held it for up to 152 ms at a time while it drew a
# TALKING piece (pub_by_face pip: 528 of 5175 steps late), and FACE_PUB_STEADY then moved the clock instead of catching up:
# every late step was lost time for her voice. Ditto never had this: it draws in its own process (ditto_server.py).
# FACE_PIP_PROC=1 (default 0 = unchanged): SoulX draws in its OWN process too. Maya's renderer file is imported there
# unchanged, exactly as before; the pictures come back through shared memory. One renderer, the same GPU memory.
class ProcRenderer:
    def __init__(self, kind):
        import multiprocessing as mp
        from multiprocessing import shared_memory
        self.shm = shared_memory.SharedMemory(create=True, size=CHUNK * 512 * 512 * 3)
        ctx = mp.get_context("spawn"); self.conn, child = ctx.Pipe()
        self.p = ctx.Process(target=_pip_proc_main, args=(child, self.shm.name, kind, FACE_IMG, E("FACE_RENDERER_DIR", "/opt/maya-ops/lt")), daemon=True)
        self.p.start(); child.close()
        if not self.conn.poll(float(E("FACE_PIP_PROC_WAIT_SEC", "900"))): raise RuntimeError("SoulX process: not ready in time")
        try: m = self.conn.recv()
        except EOFError: raise RuntimeError("SoulX process: died while loading")
        if m[0] != "ready": raise RuntimeError("SoulX process: " + str(m[1]))
        log("SoulX renderer runs in its own process, pid", self.p.pid, "kind", kind)
        import atexit; atexit.register(self.close)

    def close(self):
        try:
            if self.p.is_alive(): self.p.terminate()
            self.shm.close(); self.shm.unlink()
        except Exception: pass

    def render(self, audio):
        self.conn.send_bytes(np.ascontiguousarray(audio, np.float32).tobytes())
        while not self.conn.poll(1.0):                               # waiting here holds nothing: the publisher runs freely
            if not self.p.is_alive(): raise RuntimeError("SoulX process died")
        m = self.conn.recv()
        if m[0] != "ok": raise RuntimeError("SoulX process: " + str(m[1]))
        a = np.ndarray(m[1], np.uint8, buffer=self.shm.buf).copy()
        return [a[i] for i in range(a.shape[0])]


def _pip_proc_main(conn, shm_name, kind, face_img, rdir):
    """the child: load the renderer (Maya's file, unchanged), then draw one piece per request"""
    try:
        from multiprocessing import shared_memory
        shm = shared_memory.SharedMemory(name=shm_name)
        if kind == "fake": R = FakeRenderer()
        elif kind == "gilhog": R = _GilHog()
        else:
            os.environ.setdefault("SHIM_FACE", face_img); sys.path.insert(0, rdir)
            from flashhead_renderer import Renderer
            R = Renderer()
        conn.send(("ready", None))
    except Exception as e:
        conn.send(("error", repr(e)[:300])); return
    while True:
        try: b = conn.recv_bytes()
        except EOFError: return                                      # the face server is gone
        try:
            a = np.ascontiguousarray(np.asarray(R.render(np.frombuffer(b, np.float32).copy()), np.uint8))
            np.ndarray(a.shape, np.uint8, buffer=shm.buf)[:] = a; conn.send(("ok", a.shape))
        except Exception as e: conn.send(("error", repr(e)[:300]))


class _GilHog:
    """test stand-in only (test/nova_face_intro_test.py): a renderer that holds the interpreter in two long single calls
    (about 0.1 s each, nothing else in this process can run meanwhile) while it "draws" a piece that has sound in it"""
    def render(self, audio):
        if len(audio) and float(np.max(np.abs(audio))) > 1e-4:
            if not getattr(self, "n", 0):
                t = time.time(); sum(range(1000000)); self.n = int(1000000 * 0.1 / max(1e-4, time.time() - t))   # one call of about 0.1 s
            t0 = time.time()
            for _ in range(2):
                sum(range(self.n)); time.sleep(0.002)                 # ONE C call: the interpreter is not released inside it
            time.sleep(max(0.0, 0.29 - (time.time() - t0)))
        else: time.sleep(0.29)
        return [np.zeros((512, 512, 3), np.uint8)] * CHUNK


class Dual:
    """the two faces, one active. mode 'wide' = Ditto, 'pip' = SoulX."""
    def __init__(self, soulx, ditto):
        self.r = {"pip": soulx, "wide": ditto}; self.mode = E("FACE_START_MODE", "wide")


def make_renderer():
    kind = E("FACE_RENDERER", "flashhead")
    if kind == "fake":
        return FakeRenderer()
    if kind == "dual":
        d = DittoRenderer()                                       # first: Ditto must be up before SoulX takes the GPU memory
        os.environ.setdefault("SHIM_FACE", FACE_IMG)
        sys.path.insert(0, E("FACE_RENDERER_DIR", "/opt/maya-ops/lt"))
        if E("FACE_PIP_PROC", "0") == "1": s_ = ProcRenderer(E("FACE_PIP_RENDERER", "flashhead"))   # INTRO C: SoulX in its own process
        elif E("FACE_PIP_RENDERER", "flashhead") == "fake": s_ = FakeRenderer()
        else:
            from flashhead_renderer import Renderer
            s_ = Renderer()
        return Dual(s_, d)
    os.environ.setdefault("SHIM_FACE", FACE_IMG)                  # flashhead_renderer reads SHIM_FACE
    if E("FACE_PIP_PROC", "0") == "1":                            # MERGE 2026-12-03: NF_MULTI + NF_FACEFIX - a seat's SoulX also draws in its own
        return ProcRenderer(E("FACE_PIP_RENDERER", "flashhead"))  # process (one renderer per seat, as before: the GPU memory is the same)
    sys.path.insert(0, E("FACE_RENDERER_DIR", "/opt/maya-ops/lt"))
    from flashhead_renderer import Renderer                       # Maya's file, unchanged
    return Renderer()


# ───────────────────────── state ─────────────────────────
S = {"ready": False, "room": False, "chunks": 0, "speech_chunks": 0, "underruns": 0, "frames": 0,
     "render_ms": collections.deque(maxlen=400), "arrive_to_publish_ms": [], "sharp": [], "lines": 0,
     "error": "", "t_start": time.time(), "paused_until": 0.0,
     "mode": "pip", "mode_switches": [], "wide_ms": collections.deque(maxlen=2000), "wide_late": 0, "wide_frames": 0}
WIDE_W, WIDE_H = int(E("WIDE_W", "720")), int(E("WIDE_H", "1280"))
DUAL = None                          # the Dual object when FACE_RENDERER=dual
lock = threading.Lock()
pending = collections.deque()        # [samples f32, t_arrival] — her voice waiting to be rendered
ready = collections.deque()          # rendered chunks waiting to be published
have_speech = threading.Event()


# NOVA-AUDIT 2026-11-22 · VOICE HOLES. Her live voice reaches us in 0.2 s pieces as it is spoken (pod/rt_lk.py FLUSH), the
# renderer takes 0.4 s (Ditto) / 0.96 s (SoulX) at a time, and a take that found only part of a chunk was padded with zeros —
# 8-9 holes of 0.16-0.2 s in every 8 s sentence (docs/NOVA-FINAL.md "OPEN — her live voice has small holes").
# FACE_VOICE_PREBUF_MS (default 0 = off, unchanged): at the START of a line, wait until one chunk + this much voice is queued
# (or the line has stopped arriving for FACE_VOICE_PREBUF_IDLE_MS, i.e. it is shorter than that), then speak from that cushion.
# Pieces keep arriving at speaking speed, so the cushion stays and a take mid-line finds a full chunk; only the END of a line is
# padded. Cost: her first word starts that much later. S["voice_holes"] counts what is left: a padded take followed by more of
# the same line within FACE_VOICE_HOLE_MS (= a hole the child hears).
PREBUF_MS = float(E("FACE_VOICE_PREBUF_MS", "0"))
PREBUF_IDLE_MS = float(E("FACE_VOICE_PREBUF_IDLE_MS", "300"))
HOLE_MS = float(E("FACE_VOICE_HOLE_MS", "600"))
# NOVA-LIVE2 SPEED (2026-11-25, Refael "DO IT": "make Nova's face as fast as Zara's co-host"). Ported from maya-lt
# lane/cohost-live lk_cohost/ditto_avatar.py (Zara measured 1.38 s median, Ditto Gold PASS). All default OFF = unchanged.
#  FACE_START_FULL=1 + FACE_START_IDLE_MS (Zara LK_FACE_START_FULL=1, LK_FACE_START_MS=120): a new line starts as soon as ONE
#    full chunk of her voice is queued (no extra cushion), or when the line stopped arriving for START_IDLE_MS (a short line).
#    Replaces FACE_VOICE_PREBUF_MS (pod dbqdq: arrive->publish p50 1287 ms with the 200 ms cushion).
#  FACE_WAIT_MS (Zara LK_FACE_WAIT_MS=120): inside a line, a take that finds less than a chunk waits up to this long for more
#    voice before it pads (a padded take mid-line = a hole the child hears; dbqdq: 12 mid-line holes).
#  FACE_LEAD_FRAMES (Zara LK_FACE_LEAD_FRAMES=8): the next chunk is built only this many frames before the publisher needs
#    it, not a whole chunk ahead - voice that arrives in that window still makes the next chunk. Render p50 128 ms << 8 x 40.
START_FULL = E("FACE_START_FULL", "0") == "1"
START_IDLE_MS = float(E("FACE_START_IDLE_MS", "120"))
WAIT_MS = float(E("FACE_WAIT_MS", "0"))
LEAD_FRAMES = int(E("FACE_LEAD_FRAMES", "0"))
PUB = {"due": 0.0}                    # wall time the publisher will need its next chunk (set when it takes one)
# NOVA-LIVE2 BURST (Zara review 2026-11-26; maya-lt lane/cohost-live lk_cohost/ditto_avatar.py _burst_on/_sync_skip_ok, Zara
# LK_SYNC_SKIP=1 LK_SYNC_BURST=1 LK_SYNC_BURST_KEEP=2 LK_SYNC_SKIP_MAX=4). Default OFF = unchanged.
# Every Ditto frame leaves PRIME frames after its audio went in, so her voice waits PRIME x 40 ms (1.04 s) to stay in sync.
# When a line starts, the delay line in front of it holds IDLE silence (she was quiet). Those idle (frame, silence) pairs need
# not be PLAYED at 25 fps: the renderer runs back to back (no LEAD wait, up to BURST_MAX chunks ahead) and the head pairs that
# are pure idle silence are dropped, keeping BURST_KEEP per chunk so the body never visibly jumps. Pairs are dropped
# together, so the lip offset stays exactly 0. The moment the head of the line is voiced, bursting stops.
BURST = E("FACE_BURST", "0") == "1"
BURST_KEEP = int(E("FACE_BURST_KEEP", "2"))
BURST_MAX = int(E("FACE_BURST_MAX", "4"))
SILENT = 1e-5
BURST_IDLE_F = int(E("FACE_BURST_IDLE_FRAMES", "15"))   # 0.6 s of silence on the output = between lines [CLI-FILL]
VS = {"mid": False, "last_in": 0.0, "pad_at": None}
# NOVA-MULTI (2026-12-03, docs/NOVA-MULTI-2026-12-03.md): several children on ONE GPU = one face process per child
# (docs/NOVA-CAPACITY-2026-12-03.md: 3 separate SoulX processes whose pieces are spread over the 0.96 s piece PASS, p95 339 ms;
# 3 threads on one renderer do not, p95 870 ms). All default OFF = this file as it was.
#  FACE_SLOT_N=<N> FACE_SLOT_K=<0..N-1>: THE SCHEDULER. Every process reads the same wall clock; child K's piece starts
#    K/N of a piece after the shared 0.96 s grid, so no two children ask the GPU for a piece in the same instant.
#    [CLI-FILL] K/N = the even spread the capacity test measured; no spec gives a schedule.
#    How: the publisher takes a piece only on its own slot (the render thread starts the next piece the moment one is
#    taken, so "takes on the slot" = "draws on the slot"). Every IDLE piece (silence) is made to END on the slot: its
#    pictures are sent until the slot comes and the rest are dropped (pod 3qcvqrqfacjz72: the publish loop runs late on
#    about a third of the pictures while the same process draws, and without this her clock slid off the slot piece by
#    piece), and when the slot is less than SLOT_MIN_S away (right after her words, or after introfast left an idle piece
#    early) the piece runs on to the slot after it, holding its last idle picture for the gap (at most SLOT_MIN_S).
#    A piece of her WORDS is never cut and never held. [CLI-FILL] SLOT_MIN_S 0.52 s = 13 pictures: longer than one draw
#    alone (p95 0.40 s on that pod), so the next piece is ready when this one ends.
#  FACE_SOLO=1: a SoulX-only pod (no Ditto server, FACE_RENDERER=flashhead). GET /face_mode keeps the intro bookkeeping
#    (page flags introface / introfast) that only the dual server had; there is no wide body to switch to.
SLOT_N = int(E("FACE_SLOT_N", "0") or 0); SLOT_K = int(E("FACE_SLOT_K", "0") or 0); SOLO = E("FACE_SOLO", "0") == "1"
PIECE_S = CHUNK / FPS
SLOT_MIN_S = float(E("FACE_SLOT_MIN_MS", "520")) / 1000
#  FACE_PIP_TAIL_IDLE_MS (default 0 = off, unchanged): in the intro the take of the next 0.96 s waits for a FULL piece until
#    FACE_PIP_RESERVE_MS (450) before the publisher needs it. The last piece of a line is never full, so it was always
#    drawn that late - fine for one child on a fast machine (draw 0.3 s), too late when several children share the GPU
#    (pod 3qcvqrqfacjz72, 3 faces talking: draw p50 0.50-0.56 s, max 0.83 s -> 22-29 holds of 0.16 s in 7 lines, all
#    "after speech"). On: when no voice has arrived for this long the line is over and its tail is drawn at once.
#    [CLI-FILL] the multi boot sets 400 ms: her voice reaches the face server several times faster than real time
#    (docs/NOVA-INTRO-AB-2026-12-03.md), so 0.4 s without a new piece means the line has ended, not a pause inside it.
TAIL_IDLE_MS = float(E("FACE_PIP_TAIL_IDLE_MS", "0") or 0)
if SLOT_N: S.update({"slot_holds": 0, "slot_hold_frames": 0, "slot_cuts": 0, "slot_cut_frames": 0, "slot_off_ms": collections.deque(maxlen=600), "render_ms_tail": collections.deque(maxlen=600)})
def slot_frames(now=None):
    """(whole pictures, seconds) from now to this child's next slot; 0 pictures = on the slot (within half a picture)"""
    now = time.time() if now is None else now
    d = (SLOT_K * PIECE_S / SLOT_N - now) % PIECE_S
    return int(round(d * FPS)) % CHUNK, d
S.update({"voice_pads": 0, "voice_holes": 0, "voice_prebuf_waits": 0, "voice_lines": [], "voice_hole_log": [], "voice_holes_midline": 0})


# NOVA-LEAD PLAYBACK TRUTH (2026-11-26, docs/NOVA-LEAD-2026-11-26.md 2e; skill nova-lead-orchestra section 4): "she is speaking"
# = playback, not generation. The publisher marks every frame it puts on air as voiced or silent; a line has PLAYED OUT when
# the last voiced frame is PO_SIL frames (0.48 s) behind, no voice is queued, and the last voice TAKE is older than the
# lip delay line (voice still inside Ditto's delay line is not on air yet). GET /played_out -> {seq, ms, voiced, pending}:
# seq counts played-out lines, ms = wall time (ms) of the last voiced frame. Read-only bookkeeping: publishes nothing new.
PO = {"seq": 0, "ms": 0, "voiced": False, "sil": 99, "last_ms": 0, "take_t": 0.0}
PO_SIL = int(E("FACE_PO_SIL_FRAMES", "12"))            # [CLI-FILL] 12 frames: longer than a pause inside her sentence
PO_LOG = E("FACE_PO_LOG", "0") == "1"                  # the log line only under NF_LEAD: flag off = the log as it was
PO_LINE_S = float(E("FACE_PO_DELAY_S", "1.3"))         # >= DITTO_PRIME x 40 ms (26 -> 1.04 s) + a chunk of slack
def po_frame(voiced):
    if voiced:
        PO["sil"] = 0; PO["voiced"] = True; PO["last_ms"] = int(time.time() * 1000)
    else:
        PO["sil"] += 1
        if PO["voiced"] and PO["sil"] >= PO_SIL and not pending and not VS["mid"] and time.time() - PO["take_t"] > PO_LINE_S:
            PO["voiced"] = False; PO["seq"] += 1; PO["ms"] = PO["last_ms"]
            if PO_LOG: print("[T]", int(time.time() * 1000), "face.played_out", PO["seq"], PO["ms"], flush=True)


def voice_arrived(t, n=0):
    """called by /humanaudio under the lock: counts a hole when a padded take is followed by more of her line, and how fast
    her voice ARRIVES per line (S["voice_lines"]: [audio s, arrival span s, pieces] — audio s > span s = faster than real time)."""
    if VS["pad_at"] is not None and t - VS["pad_at"] < HOLE_MS / 1000:
        S["voice_holes"] += 1
        # NOVA-GO3 (read-only): WHERE the hole was. new_line = this voice started >1 s after the last piece arrived, i.e. a
        # NEW line that followed the previous one closely (a pause between two lines, not a gap inside her sentence).
        new_line = t - VS["last_in"] > 1.0; ln0 = VS.get("line")
        S["voice_hole_log"].append({"t": round(t - S["t_start"], 2), "after_pad_ms": round((t - VS["pad_at"]) * 1000),
                                    "since_last_in_ms": round((t - VS["last_in"]) * 1000), "new_line": new_line,
                                    "line_audio_s": round(ln0[1] / SR, 2) if ln0 else None, "underruns": S["underruns"]})
        if not new_line: S["voice_holes_midline"] += 1
        log("VOICE HOLE", S["voice_hole_log"][-1])
    ln = VS.get("line")
    if ln is None or t - VS["last_in"] > 1.0:
        if ln and ln[2] > 1: S["voice_lines"].append([round(ln[1] / SR, 2), round(VS["last_in"] - ln[0], 2), ln[2]]); del S["voice_lines"][:-12]
        VS["line"] = ln = [t, 0, 0]
    ln[1] += n; ln[2] += 1
    VS["pad_at"] = None; VS["last_in"] = t


def pending_take(n, now=None):
    """Take up to n samples of queued voice. Returns (audio, t_first_arrival or None)."""
    got, t0, need = [], None, n
    now = time.time() if now is None else now
    with lock:
        if START_FULL and pending and not VS["mid"]:
            have = sum(len(a) for a, _ in pending)
            if have < n and (now - VS["last_in"]) * 1000 < START_IDLE_MS:
                S["voice_prebuf_waits"] += 1
                return None, None                     # NOVA-LIVE2: one full chunk first (Zara START_FULL), never a padded first word
        elif PREBUF_MS > 0 and pending and not VS["mid"]:
            have = sum(len(a) for a, _ in pending)
            if have < n + int(PREBUF_MS * SR / 1000) and (now - VS["last_in"]) * 1000 < PREBUF_IDLE_MS:
                S["voice_prebuf_waits"] += 1
                return None, None                     # the line has started arriving: build the cushion first (silence meanwhile)
        while need and pending:
            a, t = pending[0]
            if t0 is None: t0 = t
            if len(a) <= need:
                got.append(a); need -= len(a); pending.popleft()
            else:
                got.append(a[:need]); pending[0] = [a[need:], t]; need = 0
        if not pending: have_speech.clear()
        if got and not need: VS["mid"] = True         # a full take: we are inside her line (until a padded take ends it)
        VS["took"] = n - need                         # INTRO C: how much of this take is real voice (the rest is padding)
        if got and need:                              # a padded take: the end of her line — or a hole if more follows
            S["voice_pads"] += 1; VS["pad_at"] = now; VS["mid"] = False
    if not got: return None, None
    a = np.concatenate(got)
    if len(a) < n: a = np.concatenate([a, np.zeros(n - len(a), np.float32)])
    return a, t0


def render_loop(R):
    import cv2
    global DUAL
    if isinstance(R, Dual):
        DUAL = R; S["mode"] = R.mode
        try:   # one real SoulX frame before the game, so the first moment of the PiP is her face, never a black tile (pod run #2)
            fr = R.r["pip"].render(np.zeros(getattr(R.r["pip"], "samples", SAMPLES), np.float32))
            S["pip_first"] = (fr[0] if isinstance(fr, tuple) else fr)[-1]
        except Exception as e: log("pip warm frame failed:", e)
    while True:
        mode = S["mode"] if DUAL else "pip"
        r = DUAL.r[mode] if DUAL else R
        n_s = getattr(r, "samples", SAMPLES); n_f = getattr(r, "chunk", CHUNK)
        # keep exactly one chunk ahead of the publisher; speech pre-empts a silence chunk that has not started.
        # Ditto is a stream (its body video and its delay line run on): its silence chunks are never thrown away.
        while True:
            with lock:
                n = len(ready)
                if n and mode == "pip" and have_speech.is_set() and not ready[-1]["speech"] and ready[-1]["mode"] == "pip":
                    ready.pop(); n -= 1
            if n == 0 or (DUAL and S["mode"] != mode): break
            if mode == "wide" and (S.get("cut_req") or S.get("cut", 0) > 0): break       # NOVA_BARGE: cut now
            if BURST and mode == "wide" and n < BURST_MAX and S.get("out_sil", 999) >= BURST_IDLE_F and hasattr(r, "burst_ok") and r.burst_ok(): break   # NOVA-LIVE2 BURST
            if NOSPIN: KICK.wait(0.01); KICK.clear()            # INTRO C FINISH: sleep until something changed (see FACE_NOSPIN)
            else: have_speech.wait(0.01)
        if DUAL and S["mode"] != mode: continue
        # only between lines: her previous line has been silent on the OUTPUT for >= BURST_IDLE_F frames (Zara: never skip a
        # frame that belongs to a line - a pause inside her sentence keeps its length)
        if S.get("cut_req") and mode == "wide" and hasattr(r, "delay"):                  # NOVA_BARGE: apply the cut here (render thread)
            S["cut_req"] = False
            with lock:
                for _c in list(ready):
                    if _c["mode"] == "wide": ready.remove(_c)
            S["cut"] = int(getattr(r, "prime", 0)); r.delay = np.zeros_like(r.delay); S["cuts"] = S.get("cuts", 0) + 1
        _cutting = mode == "wide" and S.get("cut", 0) > 0
        _idle_out = S.get("out_sil", 999) >= BURST_IDLE_F
        _bursting = BURST and mode == "wide" and _idle_out and hasattr(r, "burst_ok") and r.burst_ok()
        S["bursting"] = _bursting
        if LEAD_FRAMES and mode == "wide" and not _bursting and not _cutting:   # NOVA-LIVE2: build the next chunk just in time (Zara LEAD_FRAMES)
            while time.time() < PUB["due"] - LEAD_FRAMES / FPS and not (DUAL and S["mode"] != mode):
                time.sleep(0.005)
        _first = START_FULL and not VS["mid"] and bool(pending)
        if (WAIT_MS and VS["mid"]) or _first:         # NOVA-LIVE2: wait a moment for a full chunk instead of rendering
            # silence (a line's start) or padding (mid-line). Start: until the line pauses START_IDLE_MS; mid: WAIT_MS.
            t_w = time.time() + (0.4 if _first else WAIT_MS / 1000)
            if not _first and mode == "wide" and PUB["due"] > 0:
                # NOVA-LIVE2 GOLD FIX: never wait past the moment the publisher needs this chunk (minus a render): waiting longer
                # starved it and it froze a TALKING frame over silence = an open mouth (pod 6478ffe8j3nln5: 14 open frames).
                t_w = min(t_w, PUB["due"] - float(E("FACE_RENDER_RESERVE_MS", "170")) / 1000)
            if not _first and mode == "pip" and S.get("pip_intro") and PUB["due"] > 0:
                # INTRO A/B (2026-12-03): the SoulX face takes 0.96 s of voice at a time. In the game her lines are short; in
                # the intro a sentence is several pieces, and a take made the moment the last piece went on air found only
                # part of the next 0.96 s -> zeros in the middle of her sentence (local run with a stand-in renderer: 3
                # mid-line holes in 3 lines). Here the take waits for a full piece until the publisher is about to need it.
                # [CLI-FILL] 450 ms reserve = SoulX render p95 313 ms (pod aljlctowvj7cxt, 1 stream) + margin.
                t_w = max(t_w, PUB["due"] - float(E("FACE_PIP_RESERVE_MS", "450")) / 1000)
            while time.time() < t_w:
                with lock: have = sum(len(a) for a, _ in pending)
                if have >= n_s: break
                if _first and (time.time() - VS["last_in"]) * 1000 >= START_IDLE_MS: break
                if TAIL_IDLE_MS and not _first and (time.time() - VS["last_in"]) * 1000 >= TAIL_IDLE_MS: break   # NOVA-MULTI: her line has stopped arriving - this is its tail, draw it now
                time.sleep(0.005)
        audio, t_arr = pending_take(n_s)
        speech = audio is not None
        if speech: PO["take_t"] = time.time()
        if speech and not S.get("_rin_prev") and (mode == "wide" or S.get("pip_intro")):     # NOVA-LIVE2 one-clock trace: t5 first voiced chunk to Ditto (INTRO A/B: or to SoulX when it draws the intro)
            print("[T]", int(time.time() * 1000), "face.render_voiced", "arr_ms=%d" % ((time.time() - t_arr) * 1000 if t_arr else -1), flush=True)
        S["_rin_prev"] = speech
        if not speech: audio = np.zeros(n_s, np.float32)
        t = time.time()
        if SLOT_N: S["slot_off_ms"].append(round(((t - SLOT_K * PIECE_S / SLOT_N) % PIECE_S) * 1000))   # NOVA-MULTI: ms after her slot this draw started
        try:
            out = r.render(audio)
        except Exception as e:
            S["error"] = "render: " + repr(e)[:300]; log("RENDER ERROR", e); time.sleep(0.2); continue
        if isinstance(out, tuple): frames, pub_audio = out          # Ditto: the voice that belongs to these frames
        else: frames, pub_audio = out, audio
        if mode == "wide" and isinstance(out, tuple) and len(frames) * STEP == len(pub_audio):   # output-side silence count
            _v = [np.max(np.abs(pub_audio[j * STEP:(j + 1) * STEP])) >= SILENT for j in range(len(frames))]
            _sil_before = S.get("out_sil", 999)
            S["out_sil"] = (len(_v) - 1 - max(j for j, x in enumerate(_v) if x)) if any(_v) else _sil_before + len(_v)
        else: _sil_before = 0
        if BURST and mode == "wide" and _sil_before >= BURST_IDLE_F and isinstance(out, tuple) and len(frames) * STEP == len(pub_audio) and r.burst_behind():
            # NOVA-LIVE2 BURST: drop the head (frame, idle-silence) pairs of this chunk, keep BURST_KEEP; never a voiced pair
            k = 0
            while k < len(frames) and np.max(np.abs(pub_audio[k * STEP:(k + 1) * STEP])) < SILENT: k += 1
            drop = max(0, min(k, len(frames)) - BURST_KEEP)
            if drop:
                frames = frames[drop:]; pub_audio = pub_audio[drop * STEP:]
                S["burst_dropped"] = S.get("burst_dropped", 0) + drop; S["burst_chunks"] = S.get("burst_chunks", 0) + 1
        if _cutting and isinstance(out, tuple) and len(frames) * STEP == len(pub_audio):
            # NOVA_BARGE: these frames carry the lips of the cut voice (their sound is already zero): skip them, keep 1
            k = min(S["cut"], len(frames)); S["cut"] -= k
            drop = max(0, k - 1)
            if drop: frames = frames[drop:]; pub_audio = pub_audio[drop * STEP:]
            S["out_sil"] = 999
            if S["cut"] <= 0: print("[T]", int(time.time() * 1000), "face.cut_done", flush=True)
        ms = (time.time() - t) * 1000
        (S["wide_ms"] if mode == "wide" else S["render_ms"]).append(ms)
        if SLOT_N: S["render_ms_tail"].append(round(ms))
        if mode == "wide" and ms > n_f * 40: S["wide_late"] += 1
        if mode == "pip" and ms > n_f * 40: S["pip_late"] = S.get("pip_late", 0) + 1      # INTRO A/B: the same "late" rule for the SoulX face (read-only counter)
        if speech:
            S["speech_chunks"] += 1
            if mode == "pip":
                g = cv2.cvtColor(frames[min(n_f // 2, len(frames) - 1)], cv2.COLOR_BGR2GRAY)
                S["sharp"].append(float(cv2.Laplacian(g[96:416, 96:416], cv2.CV_64F).var()))   # centre of the face
            if S["speech_chunks"] <= 3 or S["speech_chunks"] % 15 == 0:
                cv2.imwrite(os.path.join(OUT, f"published_{mode}_speech_{S['speech_chunks']:03d}.jpg"), frames[min(n_f // 2, len(frames) - 1)])
        rgba = None
        if WIDE_PREP and mode == "wide":                    # NOVA-GO2: the publisher's per-frame resize+convert, done here
            rgba = [cv2.cvtColor(cv2.resize(f, (WIDE_W, WIDE_H), interpolation=cv2.INTER_AREA) if f.shape[1] != WIDE_W else f,
                                 cv2.COLOR_BGR2RGBA).tobytes() for f in frames]
        # INTRO C (2026-12-03 job 1d): a padded SoulX piece = `vn` pictures of her voice, then silence to the end of the 0.96 s
        vn = -(-VS.get("took", n_s) // STEP) if (speech and mode == "pip" and VS.get("took", n_s) < n_s) else None
        if PIP_PREP and mode == "pip":                      # INTRO C FINISH: the publish loop only sends (cv2 lets go of the interpreter while it converts)
            rgba = [cv2.cvtColor(f, cv2.COLOR_BGR2RGBA).tobytes() for f in frames]
        with lock:
            ready.append({"frames": frames, "audio": pub_audio, "speech": speech, "t_arr": t_arr, "mode": mode, "n": n_f, "rgba": rgba, "vn": vn})
        S["chunks"] += 1


# ───────────────────────── LiveKit publisher ─────────────────────────
_REC_N = [0]
def _recorder(name, w, h, crf):
    _REC_N[0] += 1; vp = os.path.join(OUT, f"{name}_{_REC_N[0]}_video.mp4"); ap = os.path.join(OUT, f"{name}_{_REC_N[0]}_voice.wav")
    v = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "ultrafast", "-crf", str(crf),
                          "-pix_fmt", "yuv420p", vp], stdin=subprocess.PIPE)
    a = wave.open(ap, "wb"); a.setnchannels(1); a.setsampwidth(2); a.setframerate(SR)
    if REC_THREAD: return _RecWriter(v, a), a, vp, ap
    return v, a, vp, ap


# NOVA-AUDIT 2026-11-22 · FACE_REC_THREAD (default 0 = off, unchanged). With FACE_RECORD=1 (every proof pod) the publisher
# wrote each 1080x1920 frame (6.2 MB) into the recording's ffmpeg pipe INSIDE the 25 fps publish loop; when that encoder is
# slower than the loop the pipe blocks and the live picture/voice to the child stalls and then bursts. On: a writer thread
# with a bounded queue takes the frames; a full queue drops the RECORDING's frame (S["rec_dropped"]), never the live one.
REC_THREAD = E("FACE_REC_THREAD", "0") == "1"
# FACE_PUB_STEADY (default 0 = off, unchanged): the publisher used to catch up after a late chunk by sending up to 0.5 s of
# frames with no wait — a burst the browser shows as a stall then a jump, and a burst that pulls the next voice chunk early
# (a padded take = a voice hole). On: more than FACE_PUB_STEADY_MS (80 = 2 frames) behind -> re-anchor the clock instead.
# NOVA-GO2 FACE_WIDE_PREP (default 0 = off, unchanged). Pod run jtp2b3rclx5hv6: pub_late_frames 1101 of ~4400, 273
# re-anchors — the 25 fps publish loop (asyncio) itself resized + colour-converted every 1080x1920 wide frame. On: the render
# thread hands over ready 720x1280 RGBA bytes, the loop only sends them.
WIDE_PREP = E("FACE_WIDE_PREP", "0") == "1"
WIDE_TS = E("FACE_WIDE_TS", "0") == "1"           # NOVA-AUDIT (default off): stamp wide frames on the publish clock
PUB_STEADY = E("FACE_PUB_STEADY", "0") == "1"; PUB_STEADY_S = float(E("FACE_PUB_STEADY_MS", "80")) / 1000
S.update({"pub_late_frames": 0, "pub_max_lag_ms": 0, "pub_reanchors": 0})
S["rec_dropped"] = 0
class _RecWriter:
    """looks like the Popen the old code used: .stdin.write / .stdin.close / .wait — the voice wav is written with the frame."""
    def __init__(self, proc, wav):
        import queue
        self.p, self.w, self.q = proc, wav, queue.Queue(maxsize=int(E("FACE_REC_QUEUE", "50")))
        self.stdin = self; self.th = threading.Thread(target=self._run, daemon=True); self.th.start()
    def _run(self):
        while True:
            item = self.q.get()
            if item is None: break
            try: self.p.stdin.write(item[0]); self.w.writeframes(item[1])
            except Exception: pass
    def put(self, fb, ab):
        try: self.q.put_nowait((fb, ab))
        except Exception: S["rec_dropped"] += 1
    def write(self, b): pass                           # (the old direct path; unused when threaded)
    def close(self):
        self.q.put(None); self.th.join(60)
        try: self.p.stdin.close()
        except Exception: pass
    def wait(self, t=None): return self.p.wait(t)


# INTRO C (2026-12-03 job 1a) · WHY SHE APPEARED 5.5 s LATER ON THE SOULX FACE. The page's warm gate wants 22 pictures a
# second; the SoulX stream showed a flat 19-20 in the browser (15 of 15 runs, pods 7od0u7lx724bgf / 3hz6rxz24xvttj), so the
# gate always ran to its 8 s cap. Cause (face.log of both pods, line 103): "video_encoding not set: Assignment not allowed to
# message field" - `vo.video_encoding = ...` is refused by the SDK's message class, so the 25 pictures / 3 Mbit asked for
# `nova-face-video` were NEVER applied and the SDK chose its own default for a 512x512 camera track, with simulcast on.
# The Ditto track hit the same refusal but is 720x1280 (a bigger default) and has FACE_WIDE_SMOOTH (one layer, keep the rate).
# Fix without touching the default game: `nova-face-video` stays exactly as it was. A page that asks for the intro face
# (/face_mode ...&intro=) gets a second SoulX track `nova-intro-video`, published on that ask and removed when that page
# leaves: 25 pictures a second and FACE_INTRO_BITRATE really set (CopyFrom), one layer, keep the frame rate (the same three
# settings FACE_WIDE_SMOOTH gave the Ditto track), each picture stamped on the publish clock (as FACE_WIDE_TS). A page
# that never asks never sees this track. FACE_INTRO_BITRATE 3000000 = the value the code above always meant to set.
INTRO_TS = E("FACE_INTRO_TS", "1") == "1"
PIP_CATCHUP = E("FACE_PIP_CATCHUP", "0") == "1"
INTRO_ONLY = E("FACE_INTRO_ONLY", "1") == "1"
PIP_CUSHION_F = int(E("FACE_PIP_CUSHION_FRAMES", "3"))      # [CLI-FILL] 3 steps = 120 ms: under the 125 ms a viewer notices; 85 % of the late steps measured were shorter
PIP_TAIL_KEEP = int(E("FACE_PIP_TAIL_KEEP", "3"))     # [CLI-FILL] 3 pictures (0.12 s) of the silent tail are kept: her mouth closes before the next piece
# INTRO C FINISH (2026-12-03 job 1 of the finishing pass) · THE REAL CAUSE OF THE SLOW PUBLISH WHILE SHE TALKS.
# Measured (pod f0usr7fjoz9ucy pub_prof, her live brain): one publish step cost 3.6 ms (picture) + 1.2 ms (voice) while she was
# quiet and 10.4 ms + 7.8 ms while she talked, with 159 + 146 single hand-overs over 40 ms in 3035 steps. Reproduced offline with
# the real SDK library (livekit 1.3.0, no room; /home/claude/work/fin-1203/spin.py): the same publish step next to ONE Python
# thread that never sleeps costs 22 ms + 19 ms instead of 2.1 ms + 0.7 ms. That thread exists here: render_loop waits for
# the publisher with `have_speech.wait(0.01)`, and while her voice is queued (it arrives 3-15 times faster than real time, so
# for most of every line) that event is SET, the wait returns at once and the loop spins. Every hand-over to the SDK lets go
# of the interpreter and must win it back from the spinning thread (5 ms a time). Moving SoulX to its own process (the
# first fix) removed the drawing from this process but not this loop.
#  FACE_NOSPIN=1 (default 0 = unchanged): the render loop sleeps on its own event (KICK: the publisher took a piece / voice
#    arrived / the face changed) instead of spinning. Nothing else about what is drawn or when changes.
#  FACE_PIP_PREP=1 (default 0): the SoulX picture is converted for the SDK in the render thread (as FACE_WIDE_PREP does for
#    the Ditto body), not in the 25-a-second publish loop.
#  FACE_PIP_AHEAD=1 (default 0; only for a page that asked for the intro face): HER VOICE NO LONGER DEPENDS ON THE PICTURE
#    LOOP. The voice of a piece of her words is handed to the SDK's own real-time queue in ONE go when the piece goes on air
#    (and the next piece's voice as soon as it is drawn), so it plays at true speed whatever this loop does; each picture is
#    sent at the moment its 40 ms of voice plays. A late picture is sent at once (catch-up); one that is more than
#    AHEAD_DROP_MS late is not sent (the last one holds). Silence is still handed over step by step, so the fast start (leave
#    the idle piece / the silent tail when her words are ready) works as before. No voice cushion: her first sound is not
#    delayed (the 120 ms cushion of FACE_PIP_CATCHUP is not used with this).
#    [CLI-FILL] AHEAD_LEAD_MS 20: a step's silence is handed over 20 ms before the queue runs dry = half a step, more than
#      the loop's usual wake-up error (oversleep 0.7-1.2 ms mean, pub_prof). AHEAD_DROP_MS 120 = 3 pictures (the 125 ms a
#      viewer notices, cited above). AHEAD_QUEUE_MS 3000: room for the piece on air + the next one (2 x 0.96 s).
#    FACE_AHEAD_VIDEO_LAG_MS: her pictures are sent this long after their voice starts to play (0 = together). MEASURED on
#      the pod, see docs/NOVA-INTRO-AB-2026-12-03.md "finish"; POST /tune?vlag=<ms> (FACE_TEST_HOOKS only) changes it live.
NOSPIN = E("FACE_NOSPIN", "0") == "1"
PIP_PREP = E("FACE_PIP_PREP", "0") == "1"
PIP_AHEAD = E("FACE_PIP_AHEAD", "0") == "1"
AHEAD_LEAD_S = float(E("FACE_AHEAD_LEAD_MS", "20")) / 1000
AHEAD_DROP_S = float(E("FACE_AHEAD_DROP_MS", "120")) / 1000
AHEAD_QUEUE_MS = int(E("FACE_AHEAD_QUEUE_MS", "3000"))
S["ahead_vlag_ms"] = float(E("FACE_AHEAD_VIDEO_LAG_MS", "0"))
KICK = threading.Event()
async def intro_track(on):
    from livekit import rtc
    room = S.get("_room")
    if room is None or S.get("_ibusy"): return
    S["_ibusy"] = True
    try:
        if on and S.get("_isrc") is None:
            src = rtc.VideoSource(512, 512); tr = rtc.LocalVideoTrack.create_video_track("nova-intro-video", src)
            o = rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_CAMERA)
            o.video_encoding.CopyFrom(rtc.VideoEncoding(max_framerate=FPS, max_bitrate=int(E("FACE_INTRO_BITRATE", "3000000"))))
            o.simulcast = False
            try: o.degradation_preference = rtc.TrackPublishOptions.DESCRIPTOR.fields_by_name["degradation_preference"].enum_type.values_by_name["DEGRADATION_PREFERENCE_MAINTAIN_FRAMERATE"].number
            except Exception as e: log("intro degradation_preference not set:", e)
            try: o.stream = "nova-face"
            except Exception: pass
            pub = await room.local_participant.publish_track(tr, o)
            S["_itr"] = (tr, getattr(pub, "sid", None)); S["_isrc"] = src; S["intro_tracks"] = S.get("intro_tracks", 0) + 1
            log("intro track published: nova-intro-video 512x512,", FPS, "fps,", o.video_encoding.max_bitrate, "bps, one layer, ts", INTRO_TS)
        elif not on and S.get("_isrc") is not None:
            S["_isrc"] = None; tr, sid = S.get("_itr") or (None, None); S["_itr"] = None
            if sid:
                await room.local_participant.unpublish_track(sid); log("intro track removed")
    except Exception as e:
        S["error"] = "intro track: " + repr(e)[:300]; log("INTRO TRACK ERROR", e)       # no silent fallback: GET / shows it, the page's picture gate says so in red
    finally: S["_ibusy"] = False


def _speech_ready():
    with lock: return bool(ready) and bool(ready[0]["speech"]) and ready[0]["mode"] == "pip"


async def publisher():
    from livekit import rtc, api
    import cv2
    tok = (api.AccessToken(E("LIVEKIT_API_KEY"), E("LIVEKIT_API_SECRET")).with_identity(IDENT).with_name("Nova face")
           .with_grants(api.VideoGrants(room_join=True, room=ROOM, can_publish=True, can_subscribe=False)).to_jwt())
    room = rtc.Room()
    await room.connect(E("LIVEKIT_URL"), tok)
    vsrc = rtc.VideoSource(512, 512)
    asrc = rtc.AudioSource(SR, 1, queue_size_ms=AHEAD_QUEUE_MS) if PIP_AHEAD else rtc.AudioSource(SR, 1)   # INTRO C FINISH: room for two pieces of her voice
    vtr = rtc.LocalVideoTrack.create_video_track("nova-face-video", vsrc)
    atr = rtc.LocalAudioTrack.create_audio_track("nova-face-voice", asrc)
    vo = rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_CAMERA)
    # 2026-12-17 FACE_ENC_FIX (default 1 on nova-polish; 0 = as before). Every pod since November logged "video_encoding not set:
    # Assignment not allowed to message field": `vo.video_encoding = ...` is refused by the SDK's message class, so the 25 pictures /
    # 3-4 Mbit asked for were NEVER applied on the face or the wide track, and the 512 face track stayed SIMULCAST - on a pod
    # with no NVENC that is several software encodes at once ("SIMULCAST_PARAMETERS_NOT_SUPPORTED. Falling back to multi-encoder
    # mode"), next to her wide body's encode. The robot's browser on the pod itself presented 15-17 of ~23 published pictures a
    # second while she talked (pod sw4h5xd8l7if3s). With the fix: both encodings really set (CopyFrom), the face track ONE layer,
    # keep the frame rate. FACE_VIDEO_CODEC=vp8|h264 picks the codec for both (empty = the SDK's choice, as before).
    ENC_FIX = E("FACE_ENC_FIX", "1") == "1"
    def _enc(o, bps, what):
        try:
            if ENC_FIX: o.video_encoding.CopyFrom(rtc.VideoEncoding(max_framerate=FPS, max_bitrate=bps))
            else: o.video_encoding = rtc.VideoEncoding(max_framerate=FPS, max_bitrate=bps)
            log(what, "video_encoding set:", FPS, "fps,", o.video_encoding.max_bitrate, "bps")
        except Exception as e: log(("wide " if what == "wide" else "") + "video_encoding not set:", e)
        _c = E("FACE_VIDEO_CODEC", "").upper()
        if _c:
            try: o.video_codec = o.DESCRIPTOR.fields_by_name["video_codec"].enum_type.values_by_name[_c].number; log(what, "video codec:", _c)
            except Exception as e: log(what, "video codec not set:", e)
    def _one_layer(o, what):
        try: o.simulcast = False
        except Exception as e: log(what, "simulcast not set:", e)
        try: o.degradation_preference = rtc.TrackPublishOptions.DESCRIPTOR.fields_by_name["degradation_preference"].enum_type.values_by_name["DEGRADATION_PREFERENCE_MAINTAIN_FRAMERATE"].number
        except Exception as e: log(what, "degradation_preference not set:", e)
    _enc(vo, int(E("FACE_MAX_BITRATE", "3000000")), "face")
    if ENC_FIX: _one_layer(vo, "face"); log("face: simulcast off, maintain framerate")
    ao = rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE)
    for o in (vo, ao):                               # same stream id = the browser lip-syncs the two tracks (if supported)
        try: o.stream = "nova-face"
        except Exception: pass
    await room.local_participant.publish_track(vtr, vo)
    wsrc = None
    if DUAL is not None or E("FACE_RENDERER") == "dual":         # NOVA-FINAL: her wide Ditto body, a second video track
        wsrc = rtc.VideoSource(WIDE_W, WIDE_H)
        wtr = rtc.LocalVideoTrack.create_video_track("nova-wide-video", wsrc)
        # NOVA-AUDIT FACE_WIDE_SOURCE (default screenshare = unchanged). Pod run exarcvmcwq6czb: the pod PUBLISHED 25 fps
        # (wide_published_A: 1962 frames in ~78 s) but the browser PRESENTED 9-15 a second (page fps probe) and counted ~5
        # dropped a second. A screen-share track is allowed to trade frame rate for sharpness; she is a camera-like video.
        wo = rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_CAMERA if E("FACE_WIDE_SOURCE", "screenshare") == "camera"
                                     else rtc.TrackSource.SOURCE_SCREENSHARE)
        _enc(wo, int(E("WIDE_MAX_BITRATE", "4000000")), "wide")
        # NOVA-GO2 (2026-11-23) FACE_WIDE_SMOOTH (default 0 = off, unchanged). Pod run jtp2b3rclx5hv6 (fpsprobe): the browser
        # RECEIVED only 14-20 of her 25 wide pictures a second for the first ~15 s after she appeared and again for ~15 s
        # after the ending switch, then 20-25. The track was SIMULCAST (the SDK default): the server starts a new viewer on
        # a low layer (fewer pictures a second) and climbs as its bandwidth guess grows. On: ONE layer (720x1280, 25 fps,
        # nothing to climb) and, when the link is tight, keep the frame rate and soften the picture instead of dropping frames.
        if E("FACE_WIDE_SMOOTH", "0") == "1":
            try: wo.simulcast = False
            except Exception as e: log("wide simulcast not set:", e)
            try: wo.degradation_preference = rtc.TrackPublishOptions.DESCRIPTOR.fields_by_name["degradation_preference"].enum_type.values_by_name["DEGRADATION_PREFERENCE_MAINTAIN_FRAMERATE"].number
            except Exception as e: log("wide degradation_preference not set:", e)
            log("wide smooth: simulcast off, maintain framerate, max", E("WIDE_MAX_BITRATE", "4000000"), "bps")
        try: wo.stream = "nova-face"
        except Exception: pass
        await room.local_participant.publish_track(wtr, wo)
    await room.local_participant.publish_track(atr, ao)
    S["room"] = True; log("LiveKit: published as", IDENT, "in room", ROOM, "(+ wide)" if wsrc else "")
    S["_room"] = room; S["_isrc"] = None; S["_itr"] = None        # INTRO C: her close-up track is published only when a page asks (intro_track)
    if S.get("pip_sess"): await intro_track(True)                 # a reconnect in the middle of an intro-face session

    rec = S.setdefault("_rec", {})                    # recorders open lazily per face; POST /finish closes them (same dict)

    # FACE_VIDEO_DELAY_FRAMES (default 0): hold the face back N frames behind the voice. Do NOT set it: judged BY EYE on the
    # pod recordings (2026-11-11) the mouth already starts ~120-160 ms AFTER her voice with 0, and 3 frames made it later.
    # (The in-page mouth-motion probe said "133 ms before" — it counts head motion in silence; the frames say otherwise.)
    vdelay = int(E("FACE_VIDEO_DELAY_FRAMES", "0")); vq = collections.deque()
    log("video delay frames:", vdelay)
    loop = asyncio.get_event_loop()
    t0, i, last = loop.time(), 0, {"pip": None, "wide": None}
    # NOVA-LIVE2 GOLD FIX: the last frame of a SILENT chunk (her paste gate has closed her mouth by then) per face. On an
    # underrun right after speech the publisher used to hold the last frame = a talking mouth frozen over silence.
    closed, last_speech = {"pip": None, "wide": None}, {"pip": False, "wide": False}
    S.setdefault("underrun_log", [])
    # INTRO C FINISH (FACE_PIP_AHEAD, see the flag's note): A["end"] = the moment (loop clock) the voice already handed to the
    # SDK's queue will have played out. A step's "slot" = the moment its own 40 ms of voice starts to play.
    A = {"end": 0.0, "on": False, "voiced": False, "pics": collections.deque()}
    S.update({"ahead": PIP_AHEAD, "ahead_pieces": 0, "ahead_prefetched": 0, "ahead_gaps": 0, "ahead_gap_ms": 0, "ahead_pic_late": 0, "ahead_pic_dropped": 0, "ahead_pic_max_late_ms": 0, "ahead_steps": 0})

    async def ahead_voice(c, wait):
        """the voice of one piece of her words goes to the SDK's real-time queue in one go; c["slot0"] = when it starts to play"""
        nv_ = min(c["vn"] if c.get("vn") is not None else len(c["frames"]), len(c["frames"]))
        if wait:
            w_ = A["end"] - AHEAD_LEAD_S - loop.time()
            if w_ > 0: await asyncio.sleep(w_)
        now_ = loop.time()
        if A["voiced"] and now_ > A["end"] + 0.005:            # the queue ran dry between two pieces of ONE line: a gap she did not mean
            S["ahead_gaps"] += 1; S["ahead_gap_ms"] += round((now_ - A["end"]) * 1000)
        c["slot0"] = max(now_, A["end"]); A["end"] = c["slot0"] + nv_ / FPS; c["nv"] = nv_; c["apushed"] = True
        S["ahead_pieces"] += 1
        if nv_:
            b_ = (np.clip(c["audio"][:nv_ * STEP], -1, 1) * 32767).astype(np.int16)
            await asrc.capture_frame(rtc.AudioFrame(b_.tobytes(), SR, 1, len(b_)))

    def ahead_flush():
        """send, in order, every waiting picture whose moment has come; one that is too late is not sent (the last one holds)"""
        now_ = loop.time()
        while A["pics"] and A["pics"][0][0] <= now_ + 0.001:
            tv_, f_, rgba_, slot_, sp_ = A["pics"].popleft(); late_ = now_ - tv_; _t = time.perf_counter()
            _pm = S.setdefault("pub_by_face", {}).setdefault("pip", {"frames": 0, "late": 0, "max_lag_ms": 0, "span_s": 0.0})
            _pm["frames"] += 1; _pm["span_s"] = round(_pm["span_s"] + 1 / FPS, 3)
            if late_ > 0.02:
                S["ahead_pic_late"] += 1; S["ahead_pic_max_late_ms"] = max(S["ahead_pic_max_late_ms"], round(late_ * 1000)); S["pub_late_frames"] += 1
                S["pub_max_lag_ms"] = max(S["pub_max_lag_ms"], round(late_ * 1000)); _pm["late"] += 1; _pm["max_lag_ms"] = max(_pm["max_lag_ms"], round(late_ * 1000))
            if late_ > AHEAD_DROP_S: S["ahead_pic_dropped"] += 1
            elif time.time() >= S["paused_until"]: ahead_picture(f_, rgba_, tv_)      # stamped with the moment it is meant to be seen
            _pk = S.setdefault("pub_prof", {}).setdefault("pip" + ("_talk" if sp_ else "_quiet"), {"n": 0}); _v = (time.perf_counter() - _t) * 1000
            _pk["video_sum"] = round(_pk.get("video_sum", 0.0) + _v, 1); _pk["video_max"] = round(max(_pk.get("video_max", 0.0), _v), 1); _pk["late_sum"] = round(_pk.get("late_sum", 0.0) + max(0.0, late_) * 1000, 1)
            if _v > 40: _pk["video_over40"] = _pk.get("video_over40", 0) + 1

    def ahead_picture(f_, rgba_, slot_):
        """one SoulX picture, stamped on the publish clock (the same hand-over as the step-by-step path below)"""
        if rgba_ is None: rgba_ = np.dstack([f_[:, :, ::-1], np.full(f_.shape[:2], 255, np.uint8)]).tobytes()
        _is = S.get("_isrc")
        if not (_is is not None and S.get("pip_sess") and INTRO_ONLY): vsrc.capture_frame(rtc.VideoFrame(512, 512, rtc.VideoBufferType.RGBA, rgba_))
        S["frames"] += 1
        if _is is not None and S.get("pip_sess"):
            try:
                if INTRO_TS: _is.capture_frame(rtc.VideoFrame(512, 512, rtc.VideoBufferType.RGBA, rgba_), timestamp_us=int(slot_ * 1_000_000))
                else: _is.capture_frame(rtc.VideoFrame(512, 512, rtc.VideoBufferType.RGBA, rgba_))
                S["intro_frames"] = S.get("intro_frames", 0) + 1
            except Exception as e: S["error"] = "intro track: " + repr(e)[:200]

    while True:
        slot_dl = None
        if SLOT_N and DUAL is None and last["pip"] is None:   # NOVA-MULTI: the very first piece starts the clock on this child's slot
            _sd = slot_frames()[1]
            if 0.02 < _sd < PIECE_S - 0.02: await asyncio.sleep(_sd); t0 = loop.time() - i / FPS
        with lock:
            ch = ready.popleft() if ready else None
        KICK.set()
        PUB["due"] = time.time() + (len(ch["frames"]) if ch else 4) / FPS
        if SLOT_N and DUAL is None and ch is not None and not ch["speech"] and last["pip"] is not None:
            _sd = slot_frames()[1]                      # NOVA-MULTI: this idle piece ends on the slot (see SLOT_N above)
            if _sd < SLOT_MIN_S: _sd += PIECE_S
            slot_dl = time.time() + _sd; PUB["due"] = slot_dl
            _extra = int(round(_sd * FPS)) - len(ch["frames"])
            if _extra > 0:                              # the slot after next: her last idle picture is held for the gap
                S["slot_holds"] += 1; S["slot_hold_frames"] += _extra
                ch = dict(ch, frames=list(ch["frames"]) + [ch["frames"][-1]] * _extra, audio=np.concatenate([ch["audio"], np.zeros(_extra * STEP, np.float32)]))
        if ch is None:                                  # renderer late: hold the last frame, silence — never a black frame
            S["underruns"] += 1
            m = S["mode"] if DUAL else "pip"; n = (1 if S.get("bursting") else 4) if m == "wide" else (4 if S.get("pip_fast") else CHUNK)
            lf = last[m] if last[m] is not None else (S.get("pip_first", np.zeros((512, 512, 3), np.uint8)) if m == "pip" else None)
            _hold = "last"
            if last_speech[m] and closed[m] is not None and E("FACE_UNDERRUN_CLOSED", "0") == "1":
                lf = closed[m]; _hold = "closed"                 # her own closed mouth, never a frozen talking frame
            S["underrun_log"].append([round(time.time(), 3), m, "after-speech" if last_speech[m] else "after-silence", _hold])
            del S["underrun_log"][:-40]
            if lf is None: await asyncio.sleep(0.04); t0 = loop.time() - i / FPS; continue
            ch = {"frames": [lf] * n, "audio": np.zeros(n * STEP, np.float32), "speech": False, "t_arr": None, "mode": m, "n": n, "held": True}
        if ch["speech"] and ch["t_arr"] is not None:
            S["arrive_to_publish_ms"].append(round((time.time() - ch["t_arr"]) * 1000))
            S.setdefault("a2p_mode", {"wide": [], "pip": [], "pip_intro": []})["pip_intro" if (ch["mode"] == "pip" and S.get("pip_intro")) else ch["mode"]].append(S["arrive_to_publish_ms"][-1])   # INTRO A/B: per face
        pcm = (np.clip(ch["audio"], -1, 1) * 32767).astype(np.int16)
        mode = ch["mode"]
        if mode not in rec and E("FACE_RECORD", "0") == "1":
            h0, w0 = ch["frames"][0].shape[:2]
            rec[mode] = _recorder("wide_published" if mode == "wide" else "face_published", w0, h0, 14 if mode == "wide" else 24)
        if not ch.get("held"):                          # NOVA-LIVE2 GOLD FIX bookkeeping (see `closed` above)
            last_speech[mode] = bool(ch["speech"])
            if not ch["speech"]: closed[mode] = ch["frames"][-1]
        ah = PIP_AHEAD and mode == "pip" and bool(S.get("pip_sess"))          # INTRO C FINISH: this piece goes out voice-first
        if ah != A["on"]:
            if ah: A["end"] = max(A["end"], loop.time()); A["voiced"] = False   # coming from the step-by-step path: its queue is about empty
            else: t0 = max(loop.time(), A["end"] - 1 / FPS) - i / FPS; vq.clear()   # back to the step-by-step path: its clock starts where the queued voice ends
            A["on"] = ah
        nv = 0
        if ah and ch["speech"]:
            if not ch.get("apushed"): await ahead_voice(ch, True)
            nv = ch["nv"]
        for k in range(len(ch["frames"])):
            if S.get("pip_fast") and mode == "pip" and k >= 2 and not ch["speech"] and _speech_ready():
                S["pip_fast_cuts"] = S.get("pip_fast_cuts", 0) + 1; break      # INTRO A/B introfast: her words are ready - leave the idle piece now
            if S.get("pip_fast") and mode == "pip" and ch.get("vn") is not None and k >= ch["vn"] + PIP_TAIL_KEEP and _speech_ready():
                # INTRO C (job 1d) · THE HOLE IN HER SENTENCE. Pods 7od0u7lx724bgf / 3hz6rxz24xvttj (voice_hole_log): a first
                # piece of 0.30 / 0.68 s of voice (her opener word), the rest of the sentence 298 / 351 ms later. A SoulX piece
                # is always 0.96 s, so that first piece was padded with 0.28-0.66 s of silence and the rest waited behind
                # it = a hole in the middle of her sentence. Fast start: when the next piece of her words is ready, the
                # silent tail of a padded piece is left (after PIP_TAIL_KEEP pictures, so her mouth closes), like the idle piece.
                S["pip_tail_cuts"] = S.get("pip_tail_cuts", 0) + 1; S.setdefault("pip_tail_log", []).append([ch["vn"], k]); del S["pip_tail_log"][:-40]; break
            if slot_dl is not None and k >= 2 and time.time() >= slot_dl - 0.02:
                S["slot_cuts"] += 1; S["slot_cut_frames"] += len(ch["frames"]) - k; break   # NOVA-MULTI: the slot is here - the idle pictures not shown yet are dropped
            if ah:
                # ── INTRO C FINISH · one step, voice first (FACE_PIP_AHEAD). Her words (k < nv) are already in the SDK's queue;
                #    silence is handed over here, AHEAD_LEAD_S before the queue runs dry. The step's picture is sent at the
                #    moment its own 40 ms of voice plays (+ the measured lag), by its own timer: it never holds the voice back.
                seg = pcm[k * STEP:(k + 1) * STEP]; _aud = 0.0; _vl = S["ahead_vlag_ms"] / 1000
                if k < nv:
                    slot = ch["slot0"] + k / FPS; _w = slot + min(0.0, _vl) - loop.time()
                    if _w > 0: await asyncio.sleep(_w)
                else:
                    _w = A["end"] - AHEAD_LEAD_S - loop.time()
                    if _w > 0: await asyncio.sleep(_w)
                    _now = loop.time(); slot = max(_now, A["end"]); A["end"] = slot + 1 / FPS
                    _p1 = time.perf_counter()
                    await asrc.capture_frame(rtc.AudioFrame(seg.tobytes(), SR, 1, len(seg))); _aud = time.perf_counter() - _p1
                _vo = bool(seg.any()) and int(np.max(np.abs(seg))) > 30
                A["voiced"] = k < nv
                if ch["speech"] and ch.get("vn") is None:          # a full piece of her words: the NEXT piece's voice follows it gap-free
                    with lock: _nx = ready[0] if ready else None    # the moment that piece is drawn (it waits in `ready`, about 0.6 s early)
                    if _nx is not None and _nx["speech"] and _nx["mode"] == "pip" and not _nx.get("apushed"):
                        _p1 = time.perf_counter(); await ahead_voice(_nx, False); _aud += time.perf_counter() - _p1; S["ahead_prefetched"] += 1
                f = ch["frames"][k]; last[mode] = f; _p3 = time.perf_counter()
                A["pics"].append((slot + _vl, f, ch["rgba"][k] if (ch.get("rgba") and k < len(ch["rgba"])) else None, slot, ch["speech"]))
                if slot + _vl > loop.time() + 0.001: loop.call_at(slot + _vl, ahead_flush)
                else: ahead_flush()
                _p4 = time.perf_counter(); S["ahead_steps"] += 1
                if S.get("pip_intro"):                              # the same one-clock trace line as the step-by-step path
                    if _vo:
                        if S.get("_pub_sil", 99) >= 15: print("[T]", int(time.time() * 1000), "face.pub_voiced", flush=True)
                        S["_pub_sil"] = 0
                    else: S["_pub_sil"] = S.get("_pub_sil", 99) + 1
                po_frame(_vo)
                rv = rec.get(mode)
                if rv:
                    if REC_THREAD: rv[0].put(f.tobytes(), seg.tobytes())
                    else:
                        try: rv[0].stdin.write(f.tobytes()); rv[1].writeframes(seg.tobytes())
                        except Exception: pass
                _p5 = time.perf_counter(); _pk = S.setdefault("pub_prof", {}).setdefault(mode + ("_talk" if ch["speech"] else "_quiet"), {"n": 0})
                _pk["n"] += 1
                for _nm, _v in (("step", _p4 - _p3), ("audio", _aud), ("rec", _p5 - _p4)):
                    _v *= 1000; _pk[_nm + "_sum"] = round(_pk.get(_nm + "_sum", 0.0) + _v, 1); _pk[_nm + "_max"] = round(max(_pk.get(_nm + "_max", 0.0), _v), 1)
                    if _v > 40: _pk[_nm + "_over40"] = _pk.get(_nm + "_over40", 0) + 1
                i += 1; continue
            dt = t0 + i / FPS - loop.time(); _pa = time.perf_counter()
            if dt > 0: await asyncio.sleep(dt)
            elif dt < -0.5: t0 = loop.time() - i / FPS             # we fell far behind (stall): re-anchor the clock
            elif PIP_CATCHUP and mode == "pip" and S.get("pip_sess"):
                # INTRO C (FACE_PIP_CATCHUP=1, default 0): a late step is CAUGHT UP (the next steps go out without a wait), never
                # dropped from the clock - her voice keeps its true speed. Her close-up pictures carry their own time stamps,
                # so the browser still shows them evenly. Only for a page that asked for the intro face.
                if dt < -PUB_STEADY_S: S["pip_catchups"] = S.get("pip_catchups", 0) + 1
                # ...but only PIP_CUSHION_F steps' worth. Pod i0cxd03genskzn / f0usr7fjoz9ucy: with no limit her voice ended up
                # 320-420 ms BEHIND her lips (it was 40-120 ms): the voice that is caught up waits in the sender's queue, the
                # pictures do not. So the voice keeps a fixed cushion of PIP_CUSHION_F steps (laid down when the page asks),
                # her pictures are held back by the same PIP_CUSHION_F steps, and a stall longer than the cushion is not caught up.
                if dt < -PIP_CUSHION_F / FPS: t0 = loop.time() - i / FPS - PIP_CUSHION_F / FPS; S["pip_catch_caps"] = S.get("pip_catch_caps", 0) + 1
            elif PUB_STEADY and dt < -PUB_STEADY_S:                # NOVA-AUDIT: behind by > 2 frames -> re-anchor, never burst
                t0 = loop.time() - i / FPS; S["pub_reanchors"] += 1
            _pb = time.perf_counter()
            if dt < -0.02: S["pub_late_frames"] += 1; S["pub_max_lag_ms"] = max(S["pub_max_lag_ms"], round(-dt * 1000))
            _pm = S.setdefault("pub_by_face", {}).setdefault(mode, {"frames": 0, "late": 0, "max_lag_ms": 0, "span_s": 0.0})   # read-only: the same lag numbers per face
            _pm["frames"] += 1; _pm["span_s"] = round(_pm["span_s"] + 1 / FPS + max(0.0, -dt if dt < -PUB_STEADY_S else 0.0), 3)
            if dt < -0.02: _pm["late"] += 1; _pm["max_lag_ms"] = max(_pm["max_lag_ms"], round(-dt * 1000))
            f = ch["frames"][k]; last[mode] = f
            _vd = vdelay or (PIP_CUSHION_F if (PIP_CATCHUP and S.get("pip_sess")) else 0)
            if mode == "pip" and _vd:
                vq.append(f)
                while len(vq) > _vd + 1: vq.popleft()
                f = vq[0]
            elif vq: vq.clear()
            if time.time() >= S["paused_until"]:
                if mode == "wide":
                    if ch.get("rgba") and k < len(ch["rgba"]): vf = rtc.VideoFrame(WIDE_W, WIDE_H, rtc.VideoBufferType.RGBA, ch["rgba"][k])
                    else:
                        g = cv2.resize(f, (WIDE_W, WIDE_H), interpolation=cv2.INTER_AREA) if f.shape[1] != WIDE_W else f
                        vf = rtc.VideoFrame(WIDE_W, WIDE_H, rtc.VideoBufferType.RGBA, cv2.cvtColor(g, cv2.COLOR_BGR2RGBA).tobytes())
                    if WIDE_TS: wsrc.capture_frame(vf, timestamp_us=int((t0 + i / FPS) * 1_000_000))   # the frame's slot on the publish clock, not "when we got here"
                    else: wsrc.capture_frame(vf)
                    S["wide_frames"] += 1
                else:
                    rgba = np.dstack([f[:, :, ::-1], np.full(f.shape[:2], 255, np.uint8)]).tobytes()
                    _is = S.get("_isrc")
                    # INTRO C: a page that asked for the intro face shows her close-up track in the tile too, so the game's
                    # own track is not fed for it (one picture hand-over per step instead of two: the hand-over took 10 ms a
                    # step while she talked, pod i0cxd03genskzn pub_prof). A default page: exactly as before.
                    if not (_is is not None and S.get("pip_sess") and INTRO_ONLY): vsrc.capture_frame(rtc.VideoFrame(512, 512, rtc.VideoBufferType.RGBA, rgba))
                    S["frames"] += 1
                    if _is is not None and S.get("pip_sess"):          # INTRO C: the same picture on her close-up track (25 a second)
                        try:
                            if INTRO_TS: _is.capture_frame(rtc.VideoFrame(512, 512, rtc.VideoBufferType.RGBA, rgba), timestamp_us=int((t0 + i / FPS) * 1_000_000))
                            else: _is.capture_frame(rtc.VideoFrame(512, 512, rtc.VideoBufferType.RGBA, rgba))
                            S["intro_frames"] = S.get("intro_frames", 0) + 1
                        except Exception as e: S["error"] = "intro track: " + repr(e)[:200]
            seg = pcm[k * STEP:(k + 1) * STEP]
            if mode == "wide" or S.get("pip_intro"):            # NOVA-LIVE2 one-clock trace: t6 first voiced frame on air (INTRO A/B: also the SoulX face in the intro)
                if seg.any() and np.max(np.abs(seg)) > 30:
                    if S.get("_pub_sil", 99) >= 15: print("[T]", int(time.time() * 1000), "face.pub_voiced", flush=True)
                    S["_pub_sil"] = 0
                else: S["_pub_sil"] = S.get("_pub_sil", 99) + 1
            po_frame(bool(seg.any()) and int(np.max(np.abs(seg))) > 30)
            if S.get("cushion_req"):
                _cq, S["cushion_req"] = S["cushion_req"], 0
                try:
                    if _cq > 0: await asrc.capture_frame(rtc.AudioFrame(bytes(2 * STEP * _cq), SR, 1, STEP * _cq))
                    else: asrc.clear_queue()                               # the page left: the Ditto body's voice has no cushion
                except Exception as e: log("voice cushion:", e)
            _pc = time.perf_counter()
            if PIP_AHEAD: A["end"] = max(loop.time(), A["end"]) + len(seg) / SR      # bookkeeping only: when the voice handed over so far has played
            await asrc.capture_frame(rtc.AudioFrame(seg.tobytes(), SR, 1, len(seg)))
            _pd = time.perf_counter()
            rv = rec.get(mode)
            if rv:
                if REC_THREAD: rv[0].put(f.tobytes(), seg.tobytes())
                else:
                    try: rv[0].stdin.write(f.tobytes()); rv[1].writeframes(seg.tobytes())
                    except Exception: pass
            # read-only: where one publish step's time goes, per face, talking / quiet (ms: sum, max). oversleep = the wait
            # ended later than asked; video = make + hand over the picture(s); audio = hand over 40 ms of voice; rec = the recording
            _pe = time.perf_counter(); _pk = S.setdefault("pub_prof", {}).setdefault(mode + ("_talk" if ch["speech"] else "_quiet"), {"n": 0})
            _pk["n"] += 1
            for _nm, _v in (("oversleep", (_pb - _pa - max(dt, 0.0))), ("video", _pc - _pb), ("audio", _pd - _pc), ("rec", _pe - _pd)):
                _v *= 1000; _pk[_nm + "_sum"] = round(_pk.get(_nm + "_sum", 0.0) + _v, 1); _pk[_nm + "_max"] = round(max(_pk.get(_nm + "_max", 0.0), _v), 1)
                if _v > 40: _pk[_nm + "_over40"] = _pk.get(_nm + "_over40", 0) + 1
            i += 1


# ───────────────────────── HTTP (the engine API rt_lk already speaks) ─────────────────────────
def wav_to_f32(b):
    with wave.open(io.BytesIO(b), "rb") as w:
        sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0 if sw == 2 else np.frombuffer(raw, np.uint8).astype(np.float32) / 128 - 1
    if ch > 1: a = a.reshape(-1, ch).mean(1)
    if sr != SR:
        x = np.linspace(0, len(a), int(len(a) * SR / sr), endpoint=False)
        a = np.interp(x, np.arange(len(a)), a).astype(np.float32)
    return a


async def humanaudio(req):
    t = time.time()
    data = await req.post()
    f = data.get("file")
    b = f.file.read() if hasattr(f, "file") else (f if isinstance(f, (bytes, bytearray)) else b"")
    try:
        a = wav_to_f32(b)
    except Exception as e:
        return web.json_response({"code": 1, "msg": "bad wav: " + str(e)})
    with lock:
        if not pending: S["lines"] += 1
        voice_arrived(t, len(a))
        pending.append([a, t])
    have_speech.set(); KICK.set()
    return web.json_response({"code": 0, "data": len(a)})


async def set_avatar(req):
    return web.json_response({"code": 0, "data": "face has no gestures"})


async def interrupt(req):
    with lock: pending.clear()
    have_speech.clear()
    # NOVA_BARGE (2026-11-26; Zara LK_CUT_SKIP): {"cut": true} = the child talked over her. Besides the voice not yet rendered,
    # the ~1 s already inside Ditto's delay line is cut too: the render loop zeroes the delay line, drops the chunks waiting
    # to go on air and skips the frames that belonged to the cut voice (1 kept per chunk), so she stops within one chunk.
    try: body = await req.json()
    except Exception: body = {}
    if body.get("cut") and E("FACE_CUT", "0") == "1":
        S["cut_req"] = True; VS["mid"] = False; KICK.set()
        print("[T]", int(time.time() * 1000), "face.cut_req", flush=True)
    return web.json_response({"code": 0})


async def played_out(req):
    with lock: pend = bool(pending)
    return web.json_response({"seq": PO["seq"], "ms": PO["ms"], "voiced": PO["voiced"],
                              "pending": pend or VS["mid"] or (time.time() - PO["take_t"] < PO_LINE_S and not PO["voiced"])})


async def is_speaking(req):
    with lock: v = bool(pending)
    return web.json_response({"code": 0, "data": v})


def stats():
    r = sorted(S["render_ms"]); ap = sorted(S["arrive_to_publish_ms"]); sh = sorted(S["sharp"])
    q = lambda xs, p: round(xs[min(len(xs) - 1, int(p * len(xs)))], 1) if xs else None
    return {"ok": S["ready"] and S["room"], "ready": S["ready"], "room": S["room"], "room_name": ROOM, "identity": IDENT,
            "renderer": E("FACE_RENDERER", "flashhead"), "chunks": S["chunks"], "speech_chunks": S["speech_chunks"],
            "frames_published": S["frames"], "underruns": S["underruns"], "lines": S["lines"],
            "render_ms_p50": q(r, .5), "render_ms_p95": q(r, .95),
            "arrive_to_publish_ms": {"n": len(ap), "p50": q(ap, .5), "p95": q(ap, .95), "all": ap[-40:]},
            "sharpness_laplacian_var": {"n": len(sh), "p50": q(sh, .5), "min": q(sh, 0), "max": q(sh, .999)},
            "error": S["error"], "uptime_s": round(time.time() - S["t_start"]),
            "mode": S["mode"], "mode_switches": S["mode_switches"], "wide_frames_published": S["wide_frames"],
            "wide_render_ms_p50": q(sorted(S["wide_ms"]), .5), "wide_render_ms_p95": q(sorted(S["wide_ms"]), .95),
            "wide_chunks_late": S["wide_late"], "wide_chunks": len(S["wide_ms"]),
            "nospin": NOSPIN, "pip_prep": PIP_PREP, "ahead": {k: S.get(k) for k in ("ahead", "ahead_vlag_ms", "ahead_pieces", "ahead_prefetched", "ahead_gaps", "ahead_gap_ms", "ahead_steps", "ahead_pic_late", "ahead_pic_dropped", "ahead_pic_max_late_ms")},
            "pip_chunks_late": S.get("pip_late", 0), "pip_intro": bool(S.get("pip_intro")), "pip_fast": bool(S.get("pip_fast")), "pip_fast_cuts": S.get("pip_fast_cuts", 0), "pub_prof": S.get("pub_prof", {}), "pip_proc": E("FACE_PIP_PROC", "0") == "1", "pip_catchup": PIP_CATCHUP, "pip_catchups": S.get("pip_catchups", 0), "pip_catch_caps": S.get("pip_catch_caps", 0), "pip_tail_cuts": S.get("pip_tail_cuts", 0), "pip_tail_log": S.get("pip_tail_log", []), "pip_sess": bool(S.get("pip_sess")), "intro_track": S.get("_isrc") is not None, "intro_tracks": S.get("intro_tracks", 0), "intro_frames": S.get("intro_frames", 0), "pub_by_face": S.get("pub_by_face", {}), "render_ms_max": round(r[-1], 1) if r else None,
            "arrive_to_publish_by_face": {k: {"n": len(v), "p50": q(sorted(v), .5), "p95": q(sorted(v), .95), "all": v[-80:]} for k, v in S.get("a2p_mode", {}).items()},
            "pub_late_frames": S["pub_late_frames"], "pub_max_lag_ms": S["pub_max_lag_ms"], "pub_reanchors": S["pub_reanchors"],
            "burst": BURST, "burst_dropped": S.get("burst_dropped", 0), "burst_chunks": S.get("burst_chunks", 0),
            "rec_dropped": S["rec_dropped"], "rec_thread": REC_THREAD, "pub_steady": PUB_STEADY,
            "voice_prebuf_ms": PREBUF_MS, "start_full": START_FULL, "wait_ms": WAIT_MS, "lead_frames": LEAD_FRAMES, "voice_pads": S["voice_pads"], "voice_holes": S["voice_holes"], "voice_prebuf_waits": S["voice_prebuf_waits"], "voice_lines": S["voice_lines"], "voice_holes_midline": S["voice_holes_midline"], "voice_hole_log": S["voice_hole_log"][-10:], "underrun_log": S.get("underrun_log", [])[-40:], "drive_gate": DRIVE_GATE, "gate_chunks": S.get("gate_chunks", 0), "gate_frac_mean": round(S.get("gate_frac_sum", 0) / max(1, S.get("gate_chunks", 0)), 3),
            **({"slot": {"n": SLOT_N, "k": SLOT_K, "holds": S["slot_holds"], "hold_frames": S["slot_hold_frames"], "cuts": S["slot_cuts"], "cut_frames": S["slot_cut_frames"], "min_s": SLOT_MIN_S, "render_start_off_ms": list(S["slot_off_ms"]), "render_ms_tail": list(S["render_ms_tail"])}, "solo": SOLO} if SLOT_N else {})}


async def health(req):
    return web.json_response(stats(), status=200 if S["ready"] else 503)


async def pause(req):
    if E("FACE_TEST_HOOKS", "0") != "1": return web.Response(status=404)
    s = float(req.query.get("s", "5")); S["paused_until"] = time.time() + s
    return web.json_response({"code": 0, "paused_s": s})


async def tune(req):
    """proof pods only (FACE_TEST_HOOKS): POST /tune?vlag=<ms> = how long her pictures follow their voice (FACE_PIP_AHEAD)"""
    if E("FACE_TEST_HOOKS", "0") != "1": return web.Response(status=404)
    if "vlag" in req.query: S["ahead_vlag_ms"] = max(-200.0, min(400.0, float(req.query["vlag"])))
    return web.json_response({"code": 0, "ahead_vlag_ms": S["ahead_vlag_ms"]})


async def face_mode(req):
    """NOVA-FINAL: which face talks. wide = Ditto body (intro/ending), pip = SoulX face (game). Pending voice is kept."""
    m = req.query.get("m", "")
    if m not in ("wide", "pip"): return web.json_response({"code": 1, "msg": "m=wide|pip"}, status=400)
    if DUAL is None and SOLO:
        # NOVA-MULTI: a SoulX-only pod. The one face draws the intro, the game tile and the ending; only the intro
        # bookkeeping changes (the same two lines as the dual server below). m=wide = the page left: bookkeeping off.
        if "intro" in req.query or m == "wide": S["pip_intro"] = (m == "pip" and req.query.get("intro") == "1")
        S["pip_fast"] = bool(S.get("pip_intro") and req.query.get("fast") == "1")
        # MERGE 2026-12-03 (nova-multi + intro C, never run together before): the multi branch left here, so a seat's page
        # never got her close-up track `nova-intro-video` (the intro C page shows its big picture ONLY from that track) and
        # the game lines' fast start was not passed on. The same three steps as the dual server below, nothing else:
        if m == "pip" and req.query.get("intro") == "0" and req.query.get("fast") == "1": S["pip_fast"] = True
        if m == "pip" and "intro" in req.query:
            if not S.get("pip_sess") and PIP_CATCHUP: S["cushion_req"] = PIP_CUSHION_F
            S["pip_sess"] = True; await intro_track(True)
        elif m == "wide" and S.get("pip_sess"): S["pip_sess"] = False; S["cushion_req"] = -1 if PIP_CATCHUP else 0; await intro_track(False)
        return web.json_response({"code": 0, "mode": "pip", "solo": True, "intro": bool(S.get("pip_intro")), "fast": S["pip_fast"], "sess": bool(S.get("pip_sess"))})
    if DUAL is None: return web.json_response({"code": 1, "msg": "FACE_RENDERER is not dual", "mode": "pip"})
    # INTRO A/B (2026-12-03, page flag `introface`): &intro=1 = the SoulX face is drawing the intro / ending talk (not the
    # game's tile). Bookkeeping only: the speed trace lines and the per-face arrival numbers. No intro= given = as before.
    if "intro" in req.query or m == "wide": S["pip_intro"] = (m == "pip" and req.query.get("intro") == "1")
    # &fast=1 (page flag `introfast`, default off; only with intro=1): the SoulX face is drawn in 0.96 s pieces, so her first
    # word used to wait for the idle piece on air to end (0 to 0.96 s), or for a whole held piece after an underrun. Fast:
    # the publisher leaves an IDLE piece the moment a speech piece is ready, and an underrun holds 4 frames, not 24.
    # [CLI-FILL] cut not before the 2nd frame of the idle piece; hold 4 frames = the wide face's own underrun step. Not judged by eye yet.
    S["pip_fast"] = bool(S.get("pip_intro") and req.query.get("fast") == "1")
    # GAME LINES (2026-12-03 job 2, page flag `lines`, default off): ...&intro=0&fast=1 = the same fast start for the tile's
    # short game lines (her line waited 0-0.96 s for the idle piece on air to end: the face's own part was 0.35-1.76 s
    # without the fast start and 0.34-0.42 s with it, docs/NOVA-INTRO-AB-2026-12-03.md). Only a page that sends fast=1.
    if m == "pip" and req.query.get("intro") == "0" and req.query.get("fast") == "1": S["pip_fast"] = True
    # INTRO C: an intro-face page is on (it always sends intro=1 or intro=0 with m=pip) -> her close-up track exists and is fed;
    # m=wide (that page left, or a default page) -> it is removed. A default page never sends intro=, so nothing changes for it.
    if m == "pip" and "intro" in req.query:
        if not S.get("pip_sess") and PIP_CATCHUP: S["cushion_req"] = PIP_CUSHION_F            # the publisher lays the voice cushion
        S["pip_sess"] = True; await intro_track(True)
    elif m == "wide" and S.get("pip_sess"): S["pip_sess"] = False; S["cushion_req"] = -1 if (PIP_CATCHUP or not PIP_AHEAD) else 0; await intro_track(False)
    if m != S["mode"]:
        with lock:                                   # chunks of the old face not yet published are dropped (≤ 1 chunk)
            for c in list(ready):
                if c["mode"] != m and not c.get("apushed"): ready.remove(c)     # (apushed: only with FACE_PIP_AHEAD - its voice is already on its way)
        if m == "wide": DUAL.r["wide"].reset()       # a fresh delay line (silence) — the old one belonged to before the game
        S["mode"] = m; S["mode_switches"].append([round(time.time() - S["t_start"], 2), m]); log("face mode ->", m); KICK.set()
    return web.json_response({"code": 0, "mode": S["mode"]})


async def finish(req):
    """close the recordings (proof runs): <name>.mp4 = exactly the frames + voice that went to LiveKit
       face_published.mp4 (SoulX, 512) and wide_published.mp4 (Ditto, the body's full 1080x1920 — the cut the gate reads)"""
    if E("FACE_RECORD", "0") != "1": return web.json_response({"code": 1, "msg": "FACE_RECORD off"})
    rec = S.setdefault("_rec", {}); tag = "".join(ch for ch in req.query.get("tag", "") if ch.isalnum())
    with lock: cur = dict(rec); rec.clear()           # the publisher opens fresh recorders on its next chunk
    files = []
    for mode, name in (("pip", "face_published"), ("wide", "wide_published")):
        rv = cur.get(mode)
        if not rv: continue
        try: (rv[0].close() if REC_THREAD else rv[0].stdin.close()); rv[0].wait(60); rv[1].close()
        except Exception as e: return web.json_response({"code": 1, "msg": str(e)})
        out = os.path.join(OUT, name + ("_" + tag if tag else "") + ".mp4")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", rv[2], "-i", rv[3], "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", out])
        for f_ in (rv[2], rv[3]):
            try: os.remove(f_)
            except Exception: pass
        files.append(out)
    return web.json_response({"code": 0, "files": files})


async def main():
    app = web.Application(client_max_size=64 * 1024 * 1024)
    app.router.add_post("/humanaudio", humanaudio)
    app.router.add_get("/set_avatar", set_avatar)
    app.router.add_post("/interrupt_talk", interrupt)
    app.router.add_post("/is_speaking", is_speaking)
    app.router.add_get("/played_out", played_out)
    app.router.add_get("/", health)
    app.router.add_post("/pause", pause)
    app.router.add_post("/tune", tune)
    app.router.add_post("/finish", finish)
    app.router.add_get("/face_mode", face_mode)
    runner = web.AppRunner(app); await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()
    log("HTTP on", PORT, "— loading renderer", E("FACE_RENDERER", "flashhead"), "face", FACE_IMG)
    t = time.time()
    R = await asyncio.get_event_loop().run_in_executor(None, make_renderer)      # flashhead: torch.compile warm-up here
    log(f"renderer ready in {time.time() - t:.1f} s")
    threading.Thread(target=render_loop, args=(R,), daemon=True).start()
    S["ready"] = True
    while True:
        try:
            await publisher()
        except Exception as e:
            S["room"] = False; S["error"] = "livekit: " + repr(e)[:300]; log("publisher error", e); await asyncio.sleep(3)


if __name__ == "__main__":
    asyncio.run(main())
