#!/usr/bin/env python3
"""tools/pod/nova_multi_child.py -- runs ON THE POD (NF_MULTI): ONE simulated child on ONE seat of a shared pod, from the
Play tap to her goodbye (docs/NOVA-MULTI-2026-12-03.md). tools/pod/nova_multi.py starts one of these per child, at once.

  nova_multi_child.py play <tag> <seat>        intro (recorded child lines) -> the WHOLE Freeze game -> the ending
  nova_multi_child.py banner <tag> <s-value>   only opens /beta/freeze4?s=<value> and says what the page shows (the red banner)

The real page in the pod's own Chrome (its own screen DISPLAY and its own sound sink PULSE_SINK), the real brain of that
seat (BASE), the real face server of that seat (FACE_URL). The child = the hear rig's recorded lines (test/phrases) spoken
into the page's microphone by the proof's stand-in (nova_final_proof.KIDMIC), with the intro A/B's scenario rules
(tools/pod/nova_ab.py: a line is spoken only after 1.8 s of her silence) and the proof's game / ending lines.
Per child it keeps: the page log, a per-frame probe (her voice level, the SoulX mouth motion, pictures received), the
screen recording with sound, screenshots of each stage, and the seat's face-server counters before and after.
Numbers are made from these files by tools/pod/nova_multi_report.py. Never reads or prints a key.
"""
import base64, json, os, sys, time, urllib.request, wave

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import freeze4_proof as F                                               # noqa: E402
import nova_final_proof as P                                            # noqa: E402

OUT, BASE = F.OUT, F.BASE
PHR = os.environ.get("AB_PHRASES", os.path.join(HERE, "..", "..", "test", "phrases"))
LANG = os.environ.get("NF_PROOF_LANG", "en")
# the intro A/B's "clean" rule (tools/pod/nova_ab.py SC: 1.8 s of her silence before he speaks - just over her longest
# measured pause, 1.76 s) with one more long turn in LIGHT, so every session gives 3 clean intro turns to time.
# [CLI-FILL] 3 turns: more samples per session without a longer run; the A/B's "hums" plan showed LIGHT turns work.
SCEN = os.environ.get("MULTI_SCEN", "NAME:open:1.8:hi_im_shuki;CHAT:open:1.8:my_dog_max;LIGHT:open:1.8:i_like_hiphop;LIGHT:hit:4")
CAP_S = float(os.environ.get("MULTI_RUN_CAP_S", "420"))                 # the proof's own cap (nova_final_proof.run_A)

# per animation frame: her voice level (the bridge's analyser on the sound really playing) and the mouth motion of the
# SoulX face (tools/pod/freeze4_proof.py's box: x 30-70 %, y 55-85 %); twice a second: pictures the browser has shown of
# her live face stream (the video element's own counter)
PROBE = r"""
(() => {
  const P = window.__mp = { t: [], v: [], mf: [], ft: [], fn: [], fd: [] };
  const c = document.createElement('canvas'); c.width = 48; c.height = 32; const g = c.getContext('2d', { willReadFrequently: true }); let prev = null, lastF = 0;
  const step = () => {
    try {
      const now = performance.now(); let v = 0; const an = window.__novaVoiceAnalyser;
      if (an) { const b = new Float32Array(an.fftSize); an.getFloatTimeDomainData(b); let s = 0; for (let i = 0; i < b.length; i++) s += b[i] * b[i]; v = Math.sqrt(s / b.length); }
      let m = 0; const f = document.getElementById('face');
      if (f && f.videoWidth) {
        g.drawImage(f, 0.30 * f.videoWidth, 0.55 * f.videoHeight, 0.40 * f.videoWidth, 0.30 * f.videoHeight, 0, 0, 48, 32);
        const d = g.getImageData(0, 0, 48, 32).data;
        if (prev) { let s = 0; for (let i = 0; i < d.length; i += 4) s += Math.abs(d[i] - prev[i]) + Math.abs(d[i + 1] - prev[i + 1]) + Math.abs(d[i + 2] - prev[i + 2]); m = s / (d.length / 4 * 3); }
        prev = d.slice();
        if (now - lastF >= 500 && f.getVideoPlaybackQuality) { lastF = now; const q = f.getVideoPlaybackQuality(); P.ft.push(+now.toFixed(0)); P.fn.push(q.totalVideoFrames); P.fd.push(q.droppedVideoFrames); }
      }
      if (P.t.length < 60 * 60 * 8) { P.t.push(+now.toFixed(1)); P.v.push(+v.toFixed(4)); P.mf.push(+m.toFixed(3)); }
    } catch (e) {}
    requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
})();
"""

