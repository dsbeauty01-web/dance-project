#!/usr/bin/env python3
"""tools/pod/nova_final_ctl.py — run from the operator's machine: the NOVA-FINAL proof pod (2026-11-12), start to finish.
Copy of tools/pod/freeze4_podctl.py with: name nova-final, start script tools/pod/nova_final_pod.sh, + MAYA_ASSETS_TOKEN
(read-only: the prebuilt Ditto pack is a release asset of the maya-lt repo; nothing of Maya's is changed).

  balance                      RunPod balance + spend rate (refuses nothing; just prints)
  create <commit>              ONE Secure RTX 4090 pod named nova-freeze4 on Maya's SoulX image; refuses under $5 balance
                               or if a pod named nova-final already exists. Prints the pod id only.
  status <id>                  desiredStatus / runtime / cost rate, and the pod's STAGES file
  pull <id> <dir> [files…]     download result files from the pod's :8099 results server
  terminate <id>               DELETE by id, then confirm the id is gone from the pod list
  watchdog <id> <minutes>      local backstop: terminate <id> after <minutes> whatever happens
Keys are read from $FREEZE4_ENV (default /root/.maya/host.env) inside this process only and never printed.
The pod gets OPENAI_API_KEY + LIVEKIT_URL/API_KEY/API_SECRET (the brain and the face need them) — nothing else.
"""
import json, os, sys, time, urllib.request, urllib.error

ENVF = os.environ.get("FREEZE4_ENV", "/root/.maya/host.env")
IMAGE = os.environ.get("FREEZE4_IMAGE", "ghcr.io/dsbeauty01-web/maya-lt:soulx-wide-v2")
NAME = os.environ.get("NF_NAME", "nova-final")
# NOVA-FASTBOOT (2026-11-22, docs/NOVA-FASTBOOT.md). NF_VOLUME=<network volume id> (default unset = today's boot): the pod
# boots the COMMON image below (cached on RunPod hosts: no 9-31 min pull of the 14.3 GB private image), is placed in the
# volume's data center, mounts the volume at /nfb, and nova_final_pod.sh takes Nova's heavy parts from it.
NF_VOLUME = os.environ.get("NF_VOLUME", "").strip()
# NOVA-FASTBOOT2 (2026-11-26, Refael: "machine takes 20 min, not 4"): NF_VOLUME may be a comma list of volume ids, tried in
# order; a volume whose data center has no free RTX 4090 is skipped (GraphQL gpuAvailability), and with NF_VOLUME_FALLBACK=1
# (default) the launcher falls back to the old image boot when no volume region has a 4090. 2026-11-26 the only Nova volume
# (pqbavl4mct, EU-RO-1) was skipped all day by hand for lack of capacity -> every boot paid the 9-31 min image pull.
# NF_PLAY_FAST=1: play-only pod (no W/A proof): Refael plays, nobody waits for the proof; health checks still run.
NF_VOLUME_FALLBACK = os.environ.get("NF_VOLUME_FALLBACK", "1") == "1"
if os.environ.get("NF_PLAY_FAST") == "1":
    os.environ.setdefault("NF_SKIP_W", "1"); os.environ.setdefault("NF_SKIP_A", "1")
NF_IMAGE = os.environ.get("NF_IMAGE", "runpod/pytorch:2.4.0-py3.11-cuda12.4.1-devel-ubuntu22.04")
# the newest ghcr credential; the oldest (ghcr-maya-lt, Sept) left 3 pods "Exited by Runpod" within 1-16 s on 2026-11-11
REG = os.environ.get("FREEZE4_REGISTRY", "ghcr-2026-10-30")
FLOOR = float(os.environ.get("NF_FLOOR", "5.0"))   # Refael 2026-11-23: "fuck the rule, go to work" at $4.76 -> NF_FLOOR=2 for that run; default unchanged
REST = "https://rest.runpod.io/v1"
# NOVA-MULTI (2026-12-03, docs/NOVA-MULTI-2026-12-03.md): NF_MULTI=<N> = one pod, N children (default 0 = unchanged): the pod
# gets NF_MULTI and N-1 more http ports (8766.. = the brains of children 2..N). [CLI-FILL] N <= 3: what one RTX 4090 passed
# with Ditto's memory free or not (docs/NOVA-CAPACITY-2026-12-03.md); 4 fits only with no room to spare.
NF_MULTI = int(os.environ.get("NF_MULTI", "0") or 0)
if not 0 <= NF_MULTI <= 3: raise SystemExit("REFUSED: NF_MULTI must be 0..3 (docs/NOVA-CAPACITY-2026-12-03.md)")


