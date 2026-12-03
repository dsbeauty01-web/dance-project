#!/usr/bin/env python3
"""tools/pod/nova_cap_test.py -- GPU CAPACITY: how many children can ONE RTX 4090 draw for at once, in real time?
(docs/NOVA-SPEED-COST-PLAN-2026-12-03.md Phase 1; run by tools/pod/nova_final_pod.sh under NF_CAP_TEST=1, no child, no
OpenAI, no LiveKit, no browser.)   Writes $OUT/cap_soulx.json, $OUT/cap_ditto.json, $OUT/cap_nvsmi.csv.

SoulX  = flashhead_renderer.Renderer (Maya's file, imported UNCHANGED from FACE_RENDERER_DIR, exactly as nova_face.py
         does): render(15360 f32 samples @16 kHz) -> 24 frames = 0.96 s of picture.
         "procs"   N separate processes, one Renderer (one copy of the model) each = N independent children.
         "threads" N threads calling ONE Renderer with no lock (one copy of the model). Only a speed/memory probe: the
                   renderer keeps its own state between chunks, so two children on one Renderer are NOT proven to look right.
Ditto  = ditto_server.py POST /render (chunk size from /health; Nova runs 10 frames = 0.4 s).
         "shared"  N paced clients on the ONE running server (:8031). The server is ONE stream behind a lock, so this is
                   a THROUGHPUT probe (N x real time through one engine), not N separate children.
         "servers" N separate servers (:8031 + N-1 more, started here with the first server's own environment), one
                   paced client each = N independent children.
Every stream is paced at real time: one chunk per chunk length for RUN_S seconds. "aligned" = all streams ask in the
same instant (the worst case); "spread" = stream k asks k/N of a chunk later.
PASS for N (the plan's rule): p95 <= 70 % of the chunk length on EVERY stream and 0 late chunks (render > chunk length).
The audio is her real voice (/root/line_en.wav, looped), not silence.  Values: RUN_S 60 = the plan; spread/threads runs
30 s [CLI-FILL: shorter side runs to keep the pod inside the 1.50 USD cap].
"""
import json, os, subprocess, sys, threading, time, wave

import numpy as np

E = os.environ.get
OUT = E("OUT", "/root/out")
HERE = os.path.dirname(os.path.abspath(__file__))
SR, STEP = 16000, 640
RUN_S = float(E("CAP_RUN_S", "60"))
SIDE_S = float(E("CAP_SIDE_S", "30"))
NMAX = int(E("CAP_NMAX", "4"))
PASS_FRAC = 0.70                                     # the plan: p95 <= 70 % of the chunk length
T0 = time.time()


def say(*a): print(time.strftime("%H:%M:%S", time.gmtime()), "[CAP]", *a, flush=True)


def voice():
    """her real voice at 16 kHz mono, looped to 2 minutes; noise shaped like speech only if the line is missing (said)."""
    for p in ("/root/line_en.wav", "/root/line_he.wav"):
        try:
            w = wave.open(p); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0
            if w.getframerate() == SR and len(a) > SR:
                return np.tile(a, int(120 * SR / len(a)) + 1)[:120 * SR], p
        except Exception: pass
    rng = np.random.default_rng(7); t = np.arange(120 * SR) / SR
    return (rng.standard_normal(120 * SR) * 0.08 * (0.5 + 0.5 * np.sin(2 * np.pi * 3 * t)) ** 2).astype(np.float32), "noise (no line_*.wav on the pod)"


def q(xs, p):
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(p * len(xs)))], 1) if xs else None


def paced(render, audio, n_samples, chunk_s, t0, dur, off):
    """one child: a chunk every chunk_s from t0 + off for dur seconds. Returns per-chunk ms and how late each one started."""
    ms, lag, k, frames, err = [], [], 0, 0, ""
    while True:
        due = t0 + off + k * chunk_s
        if due >= t0 + off + dur: break
        d = due - time.time()
        if d > 0: time.sleep(d)
        i = (k * n_samples) % (len(audio) - n_samples)
        ts = time.time()
        try: frames += render(audio[i:i + n_samples])
        except Exception as e:
            err = repr(e)[:300]; break
        ms.append((time.time() - ts) * 1000); lag.append((ts - due) * 1000); k += 1
    wall = max(time.time() - (t0 + off), k * chunk_s)             # a stream that keeps up has had k chunk-lengths of show time
    return {"ms": [round(x, 1) for x in ms], "start_lag_ms_max": round(max(lag), 1) if lag else None, "chunks": len(ms),
            "frames": frames, "wall_s": round(wall, 2), "error": err}


