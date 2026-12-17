#!/usr/bin/env python3
"""nova_vast.py <full commit> [tries=2]  -- NOVA-VAST (2026-12-04): nova_go.py's job on a Vast.ai RTX 4090.

Why: Refael's rule (docs/GPU-PROVIDERS.md): RunPod under $5 -> use Vast. RunPod was at about $1.90 and gave three slow
4090s in a row (docs/MACHINES.md 2026-12-04 07:53-08:07). nova_go.py (RunPod) is NOT changed by this file.

Order (same gates as nova_go.py): keys -> OpenAI has credit -> pick a Vast offer (datacenter 4090, >= NV_MIN_CORES CPU cores,
<= NV_MAX_DPH) -> create (tools/pod/nova_vast_boot.sh) -> read the machine's tunnel hosts -> send it Maya's maya-ops code
and signed Ditto-pack links (no token ever leaves this machine) -> wait for the pod's own speed line -> SPEED GATE -> the
on-pod proof A -> `HOST LINK:` -> move the machine's self-destroy to NV_STAY_MIN after the link -> exit 0, machine LEFT
RUNNING for the player (it destroys itself). Any failure: destroy by id, confirm gone on two reads 10 s apart.

Lines other tools may grep: REFUSED | READY | SLOW HOST | HOST LINK: | >> DONE instance gone | >> WARNING
Exit: 0 link sent (machine left running with its self-destroy) or ended clean, 2 refused, 3 never ready / proof failed,
  4 could not confirm an instance gone (LOOK: `vastai show instances`), 5 every machine was slow, 130 stopped.
Env: NF_BRANCH NF_PROOF_LANG NF_LIVE2 NF_LEAD DITTO_PRIME (as nova_go.py) | NV_CAP_USD money cap for this run (default 3.00)
  NV_MIN_CORES (24) NV_MAX_DPH (1.50) NV_OFFER (force an offer id) NV_LABEL (nova-vast-<mmdd>) NV_STAY_MIN (40)
  NV_HARD_MIN (75: the machine's own deadline from its first boot, before the link moves it) | NF_SPEED_* as nova_go.py
"""
import base64, io, json, os, re, secrets, signal, subprocess, sys, tarfile, time, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
ENVF = os.environ.get("FREEZE4_ENV", "/root/.maya/host.env")
SHA = sys.argv[1] if len(sys.argv) > 1 else ""
TRIES = int(sys.argv[2]) if len(sys.argv) > 2 else 2
IMAGE = os.environ.get("NV_IMAGE", "nvidia/cuda:12.4.1-cudnn-devel-ubuntu22.04")   # maya-lt Dockerfile line 12 (Ditto pack base)
QUERY = os.environ.get("NV_QUERY", "gpu_name=RTX_4090 num_gpus=1 verified=true datacenter=true reliability>0.98 inet_down>300 disk_space>=60")  # docs/GPU-PROVIDERS.md
# [CLI-FILL] 24 cores: RunPod hosts with nproc 32 passed the speed gate, a 13.6-core host chopped her voice (nova_play.py
# comment 2026-11-22); nova_go.py asks RunPod for >= 16 vCPU. 24 sits between.
MIN_CORES = float(os.environ.get("NV_MIN_CORES", "24")); MAX_DPH = float(os.environ.get("NV_MAX_DPH", "1.50"))
CAP_USD = float(os.environ.get("NV_CAP_USD", "3.00"))
LABEL = os.environ.get("NV_LABEL", "nova-vast-" + time.strftime("%m%d", time.gmtime()))
STAY = float(os.environ.get("NV_STAY_MIN", "40")); HARD = int(os.environ.get("NV_HARD_MIN", "75"))
LIM_LATE = int(os.environ.get("NF_SPEED_LATE", "3")); LIM_UNDER = int(os.environ.get("NF_SPEED_UNDER", "4"))
LIM_P95 = float(os.environ.get("NF_SPEED_P95", "300"))                            # same limits as nova_go.py (docs/NOVA-LAUNCHER.md)
MAYA_OPS_REF = os.environ.get("NV_MAYA_OPS_REF", "15324847")   # maya-lt commit whose build-soulx run pushed soulx-wide-v2 (run 37286298602)
DITTO_TAG = "ditto-pack-v2"
NEED = ("OPENAI_API_KEY", "LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET")
DOCS = os.path.join(HERE, "..", "..", "docs", "MACHINES.md")
M = {"id": None, "t0": 0.0, "dph": 0.0, "spent": 0.0, "unconfirmed": [], "u8099": None, "u8765": None, "u8098": None, "secret": None, "slow": [], "machine": None}


