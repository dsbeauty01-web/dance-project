#!/usr/bin/env python3
"""tools/pod/nova_ab.py -- runs ON THE POD (NF_AB=1): INTRO A/B on one machine (docs/NOVA-SPEED-COST-PLAN-2026-12-03.md Phase 2).

  arm A = today: the intro talk on her live Ditto body            (page default)
  arm B = ?introface=1: the intro talk on the big SoulX face      (page flag introface)
  arm C = B + &introfast=1: the SoulX face leaves its idle piece the moment her words are ready (experimental)

The real page in the pod's own Chrome, the real brain, the real face server. The child = recorded lines (test/phrases)
played into the page's microphone by the same stand-in the proof uses (nova_final_proof.KIDMIC), with the hear rig's
scenario rules (test/hear_rig/run.py: ev=STEP:mode:after[:wav]). Each intro run stops a few seconds into the game.
Per run it keeps: the page log, a per-frame probe (her voice level + mouth motion of the Ditto body and of the SoulX
face), the screen recording with sound, screenshots (talking / listening / the step back), the face server's counters
and what the pod published (wide_published_<tag>.mp4 / face_published_<tag>.mp4).
Then one FULL game per arm with the unchanged proof (nova_final_proof.run_A): B first (its files are renamed B-...), A last.
Numbers are made from these files by tools/pod/nova_ab_report.py. Never reads or prints a key.
"""
import base64, json, os, shutil, sys, time, urllib.request, wave

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import freeze4_proof as F                                               # noqa: E402
import nova_final_proof as P                                            # noqa: E402

OUT, BASE = F.OUT, F.BASE
PHR = os.environ.get("AB_PHRASES", os.path.join(HERE, "..", "..", "test", "phrases"))
LANG = "en"
# the hear rig's own scenarios (test/hear_rig/lead_scenarios.sh "normal"), and a talkative child: three long turns in a row
SC = {"normal": "NAME:open:0.6:hi_im_shuki;CHAT:open:0.7:yes_i_love_dancing;LIGHT:hit:3",
      "talky": "NAME:open:0.6:hi_im_shuki;CHAT:open:0.7:my_dog_max;LIGHT:open:1.5:i_like_hiphop;LIGHT:hit:6",
      # run 1 (pod 7od0u7lx724bgf): with the rig's 0.6-0.7 s the stand-in child spoke inside a PAUSE of her line in 7 of 12
      # CHAT/LIGHT turns (her pauses were up to 1.76 s) - not a clean "child stops -> she answers" sample. "clean" waits
      # 1.8 s of her silence [CLI-FILL: just over the longest pause measured]. "hums": four long turns in one intro, for
      # the listening-sound rule (never two turns in a row).
      "clean": "NAME:open:1.8:hi_im_shuki;CHAT:open:1.8:yes_i_love_dancing;LIGHT:hit:3",
      "hums": "NAME:open:1.8:hi_im_shuki;CHAT:open:1.8:my_dog_max;LIGHT:open:1.8:i_like_hiphop;LIGHT:open:1.8:yes_i_love_dancing;LIGHT:open:1.8:my_dog_max;LIGHT:hit:2"}
PLAN = [x for x in os.environ.get("AB_PLAN", "A:normal,B:normal,C:normal,A:talky,B:talky,C:talky,A:normal,B:normal,C:normal").split(",") if x]
# INTRO C FINISH (2026-12-03): a plan item may carry a third field, `C:clean:120` = for this run her pictures follow their
# voice by 120 ms (the face server's POST /tune?vlag=, proof pods only); the boot's own value is put back after the run.
def tune(ms):
    try: return json.loads(urllib.request.urlopen(urllib.request.Request(F.FACE + "/tune?vlag=" + str(ms), method="POST"), timeout=5).read())
    except Exception as e: return {"error": str(e)[:80]}
CAP_S = float(os.environ.get("AB_RUN_CAP_S", "170"))
GAME_S = float(os.environ.get("AB_GAME_S", "9"))                         # how far into the game an intro run goes (the step back + the tile)

