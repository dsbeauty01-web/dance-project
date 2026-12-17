#!/usr/bin/env python3
"""tools/pod/nova_multi.py -- runs ON THE POD (NF_MULTI=<N>, sourced boot tools/pod/nova_multi_pod.sh): the proof that ONE
pod serves several children at once (docs/NOVA-MULTI-2026-12-03.md).

What it does, in order:
  1. face server for seat 1 (tools/pod/nova_face.py, SoulX only, FACE_SLOT_N=N FACE_SLOT_K=0) - waits until it is ready
  2. MULTI_PLAN (default "1,3"): for each number n -> the faces of seats 2..n are started ONE AFTER ANOTHER (three loading at
     once ran out of GPU memory, docs/NOVA-CAPACITY-2026-12-03.md), then n simulated children play at the same time, each a
     whole session (tools/pod/nova_multi_child.py: intro -> the whole Freeze game -> her goodbye)
  3. while children play: the router is asked for a seat on a busy / full pod and for a seat that does not exist (the red banner)
  4. if a run with the most children had a late piece or a child that did not reach the goodbye, one run with one child fewer
Everything it measures is written to $OUT: multi_runs.json, m-<run>-s<k>-*.{json,png,mp4,log}, face_s<k>.log, STAGES lines.
Never reads or prints a key (the face servers get the LiveKit keys from this process's environment, as the boot gave them).
"""
import json, os, signal, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
E = os.environ.get
OUT = E("OUT", "/root/out"); PY = E("PY", sys.executable)
N = int(E("NF_MULTI", "3")); ROOM = E("NF_ROOM", "nova-multi")
PLAN = [int(x) for x in E("MULTI_PLAN", "1,3").split(",") if x.strip()]
# [CLI-FILL] the children tap Play in the same instant in the first run of a size and STAGGER_S apart in a repeat: the same
# instant is the hardest case for the GPU (all greet at once); a few seconds apart is how real children would arrive.
STAGGER_S = float(E("MULTI_STAGGER_S", "3"))
FP0, BP0 = int(E("MULTI_FACE_PORT0", "8010")) - 1, int(E("MULTI_BRAIN_PORT0", "8765")) - 1   # seat k: face FP0 + k, brain BP0 + k
FACES = {}                                                              # seat -> Popen
RUNS = {"n": N, "room": ROOM, "plan": PLAN, "faces": [], "runs": [], "banners": []}


def stage(msg):
    line = time.strftime("%H:%M:%S", time.gmtime()) + " " + msg
    print("STAGE", line, flush=True)
    with open(os.path.join(OUT, "STAGES"), "a") as f: f.write(line + "\n")


def save():
    with open(os.path.join(OUT, "multi_runs.json"), "w") as f: json.dump(RUNS, f, indent=1)


def get_json(url, t=4):
    try: return json.loads(urllib.request.urlopen(url, timeout=t).read())
    except Exception as e: return {"error": str(e)[:80]}


def gpu():
    try:
        g = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,utilization.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout.strip().split("\n")[0]
        a = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout.strip().replace("\n", " | ")
        return {"mem_mib_util_pct": g, "per_process_pid_mib": a, "load": open("/proc/loadavg").read().split()[:3]}
    except Exception as e: return {"error": str(e)[:80]}