def say(*a): print(*a, flush=True)


def keys():
    out = {}
    for line in open(ENVF, encoding="utf8"):
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1); out[k.strip()] = v.strip().strip('"').strip("'")
    return out


K = keys()


def vast(*args, raw=True, t=90):
    r = subprocess.run(["vastai", *args] + (["--raw"] if raw else []), capture_output=True, text=True, timeout=t)
    if r.returncode: raise RuntimeError(f"vastai {args[0]} {args[1] if len(args) > 1 else ''}: {(r.stderr or r.stdout)[:200]}")
    return json.loads(r.stdout) if raw else r.stdout


def mine_strict():
    """ids of the instances on the account, or None when the list could not be read (never counted as gone)"""
    try: return [i.get("id") for i in vast("show", "instances")]
    except Exception: return None


def destroy(why):
    iid, M["id"] = M["id"], None
    if not iid: return True
    mins = (time.time() - M["t0"]) / 60; M["spent"] += M["dph"] * mins / 60
    say(f">> {why} -- destroying instance {iid} after {mins:.1f} min (about {M['dph'] * mins / 60:.2f} USD)")
    pull(iid)
    absent = 0
    for _ in range(12):
        try: vast("destroy", "instance", str(iid), "-y", raw=False)
        except Exception as e: say(">> destroy:", str(e)[:120])
        time.sleep(5); L = mine_strict()
        if L is None: absent = 0; say("WARNING instance list unreadable - not counted as gone"); continue
        if iid in L: absent = 0; continue
        absent += 1
        if absent >= 2: say(">> DONE instance gone", iid, "(absent on 2 reads 10 s apart)"); return True
        time.sleep(10)
    M["unconfirmed"].append(iid); say(">> WARNING instance NOT CONFIRMED GONE:", iid); return False


def finish(code):
    if M["unconfirmed"]: say(">> WARNING not confirmed gone:", M["unconfirmed"], "-- exit 4"); sys.exit(4)
    sys.exit(code)


def on_signal(*_): destroy("stopped by signal"); finish(130)


def get(url, t=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "nova-vast/1.0"}), timeout=t) as f:
        return f.read().decode("utf-8", "replace")


def stages():
    try: return get(f"https://{M['u8099']}/STAGES") if M["u8099"] else ""
    except Exception: return ""


def inbox_put(name, data):
    r = urllib.request.Request(f"https://{M['u8098']}/{M['secret']}/in/{name}", data=data, method="PUT", headers={"User-Agent": "nova-vast/1.0"})
    with urllib.request.urlopen(r, timeout=300) as f: return f.read().decode()


def inbox_run(cmd, t=150):
    r = urllib.request.Request(f"https://{M['u8098']}/{M['secret']}/run", data=cmd.encode(), method="POST", headers={"User-Agent": "nova-vast/1.0"})
    with urllib.request.urlopen(r, timeout=t) as f: return f.read().decode("utf-8", "replace")


