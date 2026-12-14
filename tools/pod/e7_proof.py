#!/usr/bin/env python3
"""tools/pod/e7_proof.py -- runs ON THE POD (NF_PROOF_PAGE=energy7, tools/pod/nova_final_pod.sh): the pod's own Chrome plays Nova Energy
Dance v7 (/beta/energy7 = the Freeze v4 intro + GO LOW + the Energy Dance, docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md) and Freeze v4
(/beta/freeze4) WITH her live brain, her live Ditto lips and her live SoulX face, recorded with the tab's sound, under real-world
conditions (2026-12-13 job 2: a real girl in a cafe - her picture flickered and Nova did not hear the girl).
E7_SCEN = comma list of mock children (default "1,2,3,4,5"; 6 = typed "im rafy", 7 = quiet child), each a fresh page and its own recording:
  1 normal    energy7, the recorded girl (dance-kid-mirrored), "Hi Nova! My name is Shuki.", "Yes! I love dancing.", "Yes! I am ready!"
  2 cafe      energy7, the same voice lines with cafe ambience mixed under them at -15 dB (tools/pod/assets/cafe_bed.mp3, looped all
              game); the Ready answer goes through "Tap and talk"
  3 weak      energy7, the network throttled on the page (CDP: 1.5 Mbps, 150 ms, 2 % loss) for the whole game + a 6 s hard dip
              (0.3 Mbps, 400 ms, 20 % loss) after her greeting: her picture must fall back to her local clip, never freeze
  4 typed     energy7, no voice at all: the name and "yes" are TYPED in the text box under the camera
  5 freeze    freeze4, cafe noise under the voice, the name typed; ends 25 s into the game (the intro + the text box are the test)
Outputs in $OUT per scenario n: e7-qa-<n>.mp4, e7-qa-<n>-<k>-<stage>.png, e7-qa-<n>-page.json; e7-proof.log (one VERDICT line per
scenario, the last line = the summary). Never reads a key."""
import array, base64, json, math, os, subprocess, sys, tempfile, time, wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import freeze4_proof as F                                               # noqa: E402