def face_up(k):
    """start seat k's face server and wait until it draws and is in its room. Returns the seconds it took, or None."""
    if k in FACES and FACES[k].poll() is None: return 0.0
    env = dict(os.environ)
    env.update({"FACE_RENDERER": E("MULTI_FACE_RENDERER", "flashhead"), "FACE_SOLO": "1", "FACE_SLOT_N": str(N), "FACE_SLOT_K": str(k - 1), "FACE_PORT": str(FP0 + k),
                "LK_ROOM": f"{ROOM}-s{k}", "FACE_OUT": os.path.join(OUT, f"face_s{k}"), "FACE_RECORD": "1", "FACE_TEST_HOOKS": "1",
                # several children on one GPU: a draw takes 0.5-0.8 s, not 0.3 (pod 3qcvqrqfacjz72) - see tools/pod/nova_face.py
                # FACE_PIP_TAIL_IDLE_MS. [CLI-FILL] reserve 700 ms: between the draw p50 (563) and p95 (775) at 3 children.
                "FACE_PIP_TAIL_IDLE_MS": E("FACE_PIP_TAIL_IDLE_MS", "400"), "FACE_PIP_RESERVE_MS": E("FACE_PIP_RESERVE_MS", "700")})
    # MERGE 2026-12-03 · NF_MULTI + NF_FACEFIX (default off = the multi pod as it ran before): every seat's face server gets
    # the intro C fix - its SoulX draws in its OWN process (still one renderer per seat: the same GPU memory), the waiting
    # loop sleeps, and her voice goes out ahead of the pictures. Same values as the one-child boot (tools/pod/nova_final_pod.sh).
    if E("NF_FACEFIX", "0") == "1":
        env.update({"FACE_PIP_PROC": "1", "FACE_NOSPIN": "1", "FACE_PIP_PREP": "1", "FACE_PIP_AHEAD": "1", "FACE_AHEAD_VIDEO_LAG_MS": E("FACE_AHEAD_VIDEO_LAG_MS", "60")})
    t = time.time(); before = gpu()
    FACES[k] = subprocess.Popen([PY, "-u", os.path.join(HERE, "nova_face.py")], env=env, stdout=open(os.path.join(OUT, f"face_s{k}.log"), "ab"), stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, start_new_session=True)
    st = {}
    while time.time() - t < float(E("MULTI_FACE_WAIT_S", "600")):
        if FACES[k].poll() is not None: break
        st = get_json(f"http://127.0.0.1:{FP0 + k}/", 3)
        if st.get("ok") and (st.get("chunks") or 0) >= 3: break       # ready, in its room, and three pieces drawn
        time.sleep(2)
    dt = round(time.time() - t, 1); ok = bool(st.get("ok")) and FACES[k].poll() is None
    row = {"seat": k, "ok": ok, "load_s": dt, "gpu_before": before, "gpu_after": gpu(), "error": st.get("error") or ("exited %s" % FACES[k].poll() if FACES[k].poll() is not None else "")}
    RUNS["faces"].append(row); save()
    stage(f"multi: face {k} {'ready' if ok else 'NOT READY'} in {dt} s | gpu {row['gpu_after'].get('mem_mib_util_pct')} | {row['error']}")
    return dt if ok else None


def face_down(k):
    p = FACES.pop(k, None)
    if p and p.poll() is None:
        try: os.killpg(p.pid, signal.SIGTERM)
        except Exception: p.terminate()
        try: p.wait(20)
        except Exception: p.kill()
    stage(f"multi: face {k} stopped | gpu {gpu().get('mem_mib_util_pct')}")


def child_env(k):
    env = dict(os.environ)
    env.update({"DISPLAY": f":{100 + k}", "PULSE_SINK": f"rec{k}", "PULSE_MONITOR": f"rec{k}.monitor", "BASE": f"http://127.0.0.1:{BP0 + k}", "FACE_URL": f"http://127.0.0.1:{FP0 + k}", "OUT": OUT})
    return env


def banner(tag, seat_base, s):
    """ask the router (through seat <seat_base>'s address) for ?s=<s>; keeps the screenshot + what the page said"""
    env = child_env(seat_base)
    try: subprocess.run([PY, "-u", os.path.join(HERE, "nova_multi_child.py"), "banner", tag, str(s)], env=env, timeout=60,
                        stdout=open(os.path.join(OUT, f"m-{tag}.log"), "w"), stderr=subprocess.STDOUT)
    except Exception as e: print("banner", tag, "failed", str(e)[:100], flush=True)
    try: r = json.load(open(os.path.join(OUT, f"m-{tag}.json")))
    except Exception as e: r = {"error": str(e)[:80]}
    r["tag"] = tag; r["via_seat"] = seat_base; RUNS["banners"].append(r); save()
    stage(f"multi: router {tag}: asked s={s} via seat {seat_base} -> banner={r.get('banner')} url={str(r.get('url'))[-40:]} | {str(r.get('text'))[:90]!r}")


