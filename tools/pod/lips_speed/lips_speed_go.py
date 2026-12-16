#!/usr/bin/env python3
"""lips_speed_go.py <full commit> -- ONE process owns the lips-speed bench pod from birth to death (2026-12-16).

  balance (v2 /billing/balance) >= LS_MIN_BALANCE (2.00) else REFUSED -> create ONE Secure RTX 4090 pod "nova-lips-speed"
  on Nova's network volume (fast boot, EU-RO-1) -> poll /STAGES on :8099 -> DONE / FAILED / time cap / spend cap ->
  pull every file listed in /FILES -> terminate BY ID -> confirm gone (absent on 2 reads 10 s apart).
Every exit path (normal, error, Ctrl-C/TERM) removes the pod. Run it in the background; never detach it.
Env: LS_CAP_MIN (65) wall-clock cap · LS_CAP_USD (1.50) spend cap (costPerHr x minutes) · LS_PULL_DIR · RUNPOD_API_PY
Keys come from /root/.maya/nova.env and are never printed.
"""
import importlib.util, json, os, signal, sys, time, urllib.request

SHA = sys.argv[1]
ENVF = os.environ.get("LS_ENV", "/root/.maya/nova.env")
K = {}
for line in open(ENVF, encoding="utf8"):
    if "=" in line and not line.lstrip().startswith("#"):
        k, v = line.split("=", 1); K[k.strip()] = v.strip().replace("\r", "").strip('"').strip("'")
KEY = K["RUNPOD_API_KEY"]
spec = importlib.util.spec_from_file_location("runpod_api", os.environ.get("RUNPOD_API_PY", "/home/claude/flashtalk-state/wg/maya_launch/maya_launch/runpod_api.py"))
RA = importlib.util.module_from_spec(spec); spec.loader.exec_module(RA)
NAME = "nova-lips-speed"; VOL, DC = "pqbavl4mct", "EU-RO-1"
CAP_MIN = float(os.environ.get("LS_CAP_MIN", "65")); CAP_USD = float(os.environ.get("LS_CAP_USD", "1.50"))
MINBAL = float(os.environ.get("LS_MIN_BALANCE", "2.0"))
PULL = os.environ.get("LS_PULL_DIR", "/home/claude/work/lips-speed")
UA = {"User-Agent": "lips-speed/1.0"}
POD = {"id": None, "t0": 0.0, "rate": 0.0}


def say(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)


def balance():
    r = urllib.request.Request("https://api.runpod.io/v2/billing/balance", headers={"Authorization": "Bearer " + KEY, **UA})
    return float(json.loads(urllib.request.urlopen(r, timeout=30).read())["balanceAmount"])


def get(pid, f, t=60):
    with urllib.request.urlopen(urllib.request.Request(f"https://{pid}-8099.proxy.runpod.net/{f}", headers=UA), timeout=t) as r:
        return r.read()


def pull(pid):
    os.makedirs(PULL, exist_ok=True)
    try: files = get(pid, "FILES").decode().split()
    except Exception as e: files = ["STAGES", "boot.log"]; say("no FILES list:", str(e)[:80])
    for f in ["STAGES", "boot.log"] + files:
        try:
            b = get(pid, f, 300); p = os.path.join(PULL, f); os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").write(b); say("got", f, len(b))
        except Exception as e: say("MISS", f, str(e)[:80])


def mine():
    try: return [p for p in RA.list_pods(KEY) if p.get("name") == NAME]
    except Exception as e: say("pod list unreadable:", str(e)[:80]); return None


def kill(why):
    pid = POD["id"]
    if not pid: return True
    say("CLOSING pod", pid, "-", why)
    try: pull(pid)
    except Exception as e: say("pull failed:", str(e)[:80])
    for i in range(5):
        try: RA.terminate(pid, KEY); break
        except Exception as e: say("terminate error:", str(e)[:100]); time.sleep(5)
    absent = 0
    for i in range(15):
        L = mine()
        if L is None: absent = 0
        elif any(p.get("id") == pid for p in L): absent = 0
        else:
            absent += 1
            if absent >= 2:
                mins = (time.time() - POD["t0"]) / 60
                say(f">> DONE pod gone {pid} (absent on 2 reads 10 s apart) | {mins:.1f} min x ${POD['rate']}/h = ${mins / 60 * POD['rate']:.2f}")
                POD["id"] = None; return True
        time.sleep(10)
    say(">> WARNING could not confirm pod", pid, "is gone - check the RunPod console"); return False


