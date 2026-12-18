#!/usr/bin/env python3
"""NOVA GO - the commercial launcher (Refael 2026-12-16: "a launcher that is not dependent on LLM mistakes").
Every rule that was once a choice is now CODE:
  up          boots the pod with the ONE correct flag set (the 2026-12-16 01:10 pod booted without NF_LEAD and she chatted
              free for 15 wasted minutes - impossible here: the flags are constants).
  check POD   hands out a link ONLY after code has verified: lead mode on, lips engine ready, face server answering,
              the page really serving SCRIPT16 v2, render speed in real time. Anything missing = NO LINK.
  report POD  the truth table of a play: each turn's words, whether her sound REALLY played, reply time from the child's
              last word (clock law). A made answer with no sound = FAILED-AUDIO, printed, never hidden.
  stop POD    terminates and then PROVES the pod is dead (2026-12-17: nova_play printed 'Terminated' twice while the pod
              kept serving; only a direct v2 DELETE killed it - so stop() polls until the proxy really dies).
Needs: RUNPOD_API_PY (runpod_api.py path) + FREEZE4_ENV/.maya keys for up/stop. check/report need only the network.
"""
import json, os, re, ssl, subprocess, sys, time, urllib.request
_CA = os.environ.get("SSL_CERT_FILE") or "/root/.ccr/ca-bundle.crt"      # the session proxy's CA: curl knows it, python must be told
_CTX = ssl.create_default_context(cafile=_CA) if os.path.exists(_CA) else ssl.create_default_context()
HERE = os.path.dirname(os.path.abspath(__file__))
FLAGS = dict(NF_MIN_VCPU=os.environ.get("NF_MIN_VCPU", "16"), NF_LIVE2="1", NF_LEAD="1", NF_SKIP_W="1", NF_SKIP_A="1", NF_WATCH_MIN="55",
             NF_VOLUME="pqbavl4mct", NF_VOLUME_DC="EU-RO-1", NF_BRANCH=os.environ.get("NF_BRANCH", "nova-polish"), NF_FLOOR="0.2")
# the robot child (tools/pod/s16_robot.py): NF_S16_ROBOT=1 nova_go.py up -> the pod plays the intro itself and measures her before any human does
FLAGS.update({k: os.environ[k] for k in ("NF_S16_ROBOT", "S16_ROBOT_ONLY", "S16_ROBOT_REC", "NF_WATCH_MIN", "FACE_ENC_FIX", "FACE_VIDEO_CODEC", "WIDE_MAX_BITRATE", "FACE_MAX_BITRATE") if k in os.environ})
UA = {"User-Agent": "nova-final/1.0"}
def http(url, t=15, head=None):
    head = dict(UA, **(head or {}))                                   # the RunPod proxy 403s python's default name (known trap)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=head or {}), timeout=t, context=_CTX) as r: return r.status, r.read().decode("utf-8", "replace")
    except Exception as e: return 0, str(e)[:80]
def sh(cmd, env=None):
    e = dict(os.environ); e.update(env or {})
    return subprocess.run(cmd, cwd=HERE, env=e, capture_output=True, text=True, timeout=320).stdout.strip()
def preflight(sha):
    if subprocess.run([sys.executable, os.path.join(HERE, "s16_check.py")]).returncode != 0: sys.exit("PREFLIGHT: laws broken - no pod")
    st, body = http(f"https://raw.githubusercontent.com/dsbeauty01-web/dance-project/{sha}/beta/freeze4.html", 30)
    if st != 200 or "v4 logic pass" not in body or "createFreezeGame({ tune, pace: { rounds: 1" not in body: sys.exit("PREFLIGHT: that sha is not on GitHub with the tested v4 intro - push first")
    print("PREFLIGHT: laws pass, sha on GitHub with v3")
def up():
    sha = sh(["git", "rev-parse", "HEAD"])
    preflight(sha)
    out = sh([sys.executable, "nova_play.py", "create", sha], FLAGS)
    print(out[-500:]); m = re.search(r"pod (\w+) costPerHr", out)
    if not m: sys.exit("UP: no pod id - read the output above")
    print("\nNEXT: python3 nova_go.py check " + m.group(1))
def check(pod, cap_s=1500):
    t0, seen = time.time(), {}
    need = {"lead mode on (NOVA_LEAD=1)": re.compile(r"lead: NOVA_LEAD=1"), "lips engine ready": re.compile(r"ditto:.*ready"),
            "face server answering": re.compile(r"face :8010 http=200"), "render speed measured": re.compile(r"speed:.*wide_render")}
    while time.time() - t0 < cap_s:
        _, stages = http(f"https://{pod}-8099.proxy.runpod.net/STAGES", head=UA)
        for k, rx in need.items():
            if k not in seen and rx.search(stages or ""): seen[k] = True; print("OK   " + k)
        if "render speed measured" in seen:
            m = re.search(r"'wide_chunks_late': (\d+)", stages)
            if m and int(m.group(1)) > 2: sys.exit("CHECK: lips fell behind (%s late chunks) - NO LINK" % m.group(1))
        st, page = http(f"https://{pod}-8765.proxy.runpod.net/beta/freeze4")
        if len(seen) == len(need) and st == 200 and "v4 logic pass" in page and "createFreezeGame({ tune, pace: { rounds: 1" in page:
            print("OK   page serves the v3 live intro\n\nVERIFIED - the links:")
            for g in ("freeze4", "energy7"): print(f"  https://{pod}-8765.proxy.runpod.net/beta/{g}?lang=en&script=16")
            print("\nafter the play: python3 nova_go.py report " + pod); return
        time.sleep(20)
    sys.exit("CHECK: not verified in %d s. Missing: %s - NO LINK" % (cap_s, [k for k in need if k not in seen]))