def run(n, stagger):
    idx = len(RUNS["runs"]) + 1; name = f"r{idx}n{n}"
    for k in range(1, n + 1):
        if face_up(k) is None: stage(f"multi: run {name} NOT started: face {k} is not ready"); RUNS["runs"].append({"name": name, "n": n, "error": f"face {k} not ready"}); save(); return None
    for k in [x for x in list(FACES) if x > n]: face_down(k)         # a smaller run after a bigger one: free the GPU
    time.sleep(6)                                                       # the new face settles on its slot
    row = {"name": name, "n": n, "stagger_s": stagger, "t0": time.time(), "gpu_before": gpu(), "seats_before": get_json(f"http://127.0.0.1:{BP0 + 1}/sessions"), "children": []}
    stage(f"multi: run {name} start: {n} child(ren) at once, stagger {stagger} s | gpu {row['gpu_before'].get('mem_mib_util_pct')} | seats {[(s.get('s'), s.get('state')) for s in row['seats_before'].get('sessions', [])]}")
    t_go = time.time() + 14                                             # every child's browser is open before the first tap
    procs = {}
    for k in range(1, n + 1):
        env = child_env(k); env["MULTI_GO_AT"] = str(t_go + (k - 1) * stagger)
        procs[k] = subprocess.Popen([PY, "-u", os.path.join(HERE, "nova_multi_child.py"), "play", f"{name}-s{k}", str(k)], env=env,
                                    stdout=open(os.path.join(OUT, f"m-{name}-s{k}.log"), "w"), stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    did_router = False; t_end = time.time() + float(E("MULTI_RUN_CAP_S", "420")) + 90
    while time.time() < t_end and any(p.poll() is None for p in procs.values()):
        if not did_router and time.time() > t_go + 45:                  # every child is in its intro: all seats of this run are taken
            did_router = True; row["seats_mid"] = get_json(f"http://127.0.0.1:{BP0 + 1}/sessions"); row["gpu_mid"] = gpu()
            if E("MULTI_ROUTER", "1") == "1":
                banner(f"{name}-router-auto", 1, "auto")                # a pod with every ready seat taken -> the banner (run n == N: full)
                banner(f"{name}-router-taken", 1, "1")                  # seat 1 is taken -> the banner
                banner(f"{name}-router-missing", 1, str(N + 6))         # a seat this pod does not have -> the banner
        time.sleep(1)
    for k, p in procs.items():
        if p.poll() is None: p.kill(); stage(f"multi: run {name} child {k} KILLED at the cap")
        try: meta = json.load(open(os.path.join(OUT, f"m-{name}-s{k}-page.json")))["meta"]
        except Exception as e: meta = {"error": "no page file: " + str(e)[:60]}
        fa, fb = meta.get("face_after") or {}, meta.get("face_before") or {}
        d = lambda key: (fa.get(key) or 0) - (fb.get(key) or 0)
        c = {"seat": k, "exit": p.returncode, "goodbye": meta.get("goodbye"), "stop": meta.get("stop"), "reached_game": meta.get("reached_game"), "banner": meta.get("banner"),
             "run_s": meta.get("run_s"), "late_pieces": d("pip_chunks_late"), "underruns": d("underruns"), "pieces": d("chunks"), "speech_pieces": d("speech_chunks"),
             "voice_holes_midline": d("voice_holes_midline"), "pictures_published": d("frames_published"), "slot_holds": ((fa.get("slot") or {}).get("holds") or 0) - ((fb.get("slot") or {}).get("holds") or 0),
             "error": meta.get("error")}
        row["children"].append(c)
        stage(f"multi: run {name} seat {k}: goodbye={c['goodbye']} ({c['stop']}) late={c['late_pieces']} underruns={c['underruns']} pieces={c['pieces']} holes={c['voice_holes_midline']} {c['error'] or ''}")
    row["t1"] = time.time(); row["gpu_after"] = gpu(); row["seats_after"] = get_json(f"http://127.0.0.1:{BP0 + 1}/sessions")
    RUNS["runs"].append(row); save(); time.sleep(4)
    return row


def engine_run(n, secs, talk="all"):
    """MULTI_ENGINE_ONLY=1 - the face engines alone, n at once, with NO child and NO OpenAI voice (for a day the voice
    account is empty): her recorded arrival line (/root/line_en.wav, the capacity test's sound) is fed to each seat's face
    server the way the brain feeds it (0.2 s pieces, faster than real time), in the intro-face fast mode, every seat starting
    in the same instant. It proves the drawing, the scheduler and the LiveKit publishing under load - not a conversation.
    talk="all": every seat says the whole 9.7 s line again and again with 1.6 s between (all talk nearly all the time - harder
    than any real session). talk="turns": each seat says 4 s of the line, then is quiet for 6 s, each seat starting at its
    own moment [CLI-FILL: a child's turn + her answer is roughly that rhythm in the A/B intro runs; no spec gives one]."""
    import io, threading, wave
    name = f"e{len(RUNS.setdefault('engine', [])) + 1}n{n}" + ("t" if talk == "turns" else "")
    for k in range(1, n + 1):
        if face_up(k) is None: stage(f"multi: engine run {name} NOT started: face {k} is not ready"); return
    for k in [x for x in list(FACES) if x > n]: face_down(k)
    time.sleep(6)
    w = wave.open(E("MULTI_LINE_WAV", "/root/line_en.wav")); sr, raw = w.getframerate(), w.readframes(w.getnframes()); dur = len(raw) / 2 / sr
    step = int(sr * 0.2) * 2; pieces = [raw[i:i + step] for i in range(0, len(raw), step)]
    def wav(b):
        bio = io.BytesIO()
        with wave.open(bio, "wb") as o: o.setnchannels(1); o.setsampwidth(2); o.setframerate(sr); o.writeframes(b)
        return bio.getvalue()
    def post(k, b):
        bnd = "NMF"; d = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.wav\"\r\nContent-Type: audio/wav\r\n\r\n").encode() + wav(b) + f"\r\n--{bnd}--\r\n".encode()
        urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{FP0 + k}/humanaudio", data=d, method="POST", headers={"Content-Type": f"multipart/form-data; boundary={bnd}"}), timeout=20).read()
    t_end = time.time() + secs; lines = {k: 0 for k in range(1, n + 1)}
    say = pieces[7:27] if talk == "turns" else pieces; say_s = len(say) * 0.2; gap = 6.0 if talk == "turns" else 1.6
    def feed(k):
        if talk == "turns": time.sleep((k - 1) * (say_s + gap) / n * 0.8)   # each seat starts its turns at its own moment
        while time.time() < t_end:
            try:
                for b in say: post(k, b); time.sleep(0.02)             # [CLI-FILL] 10x real time: inside the 3-15x measured on the A/B pods
                lines[k] += 1
            except Exception as e: print("feed", k, str(e)[:80], flush=True)
            time.sleep(say_s + gap)                                     # talk="all": the boot's own W step - the line, then 1.6 s of quiet
    for k in range(1, n + 1): get_json(f"http://127.0.0.1:{FP0 + k}/face_mode?m=pip&intro=1" + ("&fast=1" if E("NF_MULTI_FAST", "true") == "true" else ""))
    before = {k: get_json(f"http://127.0.0.1:{FP0 + k}/") for k in range(1, n + 1)}
    row = {"name": name, "n": n, "secs": secs, "talk": talk, "t0": time.time(), "gpu_before": gpu(), "line_s": round(say_s, 2), "gap_s": gap, "seats": []}
    stage(f"multi: engine run {name} start: {n} face(s), talk={talk} ({say_s:.1f} s of voice, {gap} s quiet), {secs} s (no child, no OpenAI voice)")
    th = [threading.Thread(target=feed, args=(k,), daemon=True) for k in range(1, n + 1)]
    for t in th: t.start()
    time.sleep(secs / 2); row["gpu_mid"] = gpu()
    for t in th: t.join(secs + 30)
    time.sleep(3); row["t1"] = time.time(); row["gpu_after"] = gpu()
    for k in range(1, n + 1):
        a, b = get_json(f"http://127.0.0.1:{FP0 + k}/"), before[k]; d = lambda key: (a.get(key) or 0) - (b.get(key) or 0)
        npc = d("chunks"); sl = a.get("slot") or {}
        a2p = ((a.get("arrive_to_publish_by_face") or {}).get("pip_intro") or {}); a2p0 = ((b.get("arrive_to_publish_by_face") or {}).get("pip_intro") or {})
        n_new = (a2p.get("n") or 0) - (a2p0.get("n") or 0)
        c = {"seat": k, "lines_fed": lines[k], "pieces": npc, "speech_pieces": d("speech_chunks"), "late_pieces": d("pip_chunks_late"), "underruns": d("underruns"),
             "voice_holes_midline": d("voice_holes_midline"), "pictures_per_s": round(d("frames_published") / max(1e-3, row["t1"] - row["t0"]), 2), "pub_late_frames": d("pub_late_frames"), "pub_reanchors": d("pub_reanchors"),
             "underrun_log": [u for u in (a.get("underrun_log") or []) if u and u[0] >= row["t0"]], "slot_cuts": (sl.get("cuts") or 0) - ((b.get("slot") or {}).get("cuts") or 0), "slot_cut_frames": (sl.get("cut_frames") or 0) - ((b.get("slot") or {}).get("cut_frames") or 0),
             "slot_hold_frames": (sl.get("hold_frames") or 0) - ((b.get("slot") or {}).get("hold_frames") or 0),
             "render_ms": (sl.get("render_ms_tail") or [])[-npc:] if npc > 0 else [], "render_start_off_ms": (sl.get("render_start_off_ms") or [])[-npc:] if npc > 0 else [],
             "slot_holds": (sl.get("holds") or 0) - ((b.get("slot") or {}).get("holds") or 0), "pip_fast_cuts": d("pip_fast_cuts"),
             "arrive_to_publish_ms": (a2p.get("all") or [])[-n_new:] if n_new > 0 else []}
        row["seats"].append(c); r = sorted(c["render_ms"])
        stage(f"multi: engine run {name} seat {k}: late={c['late_pieces']} underruns={c['underruns']} pieces={npc} draw p50={r[len(r) // 2] if r else None} max={r[-1] if r else None} ms pictures/s={c['pictures_per_s']}")
        get_json(f"http://127.0.0.1:{FP0 + k}/face_mode?m=wide")
        try: urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{FP0 + k}/finish?tag={name}s{k}", method="POST"), timeout=120).read()
        except Exception: pass
    RUNS["engine"].append(row); save()