def pull(iid):
    if not M["u8099"]: return
    d = os.path.join(os.environ.get("NF_EVIDENCE", "/home/claude/work"), f"vast-{iid}"); os.makedirs(d, exist_ok=True)
    for f in ("STAGES", "vast_boot.log", "boot.log", "rtlk.log", "A.log", "face.log", "speed_face.json", "A_finish.json", "vast_ltenv.log", "vast_ditto_pack.log", "vast_weights.log", "ditto_up.log"):
        try: open(os.path.join(d, f), "w").write(get(f"https://{M['u8099']}/{f}", 60))
        except Exception: pass
    if os.environ.get("NF_PROOF_PAGE") == "own":                                # ENERGY OWN (2026-12-06): binary files too (mp4 / png / wav)
        try: idx = get(f"https://{M['u8099']}/", 60)
        except Exception: idx = ""
        try: bidx = get(f"https://{M['u8099']}/own-bake/", 60)
        except Exception: bidx = ""
        names = ["own-bake.log", "own-proof.log", "own-proof.mp4", "own-proof-page.json", "own_face_end.json", "kid_ready.wav"] + sorted(set(re.findall(r'(own-proof-[0-9a-z-]+\.png)', idx))) \
            + ["own-bake/" + f for f in sorted(set(re.findall(r'([a-z_]+\.mp4|bake\.json)', bidx)))]
        for f in names:
            try:
                with urllib.request.urlopen(urllib.request.Request(f"https://{M['u8099']}/{f}", headers={"User-Agent": "nova-vast/1.0"}), timeout=300) as r: b = r.read()
                os.makedirs(os.path.dirname(os.path.join(d, f)), exist_ok=True); open(os.path.join(d, f), "wb").write(b); say("got", f, len(b))
            except Exception as e: say("MISS", f, str(e)[:80])
    say(">> evidence in", d)


def machine_row(verdict, speed):
    st = stages(); boot = re.search(r"vast boot: [^\n]*", st)
    row = f"| {time.strftime('%Y-%m-%d %H:%M', time.gmtime())} | vast {M['id']} | {(boot.group(0) if boot else '?')[:90]} | {speed} | {verdict} |\n"
    try: open(DOCS, "a", encoding="utf8").write(row)
    except Exception as e: say("machines table:", str(e)[:80])


def maya_ops_tgz():
    """Maya's maya-ops/lt *.py at the soulx-wide-v2 build commit (read-only copy; no media, no .env files)"""
    tok = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()
    r = urllib.request.Request(f"https://api.github.com/repos/dsbeauty01-web/maya-lt/tarball/{MAYA_OPS_REF}", headers={"Authorization": "Bearer " + tok, "User-Agent": "nova-vast/1.0"})
    src = tarfile.open(fileobj=io.BytesIO(urllib.request.urlopen(r, timeout=180).read()), mode="r:gz")
    buf = io.BytesIO(); n = 0
    with tarfile.open(fileobj=buf, mode="w:gz") as dst:
        for m in src.getmembers():
            p = m.name.split("/", 1)[-1]
            if m.isfile() and p.startswith("maya-ops/lt/") and p.count("/") == 2 and p.endswith(".py"):
                m2 = tarfile.TarInfo(p); m2.size = m.size; m2.mode = 0o644; dst.addfile(m2, src.extractfile(m)); n += 1
    say(f"maya-ops: {n} .py files from maya-lt {MAYA_OPS_REF}")
    return buf.getvalue()


def ditto_urls():
    """GitHub's signed one-hour CDN links for the Ditto pack shards (made here; the machine gets links, not a token)"""
    tok = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()
    H = {"Authorization": "Bearer " + tok, "User-Agent": "nova-vast/1.0"}
    rel = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://api.github.com/repos/dsbeauty01-web/maya-lt/releases/tags/{DITTO_TAG}", headers=H), timeout=60).read())

    class NoRedir(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k): return None
    op = urllib.request.build_opener(NoRedir, urllib.request.ProxyHandler(), urllib.request.HTTPSHandler())
    out = {}
    for a in rel["assets"]:
        try: op.open(urllib.request.Request(a["url"], headers=dict(H, Accept="application/octet-stream")), timeout=60); raise RuntimeError("no redirect for " + a["name"])
        except urllib.error.HTTPError as e:
            if e.code not in (301, 302, 307): raise
            out[a["name"]] = {"name": a["name"], "size": a["size"], "url": e.headers["Location"]}
    say(f"ditto pack: {len(out)} signed links ({sum(v['size'] for v in out.values()) / 1e9:.2f} GB)")
    return json.dumps(out).encode()


