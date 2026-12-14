#!/usr/bin/env python3
"""nova_go.py <full commit> [cap_minutes] [tries]  -- ONE process owns the Nova pod from birth to death (2026-11-29).

Source of the design: the Maya / Zara launcher hand-off (maya-lt docs, 2026-11-29), changes 1, 2, 3 and 5:
  create -> wait READY -> SPEED GATE -> wait the on-pod proof -> HOST LINK -> wait (cap / idle / money) -> pull the
  evidence -> terminate by id and confirm it is gone.  A slow machine is thrown away and another one is taken.
Every exit path (normal, error, kill) removes the pod. Run it as a background task; never detach it.

Lines other tools may grep:  REFUSED | READY | SLOW HOST | HOST LINK: | LIVE ENDED | >> DONE pod gone | >> WARNING
Exit: 0 ended clean, 2 refused (keys / money), 3 never ready or proof failed, 4 could not confirm the pod gone (LOOK at
  the RunPod console / `nova_play.py mine`), 5 every machine was slow, 130 stopped.
LAUNCHER TRUTH (2026-11-29): "gone" = the id is absent from a real pod list on two reads 10 s apart (nova_final_ctl.confirm_gone);
  an unreadable list never counts. The evidence is always pulled BEFORE the delete.

Env (all optional): NF_BRANCH, NF_LIVE2, NF_LEAD, DITTO_PRIME, NF_PROOF_LANG ... as nova_play.py;
  NF_MIN_BALANCE   stop and refuse under this RunPod balance (a spending cap for one piece of work)
  NF_IDLE_MIN      nobody on the page for this long = stop (default 15)
  NF_GPU           comma list of RunPod GPU ids to ask for instead of the RTX 4090
  NF_SPEED_LATE / NF_SPEED_UNDER / NF_SPEED_P95   speed gate limits (defaults below)
"""
import json, os, re, signal, sys, time, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ.setdefault("NF_FLOOR", "1")            # this launcher has its own money rule (NF_MIN_BALANCE)
os.environ.setdefault("NF_SKIP_W", "1"); os.environ.setdefault("NF_GAMES", "")
os.environ.setdefault("NF_MIN_VCPU", "16")
_argv = sys.argv[1:]; sys.argv = [sys.argv[0], "noop"]
import nova_play as P                              # patches nova_final_ctl for the live RunPod API
C = P.C

SHA = _argv[0] if _argv else ""
CAP = float(_argv[1]) if len(_argv) > 1 else 45.0
TRIES = int(_argv[2]) if len(_argv) > 2 else 3
IDLE = float(os.environ.get("NF_IDLE_MIN", "15"))
MINBAL = float(os.environ.get("NF_MIN_BALANCE", "3.0"))
# SPEED GATE limits, from Nova's own measured boots on this build (docs/NOVA-LAUNCHER.md):
#   good  2026-11-28 03:54  p95 129 ms, late 0/116, underruns 0     good  11-22  p50 131, late 1/110, underruns 1
#   bad   2026-11-29 03:15  p95 798 ms, late 18/97, underruns 56  (Refael: voice and lips flicker)
#   bad   2026-11-29 03:03  p95 4092 ms, late 28/30, underruns 200 (greeting 8 s late)
#   grey  2026-11-28 03:34  p95 556 ms, late 8/103, underruns 22   -> refused too [CLI-FILL: limits sit between good and grey]
LIM_LATE = int(os.environ.get("NF_SPEED_LATE", "3")); LIM_UNDER = int(os.environ.get("NF_SPEED_UNDER", "4"))
LIM_P95 = float(os.environ.get("NF_SPEED_P95", "300"))
NEED = ("RUNPOD_API_KEY", "OPENAI_API_KEY", "LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET")   # MAYA_ASSETS_TOKEN is empty here and the fast boot (volume) runs without it
UA = {"User-Agent": "nova-final/1.0"}             # the RunPod proxy answers 403 to Python's default User-Agent
POD = {"id": None, "t0": 0.0, "note": "", "unconfirmed": []}
DOCS = os.environ.get("NF_MACHINES_DOC") or os.path.join(HERE, "..", "..", "docs", "MACHINES.md")   # 2026-12-12: a run may log elsewhere
# NOVA-MULTI (2026-12-03, docs/NOVA-MULTI-2026-12-03.md): NF_MULTI=<N> = one pod, N children. The pod plays its own proof
# (tools/pod/nova_multi.py: N simulated children at once); this launcher waits for it, pulls the files and closes the pod.
# NF_MULTI_STAY=1: after the proof the N seats stay up for real players - one link, `s=auto` gives each child a free seat.
MULTI = int(os.environ.get("NF_MULTI", "0") or 0)


def say(*a): print(*a, flush=True)