# per animation frame: her voice level (the bridge's analyser on the sound actually playing) and the mouth motion of
# (w) her Ditto body's mouth box and (f) the SoulX face's mouth box. Mouth box on the body: x 42-54 %, y 19.5-22.5 % of
# tools/pod/assets/nova_talk_calm_closed.mp4 (measured on frame 0: mouth at 470-560 x 385-425 of 1080x1920); on the
# face: tools/pod/freeze4_proof.py's own box (x 30-70 %, y 55-85 %).
PROBE = r"""
(() => {
  const P = window.__ab = { t: [], v: [], mw: [], mf: [], nw: 0, nf: 0 };
  const mk = () => { const c = document.createElement('canvas'); c.width = 48; c.height = 32; return { c, g: c.getContext('2d', { willReadFrequently: true }), prev: null }; };
  const W = mk(), Fc = mk();
  const mot = (o, v, x, y, w, h) => { if (!v || !v.videoWidth) return 0;
    o.g.drawImage(v, x * v.videoWidth, y * v.videoHeight, w * v.videoWidth, h * v.videoHeight, 0, 0, 48, 32);
    const d = o.g.getImageData(0, 0, 48, 32).data; let m = 0;
    if (o.prev) { let s = 0; for (let i = 0; i < d.length; i += 4) s += Math.abs(d[i] - o.prev[i]) + Math.abs(d[i + 1] - o.prev[i + 1]) + Math.abs(d[i + 2] - o.prev[i + 2]); m = s / (d.length / 4 * 3); }
    o.prev = d.slice(); return m; };
  const step = () => {
    try {
      let v = 0; const an = window.__novaVoiceAnalyser;
      if (an) { const b = new Float32Array(an.fftSize); an.getFloatTimeDomainData(b); let s = 0; for (let i = 0; i < b.length; i++) s += b[i] * b[i]; v = Math.sqrt(s / b.length); }
      const mw = mot(W, document.getElementById('novaWide'), 0.42, 0.195, 0.12, 0.03), mf = mot(Fc, document.getElementById('face'), 0.30, 0.55, 0.40, 0.30);
      if (P.t.length < 60 * 60 * 6) { P.t.push(+performance.now().toFixed(1)); P.v.push(+v.toFixed(4)); P.mw.push(+mw.toFixed(3)); P.mf.push(+mf.toFixed(3)); }
    } catch (e) {}
    requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
})();
"""


def b64(name):
    with open(os.path.join(PHR, name + ".wav"), "rb") as fh: return base64.b64encode(fh.read()).decode()


def last_word(name):
    """the clip's last sample over -35 dBFS, s (test/hear_rig/answer_latency.py's rule)"""
    import array
    f = wave.open(os.path.join(PHR, name + ".wav")); a = array.array("h", f.readframes(f.getnframes())); sr = f.getframerate() * f.getnchannels()
    idx = [i for i, v in enumerate(a) if abs(v) > 580]
    return round(idx[-1] / sr, 3) if idx else 0.0


def face_stats():
    try: return json.loads(urllib.request.urlopen(F.FACE + "/", timeout=3).read())
    except Exception as e: return {"error": str(e)[:80]}


def fsize(n):
    try: return os.path.getsize(os.path.join(OUT, n))
    except Exception: return 0