STATE = """() => { const L = window.freeze4Log || [], hv = L.filter(e => e.kind === 'her-voice'), now = (performance.now() - (window.freeze4T0 || 0)) / 1000;
  const endQ = L.find(x => x.kind === 'ending' && String(x.detail).startsWith('question said'));
  return { step: (window.freeze4Lead || {}).step || '', her: !!hv.length && hv[hv.length - 1].detail === 'start', n: hv.filter(e => e.detail === 'start').length,
    arm: !!(window.freeze4Shoulder && window.freeze4Shoulder.on), stage: document.getElementById('novaPane').dataset.stage, gate: document.body.dataset.gate || '',
    shown: !!(window.freeze4Lead || {}).shown, banner: !document.getElementById('banner').classList.contains('hidden'), bannerText: document.getElementById('banner').innerText.slice(0, 300),
    greeted: L.some(e => e.kind === 'lead' && String(e.detail).startsWith('greeting played')), listening: document.getElementById('novaPane').classList.contains('listening'),
    air: L.some(e => e.kind === 'voice' && e.detail === 'air'), started: (window.novaEvents || []).some(e => e.event === 'round_start'),
    face: window.freeze4Face ? window.freeze4Face.state : null, ended: document.getElementById('end').classList.contains('on'),
    endQ: endQ ? now - endQ.t : null, endDone: L.some(e => e.kind === 'ending' && String(e.detail).startsWith('done')), seat: window.freeze4Seat || null }; }"""


def b64f(path):
    with open(path, "rb") as fh: return base64.b64encode(fh.read()).decode()


def last_word(path):
    """the clip's last sample over -35 dBFS, s (test/hear_rig/answer_latency.py's rule)"""
    import array
    f = wave.open(path); a = array.array("h", f.readframes(f.getnframes())); sr = f.getframerate() * f.getnchannels()
    idx = [i for i, v in enumerate(a) if abs(v) > 580]
    return round(idx[-1] / sr, 3) if idx else 0.0


def get_json(url, t=3):
    try: return json.loads(urllib.request.urlopen(url, timeout=t).read())
    except Exception as e: return {"error": str(e)[:80]}


def fsize(n):
    try: return os.path.getsize(os.path.join(OUT, n))
    except Exception: return 0