def report(pod):
    _, log = http(f"https://{pod}-8099.proxy.runpod.net/rtlk.log", 30, UA)
    ev = []
    for ln in (log or "").splitlines():
        m = re.match(r"\[T\] (\d+) (kid\.speech_stopped|page\.(you-text|lead-her|her-voice|lead)) (?:page_t=\S+ )?(.*)", ln)
        if m: ev.append((int(m.group(1)), m.group(2).replace("page.", ""), (m.group(4) or "").replace("_", " ").strip()))
    rows, fails, last_stop = [], [], None
    for i, (t, k, d) in enumerate(ev):
        if k == "kid.speech_stopped": last_stop = t
        if k == "you-text": rows.append((t, "KID", d, "", "")); continue
        if k == "lead-her":
            try: txt = json.loads(d.replace(" ", "_").replace('_', ' ')).get("text", d)
            except Exception: txt = re.sub(r'^.*"text":"|"}$', "", d)
            start = next((t2 for t2, k2, d2 in ev[i:] if k2 == "her-voice" and d2 == "start" and t2 - t < 2500), None)
            face = any(k2 == "lead" and d2.startswith("played out") and txt[:18].lower() in d2.lower() for t2, k2, d2 in ev[i:i + 40])
            played = "voice" if start else ("face" if face else "FAILED-AUDIO")
            reply = (start or t) - last_stop if last_stop and (start or t) > last_stop and (start or t) - last_stop < 20000 else ""
            if played == "FAILED-AUDIO": fails.append(txt[:50])
            rows.append((t, "NOVA", txt[:70], played, str(reply) + " ms" if reply else "")); last_stop = None
    t0 = rows[0][0] if rows else 0
    print(f"{'sec':>6}  {'who':4} {'said':<70} {'sound':12} reply")
    for t, who, txt, played, reply in rows: print(f"{(t - t0) / 1000:6.1f}  {who:4} {txt:<70} {played:12} {reply}")
    print("\nFAILED-AUDIO lines: %d %s" % (len(fails), fails[:3]))
def stop(pod):
    """Kill the pod and PROVE it. nova_play's terminate printed 'Terminated' twice while a pod kept running (2026-12-17), so the
       direct RunPod v2 DELETE is ALWAYS sent too, and the pod only counts as dead when the API says 404 and the page is gone."""
    import urllib.request, urllib.error, ssl, os
    key = (os.environ.get("RUNPOD_API_KEY") or "").replace("\r", "").strip()     # never printed
    if not key:
        for ln in open(os.environ.get("FREEZE4_ENV", "/root/.maya/nova.env"), encoding="utf-8"):
            if ln.startswith("RUNPOD_API_KEY="): key = ln.split("=", 1)[1].strip().strip('"').replace("\r", "")
    ctx = ssl.create_default_context(cafile="/root/.ccr/ca-bundle.crt" if os.path.exists("/root/.ccr/ca-bundle.crt") else None)
    def api(method):
        rq = urllib.request.Request("https://api.runpod.io/v2/pods/" + pod, method=method, headers={"Authorization": "Bearer " + key, "User-Agent": "maya-launch/0.1"})
        try: return urllib.request.urlopen(rq, timeout=30, context=ctx).status
        except urllib.error.HTTPError as e: return e.code
        except Exception as e: return 0
    for i in range(6):
        try: sh([sys.executable, "nova_play.py", "terminate", pod])
        except BaseException as e: print("STOP: nova_play terminate failed (%s) - the direct DELETE goes anyway" % str(e)[:60])
        d = api("DELETE"); time.sleep(10); g = api("GET")
        st, _ = http(f"https://{pod}-8765.proxy.runpod.net/beta/freeze4", 10)
        print("STOP #%d: direct DELETE http=%s, GET http=%s, page http=%s" % (i + 1, d, g, st))
        if g == 404 and st in (0, 404, 502): print("STOP: pod really dead (API 404, page %s)" % st); return
        time.sleep(10)
    sys.exit("STOP: COULD NOT KILL THE POD - do it in the RunPod console NOW")
if __name__ == "__main__":
    a = sys.argv[1:] or ["help"]
    {"up": up, "check": lambda: check(a[1]), "report": lambda: report(a[1]), "stop": lambda: stop(a[1]),
     "preflight": lambda: preflight(sh(["git", "rev-parse", "HEAD"]))}.get(a[0], lambda: print(__doc__))() if a[0] != "up" else up()