def keys():
    out = {}
    for line in open(ENVF, encoding="utf8"):
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1); out[k.strip()] = v.strip().strip('"').strip("'")
    return out


K = keys()
AUTH = {"Authorization": "Bearer " + K["RUNPOD_API_KEY"], "Content-Type": "application/json", "User-Agent": "nova-final/1.0"}


def req(method, url, body=None, timeout=30):
    r = urllib.request.Request(url, method=method, headers=AUTH, data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as f:
            t = f.read().decode() or "null"; return f.status, json.loads(t) if t.strip()[:1] in "[{" else t
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:500]
    except urllib.error.URLError as e:                  # proxy 502 / tunnel failure: a status, never an exception (terminate retries v2)
        return 0, str(e)[:200]


def balance():
    s, d = req("POST", "https://api.runpod.io/graphql", {"query": "query { myself { clientBalance currentSpendPerHr } }"})
    m = (d or {}).get("data", {}).get("myself", {}) if isinstance(d, dict) else {}
    return m.get("clientBalance"), m.get("currentSpendPerHr")


def pods():
    s, d = req("GET", REST + "/pods")
    return d if isinstance(d, list) else []


def pods_strict():
    """LAUNCHER TRUTH (2026-11-29, plan package L): the pod list, or None when the API did not answer with a list.
    pods() turns an error into [] - and an empty list read as "gone" while the pod was still RUNNING (pod n0ghbu0vlmqjje)."""
    try: s, d = req("GET", REST + "/pods")
    except Exception: return None
    return d if (isinstance(d, list) and s == 200) else None


def confirm_gone(pid, list_fn=None, sleep=time.sleep, checks=2, gap_s=10.0, tries=12, retry_s=5.0):
    """True only when <pid> is absent from a REAL pod list on `checks` reads `gap_s` apart. A failed read never counts.
    False after `tries` attempts (the caller prints WARNING and exits 4)."""
    list_fn = list_fn or pods_strict
    absent = 0
    for _ in range(tries):
        lst = list_fn()
        if lst is None: print("WARNING pod list unreadable - not counted as gone", flush=True); absent = 0; sleep(retry_s); continue
        if any(p.get("id") == pid for p in lst): absent = 0; sleep(retry_s); continue
        absent += 1
        if absent >= checks: return True
        sleep(gap_s)
    return False


def volume(vid):
    """the network volume's record (id, name, size, dataCenterId) from GraphQL; refuses an unknown id"""
    if os.environ.get("NF_VOLUME_DC"):   # 2026-12-07: this key's GraphQL answers 401 - the volume's data center given (CONTEXT.md: nova-vol in EU-RO-1)
        return {"id": vid, "name": "given", "size": "?", "dataCenterId": os.environ["NF_VOLUME_DC"]}
    s, d = req("POST", "https://api.runpod.io/graphql", {"query": "query { myself { networkVolumes { id name size dataCenterId } } }"})
    for v in ((d or {}).get("data", {}).get("myself", {}) or {}).get("networkVolumes", []) if isinstance(d, dict) else []:
        if v["id"] == vid: return v
    raise SystemExit(f"REFUSED: network volume {vid} not found on the account")


def dc_4090_ok(dc):
    """True when the data center lists RTX 4090 stock (any level but None); unknown -> True (let create decide)"""
    try:
        s, d = req("POST", "https://api.runpod.io/graphql", {"query": "query { dataCenters { id gpuAvailability(input:{gpuCount:1}) { gpuTypeId stockStatus } } }"})
        for x in d["data"]["dataCenters"]:
            if x["id"] == dc:
                return any("4090" in (g.get("gpuTypeId") or "") and g.get("stockStatus") for g in x.get("gpuAvailability") or [])
    except Exception: return True
    return False