def pick_offer():
    L = vast("search", "offers", QUERY, "-o", "dph+")
    ok = [o for o in L if (o.get("cpu_cores_effective") or 0) >= MIN_CORES and o["dph_total"] <= MAX_DPH and o.get("machine_id") not in M["slow"]]
    if os.environ.get("NV_OFFER"): ok = [o for o in L if o["id"] == int(os.environ["NV_OFFER"])]
    if not ok: raise SystemExit(f"REFUSED: no Vast offer with >= {MIN_CORES:.0f} cores under {MAX_DPH:.2f} USD/h")
    o = ok[0]
    say(f"offer {o['id']} {o.get('geolocation')} {o['dph_total']:.3f} USD/h, {o.get('cpu_cores_effective')} cores ({o.get('cpu_name')}), down {o.get('inet_down'):.0f} Mb/s, driver {o.get('driver_version')}")
    return o


def one_machine():
    o = pick_offer()
    if M["spent"] + o["dph_total"] * (HARD / 60) > CAP_USD:
        say(f"REFUSED: spent {M['spent']:.2f} + this machine's worst case {o['dph_total'] * HARD / 60:.2f} > cap {CAP_USD:.2f} USD"); return 2
    M["secret"] = secrets.token_hex(16)
    env = {k: K[k] for k in NEED} | {"NV_SHA": SHA, "NV_SECRET": M["secret"], "NV_HARD_MIN": str(HARD), "NF_WATCH_MIN": str(HARD),
           "NF_BRANCH": os.environ.get("NF_BRANCH", "nova-lead-fast"), "NF_SKIP_W": "1", "NF_SKIP_A": "0", "NF_GAMES": "",
           "DITTO_PACK": DITTO_TAG}
    for k in ("NF_PROOF_LANG", "DITTO_PRIME", "NF_LEAD", "NF_FACEFIX", "NF_PROOF_PAGE", "NF_ROOM", "NF_OWN_REBAKE"):   # + ENERGY OWN 2026-12-06
        if os.environ.get(k): env[k] = os.environ[k]
    if os.environ.get("NF_LIVE2") == "1": env |= {"NF_LIVE2": "1", "ELEVENLABS_API_KEY": K.get("ELEVENLABS_API_KEY", "")}
    bad = [k for k, v in env.items() if re.search(r"\s", v)]
    if bad: raise SystemExit(f"REFUSED: a value has a space ({bad}) - the Vast env string cannot carry it")
    raw = f"https://raw.githubusercontent.com/dsbeauty01-web/dance-project/{SHA}/tools/pod/nova_vast_boot.sh"
    onstart = (f"(apt-get update -qq; apt-get install -y -qq curl ca-certificates) >/root/pre.log 2>&1; "
               f"curl -fsSL {raw} -o /root/nv.sh >> /root/pre.log 2>&1; nohup bash /root/nv.sh > /dev/null 2>&1 &")
    if os.environ.get("NV_ADOPT"):                                              # take over a machine this launcher created (a launcher restart)
        M["id"], M["t0"], M["dph"], M["machine"] = int(os.environ["NV_ADOPT"]), time.time() - float(os.environ.get("NV_ADOPT_AGE_MIN", "0")) * 60, o["dph_total"], o.get("machine_id")
        M["secret"] = os.environ["NV_SECRET"]; iid = M["id"]; say("adopted instance", iid)
        return after_create(iid)
    r = vast("create", "instance", str(o["id"]), "--image", IMAGE, "--disk", "80", "--ssh", "--direct", "--label", LABEL,
             "--env", " ".join(f"-e {k}={v}" for k, v in env.items()), "--onstart-cmd", onstart)
    iid = r.get("new_contract")
    if not iid: say("FAILED: create answered", {k: v for k, v in r.items() if k != "env"}); return 3
    M["id"], M["t0"], M["dph"], M["machine"] = iid, time.time(), o["dph_total"], o.get("machine_id")
    for p in (8099, 8765, 8098): M[f"u{p}"] = None
    say(f"instance {iid} label {LABEL} created {time.strftime('%H:%M:%S', time.gmtime())} UTC | self-destroy {HARD} min after its first boot")
    return after_create(iid)