OUT, BASE = F.OUT, F.BASE
CAP_S = float(os.environ.get("E7_CAP_S", "330"))
KIDS = {k: os.environ.get("KID_WAV_" + k.upper(), f"/root/kid_{k}.wav") for k in ("name", "chat", "ready")}
CAFE = os.environ.get("CAFE_WAV", "/root/cafe.wav")
CAFE_UNDER_DB = float(os.environ.get("E7_CAFE_UNDER_DB", "15"))        # the brief: "a cafe ambience track at about -15 dB under the voice"
E7Q = "rec=0&backend=wasm&replay=dance-kid-mirrored&sync=1"
if os.environ.get("E7_EXTRA_Q"): E7Q += "&" + os.environ["E7_EXTRA_Q"]   # 2026-12-13 v8: e.g. introface=0 for the Ditto soft-calm body test
F4Q = "rec=0&replay=own-right-up,frozen-body,dance-hype,still-sway&checked=1&facewait=40&lang=en"
SCEN = {"1": dict(tag="normal", page="energy7", q=E7Q, say=["name", "chat", "ready"]),
        "2": dict(tag="cafe", page="energy7", q=E7Q, say=["name", "chat", "ready"], cafe=True, tapready=True),
        "3": dict(tag="weak", page="energy7", q=E7Q, say=["name", "chat", "ready"], net=True),
        "4": dict(tag="typed", page="energy7", q=E7Q, say=[], type={"name": "My name is Shuki", "ready": "yes"}),
        "5": dict(tag="freeze", page="freeze4", q=F4Q, say=["chat"], cafe=True, type={"name": "My name is Shuki"}, stop_after_game_s=25),
        # 2026-12-14 Refael live 082836: (6) a lowercase typed name must be caught, never "That's okay, let's play!" after she said it;
        # (7) a fully quiet child: she says at most her greeting + ONE re-ask, then listens - no talking to herself, no "step back".
        "6": dict(tag="rafy", page="energy7", q=E7Q, say=[], type={"name": "im rafy", "ready": "yes"}, expect="rafy"),
        "7": dict(tag="quiet", page="energy7", q=E7Q, say=[], quiet_s=45),
        # 2026-12-14 SHARED INTRO: (8) the child types "freeze" at the game pick -> the Freeze page, no second greeting, the game starts
        # 2026-12-14 FREEZE PERFECT: (9) the whole Freeze game (recorded child moves, typed name, cafe noise) to its result screen
        "9": dict(tag="freezefull", page="freeze4", q=F4Q, say=["chat"], cafe=True, type={"name": "My name is Shuki"}),
        # 2026-12-14 THE GAME LOOP (Refael: "1 min dance between games, then another game?"):
        # (10) Energy game -> 1-min dance break -> "Wanna play Freeze now?" typed "freeze" -> the Freeze page plays
        "10": dict(tag="loopE", page="energy7", q=E7Q, say=[], type={"name": "im rafy", "pick": "energy", "ready": "yes", "next": "freeze"}, expect="rafy", loop="E", cap=480),
        # (11) Freeze (from the shared intro) -> her "dance break" -> the Energy page -> 1-min break -> "Wanna play Energy now?" typed
        #      "energy" -> the Energy dance starts
        "11": dict(tag="loopF", page="freeze4", q=F4Q + "&e7from=1&name=Rafy&e7replay=dance-kid-mirrored&sync=1", say=[], cafe=True, type={"next": "energy"}, loop="F", cap=480),
        # 2026-12-14 FINAL CHECK, 3 kinds of child x both games: Energy normal (1) / quiet (7) / ENERGETIC (12); Freeze normal (9) /
        # QUIET (13) / ENERGETIC (14). Energetic = answers fast (0.2 s after her) AND talks over her once (a barge-in) in the chat.
        "12": dict(tag="energetic", page="energy7", q=E7Q, say=["name", "chat", "ready"], fast=True, cap=480),
        "13": dict(tag="freezequiet", page="freeze4", q=F4Q, say=[], full_ok=True, cap=480),
        "14": dict(tag="freezeenergetic", page="freeze4", q=F4Q, say=["name", "chat"], cafe=True, fast=True, full_ok=True, cap=480),
        "8": dict(tag="pickfreeze", page="energy7", q=E7Q, say=[], type={"name": "im rafy", "pick": "freeze"}, expect="rafy", pickfreeze=True)}
NET_BASE = dict(offline=False, latency=150, downloadThroughput=1.5e6 / 8, uploadThroughput=1.5e6 / 8, packetLoss=2, packetQueueLength=0, packetReordering=False)
NET_DIP = dict(offline=False, latency=400, downloadThroughput=0.3e6 / 8, uploadThroughput=0.3e6 / 8, packetLoss=20, packetQueueLength=0, packetReordering=False)
# 2026-12-13 (fix 6, pod 347hbacwsjde0j run 3 NOT RUN: the throttle hit the 17 MB preload, Play was clicked on a not-ready page). Two more
# holes found while fixing it: (1) CDP network emulation shapes the page's HTTP + WebSocket only - her live picture and voice come over
# WebRTC (LiveKit) and are NOT shaped by it, so the picture fallback could never be tested that way; (2) the throttle stayed on if the run
# crashed. Now: the page loads and preloads at full speed (Play enabled = preload done, never the red banner), THEN the weak network goes on
# at two levels - CDP (HTTP/WS: the brain socket, the mic upload) and, when the pod container allows it (NET_ADMIN), tc netem on the pod's
# default interface (the same 1.5 Mbps / 150 ms / 2 % and the 6 s dip at 0.3 Mbps / 400 ms / 20 %). Egress shaping on the pod = her video
# leaves the pod at 1.5 Mbps (the agent publishes it from this pod) - the child's weak downlink as Chrome sees it. It also slows the pod's
# own OpenAI socket (harder than a real child's wifi - say so when reading the result). Without NET_ADMIN the run says so in its VERDICT
# ("WebRTC not shaped") and does not demand a picture fallback. Always cleared in a finally.
NETEM_BASE, NETEM_DIP = "delay 150ms loss 2% rate 1500kbit", "delay 400ms loss 20% rate 300kbit"