def intro_run(p, tag, arm, scen):
    b = F.browser(p); ctx, pg, logs = F.page_of(b)
    if os.environ.get("NF_REC_PROOF") == "1": ctx.add_init_script("window.__SYNTH_MEDIA = 1;")
    ctx.add_init_script(P.KIDMIC); ctx.add_init_script(PROBE)
    url = (f"{BASE}/beta/freeze4?replay={os.environ.get('NF_PROOF_REPLAY', 'own-right-up,frozen-body,dance-hype,still-sway')}&rounds=2&checked=1&facewait=40&lang={LANG}"
           + P.PAGE_EXTRA + "&shrug=off&rec=0" + ("&introface=1" if arm in ("B", "C") else "") + ("&introfast=1" + os.environ.get("AB_C_EXTRA", "") if arm == "C" else ""))
    meta = {"tag": tag, "arm": arm, "scenario": scen, "url": url.replace(BASE, ""), "rtlk0": fsize("rtlk.log"), "face0": fsize("face.log"), "t_wall0": time.time(), "face_before": face_stats()}
    pg.goto(url); time.sleep(3)
    rec = F.recorder_start(os.path.join(OUT, f"ab-{tag}.mp4")); t_rec = time.time(); time.sleep(1.5)
    pg.click("#go"); t0 = time.time()
    EV = [dict(zip(("step", "mode", "after", "wav"), x.split(":") + [None])) for x in SC[scen].split(";") if x]
    evs = {"i": 0, "step": "", "t_step": 0, "her": False, "t_her": 0, "n": 0, "t_arm": None, "t_prev": 0, "n_prev": 0, "d_prev": 0}
    got, kids, t_game = {}, [], None

    def scenario():                                                     # test/hear_rig/run.py scenario(), open + hit only
        q = pg.evaluate("""() => { const hv = (window.freeze4Log || []).filter(e => e.kind === 'her-voice'); return { step: (window.freeze4Lead || {}).step || '',
            her: !!hv.length && hv[hv.length - 1].detail === 'start', n: hv.filter(e => e.detail === 'start').length, arm: !!(window.freeze4Shoulder && window.freeze4Shoulder.on),
            stage: document.getElementById('novaPane').dataset.stage, gate: document.body.dataset.gate || '', shown: !!(window.freeze4Lead || {}).shown,
            banner: !document.getElementById('banner').classList.contains('hidden'),
            greeted: (window.freeze4Log || []).some(e => e.kind === 'lead' && String(e.detail).startsWith('greeting played')), listening: document.getElementById('novaPane').classList.contains('listening') }; }""")
        now = time.time()
        if q["step"] != evs["step"]: evs["step"] = q["step"]; evs["t_step"] = now; print(tag, "step", q["step"], round(now - t0, 2), flush=True)
        if q["her"] != evs["her"]: evs["her"] = q["her"]; evs["t_her"] = now
        evs["n"] = q["n"]
        if q["arm"] and evs["t_arm"] is None: evs["t_arm"] = now
        if evs["i"] < len(EV):
            e = EV[evs["i"]]; aft = float(e["after"] or 0); fire = False
            if e["step"] == q["step"] and (q["greeted"] or e["step"] != "NAME"):     # never before her greeting has played out (the proof's own rule)
                if e["mode"] == "hit": fire = q["arm"] and now - evs["t_arm"] > aft
                else: fire = (not q["her"] and now - evs["t_her"] > aft and now - evs["t_step"] > aft and now - evs["t_prev"] > evs["d_prev"] + 0.3
                              and (evs["n"] > evs["n_prev"] or now - evs["t_prev"] > evs["d_prev"] + 7))
            if fire:
                evs["i"] += 1
                if e["mode"] == "hit":
                    pg.evaluate("() => { window.freeze4Log.push({ t: +((performance.now() - window.freeze4T0) / 1000).toFixed(2), kind: 'rig-kid', detail: '(lifts the shoulder)' }); window.freeze4Shoulder.on && window.freeze4Shoulder.end('win'); }")
                    print(tag, "KID lifts the shoulder at", round(now - t0, 2), flush=True)
                else:
                    r = pg.evaluate("async ([b, w]) => { const d = await window.__kidSay(b); const t = performance.now(); window.freeze4Log.push({ t: +((t - window.freeze4T0) / 1000).toFixed(3), kind: 'rig-kid', detail: w }); return [t, d]; }", [b64(e["wav"]), e["wav"]])
                    kids.append({"wav": e["wav"], "step": e["step"], "t_start_ms": r[0], "dur": r[1], "last_word_s": last_word(e["wav"])})
                    evs["t_prev"] = now; evs["d_prev"] = r[1]; evs["n_prev"] = q["n"]
                    print(tag, "KID says", e["wav"], "at", round(now - t0, 2), "dur", round(r[1], 2), "step", e["step"], flush=True)
        return q

    while time.time() - t0 < CAP_S:
        q = scenario(); now = time.time()
        if q["banner"] and "banner" not in got: got["banner"] = F.shot(pg, f"ab-{tag}-unexpected-banner.png")
        if q["shown"] and q["stage"] == "wide" and not q["gate"]:
            if q["her"] and now - evs["t_her"] > 0.9 and "talk" not in got: got["talk"] = F.shot(pg, f"ab-{tag}-1-intro-talking.png")
            if q["her"] and now - evs["t_her"] > 1.6 and "talk2" not in got and "talk" in got: got["talk2"] = F.shot(pg, f"ab-{tag}-1b-intro-talking.png")
            if q["listening"] and "listen" not in got: got["listen"] = F.shot(pg, f"ab-{tag}-2-intro-listening.png")
        if q["stage"] == "game" and t_game is None:
            t_game = now; got["step0"] = F.shot(pg, f"ab-{tag}-3-game-start-0.png")
        if t_game is not None:
            for k, dt in (("step1", 0.35), ("step2", 0.9), ("step3", 2.5), ("step4", 6.0)):
                if k not in got and now - t_game > dt: got[k] = F.shot(pg, f"ab-{tag}-3-game-start-{k[-1]}.png")
            if now - t_game > GAME_S: break
        time.sleep(0.08)
    F.recorder_stop(rec)
    data = pg.evaluate("() => ({ log: window.freeze4Log || [], probe: window.__ab || null, t0: window.freeze4T0, now: performance.now(), wide: window.freeze4Wide ? window.freeze4Wide.state : null, face: window.freeze4Face ? window.freeze4Face.state : null })")
    b.close(); time.sleep(2.5)                                           # the brain closes the session (arm B: the face goes back to the Ditto body)
    meta.update({"kids": kids, "shots": sorted(got), "reached_game": t_game is not None, "t_game_s": round(t_game - t0, 2) if t_game else None, "run_s": round(time.time() - t0, 1),
                 "rtlk1": fsize("rtlk.log"), "face1": fsize("face.log"), "face_after": face_stats(), "page_t0": data.get("t0")})
    try: meta["finish"] = json.loads(urllib.request.urlopen(urllib.request.Request(F.FACE + f"/finish?tag=ab{tag.replace('-', '')}", method="POST"), timeout=120).read())
    except Exception as e: meta["finish"] = {"error": str(e)[:80]}
    with open(os.path.join(OUT, f"ab-{tag}-page.json"), "w") as fh: json.dump({"meta": meta, "log": data["log"], "probe": data["probe"]}, fh)
    with open(os.path.join(OUT, f"ab-{tag}-console.log"), "w") as fh: fh.write("\n".join(logs) + "\n")
    print(tag, "done", json.dumps({k: meta[k] for k in ("reached_game", "t_game_s", "run_s", "shots")}), flush=True)
    return meta