def after_create(iid):

    while time.time() - M["t0"] < 15 * 60:                                      # tunnel hosts: the boot prints them to the container log
        try:                                                                    # (`vastai execute` works only on STOPPED instances - measured 2026-12-04)
            out = vast("logs", str(iid), raw=False, t=60).replace("NV_TUNNEL_", "p").replace("=", "-")
            for p in (8099, 8765, 8098):
                m = re.search(rf"p{p}-([a-z0-9-]+\.trycloudflare\.com)", out)
                if m: M[f"u{p}"] = m.group(1)
        except Exception: pass
        if M["u8099"] and M["u8765"] and M["u8098"]: break
        time.sleep(20)
    if not (M["u8099"] and M["u8765"] and M["u8098"]): machine_row("no tunnels (15 min)", "-"); destroy("FAILED: no tunnel hosts in 15 min"); return 3
    say(f"tunnels up after {(time.time() - M['t0']) / 60:.1f} min | proofs https://{M['u8099']}/STAGES")
    time.sleep(5)
    say(inbox_put("maya-ops.tgz", maya_ops_tgz()).strip()); say(inbox_put("ditto_urls.json", ditto_urls()).strip()); say(inbox_put("go", b"go").strip())

    speed = None                                                                 # 1) READY = the pod measured its own speed
    while time.time() - M["t0"] < 35 * 60:
        st = stages()
        if "FAILED" in st and "speed:" not in st and re.search(r"FAILED: (Ditto not ready|the launcher|could not fetch)", st):
            machine_row("boot FAILED", "-"); destroy("FAILED during boot: " + re.search(r"FAILED[^\n]*", st).group(0)[:120]); return 3
        m = re.search(r"speed: (\{[^\n]*\})", st)
        if m:
            try: speed = json.loads(m.group(1).replace("'", '"').replace("None", "null"))
            except Exception: speed = {}
            break
        time.sleep(15)
    if speed is None: machine_row("never ready (35 min)", "-"); destroy("FAILED before READY (35 min)"); return 3
    say("READY", time.strftime("%H:%M:%S", time.gmtime()), f"after {(time.time() - M['t0']) / 60:.1f} min")
    late, n, under, p95 = speed.get("wide_chunks_late"), speed.get("wide_chunks"), speed.get("underruns"), speed.get("wide_render_ms_p95")   # 2) SPEED GATE
    line = f"p95 {p95} ms, late {late}/{n}, underruns {under}"
    say(f"speed gate: {line} (limits: p95 {LIM_P95:.0f}, late {LIM_LATE}, underruns {LIM_UNDER})")
    if None in (late, under, p95): machine_row("speed gate: no numbers", line); destroy("speed gate had no numbers"); return 3
    if late > LIM_LATE or under > LIM_UNDER or p95 > LIM_P95:
        M["slow"].append(M["machine"]); machine_row("SLOW, thrown away", line); destroy("SLOW HOST -- the link is NOT sent"); return 5

    if os.environ.get("NF_PROOF_PAGE") == "own":                                # ENERGY OWN (2026-12-06): the pod's own Chrome plays /beta/energy-own;
        t1 = time.time()                                                        # wait for it, pull everything, destroy (no link is ever sent)
        while time.time() - t1 < 20 * 60:
            st = stages()
            if "own: done" in st: break
            time.sleep(15)
        st = stages(); m = re.search(r"own: exit (\d+)[^\n]*", st); say(m.group(0) if m else "own proof: no exit line")
        machine_row("own proof " + ("done" if "own: done" in st else "NOT finished"), line)
        destroy("OWN PROOF ended"); return 0 if (m and m.group(1) == "0") else 3
    t1 = time.time()                                                             # 3) the on-pod proof (her own browser plays)
    while time.time() - t1 < 12 * 60:
        try:
            a = json.loads(get(f"https://{M['u8099']}/A_finish.json")); idx = get(f"https://{M['u8099']}/")
            if a.get("code") != 0 or "A-unexpected-banner" in idx or "A-5-ending-wide.png" not in idx:
                machine_row("proof FAILED", line); destroy(f"FAILED: on-pod proof (code {a.get('code')}, banner {'A-unexpected-banner' in idx})"); return 3
            break
        except Exception: time.sleep(15)
    else: machine_row("proof never finished", line); destroy("FAILED: proof never finished"); return 3

    out = inbox_run(f"echo $(( $(date +%s) + {int(STAY * 60)} )) > /root/out/vast_deadline && date -u -d @$(cat /root/out/vast_deadline) +%H:%M:%S")
    machine_row(f"OK, link sent, left running (self-destroy {out.split()[0] if out.split() else '?'} UTC)", line)
    lang = os.environ.get("NF_PROOF_LANG", "en")
    say("HOST LINK:\n" + f"https://{M['u8765']}/beta/freeze4?lang={lang}")
    say(f"machine {M['id']} at {M['dph']:.3f} USD/h stays up and DESTROYS ITSELF at {out.split()[0] if out.split() else '?'} UTC "
        f"({STAY:.0f} min). Stop sooner: vastai destroy instance {M['id']}")
    return 0