def summarise(streams, chunk_s):
    """the row of the table for one N: per stream and the worst stream; PASS by the plan's rule."""
    rows = []
    for s in streams:
        s = s or {"ms": [], "frames": 0, "wall_s": 0, "error": "the stream gave no result"}
        m = s.get("ms") or []
        rows.append({"chunks": len(m), "p50": q(m, .5), "p95": q(m, .95), "max": round(max(m), 1) if m else None,
                     "late": sum(1 for x in m if x > chunk_s * 1000), "start_lag_ms_max": s.get("start_lag_ms_max"),
                     "fps": round(s["frames"] / s["wall_s"], 2) if s.get("wall_s") else None, "error": s.get("error", "")})
    ok = bool(rows) and all(r["chunks"] > 0 and not r["error"] and r["late"] == 0 and r["p95"] is not None and r["p95"] <= PASS_FRAC * chunk_s * 1000 for r in rows)
    worst = max((r["p95"] or 1e9) for r in rows) if rows else None
    return {"streams": rows, "worst_p95": worst, "worst_max": max((r["max"] or 0) for r in rows) if rows else None,
            "late_total": sum(r["late"] for r in rows), "fps_min": min((r["fps"] or 0) for r in rows) if rows else None,
            "pass": ok, "pass_limit_ms": round(PASS_FRAC * chunk_s * 1000)}


# ───────────────────────── GPU / CPU sampler ─────────────────────────
NV = []
def _sampler():
    with open(os.path.join(OUT, "cap_nvsmi.csv"), "w") as f:
        f.write("t_epoch,gpu_util_pct,mem_used_mib,load1\n")
        while True:
            try:
                o = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"],
                                   capture_output=True, text=True, timeout=5).stdout.strip().split("\n")[0]
                u, m = [float(x) for x in o.split(",")]; l = float(open("/proc/loadavg").read().split()[0])
                NV.append((time.time(), u, m, l)); f.write(f"{time.time():.1f},{u:.0f},{m:.0f},{l}\n"); f.flush()
            except Exception: pass
            time.sleep(1)


def gpu(t_a, t_b):
    s = [x for x in NV if t_a <= x[0] <= t_b]
    if not s: return {}
    return {"gpu_util_mean": round(sum(x[1] for x in s) / len(s), 1), "gpu_util_max": max(x[1] for x in s),
            "vram_mib_max": max(x[2] for x in s), "load1_max": max(x[3] for x in s), "samples": len(s)}


def mem_now():
    try: return float(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout.split()[0])
    except Exception: return None


# ───────────────────────── SoulX worker (its own process) ─────────────────────────
def soulx_worker(idx):
    """stdin: JSON lines {"t0","dur","off","threads"}; stdout marker lines CAPREADY / CAPRES <json> / CAPERR."""
    os.environ.setdefault("SHIM_FACE", os.path.join(HERE, "assets", "nova_face_ref.png"))
    sys.path.insert(0, E("FACE_RENDERER_DIR", "/opt/maya-ops/lt"))
    t = time.time()
    try:
        from flashhead_renderer import Renderer                    # Maya's file, unchanged (read-only import)
        R = Renderer()
        n_s = int(getattr(R, "samples", 15360)); n_f = int(getattr(R, "chunk", 24))
        a, src = voice()
        fr = R.render(a[:n_s]); fr = fr[0] if isinstance(fr, tuple) else fr
        info = {"load_s": round(time.time() - t, 1), "frames_per_chunk": len(fr), "frame_shape": list(np.asarray(fr[0]).shape), "samples": n_s, "audio": src}
        try:
            import torch
            info["torch_mem_alloc_mib"] = round(torch.cuda.memory_allocated() / 2 ** 20); info["torch_mem_reserved_mib"] = round(torch.cuda.memory_reserved() / 2 ** 20)
        except Exception: pass
    except Exception as e:
        print("CAPERR", json.dumps({"idx": idx, "error": repr(e)[:400]}), flush=True); return
    print("CAPREADY", json.dumps(dict(info, idx=idx)), flush=True)
    def render(x):
        o = R.render(x); o = o[0] if isinstance(o, tuple) else o
        return len(o)
    chunk_s = n_f / 25.0
    for line in sys.stdin:
        try: c = json.loads(line)
        except Exception: continue
        if c.get("quit"): break
        nt = int(c.get("threads", 1))
        if nt <= 1: res = [paced(render, a, n_s, chunk_s, c["t0"], c["dur"], c.get("off", 0.0))]
        else:
            res = [None] * nt
            def one(k): res[k] = paced(render, a, n_s, chunk_s, c["t0"], c["dur"], k * c.get("spread", 0.0))
            th = [threading.Thread(target=one, args=(k,)) for k in range(nt)]
            [x.start() for x in th]; [x.join() for x in th]
        print("CAPRES", json.dumps({"idx": idx, "streams": res}), flush=True)