def netem(spec):
    """tc netem on the default interface; spec None = clear. -> (ok, message)."""
    try:
        dev = subprocess.run(["sh", "-c", "ip route show default | awk '{print $5; exit}'"], capture_output=True, text=True, timeout=5).stdout.strip() or "eth0"
        cmd = ["tc", "qdisc", "del", "dev", dev, "root"] if spec is None else ["tc", "qdisc", "replace", "dev", dev, "root", "netem"] + spec.split()
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        ok = r.returncode == 0 or (spec is None and "No such file" in (r.stderr or "") + (r.stdout or ""))
        return ok, f"{dev}: {' '.join(cmd[3:]) if spec else 'cleared'}" + ("" if ok else f" FAILED ({(r.stderr or '').strip()[:120]})")
    except Exception as e:
        return False, f"tc not usable: {type(e).__name__} {str(e)[:80]}"

# the mock child's microphone: a voice line plays into the page's microphone (and the recording); the cafe bed loops under it
KIDMIC = r"""
(() => {
  const md = navigator.mediaDevices; if (!md || !md.getUserMedia) return;
  const real = md.getUserMedia.bind(md); let ctx = null, dest = null;
  const ensure = () => { if (!ctx) { ctx = new AudioContext(); dest = ctx.createMediaStreamDestination();
      const n = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate), d = n.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * 0.002;
      const ns = ctx.createBufferSource(); ns.buffer = n; ns.loop = true; ns.connect(dest); ns.start(); } return dest; };
  window.__kidMic = { asked: [], given: 0, said: 0, cafe: 0 };
  md.getUserMedia = async (c) => {
    window.__kidMic.asked.push(JSON.stringify(c).slice(0, 120));
    const s = await real(c);
    if (c && c.audio) { s.getAudioTracks().forEach(t => { t.stop(); s.removeTrack(t); }); window.__kidMic.given++;
      const t = ensure().stream.getAudioTracks()[0].clone(); if (!c.video) return new MediaStream([t]); s.addTrack(t); }
    return s;
  };
  const dec = async (b64) => { ensure(); if (ctx.state === 'suspended') await ctx.resume(); const bin = atob(b64), u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return ctx.decodeAudioData(u.buffer); };
  window.__kidSay = async (b64) => { const buf = await dec(b64), n = ctx.createBufferSource(); n.buffer = buf; n.connect(dest); n.connect(ctx.destination); n.start(); window.__kidMic.said++; return buf.duration; };
  window.__kidCafe = async (b64, gain) => { const buf = await dec(b64), n = ctx.createBufferSource(), g = ctx.createGain(); g.gain.value = gain; n.buffer = buf; n.loop = true; n.connect(g); g.connect(dest); g.connect(ctx.destination); n.start(); window.__kidMic.cafe = gain; return buf.duration; };
})();
"""


def b64(p): return base64.b64encode(open(p, "rb").read()).decode() if os.path.exists(p) and os.path.getsize(p) > 2000 else None


def rms_db(p):
    try:
        w = wave.open(p); a = array.array("h", w.readframes(w.getnframes())); w.close()
        a = [x for x in a if abs(x) > 300] or list(a)                     # the voiced part (leading/trailing silence out)
        return 20 * math.log10(max(1e-9, math.sqrt(sum(x * x for x in a) / max(1, len(a))) / 32768.0))
    except Exception: return None