def get(url, t=20, head=False):
    r = urllib.request.Request(url, headers=UA, method="HEAD" if head else "GET")
    with urllib.request.urlopen(r, timeout=t) as f:
        return f.headers if head else f.read().decode("utf-8", "replace")


def base(port=8099): return f"https://{POD['id']}-{port}.proxy.runpod.net"


def stages():
    try: return get(base() + "/STAGES")
    except Exception: return ""


def machine_row(verdict, speed):
    """One row per machine, so bad host types can be read off a table later."""
    st = stages(); boot = re.search(r"boot \(watchdog[^\n]*", st)
    row = f"| {time.strftime('%Y-%m-%d %H:%M', time.gmtime())} | {POD['id']} | {(boot.group(0) if boot else '?')[:70]} | {speed} | {verdict} |\n"
    try:
        new = not os.path.exists(DOCS)
        with open(DOCS, "a", encoding="utf8") as f:
            if new: f.write("# Machines Nova was given (nova_go.py)\n\n| UTC | pod | boot line | speed | verdict |\n|---|---|---|---|---|\n")
            f.write(row)
    except Exception as e: say("machines table:", str(e)[:80])


def kill_pod(why):
    """Pull the evidence, delete by id, confirm gone. Safe to call twice."""
    pid, POD["id"] = POD["id"], None
    if not pid: return True
    say(f">> {why} -- closing pod {pid} after {(time.time() - POD['t0']) / 60:.1f} min")
    try:
        d = os.path.join(os.environ.get("NF_EVIDENCE", "/home/claude/work"), "go-" + pid)
        idx = ""
        for _k in range(4):                                   # 2026-12-14: one proxy hiccup lost a whole run's evidence - retry
            try: idx = get(f"https://{pid}-8099.proxy.runpod.net/", 30); break
            except Exception as _e: say(">> evidence index try", _k + 1, "failed:", str(_e)[:80]); time.sleep(8)
        files = ["STAGES", "rtlk.log", "A.log", "speed_face.json"] + (["cap_soulx.json", "cap_ditto.json", "cap_nvsmi.csv", "cap.log", "boot.log", "load.txt"] + sorted(set(re.findall(r'cap_[0-9a-z_]+\.log', idx))) if os.environ.get("NF_CAP_TEST") == "1" else []) + (["cface.log", "cface-page.json", "cface-console.log", "cface.mp4", "pub-face_published_cface.mp4", "face.log", "boot.log"] + sorted(set(re.findall(r'(cface-[0-9A-Za-z_.-]+\.png)', idx))) if os.environ.get("NF_CFACE") == "1" else []) + (["ab.log", "ab_runs.json", "face.log", "boot.log", "ab_face_end.json", "ab_ditto_end.json", "load.txt"] + sorted(set(re.findall(r'((?:ab|A|B|C|pub|nova-final-run)-[0-9A-Za-z_.-]+\.(?:png|json|log|mp4))', idx))) if os.environ.get("NF_AB") == "1" else []) + (["multi.log", "multi_runs.json", "boot.log", "load.txt"] + sorted(set(re.findall(r'((?:m-[0-9A-Za-z_.-]+|rtlk_s\d|face_s\d)\.(?:png|json|log|mp4))', idx))) if MULTI else []) + sorted(set(re.findall(r'(play-[0-9a-z-]+\.mp4|A-[0-9a-z-]+\.png|nova-final-run\.mp4|energy-proof[0-9a-z.-]*\.(?:mp4|png|json|log))', idx)))
        if os.environ.get('NF_PROOF_PAGE') == 'own':   # ENERGY OWN (2026-12-06): the proof, the bakes, the brain + face logs
            files += ['own-bake.log', 'own-proof.log', 'own-proof.mp4', 'own-proof-page.json', 'own_face_end.json', 'face.log', 'boot.log', 'kid_ready.wav'] + sorted(set(re.findall(r'(own-proof-[0-9a-z-]+\.png)', idx)))
            try: files += ['own-bake/' + f for f in sorted(set(re.findall(r'([a-z_]+\.mp4|bake\.json)', get(f'https://{pid}-8099.proxy.runpod.net/own-bake/', 20))))]
            except Exception as e: say('own-bake listing:', str(e)[:80])
        if os.environ.get('NF_PROOF_PAGE') == 'energy4':   # ENERGY DANCE v4 (2026-12-07): the proof, the brain + face logs
            files += ['e4-proof.log', 'e4-proof.mp4', 'e4-proof-page.json', 'e4_face_end.json', 'e4_ditto_end.json', 'face.log', 'boot.log', 'kid_ready.wav', 'kid_name.wav', 'kid_chat.wav', 'speed_ditto.json'] + sorted(set(re.findall(r'(e4-proof-[0-9a-z-]+\.png)', idx)))
        if os.environ.get('NF_PROOF_PAGE') == 'energy5':   # ENERGY DANCE v5 (2026-12-07): the proof, the brain + face logs
            files += ['e5-proof.log', 'e5-proof.mp4', 'e5-proof-page.json', 'face.log', 'boot.log', 'kid_ready.wav', 'kid_name.wav', 'kid_chat.wav', 'speed_ditto.json', 'rtlk_copy.log', 'e5_face_end.json', 'e5_finish.json', 'face/face_published_e5proof.mp4'] + sorted(set(re.findall(r'(e5-proof-[0-9a-z-]+\.png|face_live\d+\.json|finish_live\d+\.json)', idx))) + ['face/' + f for f in sorted(set(re.findall(r'(face_published_live\d+\.mp4)', get(f'https://{pid}-8099.proxy.runpod.net/face/', 20))))]
        if os.environ.get('NF_PROOF_PAGE') == 'lip6':   # ENERGY DANCE v6 STEP 1 (2026-12-12): the Ditto lip + speed test of the studio body
            files += ['lip6.log', 'lip6_offline.json', 'lip6_face_end.json', 'lip6_ditto_end.json', 'lip6_finish.json', 'speed_ditto.json', 'ditto_burst.json', 'face.log', 'boot.log', 'ditto/ditto_server.log', 'ditto_up.log'] + sorted(set(re.findall(r'(lip6-[0-9a-zA-Z_-]+\.mp4)', idx)))
        if os.environ.get('NF_PROOF_PAGE') == 'energy7':   # ENERGY DANCE v7 (2026-12-13): the QA runs, the brain + face logs
            files += ['e7-proof.log', 'e7_face_end.json', 'e7_ditto_end.json', 'face.log', 'boot.log', 'rtlk_copy.log', 'speed_ditto.json', 'kid_name.wav', 'kid_chat.wav', 'kid_ready.wav'] + sorted(set(re.findall(r'(e7-qa-[0-9a-z-]+\.(?:png|mp4|json))', idx))) + ([] if os.environ.get('NF_NOFACE_PULL') == '1' else ['face/' + f for f in sorted(set(re.findall(r'(wide_published_e7s\d+\.mp4)', get(f'https://{pid}-8099.proxy.runpod.net/face/', 20))))])   # NF_NOFACE_PULL=1: a flow-only run on a tight disk
        if os.environ.get('NF_PROOF_PAGE') == 'energy6':   # ENERGY DANCE v6 (2026-12-12): the proof, the brain + face logs, the face server's own recordings
            files += ['e6-proof.log', 'e6-proof.mp4', 'e6-proof-page.json', 'e6_face_end.json', 'e6_ditto_end.json', 'e6_finish.json', 'face.log', 'boot.log', 'rtlk_copy.log', 'speed_ditto.json', 'kid_name.wav', 'kid_chat.wav', 'kid_ready.wav', 'pub-wide_published_e6proof.mp4', 'pub-face_published_e6proof.mp4'] + sorted(set(re.findall(r'(e6-proof-[0-9a-z-]+\.png|e6-qa-[0-9a-z-]+\.(?:png|mp4|json))', idx)))
        C.pull(pid, d, files); say(">> evidence in", d)
    except Exception as e: say(">> evidence not pulled:", type(e).__name__, str(e)[:200])
    ok = False
    for _ in range(3):
        try: ok = C.terminate(pid)
        except Exception as e: say(">> terminate error:", str(e)[:100])
        if ok: break
        time.sleep(5)
    if not ok: POD["unconfirmed"].append(pid)
    say(">> DONE pod gone" if ok else ">> WARNING pod NOT CONFIRMED GONE: " + pid + " (exit 4)")
    return ok