class Worker:
    def __init__(self, idx):
        self.idx, self.lines, self.info, self.err = idx, [], None, None
        self.p = subprocess.Popen([sys.executable, "-u", os.path.abspath(__file__), "soulx-worker", str(idx)], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=open(os.path.join(OUT, f"cap_soulx_w{idx}.log"), "w"), text=True)
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for l in self.p.stdout:
            if l.startswith("CAPREADY"): self.info = json.loads(l[9:])
            elif l.startswith("CAPERR"): self.err = json.loads(l[7:])["error"]
            elif l.startswith("CAPRES"): self.lines.append(json.loads(l[7:]))

    def wait_ready(self, t):
        t_end = time.time() + t
        while time.time() < t_end and self.info is None and self.err is None and self.p.poll() is None: time.sleep(1)
        if self.info is None and self.err is None: self.err = "not ready in %d s (exit %s)" % (t, self.p.poll())
        return self.info is not None

    def run(self, **c):
        self.lines.clear(); self.p.stdin.write(json.dumps(c) + "\n"); self.p.stdin.flush()

    def result(self, t):
        t_end = time.time() + t
        while time.time() < t_end and not self.lines and self.p.poll() is None: time.sleep(0.2)
        return self.lines[0]["streams"] if self.lines else [{"ms": [], "frames": 0, "wall_s": 0, "error": "no result (exit %s)" % self.p.poll()}]

    def stop(self):
        try: self.p.stdin.write('{"quit":1}\n'); self.p.stdin.flush(); self.p.wait(10)
        except Exception:
            try: self.p.kill()
            except Exception: pass