def pick_volume():
    """first volume of NF_VOLUME (comma list) whose data center has a free 4090; None = old image boot"""
    for vid in [v.strip() for v in NF_VOLUME.split(",") if v.strip()]:
        v = volume(vid)
        if dc_4090_ok(v["dataCenterId"]):
            print("fast boot: picked volume", vid, v["dataCenterId"], "(4090 in stock)"); return v
        print("fast boot: volume", vid, v["dataCenterId"], "has no free 4090 - next")
    if NF_VOLUME and not NF_VOLUME_FALLBACK: raise SystemExit("REFUSED: no volume region has a free 4090 (NF_VOLUME_FALLBACK=0)")
    if NF_VOLUME: print("fast boot: NO volume region has a free 4090 - falling back to the image boot (9-31 min pull)")
    return None


def registry_auth_id():
    s, d = req("GET", REST + "/containerregistryauth")
    for a in d if isinstance(d, list) else []:
        if a.get("name") == REG: return a["id"]
    raise SystemExit(f"registry credential {REG} not found (names: %s)" % [a.get("name") for a in (d if isinstance(d, list) else [])])


def create(commit):
    bal, rate = balance()
    if bal is None and os.environ.get("NF_BALANCE_ASSUMED"):   # 2026-12-07: this key's GraphQL answers 401 (REST works); the balance read elsewhere, said here
        bal = float(os.environ["NF_BALANCE_ASSUMED"]); print("balance lookup failed - using the balance read elsewhere:", bal)
    print("balance", bal, "spend/h now", rate)
    if bal is None or float(bal) < FLOOR: raise SystemExit(f"REFUSED: balance {bal} < ${FLOOR}")
    if any(p.get("name") == NAME for p in pods()): raise SystemExit(f"REFUSED: a pod named {NAME} already exists")
    url = f"https://raw.githubusercontent.com/dsbeauty01-web/dance-project/{commit}/tools/pod/nova_final_pod.sh"
    vol = pick_volume() if NF_VOLUME else None
    body = {
        # field set mirrors maya-lt maya_launch/providers/runpod.py create() (the body Maya's lives boot with)
        "name": NAME, "imageName": IMAGE, "computeType": "GPU", "gpuTypeIds": ["NVIDIA GeForce RTX 4090"], "gpuCount": 1,
        "gpuTypePriority": "custom", "cloudType": "SECURE", "containerDiskInGb": 60, "volumeInGb": 0, "volumeMountPath": "/workspace",
        "ports": ["8099/http", "8765/http"] + [f"{8765 + k}/http" for k in range(1, NF_MULTI)], "supportPublicIp": True, "containerRegistryAuthId": None if vol else registry_auth_id(),   # 2026-12-07: the fast boot (public image) needs none; the listing has no REST v2 mapping
        "dockerEntrypoint": ["/bin/bash", "-c"],
        "dockerStartCmd": [f"mkdir -p /root/out; curl -fsSL {url} -o /root/f4.sh >> /root/out/fetch.log 2>&1; "
                           f"NF_BRANCH={os.environ.get('NF_BRANCH', 'nova-final')} bash /root/f4.sh; sleep infinity"],
        "env": {k: K[k] for k in ("OPENAI_API_KEY", "LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET", "MAYA_ASSETS_TOKEN")} | {"NF_WATCH_MIN": os.environ.get("NF_WATCH_MIN", "55"), "NF_SKIP_W": os.environ.get("NF_SKIP_W", "0"), "NF_SKIP_A": os.environ.get("NF_SKIP_A", "0"), "NF_GAMES": os.environ.get("NF_GAMES", "wave upperbody"),
                **({"NF_PROOF_LANG": os.environ["NF_PROOF_LANG"]} if os.environ.get("NF_PROOF_LANG") else {}),   # NOVA-GO5
                **({"NF_PROOF_PAGE": os.environ["NF_PROOF_PAGE"]} if os.environ.get("NF_PROOF_PAGE") else {}),   # 2026-12-05 dance-along proof
                **({"DITTO_PRIME": os.environ["DITTO_PRIME"]} if os.environ.get("DITTO_PRIME") else {}),
                **({"NF_LIVE2": "1", "ELEVENLABS_API_KEY": K.get("ELEVENLABS_API_KEY", "")} if os.environ.get("NF_LIVE2") == "1" else {}),
                **({"NF_LEAD": "1"} if os.environ.get("NF_LEAD") == "1" else {}),   # NOVA-LEAD: she leads, native voice (needs NF_LIVE2=1)
                **{k: os.environ[k] for k in ("FACE_BURST", "FACE_INTRO_BITRATE", "FACE_MAX_BITRATE", "NOVA_EL_OPENERS", "NOVA_EL_JOIN", "NOVA_BARGE", "NF_CAP_TEST", "NF_ROOM", "NF_AB", "NF_CFACE", "NF_FACEFIX", "NF_MULTI", "NF_MULTI_FAST", "NF_MULTI_STAY", "NF_MULTI_TIMEOUT", "MULTI_PLAN", "MULTI_STAGGER_S", "MULTI_SCEN", "MULTI_FALLBACK", "MULTI_REC", "MULTI_ROUTER", "MULTI_ENGINE_ONLY", "MULTI_ENGINE_S", "MULTI_ENGINE_PLAN", "CAP_ENGINES", "CAP_NS", "CAP_NMAX", "CAP_KILL_DITTO_AT", "CAP_THREADS", "AB_PLAN", "AB_FULL", "AB_C_EXTRA", "NOVA_RT_EFFORT_KID", "AB_GAME_S", "FACE_AHEAD_VIDEO_LAG_MS", "MULTI_PAGE_EXTRA", "NF_ENERGY_PROOF", "NF_DITTO_SRC", "NF_E7_SWAY", "NF_E7_SOFTCALM", "E7_EXTRA_Q", "NF_E5_STAY", "NF_FACE_IMG", "E5_CAP_S", "FACE_WAIT_MS_GOLD", "LIP6_CFGS", "LIP6_LIVE", "NF_LIP6_TIMEOUT", "DITTO_AMP", "DITTO_MASK", "DITTO_EYE_HOLD", "NF_E6_TIMEOUT", "E6_PLAN", "E6_SCEN", "NF_E7_TIMEOUT", "E7_SCEN", "E7_CAP_S", "NOVA_VAD_THR", "NOVA_E7_VOICE", "WIDE_MAX_BITRATE", "NF_DITTO_BANK", "NOVA_GESTURES", "DITTO_GESTURE_XFADE", "WIDE_W", "WIDE_H", "NOVA_SEMVAD", "NOVA_SEMVAD_EAGER", "NOVA_ROOM_VAD_LOUD", "NOVA_TURN_SILENCE_MS", "FACE_VOICE_PREBUF_MS", "NOVA_RT_EFFORT") if os.environ.get(k)}},   # 2026-12-03: capacity test, own LiveKit room, intro A/B   # NOVA-LIVE2: burst A/B   # NOVA-LIVE2   # NOVA-GO5: shorter lip delay trial
    }
    if vol:
        body.pop("containerRegistryAuthId", None)
        body |= {"imageName": NF_IMAGE, "networkVolumeId": vol["id"], "dataCenterIds": [vol["dataCenterId"]], "volumeMountPath": "/nfb"}
        body["env"]["NF_VOLUME_DIR"] = "/nfb"
        print("fast boot: volume", vol["id"], vol["name"], vol["size"], "GB", vol["dataCenterId"], "| image", NF_IMAGE)
    s, d = req("POST", REST + "/pods", body, timeout=60)
    if not isinstance(d, dict) or "id" not in d: raise SystemExit(f"CREATE FAILED {s}: {str(d)[:300]}")
    print("pod", d["id"], "costPerHr", d.get("costPerHr"), "created", time.strftime("%H:%M:%S", time.gmtime()), "UTC")