def finish(code):
    """every exit goes through here: a pod that was not confirmed gone turns any exit into 4"""
    if POD["unconfirmed"]: say(">> WARNING not confirmed gone:", ", ".join(POD["unconfirmed"]), "-- exit 4"); sys.exit(4)
    sys.exit(code)


def bye(code, why):
    kill_pod(why); finish(code)


def on_signal(*_): bye(130, "stopped by signal")


def one_machine():
    """Returns 0 (ended clean), 3 (never ready / proof failed) or 5 (slow machine)."""
    C.create(SHA)
    mine = [p for p in C.pods() if p.get("name") == C.NAME]
    if not mine: say("FAILED: created but not listed"); return 3
    POD["id"], POD["t0"] = mine[0]["id"], time.time()
    say("pod", POD["id"], "| watchdog on the pod", os.environ.get("NF_WATCH_MIN"), "min")

    if os.environ.get("NF_CAP_TEST") == "1":                                    # NOVA-CAPACITY (2026-12-03): no face server, no "she talks" proof -
        seen = False                                                            # wait for the pod's capacity test, pull its files, close the pod
        while time.time() - POD["t0"] < CAP * 60:
            st = stages()
            if "cap: start" in st and not seen: seen = True; say("CAP TEST started", f"after {(time.time() - POD['t0']) / 60:.1f} min")
            if "cap: done" in st or "FAILED: Ditto not ready" in st: break
            if not seen and time.time() - POD["t0"] > 14 * 60: machine_row("never ready (14 min)", "-"); kill_pod("FAILED before the capacity test (14 min)"); return 3
            time.sleep(15)
        machine_row("capacity test " + ("done" if "cap: done" in stages() else "NOT finished"), "see docs/NOVA-CAPACITY-2026-12-03.md")
        kill_pod("CAP TEST ended"); return 0
    if os.environ.get("NF_ENERGY_PROOF") == "1":                                # ENERGY DANCE PROOF (2026-12-06): the pod's Chrome plays /beta/energy,
        seen = False                                                            # its session log lands on the volume; wait, pull, close
        while time.time() - POD["t0"] < CAP * 60:
            st = stages()
            if "energy: start" in st and not seen: seen = True; say("ENERGY PROOF started", f"after {(time.time() - POD['t0']) / 60:.1f} min")
            if "energy: done" in st: break
            if not seen and time.time() - POD["t0"] > 14 * 60: machine_row("never ready (14 min)", "-"); kill_pod("FAILED before the energy proof (14 min)"); return 3
            time.sleep(15)
        st = stages(); m = re.search(r"energy: exit (\d+)[^\n]*", st); say(m.group(0) if m else "energy proof: no exit line")
        machine_row("energy proof " + ("done" if "energy: done" in st else "NOT finished"), "see docs/NOVA-ENERGY-DANCE-2-2026-12-06.md")
        kill_pod("ENERGY PROOF ended"); return 0 if (m and m.group(1) == "0") else 3
    if os.environ.get("NF_PROOF_PAGE") == "energy4":                            # ENERGY DANCE v4 (2026-12-07): the pod's Chrome plays /beta/energy4 with
        seen = False                                                            # her live brain + live Ditto body; wait, pull, close
        while time.time() - POD["t0"] < CAP * 60:
            st = stages()
            if "e4: start" in st and not seen: seen = True; say("E4 PROOF started", f"after {(time.time() - POD['t0']) / 60:.1f} min", (re.findall(r"speed: [^\n]*", st) or [""])[-1][:200])
            if "e4: done" in st or "FAILED: Ditto not ready" in st: break
            if not seen and time.time() - POD["t0"] > 20 * 60: machine_row("never ready (20 min)", "-"); kill_pod("FAILED before the e4 proof (20 min)"); return 3
            time.sleep(15)
        st = stages(); m = re.search(r"e4: exit (\d+)[^\n]*", st); say(m.group(0) if m else "e4 proof: no exit line")
        machine_row("e4 proof " + ("done" if "e4: done" in st else "NOT finished"), "see docs/NOVA-ENERGY-DANCE-v4-2026-12-07.md")
        kill_pod("E4 PROOF ended"); return 0 if (m and m.group(1) == "0") else 3
    if os.environ.get("NF_PROOF_PAGE") == "energy6":                            # ENERGY DANCE v6 (2026-12-12): the pod's Chrome plays /beta/energy6; no link
        seen = False
        while time.time() - POD["t0"] < CAP * 60:
            st = stages()
            if "e6: start" in st and not seen: seen = True; say("E6 PROOF started", f"after {(time.time() - POD['t0']) / 60:.1f} min", (re.findall(r"speed: [^\n]*", st) or [""])[-1][:200])
            m6 = re.search(r"speed: (\{[^\n]*\})", st)                           # 2026-12-12: the speed gate for this proof too (pod bla1v910s5ny3o:
            if m6 and not POD.get("e6speed"):                                     # p50 8.7 s per chunk, 150 underruns - the whole proof was void)
                POD["e6speed"] = True
                try: sp = json.loads(m6.group(1).replace("'", '"'))
                except Exception: sp = {}
                line6 = f"p95 {sp.get('wide_render_ms_p95')} ms, late {sp.get('wide_chunks_late')}/{sp.get('wide_chunks')}, underruns {sp.get('underruns')}"; say("speed gate:", line6)
                if (sp.get("wide_render_ms_p95") or 0) > LIM_P95 or (sp.get("wide_chunks_late") or 0) > LIM_LATE or (sp.get("underruns") or 0) > LIM_UNDER:
                    machine_row("SLOW, thrown away", line6); kill_pod("SLOW HOST -- e6 proof void, another machine"); POD.pop("e6speed", None); return 5
            if "e6: done" in st or "FAILED: Ditto not ready" in st: break
            if not seen and time.time() - POD["t0"] > 20 * 60: machine_row("never ready (20 min)", "-"); kill_pod("FAILED before the e6 proof (20 min)"); return 3
            time.sleep(15)
        st = stages(); m = re.search(r"e6: exit (\d+)[^\n]*", st); say(m.group(0) if m else "e6 proof: no exit line")
        machine_row("e6 proof " + ("done" if "e6: done" in st else "NOT finished"), "see docs/NOVA-ENERGY-DANCE-v6-2026-12-12.md")
        kill_pod("E6 PROOF ended"); return 0 if (m and m.group(1) == "0") else 3
    if os.environ.get("NF_PROOF_PAGE") == "energy7":                            # ENERGY DANCE v7 (2026-12-13): the pod's Chrome plays /beta/energy7 + /beta/freeze4
        seen = False                                                            # under cafe noise / a weak network / typed turns; no link, ever
        while time.time() - POD["t0"] < CAP * 60:
            st = stages()
            if "e7: start" in st and not seen: seen = True; say("E7 PROOF started", f"after {(time.time() - POD['t0']) / 60:.1f} min", (re.findall(r"speed: [^\n]*", st) or [""])[-1][:200])
            m7 = re.search(r"speed: (\{[^\n]*\})", st)                           # the speed gate (the slow-host reject), as energy6
            if m7 and not POD.get("e7speed"):
                POD["e7speed"] = True
                try: sp = json.loads(m7.group(1).replace("'", '"'))
                except Exception: sp = {}
                line7 = f"p95 {sp.get('wide_render_ms_p95')} ms, late {sp.get('wide_chunks_late')}/{sp.get('wide_chunks')}, underruns {sp.get('underruns')}"; say("speed gate:", line7)
                if (sp.get("wide_render_ms_p95") or 0) > LIM_P95 or (sp.get("wide_chunks_late") or 0) > LIM_LATE or (sp.get("underruns") or 0) > LIM_UNDER:
                    machine_row("SLOW, thrown away", line7); kill_pod("SLOW HOST -- e7 proof void, another machine"); POD.pop("e7speed", None); return 5
            if "e7: done" in st or "FAILED: Ditto not ready" in st: break
            if not seen and time.time() - POD["t0"] > 20 * 60: machine_row("never ready (20 min)", "-"); kill_pod("FAILED before the e7 proof (20 min)"); return 3
            if int(time.time() - POD["t0"]) % 300 < 15:
                try:
                    bal, _ = C.balance()
                    if bal is not None and float(bal) < MINBAL: kill_pod(f"E7 PROOF STOPPED: balance {float(bal):.2f} under the cap {MINBAL:.2f}"); return 0
                except Exception: pass
            time.sleep(15)
        st = stages(); m = re.search(r"e7: exit (\d+)[^\n]*", st); say(m.group(0) if m else "e7 proof: no exit line")
        machine_row("e7 proof " + ("done" if "e7: done" in st else "NOT finished"), "see docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md")
        # 2026-12-14 NF_E7_LIVE=1 (Refael: "let run live"): the proof PASSED -> the founder's own link to the same pod, then the
        # usual cap / idle stop. A failed proof never gets a link.
        if os.environ.get("NF_E7_LIVE") == "1" and m and m.group(1) == "0":
            q = os.environ.get("E7_EXTRA_Q", "")
            say("HOST LINK:\n" + base(8765) + "/beta/energy7" + ("?" + q if q else ""))
            say(f"stays on up to {CAP:.0f} min; stops by itself after {IDLE:.0f} min with nobody on the page")
            seen_t, size = time.time(), -1
            while time.time() - POD["t0"] < CAP * 60:
                time.sleep(30)
                try:
                    n = int(get(base() + "/rtlk.log", 15, head=True).get("Content-Length") or 0)
                    if n != size: size, seen_t = n, time.time()
                except Exception: pass
                if time.time() - seen_t > IDLE * 60: break
            say("LIVE ENDED")
        kill_pod("E7 PROOF ended"); return 0 if (m and m.group(1) == "0") else 3
    if os.environ.get("NF_PROOF_PAGE") == "lip6":                               # ENERGY DANCE v6 STEP 1 (2026-12-12): no browser, no link - wait, pull, close
        seen = False
        while time.time() - POD["t0"] < CAP * 60:
            st = stages()
            if "lip6: offline start" in st and not seen: seen = True; say("LIP6 started", f"after {(time.time() - POD['t0']) / 60:.1f} min")
            if "lip6: done" in st or "FAILED: Ditto not ready" in st: break
            if not seen and time.time() - POD["t0"] > 20 * 60: machine_row("never ready (20 min)", "-"); kill_pod("FAILED before the lip6 test (20 min)"); return 3
            time.sleep(15)
        st = stages(); say((re.findall(r"speed: [^\n]*", st) or ["no speed line"])[-1][:200]); say((re.findall(r"lip6: [^\n]*", st) or ["no lip6 line"])[-1][:300])
        machine_row("lip6 test " + ("done" if "lip6: done" in st else "NOT finished"), "see docs/NOVA-ENERGY-DANCE-v6-2026-12-12.md")
        kill_pod("LIP6 TEST ended"); return 0 if "lip6: done" in st else 3
    if os.environ.get("NF_PROOF_PAGE") == "energy5":                            # ENERGY DANCE v5 (2026-12-07): the pod's Chrome plays /beta/energy5;
        seen = False                                                            # NF_E5_STAY=1 + a passing proof = the pod stays up for the founder's live play
        while time.time() - POD["t0"] < CAP * 60:
            st = stages()
            if "e5: start" in st and not seen: seen = True; say("E5 PROOF started", f"after {(time.time() - POD['t0']) / 60:.1f} min", (re.findall(r"speed: [^\n]*", st) or [""])[-1][:200])
            if "e5: done" in st or "FAILED: Ditto not ready" in st: break
            if not seen and time.time() - POD["t0"] > 20 * 60: machine_row("never ready (20 min)", "-"); kill_pod("FAILED before the e5 proof (20 min)"); return 3
            time.sleep(15)
        st = stages(); m = re.search(r"e5: exit (\d+)[^\n]*", st); say(m.group(0) if m else "e5 proof: no exit line")
        machine_row("e5 proof " + ("done" if "e5: done" in st else "NOT finished"), "see docs/NOVA-ENERGY-DANCE-v5-2026-12-07.md")
        ok = bool(m and m.group(1) == "0")
        if os.environ.get("NF_E5_SMOKE") == "1" and m: ok = True; say("SMOKE: the short proof ran (exit " + m.group(1) + ") - the pod serves the page")
        if not (ok and os.environ.get("NF_E5_STAY") == "1"): kill_pod("E5 PROOF ended"); return 0 if ok else 3
        say("PROOF FILES: " + base() + "/e5-proof.mp4")
        say("HOST LINK:\n" + base(8765) + "/beta/energy5")
        say(f"stays on up to {CAP:.0f} min from boot; stops by itself after {IDLE:.0f} min with nobody on the page")
        seen_t, size = time.time(), -1
        while time.time() - POD["t0"] < CAP * 60:
            time.sleep(30)
            try:
                n = int(get(base() + "/rtlk.log", 15, head=True).get("Content-Length") or 0)
                if n != size: size, seen_t = n, time.time()
            except Exception: pass
            if os.path.exists(os.environ.get("NF_STOP_FILE", "/nonexistent-stop")): kill_pod("LIVE ENDED: stop file"); return 0
            if time.time() - seen_t > IDLE * 60: kill_pod(f"LIVE ENDED: nobody for {IDLE:.0f} min"); return 0
        kill_pod(f"LIVE ENDED: cap {CAP:.0f} min"); return 0
    if os.environ.get("NF_PROOF_PAGE") == "own":                                # ENERGY OWN (2026-12-06): bake her close-up on the pod, then the pod's
        seen = False                                                            # Chrome plays /beta/energy-own with her live brain + face; wait, pull, close
        while time.time() - POD["t0"] < CAP * 60:
            st = stages()
            if "own: bake start" in st and not seen: seen = "bake"; say("OWN BAKE started", f"after {(time.time() - POD['t0']) / 60:.1f} min")
            if "own: start" in st and seen != "proof": seen = "proof"; say("OWN PROOF started", f"after {(time.time() - POD['t0']) / 60:.1f} min")
            if "own: done" in st or "FAILED: Ditto not ready" in st: break
            if seen != "proof" and time.time() - POD["t0"] > 24 * 60: machine_row("never ready (24 min)", "-"); kill_pod("FAILED before the own proof (24 min)"); return 3
            time.sleep(15)
        st = stages(); m = re.search(r"own: exit (\d+)[^\n]*", st); say(m.group(0) if m else "own proof: no exit line")
        machine_row("own proof " + ("done" if "own: done" in st else "NOT finished"), "see docs/NOVA-ENERGY-OWN-2026-12-06.md")
        kill_pod("OWN PROOF ended"); return 0 if (m and m.group(1) == "0") else 3
    if MULTI:                                                                   # NOVA-MULTI: a SoulX-only pod has no Ditto speed line -
        seen = False                                                            # ready = the pod's multi proof started (16 min, slow image boots included)
        while time.time() - POD["t0"] < CAP * 60:
            st = stages()
            if "multi: start" in st and not seen: seen = True; say("MULTI started", f"after {(time.time() - POD['t0']) / 60:.1f} min")
            if "multi: done" in st: break
            if not seen and time.time() - POD["t0"] > float(os.environ.get("NF_MULTI_READY_MIN", "16")) * 60:
                machine_row("never ready (16 min)", "-"); kill_pod("FAILED before the multi proof (16 min)"); return 3
            time.sleep(15)
        st = stages(); done = "multi: done" in st
        machine_row(f"multi {MULTI} children: proof " + ("done" if done else "NOT finished"), "see docs/NOVA-MULTI-2026-12-03.md")
        if done and os.environ.get("NF_MULTI_STAY") == "1" and "multi: staying up" in st:
            lang = os.environ.get("NF_PROOF_LANG", "en")
            say("HOST LINK (one link for every child; each gets a free seat, a full pod says so on the page):\n" + base(8765) + f"/beta/freeze4?lang={lang}&s=auto")
            seen_t, size = time.time(), -1
            while time.time() - POD["t0"] < CAP * 60:                           # cap / nobody on any seat for NF_IDLE_MIN
                time.sleep(30); n = 0
                for k in range(1, MULTI + 1):
                    try: n += int(get(base() + f"/rtlk_s{k}.log", 15, head=True).get("Content-Length") or 0)
                    except Exception: pass
                if n != size: size, seen_t = n, time.time()
                if time.time() - seen_t > IDLE * 60: kill_pod(f"LIVE ENDED: nobody for {IDLE:.0f} min"); return 0
            kill_pod(f"LIVE ENDED: cap {CAP:.0f} min"); return 0
        kill_pod("MULTI proof ended"); return 0 if done else 3
    speed = None
    while time.time() - POD["t0"] < 14 * 60:                                   # 1) READY = the pod measured its own speed
        st = stages()
        if "google-chrome: command not found" in st:                            # 2026-12-03 pod cmey7h4nbq7wx9: the package install failed (a lock on the
            machine_row("boot broken (no Chrome installed)", "-"); kill_pod("BROKEN BOOT: Chrome was not installed -- another machine"); return 5   # shared cache): no proof can run
        m = re.search(r"speed: (\{[^\n]*\})", st)
        if m:
            try: speed = json.loads(m.group(1).replace("'", '"'))
            except Exception: speed = {}
            break
        time.sleep(10)
    if speed is None: machine_row("never ready (14 min)", "-"); kill_pod("FAILED before READY (14 min)"); return 3
    say("READY", time.strftime("%H:%M:%S", time.gmtime()), f"after {(time.time() - POD['t0']) / 60:.1f} min")

    late, n, under = speed.get("wide_chunks_late"), speed.get("wide_chunks"), speed.get("underruns")   # 2) SPEED GATE
    p95 = speed.get("wide_render_ms_p95")
    line = f"p95 {p95} ms, late {late}/{n}, underruns {under}"
    say(f"speed gate: {line} (limits: p95 {LIM_P95:.0f}, late {LIM_LATE}, underruns {LIM_UNDER})")
    if None in (late, under, p95): say("speed gate: no numbers -- not blocking")
    elif late > LIM_LATE or under > LIM_UNDER or p95 > LIM_P95:
        machine_row("SLOW, thrown away", line); kill_pod("SLOW HOST -- the link is NOT sent"); return 5
    if os.environ.get("NF_CFACE") == "1":                                       # INTRO C picture check (2026-12-03): no brain session, no link
        while time.time() - POD["t0"] < CAP * 60:
            st = stages()
            if "cface: done" in st: break
            time.sleep(10)
        machine_row("OK (intro C picture check " + ("done" if "cface: done" in stages() else "NOT finished") + ")", line)
        kill_pod("CFACE TEST ended"); return 0
    if os.environ.get("NF_AB") == "1":                                          # INTRO A/B (2026-12-03): the pod plays both arms itself -
        while time.time() - POD["t0"] < CAP * 60:                               # wait for it, pull the files, close the pod (no link)
            st = stages()
            if "ab: done" in st: break
            time.sleep(15)
        machine_row("OK (intro A/B " + ("done" if "ab: done" in stages() else "NOT finished") + ")", line)
        kill_pod("AB TEST ended"); return 0

    while time.time() - POD["t0"] < 22 * 60:                                   # 3) the on-pod proof (her own browser plays)
        try:
            a = json.loads(get(base() + "/A_finish.json"))
            idx = get(base() + "/")
            if a.get("code") != 0 or "A-unexpected-banner" in idx or "A-5-ending-wide.png" not in idx:
                machine_row("proof FAILED", line); kill_pod(f"FAILED: on-pod proof (code {a.get('code')}, banner {'A-unexpected-banner' in idx})"); return 3
            break
        except Exception: time.sleep(10)
    else: machine_row("proof never finished", line); kill_pod("FAILED: proof never finished"); return 3
    machine_row("OK", line)

    lang = os.environ.get("NF_PROOF_LANG", "en")
    say("HOST LINK:\n" + base(8765) + f"/beta/freeze4?lang={lang}")              # 4) the link, only now
    say(f"stays on up to {CAP:.0f} min; stops by itself after {IDLE:.0f} min with nobody on the page")

    seen, size = time.time(), -1                                                # 5) wait: cap / idle / money
    while time.time() - POD["t0"] < CAP * 60:
        time.sleep(30)
        try:
            n = int(get(base() + "/rtlk.log", 15, head=True).get("Content-Length") or 0)   # the brain log grows while a page is open
            if n != size: size, seen = n, time.time()
        except Exception: pass
        if time.time() - seen > IDLE * 60: kill_pod(f"LIVE ENDED: nobody for {IDLE:.0f} min"); return 0
        if int(time.time() - POD["t0"]) % 300 < 30:
            try:
                bal, _ = C.balance()
                if bal is not None and float(bal) < MINBAL: kill_pod(f"LIVE ENDED: balance {float(bal):.2f} under the cap {MINBAL:.2f}"); return 0
            except Exception: pass
    kill_pod(f"LIVE ENDED: cap {CAP:.0f} min"); return 0