def soulx():
    """Workers are loaded ONE AT A TIME (run 1, pod aljlctowvj7cxt: three loading at once ran out of memory while loading,
    though each needs 5.8 GB once loaded), and every N in CAP_NS is run as soon as N are loaded. CAP_KILL_DITTO_AT=<n>:
    the Ditto server is stopped before worker n is loaded (a SoulX-only pod: its 3.1 GB go to the n-th face)."""
    NS = [int(x) for x in E("CAP_NS", ",".join(str(i) for i in range(1, NMAX + 1))).split(",") if x]
    KILL_AT = int(E("CAP_KILL_DITTO_AT", "0"))
    res = {"engine": "SoulX-FlashHead (flashhead_renderer.Renderer)", "chunk_s": 0.96, "run_s": RUN_S, "pass_rule": "p95 <= 70 % of the chunk on every stream, 0 late",
           "vram_before_mib": mem_now(), "workers": [], "procs_aligned": {}, "procs_spread": {}, "threads_one_renderer": {}, "ditto_stopped_before_worker": KILL_AT or None}
    path = os.path.join(OUT, "cap_soulx.json")
    def save(): json.dump(res, open(path, "w"), indent=1)
    W = []; chunk_s = 0.96
    for n in range(1, NMAX + 1):
        if KILL_AT and n == KILL_AT:
            subprocess.run(["pkill", "-f", "ditto_server.py"]); time.sleep(4); res["vram_after_ditto_stopped_mib"] = mem_now(); say("ditto server stopped (SoulX-only from here)", res["vram_after_ditto_stopped_mib"])
        w = Worker(n - 1); ok = w.wait_ready(float(E("CAP_LOAD_S", "420")))
        res["workers"].append({"idx": n - 1, "info": w.info, "error": w.err, "vram_after_mib": mem_now()}); save()
        say("soulx worker", n - 1, ":", w.info or w.err)
        if not ok:
            if n == 1: res["error"] = "the first SoulX renderer did not load: " + str(w.err)
            w.stop(); break
        W.append(w)
        if n not in NS: continue
        for mode, dur in (("procs_aligned", RUN_S), ("procs_spread", SIDE_S)):
            if mode == "procs_spread" and n == 1: continue
            t0 = time.time() + 2.0
            for k in range(n): W[k].run(t0=t0, dur=dur, off=(k * chunk_s / n if mode == "procs_spread" else 0.0))
            streams = [W[k].result(dur + 60)[0] for k in range(n)]
            row = summarise(streams, chunk_s); row.update(gpu(t0, t0 + dur)); row["how"] = f"{n} processes, one Renderer each" + (" (Ditto server stopped)" if KILL_AT and n >= KILL_AT else " (Ditto server loaded, idle)")
            res[mode][str(n)] = row; save()
            say("soulx", mode, "N=%d" % n, {k: row.get(k) for k in ("worst_p95", "worst_max", "late_total", "fps_min", "pass", "gpu_util_mean", "vram_mib_max")})
            time.sleep(2)
    res["vram_all_loaded_mib"] = mem_now(); res["loaded"] = len(W); save()
    if not W: return res
    for x in W[1:]: x.stop()
    time.sleep(3); res["vram_one_loaded_mib"] = mem_now()
    for n in (range(2, NMAX + 1) if E("CAP_THREADS", "1") == "1" else []):   # N threads on ONE Renderer, no lock (speed/memory probe)
        if W[0].p.poll() is not None: res["threads_one_renderer"][str(n)] = {"error": "the worker died in the run before"}; break
        t0 = time.time() + 2.0
        W[0].run(t0=t0, dur=SIDE_S, threads=n, spread=0.0)
        streams = W[0].result(SIDE_S + 90)
        row = summarise(streams, chunk_s); row.update(gpu(t0, t0 + SIDE_S)); row["how"] = f"{n} threads on one Renderer, no lock"
        res["threads_one_renderer"][str(n)] = row; save()
        say("soulx threads N=%d" % n, {k: row.get(k) for k in ("worst_p95", "worst_max", "late_total", "fps_min", "pass", "gpu_util_mean", "vram_mib_max")})
    W[0].stop(); time.sleep(3); res["vram_after_mib"] = mem_now(); save()
    return res


# ───────────────────────── Ditto ─────────────────────────
import urllib.request
def dh(port):
    return json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5).read())