def status(pid):
    s, d = req("GET", f"{REST}/pods/{pid}")
    if isinstance(d, dict):
        print({k: d.get(k) for k in ("name", "desiredStatus", "costPerHr", "lastStatusChange", "image", "machineId")})
    else: print(s, d)
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://{pid}-8099.proxy.runpod.net/STAGES", headers={"User-Agent": "nova-final/1.0"}), timeout=20) as f:
            print(f.read().decode()[-2500:])
    except Exception as e: print("results server:", str(e)[:120])


def pull(pid, d, files):
    os.makedirs(d, exist_ok=True)
    for f in files:
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://{pid}-8099.proxy.runpod.net/{f}", headers={"User-Agent": "nova-final/1.0"}), timeout=180) as r:
                b = r.read()
            os.makedirs(os.path.dirname(os.path.join(d, f)) or d, exist_ok=True)
            open(os.path.join(d, f), "wb").write(b); print("got", f, len(b))
        except Exception as e: print("MISS", f, str(e)[:100])


def terminate(pid, list_fn=None, sleep=time.sleep):
    s, d = req("DELETE", f"{REST}/pods/{pid}")
    print("DELETE", pid, "->", s)
    if not (isinstance(s, int) and 200 <= s < 300):   # 2026-12-14: REST v1 answered 502 (retired); v2 DELETE closes it (204)
        try: s2, _ = req("DELETE", f"https://api.runpod.io/v2/pods/{pid}"); print("DELETE v2", pid, "->", s2)
        except Exception as e: print("DELETE v2 failed:", str(e)[:80])
    if confirm_gone(pid, list_fn, sleep): print("CONFIRMED GONE", pid, "(absent on 2 reads 10 s apart)"); return True
    print("WARNING STILL LISTED (or the list could not be read)", pid); return False