def on_sig(s, f):
    kill(f"signal {s}"); sys.exit(130)


signal.signal(signal.SIGTERM, on_sig); signal.signal(signal.SIGINT, on_sig)


def main():
    b0 = balance(); say(f"balance ${b0:.2f}")
    if b0 < MINBAL: say(f"REFUSED: balance ${b0:.2f} under ${MINBAL:.2f}"); return 2
    L = mine()
    if L is None: say("REFUSED: pod list unreadable"); return 2
    if L: say("REFUSED: a pod named", NAME, "already exists:", [p.get("id") for p in L]); return 2
    url = f"https://raw.githubusercontent.com/dsbeauty01-web/dance-project/{SHA}/tools/pod/lips_speed/lips_speed_pod.sh"
    body = {"name": NAME, "imageName": "runpod/pytorch:2.4.0-py3.11-cuda12.4.1-devel-ubuntu22.04", "computeType": "GPU",
            "gpuTypeIds": ["NVIDIA GeForce RTX 4090"], "gpuCount": 1, "cloudType": "SECURE", "containerDiskInGb": 60, "volumeInGb": 0,
            "networkVolumeId": VOL, "dataCenterIds": [DC], "volumeMountPath": "/nfb", "ports": ["8099/http"], "minVCPUPerGPU": 16,
            "dockerEntrypoint": ["/bin/bash", "-c"],
            "dockerStartCmd": [f"mkdir -p /root/out; curl -fsSL {url} -o /root/ls.sh >> /root/out/fetch.log 2>&1; bash /root/ls.sh; sleep infinity"],
            "env": {"NF_VOLUME_DIR": "/nfb", "LS_BRANCH": "lips-speed-test", "LS_WATCH_MIN": str(int(CAP_MIN) + 8),
                    "MAYA_ASSETS_TOKEN": K.get("MAYA_ASSETS_TOKEN", ""),
                    **{k: os.environ[k] for k in ("LS_SKIP_SOULX", "LS_DITTO_CFGS", "LS_SOULX_CFGS", "LS_SKIP_DITTO", "LS_REPEAT", "LS_LOSSY_PASSES") if os.environ.get(k)}}}
    d = None
    for i in range(6):
        try: d = RA.create_pod(body, KEY); break
        except Exception as e:
            say(f"create try {i + 1}/6 failed:", str(e)[:160])
            if i < 5: time.sleep(90)
    if not d or "id" not in d: say("FAILED: no pod created (no free Secure 4090 in", DC, ")"); return 3
    POD.update(id=d["id"], t0=time.time(), rate=float(d.get("costPerHr") or 0.69))
    say("pod", POD["id"], "costPerHr", POD["rate"])
    seen = ""
    try:
        while True:
            time.sleep(30)
            mins = (time.time() - POD["t0"]) / 60; usd = mins / 60 * POD["rate"]
            try: st = get(POD["id"], "STAGES", 20).decode()
            except Exception: st = seen
            if st != seen:
                for l in st[len(seen):].strip().splitlines(): say("  pod:", l[:260])
                seen = st
            if st.rstrip().endswith("DONE"): kill("bench DONE"); break
            if "FAILED" in st and "NFB FAILED" not in st: kill("pod said FAILED"); break
            if mins > CAP_MIN: kill(f"time cap {CAP_MIN} min"); break
            if usd > CAP_USD: kill(f"spend cap ${CAP_USD}"); break
    finally:
        if POD["id"]: kill("launcher exit")
    try: say(f"balance after ${balance():.2f} (before ${b0:.2f})")
    except Exception: pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