def main():
    if len(SHA) != 40: say("usage: nova_go.py <full 40-char commit> [cap_minutes=45] [tries=3]"); sys.exit(2)
    missing = [k for k in NEED if not C.K.get(k)]                               # fail at $0 and name the key
    if missing: say("REFUSED: missing keys", missing); sys.exit(2)
    try:                                                                        # an empty OpenAI account = she cannot speak (2026-11-28)
        if os.environ.get("NF_CFACE") == "1": raise RuntimeError("skipped: the picture check uses no voice model")   # 2026-12-03
        r = urllib.request.Request("https://api.openai.com/v1/chat/completions", method="POST", data=json.dumps({"model": "gpt-4o-mini", "max_tokens": 1, "messages": [{"role": "user", "content": "hi"}]}).encode(),
                                   headers={"Authorization": "Bearer " + C.K["OPENAI_API_KEY"], "Content-Type": "application/json"})
        urllib.request.urlopen(r, timeout=30).read()
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        if "insufficient_quota" in body or "credit" in body:
            # NOVA-MULTI: MULTI_ENGINE_ONLY=1 is the one run that needs no voice (the face engines alone) - said, never silent
            if not (MULTI and os.environ.get("MULTI_ENGINE_ONLY") == "1"): say("REFUSED: the OpenAI account has no credit -- top up first"); sys.exit(2)
            say(">> NOTE the OpenAI account has no credit: this is an ENGINE-ONLY run (no child, no voice)")
        say("openai check:", e.code, "(not blocking)")
    except Exception as e: say("openai check:", str(e)[:80], "(not blocking)")
    os.environ["NF_WATCH_MIN"] = str(int(CAP + 30))                             # the pod's own stop: after the launcher's
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(s, on_signal)
    rc = 5
    for k in range(1, TRIES + 1):
        bal, _ = C.balance()
        if bal is None and os.environ.get("NF_BALANCE_ASSUMED"):   # 2026-12-07: this key's GraphQL answers 401; the balance read elsewhere is passed in and said
            bal = float(os.environ["NF_BALANCE_ASSUMED"]); say(f"balance lookup failed (GraphQL 401) - using the balance read elsewhere: {bal:.2f}")
        if bal is None or float(bal) < MINBAL + 0.25: say(f"REFUSED: RunPod balance {bal} under {MINBAL + 0.25:.2f} (cap {MINBAL:.2f} + one boot)"); sys.exit(2)
        say(f"nova_go: try {k} of {TRIES} | balance {float(bal):.2f} | commit {SHA[:8]}")
        try: rc = one_machine()
        except SystemExit as e:
            msg = str(e); kill_pod("create stopped: " + msg[:120]); say(msg[:200]); finish(2 if "REFUSED" in msg else 3)
        except Exception as e:
            say(f"FAILED: {type(e).__name__}: {str(e)[:160]}")           # said even when no pod exists yet (2026-12-03: a create error ended silently)
            kill_pod(f"FAILED: {type(e).__name__}: {str(e)[:160]}"); finish(3)
        if rc != 5: finish(rc)
        say(f"slow machine on try {k} -> another one"); time.sleep(5)
    say("every machine was slow"); finish(5)


if __name__ == "__main__": main()