def main():
    stage(f"multi: start (N={N}, plan {PLAN}, room {ROOM}-s1..s{N}, SoulX only, no Ditto)")
    seen = {}
    if E("MULTI_ENGINE_ONLY", "0") == "1":
        for x in [y.strip() for y in E("MULTI_ENGINE_PLAN", ",".join(str(n) for n in PLAN)).split(",") if y.strip()]:   # "3" = all talk, "3t" = turns
            engine_run(max(1, min(N, int(x.rstrip("t")))), float(E("MULTI_ENGINE_S", "75")), "turns" if x.endswith("t") else "all")
        if E("MULTI_ROUTER", "1") == "1" and N > 1:                    # the router on the real pod address needs no voice
            banner("router-move", 1, "2"); banner("router-missing", 1, str(N + 6)); banner("router-auto", 1, "auto")
        PLAN.clear()
    for n in PLAN:
        n = max(1, min(N, n)); st = STAGGER_S if seen.get(n) else 0.0; seen[n] = True
        if n > 1 and E("MULTI_ROUTER", "1") == "1" and not any(b.get("tag") == "router-move" for b in RUNS["banners"]):
            if face_up(2) is not None: banner("router-move", 1, "2")   # a free seat asked through seat 1's address: the page moves to seat 2's address
        run(n, st)
    top = [r for r in RUNS["runs"] if PLAN and r.get("n") == max(PLAN) and "children" in r]
    bad = any((c.get("late_pieces") or 0) > 0 or not c.get("goodbye") for r in top for c in r["children"]) or not top
    if PLAN and bad and max(PLAN) > 2 and E("MULTI_FALLBACK", "1") == "1":
        stage(f"multi: {max(PLAN)} at once had a late piece or an unfinished child -> one run with {max(PLAN) - 1}")
        run(max(PLAN) - 1, 0.0)
    for k in list(FACES):                                               # the faces' own last counters, then leave them up or stop them
        RUNS.setdefault("face_end", {})[str(k)] = get_json(f"http://127.0.0.1:{FP0 + k}/")
    save()
    if E("NF_MULTI_STAY", "0") == "1":
        for k in range(1, N + 1): face_up(k)
        stage(f"multi: staying up for players: {N} seats | {[(s.get('s'), s.get('state')) for s in get_json(f'http://127.0.0.1:{BP0 + 1}/sessions').get('sessions', [])]}")
    else:
        for k in list(FACES): face_down(k)
    print("multi done", len(RUNS["runs"]), "runs", flush=True)


if __name__ == "__main__": main()