def ditto_client(port, a, n_s, chunk_s, t0, dur, off, out, k):
    def render(x):
        m = json.loads(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/render", data=np.ascontiguousarray(x, np.float32).tobytes(), method="POST"), timeout=30).read())
        return len(np.load(m["path"]))                               # the face server loads the frames too (nova_face.DittoRenderer)
    out[k] = paced(render, a, n_s, chunk_s, t0, dur, off)


def ditto_run(ports, n, a, n_s, chunk_s, dur, spread):
    """n paced clients; client k talks to ports[k % len(ports)]"""
    h0 = {p: dh(p) for p in set(ports)}
    out = [None] * n; t0 = time.time() + 2.0
    th = [threading.Thread(target=ditto_client, args=(ports[k % len(ports)], a, n_s, chunk_s, t0, dur, (k * chunk_s / n if spread else 0.0), out, k)) for k in range(n)]
    [x.start() for x in th]; [x.join() for x in th]
    row = summarise(out, chunk_s); row.update(gpu(t0, t0 + dur))
    h1 = {p: dh(p) for p in set(ports)}
    row["server_late"] = sum(h1[p].get("late", 0) - h0[p].get("late", 0) for p in h1)      # takes that had to HOLD a frame (frames not ready in DITTO_TAKE_TIMEOUT)
    row["server_debt"] = sum(h1[p].get("debt", 0) for p in h1)
    row["server_renders"] = sum(h1[p].get("renders", 0) - h0[p].get("renders", 0) for p in h1)
    if row["server_late"]: row["pass"] = False
    return row


def ditto():
    res = {"engine": "Ditto (ditto_server.py /render)", "run_s": RUN_S, "pass_rule": "p95 <= 70 % of the chunk on every stream, 0 late (client) and 0 held takes (server late)",
           "shared_server": {}, "separate_servers": {}, "servers": []}
    path = os.path.join(OUT, "cap_ditto.json")
    def save(): json.dump(res, open(path, "w"), indent=1)
    try: h = dh(8031)
    except Exception as e: res["error"] = "ditto :8031 " + repr(e)[:200]; save(); return res
    n_s, chunk_s = int(h["chunk_samples"]), int(h["chunk_frames"]) / 25.0
    res.update({"chunk_s": chunk_s, "prime": h.get("prime"), "src": (h.get("info") or {}).get("src"), "src_wh": (h.get("info") or {}).get("src_wh"), "vram_one_server_mib": mem_now()})
    a, src = voice(); res["audio"] = src; save()
    for n in range(1, NMAX + 1):                                          # (a) N clients, ONE server = throughput of one engine
        row = ditto_run([8031], n, a, n_s, chunk_s, RUN_S, False); row["how"] = f"{n} paced clients on the one server (one stream behind a lock)"
        res["shared_server"][str(n)] = row; save()
        say("ditto shared N=%d" % n, {k: row.get(k) for k in ("worst_p95", "worst_max", "late_total", "server_late", "fps_min", "pass", "gpu_util_mean", "vram_mib_max")})
        time.sleep(2)
    # (b) N separate servers = N independent children. The first server's own environment and command line are reused.
    try:
        pid = int(subprocess.run(["pgrep", "-f", "ditto_server.py"], capture_output=True, text=True).stdout.split()[0])
        env = dict(x.split("=", 1) for x in open(f"/proc/{pid}/environ").read().split("\0") if "=" in x)
        cmd = [x for x in open(f"/proc/{pid}/cmdline").read().split("\0") if x]; cwd = os.readlink(f"/proc/{pid}/cwd")
    except Exception as e: res["separate_servers_error"] = "could not read the running server: " + repr(e)[:200]; save(); return res
    procs, ports = [], [8031]
    for i in range(1, NMAX):
        port = 8031 + i
        procs.append(subprocess.Popen(cmd, env=dict(env, DITTO_PORT=str(port)), cwd=HERE if not os.path.isdir(cwd) else cwd,
                                      stdout=open(os.path.join(OUT, f"cap_ditto_s{port}.log"), "w"), stderr=subprocess.STDOUT))
        t_s, ok, err = time.time(), False, ""
        while time.time() - t_s < float(E("CAP_DITTO_LOAD_S", "240")):
            if procs[-1].poll() is not None: err = "exited %s" % procs[-1].poll(); break
            try:
                hh = dh(port)
                if hh.get("ready"): ok = True; break
                if hh.get("error"): err = str(hh["error"])[:200]; break
            except Exception: pass
            time.sleep(2)
        res["servers"].append({"port": port, "ready": ok, "load_s": round(time.time() - t_s, 1), "error": err or ("" if ok else "not ready in time"), "vram_after_mib": mem_now()}); save()
        say("ditto server", port, res["servers"][-1])
        if not ok: break
        ports.append(port)
        n = len(ports)
        row = ditto_run(ports, n, a, n_s, chunk_s, RUN_S, False); row["how"] = f"{n} servers, one paced client each"
        res["separate_servers"][str(n)] = row; save()
        say("ditto servers N=%d" % n, {k: row.get(k) for k in ("worst_p95", "worst_max", "late_total", "server_late", "fps_min", "pass", "gpu_util_mean", "vram_mib_max")})
    for p in procs:
        try: p.terminate()
        except Exception: pass
    save(); return res


def main():
    threading.Thread(target=_sampler, daemon=True).start(); time.sleep(2)
    hw = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
    say("start", hw, "nproc", os.cpu_count())
    which = E("CAP_ENGINES", "soulx,ditto").split(",")
    if "soulx" in which:
        try: r = soulx(); r["gpu"] = hw; r["nproc"] = os.cpu_count(); json.dump(r, open(os.path.join(OUT, "cap_soulx.json"), "w"), indent=1)
        except Exception as e: say("SOULX FAILED", repr(e)[:300])
    subprocess.run(["pkill", "-f", "soulx-worker"]); time.sleep(3)
    if "ditto" in which:
        try: r = ditto(); r["gpu"] = hw; r["nproc"] = os.cpu_count(); json.dump(r, open(os.path.join(OUT, "cap_ditto.json"), "w"), indent=1)
        except Exception as e: say("DITTO FAILED", repr(e)[:300])
    say("done in %.0f s" % (time.time() - T0))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "soulx-worker": soulx_worker(int(sys.argv[2]))
    else: main()