def full_run(p, arm):
    """the unchanged proof (intro -> the whole game -> the ending). Arm B: the same proof with &introface=1, arm C: with
    &introface=1&introfast=1; their files are renamed B-... / C-..."""
    keep = P.PAGE_EXTRA; m = {"arm": arm, "rtlk0": fsize("rtlk.log"), "face0": fsize("face.log"), "face_before": face_stats(), "t_wall0": time.time()}
    if arm in ("B", "C"): P.PAGE_EXTRA = keep + "&introface=1" + ("&introfast=1" + os.environ.get("AB_C_EXTRA", "") if arm == "C" else "")
    try: P.run_A(p)
    except Exception as e: m["error"] = repr(e)[:300]; print("full", arm, "FAILED", m["error"], flush=True)
    P.PAGE_EXTRA = keep; time.sleep(2.5)
    m.update({"rtlk1": fsize("rtlk.log"), "face1": fsize("face.log"), "face_after": face_stats()})
    try: m["finish"] = json.loads(urllib.request.urlopen(urllib.request.Request(F.FACE + f"/finish?tag=full{arm}", method="POST"), timeout=120).read())
    except Exception as e: m["finish"] = {"error": str(e)[:80]}
    if arm in ("B", "C"):
        for f in sorted(os.listdir(OUT)):
            if f.startswith("A-") or f in ("nova-final-run.mp4", "nova-final-run.mp4.ffmpeg.log"):
                shutil.move(os.path.join(OUT, f), os.path.join(OUT, (arm + "-" + f[2:]) if f.startswith("A-") else f.replace("nova-final-run", "nova-final-run-" + arm)))
    return m


def main():
    from playwright.sync_api import sync_playwright
    runs, n = [], {}
    path = os.path.join(OUT, "ab_runs.json")
    with sync_playwright() as p:
        vlag0 = ((face_stats().get("ahead") or {}).get("ahead_vlag_ms"))
        for item in PLAN:
            arm, scen, *vl = item.split(":"); n[item] = n.get(item, 0) + 1; tag = f"{arm}-{scen}{n[item]}" + (f"v{vl[0]}" if vl else "")
            if vl: print(tag, "picture lag for this run", tune(vl[0]), flush=True)
            try: runs.append(intro_run(p, tag, arm, scen))
            except Exception as e: runs.append({"tag": tag, "arm": arm, "error": repr(e)[:300]}); print(tag, "FAILED", repr(e)[:300], flush=True)
            if vl and vlag0 is not None: print(tag, "picture lag back to the boot's", tune(vlag0), flush=True)
            json.dump({"runs": runs}, open(path, "w"))
        full = []
        for arm in [x for x in os.environ.get("AB_FULL", "B,A").split(",") if x]:
            full.append(full_run(p, arm)); json.dump({"runs": runs, "full": full}, open(path, "w"))
    print("ab done", len(runs), "intro runs,", len(full), "full runs", flush=True)


if __name__ == "__main__": main()