def play(tag, seat):
    from playwright.sync_api import sync_playwright
    pre = f"m-{tag}"
    with sync_playwright() as p:
        b = F.browser(p); ctx, pg, logs = F.page_of(b)
        if os.environ.get("NF_REC_PROOF") == "1": ctx.add_init_script("window.__SYNTH_MEDIA = 1;")
        ctx.add_init_script(P.KIDMIC); ctx.add_init_script(PROBE)
        url = (f"{BASE}/beta/freeze4?replay={os.environ.get('NF_PROOF_REPLAY', 'own-right-up,frozen-body,dance-hype,still-sway')}&rounds=2&checked=1&facewait=40&lang={LANG}"
               + P.PAGE_EXTRA + f"&shrug=off&rec=0&s={seat}" + os.environ.get("MULTI_PAGE_EXTRA", ""))
        rl, fl = f"rtlk_s{seat}.log", f"face_s{seat}.log"
        meta = {"tag": tag, "seat": seat, "url": url.replace(BASE, ""), "scenario": SCEN, "rtlk": rl, "facelog": fl, "rtlk0": fsize(rl), "face0": fsize(fl),
                "t_wall0": time.time(), "face_before": get_json(F.FACE + "/"), "seats_before": get_json(BASE + "/sessions")}
        pg.goto(url); time.sleep(3)
        rec = F.recorder_start(os.path.join(OUT, f"{pre}.mp4")) if os.environ.get("MULTI_REC", "1") == "1" else None
        time.sleep(1.5)
        t_go = float(os.environ.get("MULTI_GO_AT", "0"))                # all children tap Play at the same wall-clock instant (+ their stagger)
        while time.time() < t_go: time.sleep(0.02)
        pg.click("#go"); t0 = time.time(); meta["t_play_wall"] = t0
        EV = [dict(zip(("step", "mode", "after", "wav"), x.split(":") + [None])) for x in SCEN.split(";") if x]
        evs = {"i": 0, "step": "", "t_step": 0, "her": False, "t_her": 0, "n": 0, "t_arm": None, "t_prev": 0, "n_prev": 0, "d_prev": 0}
        got, kids, t_game = {}, [], None
        kid_game = os.environ.get("KID_WAV_GAME", "/root/kid_game.wav"); kid_end = os.environ.get("KID_WAV_END", "/root/kid_end.wav")

        def say(path, name, step):
            r = pg.evaluate("async ([b, w]) => { const d = await window.__kidSay(b); const t = performance.now(); window.freeze4Log.push({ t: +((t - window.freeze4T0) / 1000).toFixed(3), kind: 'rig-kid', detail: w }); return [t, d]; }", [b64f(path), name])
            kids.append({"wav": name, "step": step, "t_start_ms": r[0], "dur": r[1], "last_word_s": last_word(path)})
            print(tag, "KID says", name, "at", round(time.time() - t0, 2), "dur", round(r[1], 2), "step", step, flush=True)
            return r[1]

        def scenario(q, now):                                           # tools/pod/nova_ab.py scenario(): open + hit
            if q["step"] != evs["step"]: evs["step"] = q["step"]; evs["t_step"] = now; print(tag, "step", q["step"], round(now - t0, 2), flush=True)
            if q["her"] != evs["her"]: evs["her"] = q["her"]; evs["t_her"] = now
            evs["n"] = q["n"]
            if q["arm"] and evs["t_arm"] is None: evs["t_arm"] = now
            if evs["i"] >= len(EV): return
            e = EV[evs["i"]]; aft = float(e["after"] or 0); fire = False
            if e["step"] == q["step"] and (q["greeted"] or e["step"] != "NAME"):     # never before her greeting has played out
                if e["mode"] == "hit": fire = q["arm"] and now - evs["t_arm"] > aft
                else: fire = (not q["her"] and now - evs["t_her"] > aft and now - evs["t_step"] > aft and now - evs["t_prev"] > evs["d_prev"] + 0.3
                              and (evs["n"] > evs["n_prev"] or now - evs["t_prev"] > evs["d_prev"] + 7))
            if not fire: return
            evs["i"] += 1
            if e["mode"] == "hit":
                pg.evaluate("() => { window.freeze4Log.push({ t: +((performance.now() - window.freeze4T0) / 1000).toFixed(2), kind: 'rig-kid', detail: '(lifts the shoulder)' }); window.freeze4Shoulder.on && window.freeze4Shoulder.end('win'); }")
                print(tag, "KID lifts the shoulder at", round(now - t0, 2), flush=True)
            else:
                d = say(os.path.join(PHR, e["wav"] + ".wav"), e["wav"], e["step"]); evs["t_prev"] = now; evs["d_prev"] = d; evs["n_prev"] = q["n"]

        why = "cap"
        while time.time() - t0 < CAP_S:
            q = pg.evaluate(STATE); now = time.time()
            if t_game is None: scenario(q, now)
            if q["banner"] and "banner" not in got: got["banner"] = F.shot(pg, f"{pre}-unexpected-banner.png"); meta["banner_text"] = q["bannerText"]; print(tag, "BANNER", q["bannerText"][:200], flush=True)
            if q["banner"] and now - t0 > 20 and t_game is None: why = "banner"; break
            if q["shown"] and q["stage"] == "wide" and not q["gate"] and not q["ended"]:
                if q["her"] and now - evs["t_her"] > 0.9 and "talk" not in got: got["talk"] = F.shot(pg, f"{pre}-1-intro-talking.png")
                if q["listening"] and "listen" not in got: got["listen"] = F.shot(pg, f"{pre}-2-intro-listening.png")
            if q["stage"] == "game" and t_game is None: t_game = now; print(tag, "GAME at", round(now - t0, 2), flush=True)
            if t_game is not None and not q["ended"]:
                if q["started"] and (q["face"] or {}).get("live") and "pip" not in got and now - t_game > 2.5: got["pip"] = F.shot(pg, f"{pre}-3-game-face-tile.png")
                if (q["face"] or {}).get("badge") == "freeze" and "freeze" not in got: time.sleep(0.8); got["freeze"] = F.shot(pg, f"{pre}-4-freeze-hold.png")
                if q["air"] and "kidgame" not in got and os.path.exists(kid_game):          # the proof's game line (nova_final_proof.run_A)
                    got.setdefault("t_air", now)
                    if now - got["t_air"] > 0.3: got["kidgame"] = say(kid_game, "kid_game", "GAME")
            if q["ended"]:
                got.setdefault("t_end", now)
                if "endshot" not in got and now - got["t_end"] > 5: got["endshot"] = F.shot(pg, f"{pre}-5-ending.png")
                if "kidend" not in got and os.path.exists(kid_end) and (q["endQ"] or 0) > 0.8: got["kidend"] = say(kid_end, "kid_end", "END"); got["t_kidend"] = now
                if q["endDone"]:
                    got.setdefault("t_enddone", now)
                    if now - got["t_enddone"] > 3: why = "goodbye"; break
                elif now - got["t_end"] > 75: why = "ending-cap"; break
            time.sleep(0.1)
        try: F.shot(pg, f"{pre}-6-after.png")
        except Exception: pass
        if rec: F.recorder_stop(rec)
        meta["face_after"] = get_json(F.FACE + "/"); meta["t_wall1"] = time.time(); meta["seats_during"] = get_json(BASE + "/sessions")
        data = pg.evaluate("() => ({ log: window.freeze4Log || [], probe: window.__mp || null, events: window.novaEvents || [], t0: window.freeze4T0, now: performance.now(), face: window.freeze4Face ? window.freeze4Face.state : null, kidmic: window.__kidMic || null })")
        b.close(); time.sleep(2.5)                                      # the brain closes the session, the seat is free again
        meta.update({"kids": kids, "shots": sorted(k for k in got if not k.startswith("t_") and k not in ("kidgame", "kidend")), "reached_game": t_game is not None,
                     "t_game_s": round(t_game - t0, 2) if t_game else None, "ended": "t_end" in got, "goodbye": why == "goodbye", "stop": why, "run_s": round(time.time() - t0, 1),
                     "banner": "banner" in got, "rtlk1": fsize(rl), "face1": fsize(fl), "page_t0": data.get("t0"), "seats_after": get_json(BASE + "/sessions")})
        try: meta["finish"] = json.loads(urllib.request.urlopen(urllib.request.Request(F.FACE + "/finish?tag=" + "".join(c for c in tag if c.isalnum()), method="POST"), timeout=120).read())
        except Exception as e: meta["finish"] = {"error": str(e)[:80]}
        with open(os.path.join(OUT, f"{pre}-page.json"), "w") as fh: json.dump({"meta": meta, "log": data["log"], "probe": data["probe"], "events": data["events"]}, fh)
        with open(os.path.join(OUT, f"{pre}-console.log"), "w") as fh: fh.write("\n".join(logs) + "\n")
        print(tag, "done", json.dumps({k: meta[k] for k in ("reached_game", "t_game_s", "ended", "goodbye", "stop", "run_s", "shots", "banner")}), flush=True)
        return 0 if why == "goodbye" else 1