def run(p, n, sc, kid):
    page = sc["page"]; url = f"{BASE}/beta/{page}?{sc['q']}"
    ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix="e7chrome-"), executable_path=F.CHROME, headless=False,
        no_viewport=True, permissions=["camera", "microphone"], args=[
        "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-audio-capture={F.SILENCE}",
        f"--window-size={F.W},{F.H}", "--window-position=0,0", "--kiosk", "--no-first-run", "--disable-infobars", "--password-store=basic", "--no-sandbox", "--noerrdialogs"])
    ctx.add_init_script(KIDMIC)
    pg = ctx.pages[0] if ctx.pages else ctx.new_page(); con = []
    pg.on("console", lambda m: con.append(f"[{m.type}] {m.text}")); pg.on("pageerror", lambda e: con.append(f"[pageerror] {e}"))
    cdp = None
    pg.goto(url); t0 = time.time()
    pg.wait_for_function("() => (document.getElementById('go') && !document.getElementById('go').disabled && /Play|▶/.test(document.getElementById('go').textContent)) || !document.getElementById('banner').classList.contains('hidden')", timeout=240000)
    print(f"[{n} {sc['tag']}] ready after", round(time.time() - t0, 1), "s", flush=True)
    shaped = None
    if sc.get("net"):                                                    # the weak network hits the LIVE game only (the page is loaded AND preloaded)
        if not pg.evaluate("() => { const g = document.getElementById('go'); return !!g && !g.disabled && /Play|▶/.test(g.textContent); }"):
            raise RuntimeError("weak-network run: the page is not ready (red banner or preload not done) - not throttling a broken page")
        cdp = ctx.new_cdp_session(pg); cdp.send("Network.enable"); cdp.send("Network.emulateNetworkConditions", NET_BASE)
        shaped, msg = netem(NETEM_BASE)
        print(f"[{n} {sc['tag']}] network throttled AFTER the preload: CDP (HTTP/WS) {NET_BASE} | WebRTC (tc netem) {msg}", flush=True)
    if sc.get("cafe") and kid.get("cafe"):
        pg.evaluate("([b, g]) => window.__kidCafe(b, g)", [kid["cafe"], kid["cafe_gain"]]); print(f"[{n} {sc['tag']}] cafe bed on, gain {kid['cafe_gain']:.3f}", flush=True)
    rec = F.recorder_start(os.path.join(OUT, f"e7-qa-{n}.mp4")); time.sleep(1.0)
    pg.mouse.click(*pg.evaluate("() => { const r = document.getElementById('go').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }"))
    H = lambda k, re_='': f"e.kind==='{k}'" + (f"&&/{re_}/.test(typeof e.detail==='string'?e.detail:JSON.stringify(e.detail))" if re_ else "")
    cnt = lambda k, m: f"(window.novaLog.filter(x=>x.kind==='{k}').length>={m})"
    marks = [("reveal", H('magic', 'entrance done'), 0.5), ("greet", H('greeting', 'first sound'), 1.5), ("name", H('you-text'), 1.0),
             ("chat", H('lead', 'step CHAT'), 2.0), ("bar", H('lead', 'gold bar armed'), 1.0), ("lower", H('line', 'Lower'), 1.0),
             ("win", H('drop-win'), 0.15), ("cheer", H('line', 'own words: win'), 2.0), ("ready", H('ready-open'), 0.6), ("go", H('ready-yes'), 1.5),
             ("dance", H('count', 'DANCE'), 3.0), ("card", H('card'), 0.6), ("fire", H('FIRE'), 0.5), ("face-1", H('face-on'), 1.2), ("face-2", cnt('face-on', 2), 1.2),
             ("fallback", H('steady', 'fallback'), 0.3), ("live-again", H('steady', '"to":"live"'), 0.3), ("typed", H('typed'), 0.6), ("tap", H('tap-talk'), 0.4),
             ("goodbye", H('goodbye'), 2.5), ("result", H('result'), 2.5), ("freeze-game", H('music', 'song started'), 3.0)]
    seen, k_, t_end, said, done = set(), 0, time.time() + sc.get("cap", CAP_S), {}, {}
    L = []; allL = {}                                                     # 2026-12-14: the loop crosses pages - every page's log is kept
    while time.time() < t_end:
        try: L = pg.evaluate("() => window.novaLog || window.freeze4Log || []") or []   # 2026-12-14: a page switch (energy7 -> freeze4) returns None mid-navigation
        except Exception: time.sleep(0.5); continue
        try: allL[(pg.url or "").split("?")[0]] = L
        except Exception: pass
        txt = lambda e: e["detail"] if isinstance(e["detail"], str) else json.dumps(e["detail"])
        has = lambda k, s='': any(e["kind"] == k and s in txt(e) for e in L)
        last_t = lambda k, s='': max([e["t"] for e in L if e["kind"] == k and s in txt(e)] or [None]) if has(k, s) else None
        for name, cond, wait in marks:
            if name in seen: continue
            try: hit = pg.evaluate(f"() => (window.novaLog || []).some(e => {cond})")
            except Exception: hit = False
            if hit:
                seen.add(name); k_ += 1; time.sleep(wait); F.shot(pg, f"e7-qa-{n}-{k_:02d}-{name}.png")
        try:
            now_t = pg.evaluate("() => (performance.now() - (window.freeze4T0 || 0)) / 1000") or 0
            her_quiet = pg.evaluate("() => { const L = window.novaLog || []; const v = L.filter(e => e.kind === 'her-voice').slice(-1)[0]; return !v || v.detail === 'end' ? (v ? v.t : 0) : -1; }")
        except Exception: time.sleep(0.5); continue
        sayk = lambda key: pg.evaluate("b => window.__kidSay(b)", kid[key]) if kid.get(key) else None
        def typek(key):
            pg.click(".kin input"); pg.keyboard.type(sc["type"][key], delay=60); pg.keyboard.press("Enter"); return sc["type"][key]
        # the name: 0.8 s after her greeting played out
        if "name" not in said and has("lead", "greeting played"):
            time.sleep(0.8)
            if "name" in sc.get("type", {}): said["name"] = typek("name")
            elif "name" in sc["say"]: said["name"] = sayk("name")
            else: said["name"] = None
        # the chat answer: her question after the name has played out (her voice quiet 0.7 s after CHAT began)
        ct = last_t("lead", "step CHAT")
        gap = 0.2 if sc.get("fast") else 0.7
        if "chat" in sc["say"] and "chat" not in said and ct is not None and her_quiet != -1 and her_quiet > ct and now_t - her_quiet > gap:
            said["chat"] = sayk("chat")
        if sc.get("fast") and "chat" in said and "barge" not in said and her_quiet == -1 and ct is not None and now_t - ct > 3:
            said["barge"] = sayk("chat"); print(f"[{n}] energetic child talks over her (barge-in)", flush=True)
        # Ready: her ready question played out (or 6 s after the Ready turn opened)
        rt = last_t("ready-open")
        if "ready" not in said and rt is not None and (has("ready", "played out") or now_t - rt > 6) and (her_quiet != -1 and now_t - max(her_quiet, rt) > 0.8):
            if "ready" in sc.get("type", {}): said["ready"] = typek("ready")
            elif sc.get("tapready") and kid.get("ready"):
                pg.click(".kin .tap"); time.sleep(0.3); d = sayk("ready") or 1.5; time.sleep(d + 0.5)
                if pg.evaluate("() => document.querySelector('.kin .tap').classList.contains('on')"): pg.click(".kin .tap")
                said["ready"] = "tap+" + str(round(d, 1))
            elif "ready" in sc["say"]: said["ready"] = sayk("ready")
            else: said["ready"] = None
        if cdp and "dip" not in done and has("lead", "greeting played"):
            done["dip"] = time.time(); cdp.send("Network.emulateNetworkConditions", NET_DIP); print(f"[{n}] network DIP on" + (" | " + netem(NETEM_DIP)[1] if shaped else ""), flush=True)
        if cdp and done.get("dip") and "dipoff" not in done and time.time() - done["dip"] > 6:
            done["dipoff"] = 1; cdp.send("Network.emulateNetworkConditions", NET_BASE); print(f"[{n}] network DIP off (back to the throttled base)" + (" | " + netem(NETEM_BASE)[1] if shaped else ""), flush=True)
        if sc.get("stop_after_game_s") and has("music", "song started"):
            if "gs" not in done: done["gs"] = time.time()
            elif time.time() - done["gs"] > sc["stop_after_game_s"]: break
        if "pick" in sc.get("type", {}) and "pick" not in said and has("screen", "5-pick") and her_quiet != -1 and now_t - max(her_quiet, last_t("screen", "5-pick") or 0) > 0.8:
            said["pick"] = typek("pick")
        if sc.get("pickfreeze") and "pick" in said and "go2" not in done and "freeze4" in (pg.url or ""):
            try:
                if pg.is_visible("#go"): time.sleep(1.0); pg.click("#go"); done["go2"] = time.time(); print(f"[{n}] freeze page: tapped Play (the browser needs a tap after the page switch)", flush=True)
            except Exception: pass
        if sc.get("pickfreeze") and has("lead", "from the shared intro") and has("music", "song started"):
            if "fz" not in done: done["fz"] = time.time()
            elif time.time() - done["fz"] > 12: break
        if sc.get("quiet_s") and has("lead", "greeting played"):
            if "q0" not in done: done["q0"] = time.time()
            elif time.time() - done["q0"] > sc["quiet_s"]: break
        if sc.get("loop"):
            nk = "next-game"
            if "next" in sc.get("type", {}) and "next" not in said and has(nk, "asked") and her_quiet != -1 and now_t - max(her_quiet, last_t(nk, "asked") or 0) > 0.8:
                said["next"] = typek("next")
            want = "freeze4" if sc["loop"] == "E" else "energy7"
            if "next" in said or (sc["loop"] == "F" and done.get("left")):
                try:
                    if want in (pg.url or "") and "go2" not in done and pg.is_visible("#go"):
                        time.sleep(1.0); pg.click("#go"); done["go2"] = time.time(); print(f"[{n}] {want}: tapped Play (a tap after the page switch)", flush=True)
                except Exception: pass
            if sc["loop"] == "F" and has("next", "to ") : done["left"] = 1
            if sc["loop"] == "F" and not done.get("left") and "energy7" in (pg.url or ""): done["left"] = 1
            if sc["loop"] == "E" and has("lead", "from the shared intro") and has("music", "song started"):
                if "fz" not in done: done["fz"] = time.time()
                elif time.time() - done["fz"] > 12: break
            if sc["loop"] == "F" and "energy7" in (pg.url or "") and has("song-start"):
                if "es" not in done: done["es"] = time.time()
                elif time.time() - done["es"] > 15: break
        elif "result" in seen: break
        if any(e["kind"] in ("refused", "FATAL") for e in L): F.shot(pg, f"e7-qa-{n}-refused.png"); break
        time.sleep(0.25)
    time.sleep(3)
    if sc.get("net"):                                                    # the weak network ends with the game (the next scenario starts clean)
        try: cdp.send("Network.emulateNetworkConditions", dict(NET_BASE, latency=0, downloadThroughput=-1, uploadThroughput=-1, packetLoss=0))
        except Exception: pass
        if shaped: print(f"[{n}] network restored | {netem(None)[1]}", flush=True)
    data = pg.evaluate("() => ({ log: window.novaLog, sid: window.__sessionLog?.sid, drop: window.__e7?.drop || null, mic: window.__kidMic, url: location.href.split('?')[0] })")
    F.recorder_stop(rec); pg.goto("about:blank"); time.sleep(2); ctx.close()
    with open(os.path.join(OUT, f"e7-qa-{n}-page.json"), "w") as fh: json.dump({**data, "said": said, "done": {k: 1 for k in done}, "console": con[-300:]}, fh)
    if sc.get("loop"):                                                    # the earlier page(s) + the last page's final log
        last_url = data.get("url")
        data["log"] = sum((v for u, v in allL.items() if u != last_url), []) + (data.get("log") or [])
    L = data.get("log") or []; kk = lambda kind: [e for e in L if e["kind"] == kind]   # 2026-12-14: a page that never loaded (404) gives no log
    J = lambda e: e["detail"] if isinstance(e["detail"], dict) else (json.loads(e["detail"]) if str(e["detail"]).startswith("{") else {})
    vol = subprocess.run(["ffmpeg", "-i", os.path.join(OUT, f"e7-qa-{n}.mp4"), "-vn", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    mean = next((l.split("mean_volume:")[1].strip() for l in vol.splitlines() if "mean_volume" in l), "?")
    errs = [c for c in con if "pageerror" in c]
    chk = {"reply": [J(e) for e in kk("reply-time")], "kid": [e["detail"] for e in kk("you-text")], "typed": [e["detail"] for e in kk("typed")],
           "tap": [e["detail"] for e in kk("tap-talk")], "levels": [J(e).get("peakDb") for e in kk("kid-level")], "unclear": [e["detail"][:60] for e in kk("you-unclear")],
           "her": [J(e).get("text", "") for e in kk("lead-her")], "steady": [e["detail"] for e in kk("steady") + kk("steady-face")],
           "play_to_dance": [J(e) for e in kk("play-to-dance")], "ready": [J(e) for e in kk("ready-yes")], "drop": data.get("drop"),
           "backups": [e["detail"][:90] for e in kk("lead") if "backup" in str(e["detail"])], "refused": [e["detail"] for e in kk("refused")],
           "errors": errs[:5], "result": (kk("result") or [{"detail": "{}"}])[-1]["detail"] if kk("result") else None, "mean_db": mean, "sid": data.get("sid"), "said": said}
    exp = sc.get("expect", "shuki")
    heard_name = any(exp in str(e["detail"]).lower() for e in kk("you-text"))
    pushes = [str(e["detail"]) for e in kk("lead") if "push " in str(e["detail"])]
    ok = not kk("refused") and not errs and heard_name and (bool(kk("result")) if page == "energy7" else has("music", "song started"))
    if sc.get("expect"):                                                   # the name was caught by the page and the no-name line never played
        caught = any(('"name": "%s"' % exp) in str(e["detail"]).lower().replace('":"', '": "') for e in kk("lead-kid")) or any(("name from her own echo: " + exp) in str(e["detail"]).lower() for e in kk("lead"))
        noname = any("(noname)" in x for x in pushes)
        print(f"[{n} {sc['tag']}] name caught by the page {caught} | no-name line played {noname}", flush=True)
        ok = ok and caught and not noname
    if sc.get("tag") == "freezefull":                                      # the whole Freeze game reached its end (the result mark)
        ok = ok and bool(kk("result")); print(f"[{n} freezefull] game end reached {bool(kk('result'))}", flush=True)
    if sc.get("pickfreeze"):                                               # the Freeze page took over: no greeting there, the rule line, the song
        fz_rule = any("from the shared intro" in str(e["detail"]) for e in kk("lead")); fz_song = any("song started" in str(e["detail"]) for e in kk("music"))
        fz_greet = any("(greet)" in str(e["detail"]) for e in kk("lead"))
        print(f"[{n} {sc['tag']}] freeze page: rule line {fz_rule} | song {fz_song} | greeted again {fz_greet}", flush=True)
        ok = not kk("refused") and not errs and fz_rule and fz_song and not fz_greet
    if sc.get("quiet_s"):                                                  # quiet child: greeting + at most one re-ask, nothing else
        heard_name = True
        talk_to_self = [x for x in pushes if not ("(greet)" in x or "(reask)" in x)]
        print(f"[{n} {sc['tag']}] her pushed lines {pushes} | lines after the re-ask {talk_to_self}", flush=True)
        ok = not kk("refused") and not errs and len(pushes) <= 2 and not talk_to_self
    if sc.get("loop"):                                                     # the loop: a real 1-min break, the yes, the next game really started
        brk_s = [J(e) for e in kk("break") if J(e).get("start")]; brk_e = [J(e) for e in kk("break") if J(e).get("end")]
        nxt = [J(e) for e in kk("next-game") if J(e).get("ans")]; lines = [J(e).get("line") for e in kk("break") if J(e).get("line")]
        if sc["loop"] == "E":
            nxt_ok = any(x.get("ans") == "freeze" for x in nxt)
            started = any("from the shared intro" in str(e["detail"]) for e in kk("lead")) and any("song started" in str(e["detail"]) for e in kk("music"))
        else:
            nxt_ok = any(x.get("ans") == "energy" for x in nxt)
            started = bool(kk("song-start")) and bool([e for e in kk("result") if "rounds" in str(e["detail"])])
        brk_ms = brk_e[0].get("ms") if brk_e else None
        print(f"[{n} {sc['tag']}] break start {bool(brk_s)} | break end {bool(brk_e)} ({brk_ms} ms) | her break lines {lines} | next {nxt} | next game started {started}", flush=True)
        ok = not kk("refused") and not errs and bool(brk_s) and bool(brk_e) and (brk_ms or 0) > 55000 and nxt_ok and started
        if sc["loop"] == "E": ok = ok and heard_name
    if sc.get("full_ok"):                                                  # a whole game for a child without a caught name (quiet / loud)
        song = any("song started" in str(e["detail"]) for e in kk("music"))
        ok = not kk("refused") and not errs and song and bool(kk("result"))
        print(f"[{n} {sc['tag']}] song {song} | result {bool(kk('result'))}", flush=True)
    if sc.get("net") and shaped: ok = ok and bool(kk("steady"))         # her picture was really shaped: it must have fallen back (and it is logged)
    if sc.get("net") and not shaped: print(f"[{n} {sc['tag']}] NOTE: WebRTC not shaped (no tc/NET_ADMIN on this pod) - only HTTP/WS were weak; no picture fallback demanded", flush=True)
    print(f"[{n} {sc['tag']}] CHECKS", json.dumps(chk, default=str)[:6000], flush=True)
    print(f"VERDICT {n} {sc['tag']} {'PASS' if ok else 'FAIL'}: name heard {heard_name}{(' | WebRTC shaped ' + str(bool(shaped))) if sc.get('net') else ''} | screens {[e['detail'] for e in kk('screen')]} | sid {data.get('sid')}", flush=True)
    return ok


def face_healthy(wait_s):
    """True when her face server answers on :8010 (http 200) within wait_s seconds."""
    import urllib.request
    t0 = time.time()
    while time.time() - t0 < wait_s:
        try:
            with urllib.request.urlopen("http://127.0.0.1:8010/", timeout=4) as r:
                if r.status == 200: return True
        except Exception: pass
        time.sleep(3)
    return False


def main():
    from playwright.sync_api import sync_playwright
    kid = {k: b64(p) for k, p in KIDS.items()}
    kid["cafe"] = b64(CAFE)
    v, c = rms_db(KIDS["name"]), rms_db(CAFE)
    kid["cafe_gain"] = 10 ** ((v - CAFE_UNDER_DB - c) / 20) if (v is not None and c is not None) else 0.1
    print("kid lines:", {k: bool(x) for k, x in kid.items() if k != "cafe_gain"}, "| voice %.1f dBFS, cafe %.1f dBFS -> gain %.3f (cafe %.1f dB under the voice)"
          % (v or 0, c or 0, kid["cafe_gain"], CAFE_UNDER_DB), flush=True)
    res = {}
    with sync_playwright() as p:
        for n in [x.strip() for x in os.environ.get("E7_SCEN", "1,2,3,4,5").split(",") if x.strip() in SCEN]:
            # ENERGY v8 (law 12): her face server must answer before a scenario starts (the pod's watchdog restarts it); a scenario
            # that fails while the face was down is run again, at most twice - never reported as "not run".
            for attempt in (1, 2, 3):
                fh = face_healthy(90)
                print(f"[{n}] face health before attempt {attempt}: {'OK' if fh else 'DOWN (90 s)'}", flush=True)
                try: res[n] = run(p, n, SCEN[n], kid)
                except Exception as e: print(f"[{n}] FAILED {type(e).__name__}: {str(e)[:300]}", flush=True); res[n] = False
                finally:
                    if SCEN[n].get("net"): print(f"[{n}] netem cleanup: {netem(None)[1]}", flush=True)   # never leave the pod throttled
                # LAW 14 TRUE-LOOK (2026-12-14): close the face server's own recording after every scenario so the exact
                # published video + voice of THIS run is kept as face/wide_published_e7s<n>.mp4 (pulled by nova_go).
                try:
                    import urllib.request as _u
                    _r = _u.urlopen(_u.Request(f"http://127.0.0.1:8010/finish?tag=e7s{n}", data=b"", method="POST"), timeout=180).read()
                    print(f"[{n}] true-look finish: {_r.decode()[:200]}", flush=True)
                except Exception as _e: print(f"[{n}] true-look finish FAILED: {str(_e)[:120]}", flush=True)
                if res[n] or face_healthy(5): break
                print(f"[{n}] her face server was down during the run - rerun", flush=True)
    print("VERDICT", "PASS" if res and all(res.values()) else "FAIL", ": QA", json.dumps(res), flush=True)
    return 0 if res and all(res.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