if __name__ == "__main__":
    c, *a = sys.argv[1:]
    if c == "balance": print("balance", *balance())
    elif c == "mine": print([(p.get("id"), p.get("desiredStatus")) for p in pods() if p.get("name") == NAME])
    elif c == "create": create(a[0])
    elif c == "create-retry":                           # no capacity is free to wait for: retry every 45 s, at most N tries
        for i in range(int(a[1]) if len(a) > 1 else 27):
            try:
                create(a[0]); break
            except SystemExit as e:
                print(time.strftime("%H:%M:%S"), "try", i + 1, str(e)[:120], flush=True)
                if "REFUSED" in str(e): raise
                time.sleep(45)
    elif c == "status": status(a[0])
    elif c == "tagcheck":                               # does <tag> exist on ghcr maya-lt? (manifest HEAD; prints status + size only)
        import base64
        tok = K.get("APP_GH_TOKEN") or K.get("MAYA_ASSETS_TOKEN")
        b = base64.b64encode(f"x:{tok}".encode()).decode()
        r = urllib.request.Request("https://ghcr.io/token?scope=repository:dsbeauty01-web/maya-lt:pull", headers={"Authorization": "Basic " + b})
        bear = json.loads(urllib.request.urlopen(r, timeout=20).read())["token"]
        for tag in a:
            r = urllib.request.Request(f"https://ghcr.io/v2/dsbeauty01-web/maya-lt/manifests/{tag}", method="GET", headers={
                "Authorization": "Bearer " + bear, "Accept": "application/vnd.oci.image.index.v1+json,application/vnd.docker.distribution.manifest.v2+json,application/vnd.oci.image.manifest.v1+json"})
            try:
                m = json.loads(urllib.request.urlopen(r, timeout=20).read())
                size = sum(l.get("size", 0) for l in m.get("layers", [])) / 1e9
                print(tag, "EXISTS", m.get("mediaType", "")[-30:], f"layers {len(m.get('layers', []))} {size:.1f} GB")
            except urllib.error.HTTPError as e: print(tag, "HTTP", e.code)
    elif c == "auths":                                  # registry credential names + ids (no secrets in this listing)
        s, d = req("GET", REST + "/containerregistryauth")
        for x in d if isinstance(d, list) else []: print(x.get("id"), x.get("name"))
    elif c == "show":                                   # the full pod record, minus env (keys) and start command
        s, d = req("GET", f"{REST}/pods/{a[0]}")
        print({k: v for k, v in d.items() if k not in ("env", "dockerStartCmd")} if isinstance(d, dict) else (s, d))
    elif c == "pull": pull(a[0], a[1], a[2:])
    elif c == "terminate": terminate(a[0])
    elif c == "watchdog":
        time.sleep(float(a[1]) * 60); print("LOCAL WATCHDOG fired"); terminate(a[0])