def banner(tag, s):
    """open the page on ?s=<s> and say what it shows: a seat (no banner) or the red banner with its words"""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=F.CHROME, headless=True, args=["--no-sandbox", "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--window-size=1280,720"])
        pg = br.new_context(viewport={"width": 1280, "height": 720}).new_page()
        pg.goto(f"{BASE}/beta/freeze4?lang={LANG}&s={s}"); time.sleep(float(os.environ.get("MULTI_BANNER_WAIT_S", "5")))
        st = pg.evaluate("() => ({ url: location.href, banner: !document.getElementById('banner').classList.contains('hidden'), text: document.getElementById('banner').innerText, seat: window.freeze4Seat || null, start: document.getElementById('startScr').classList.contains('on') })")
        pg.screenshot(path=os.path.join(OUT, f"m-{tag}.png")); br.close()
    st["asked"] = s; st["seats"] = get_json(BASE + "/sessions")
    with open(os.path.join(OUT, f"m-{tag}.json"), "w") as fh: json.dump(st, fh)
    print(tag, json.dumps(st)[:600], flush=True)
    return 0


if __name__ == "__main__":
    mode, tag, arg = sys.argv[1], sys.argv[2], sys.argv[3]
    sys.exit(play(tag, int(arg)) if mode == "play" else banner(tag, arg))