def main():
    if len(SHA) != 40: say("usage: nova_vast.py <full 40-char commit> [tries=2]"); sys.exit(2)
    missing = [k for k in NEED if not K.get(k)]
    if missing: say("REFUSED: missing keys", missing); sys.exit(2)
    try:                                                                        # an empty OpenAI account = she cannot speak (nova_go.py)
        r = urllib.request.Request("https://api.openai.com/v1/chat/completions", method="POST", data=json.dumps({"model": "gpt-4o-mini", "max_tokens": 1, "messages": [{"role": "user", "content": "hi"}]}).encode(),
                                   headers={"Authorization": "Bearer " + K["OPENAI_API_KEY"], "Content-Type": "application/json"})
        urllib.request.urlopen(r, timeout=30).read()
    except urllib.error.HTTPError as e:
        if "insufficient_quota" in e.read().decode("utf-8", "replace"): say("REFUSED: the OpenAI account has no credit -- top up first"); sys.exit(2)
        say("openai check:", e.code, "(not blocking)")
    except Exception as e: say("openai check:", str(e)[:80], "(not blocking)")
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(s, on_signal)
    rc = 5
    for k in range(1, TRIES + 1):
        say(f"nova_vast: try {k} of {TRIES} | spent so far about {M['spent']:.2f} USD (cap {CAP_USD:.2f}) | commit {SHA[:8]}")
        try: rc = one_machine()
        except SystemExit as e: say(str(e)[:200]); destroy("stopped: " + str(e)[:100]); finish(2 if "REFUSED" in str(e) else 3)
        except Exception as e: say(f"FAILED: {type(e).__name__}: {str(e)[:200]}"); destroy(f"FAILED: {type(e).__name__}"); finish(3)
        if rc != 5: finish(rc)
        say(f"slow machine on try {k} -> another one"); time.sleep(5)
    say("every machine was slow"); finish(5)


if __name__ == "__main__": main()
