#!/usr/bin/env python3
"""tools/pod/e6_proof.py -- runs ON THE POD (NF_PROOF_PAGE=energy6, tools/pod/nova_final_pod.sh): the pod's own Chrome plays Nova Energy
Dance v6 "on Ditto" (/beta/energy6, docs/NOVA-ENERGY-DANCE-v6-2026-12-12.md) start to result WITH her live brain (?intro=page-energy6), her
live Ditto lips (talk) and her live SoulX face (dance moments). Recorded with the tab's sound.

QA (2026-12-13): E6_SCEN = comma list of mock children (default "1" = the happy kid), each a fresh page and its own recording:
  1 happy      recorded girl (dance-kid-mirrored), "Hi Nova! My name is Shuki.", talks while she explains, "Yes! I am ready!"
  2 silent     the same girl, never a word
  3 nolow      frozen-body (never goes low), name, yes
  4 close      doc-too-close (arms only), name, yes
  5 notready   the girl, name, "No, I'm not ready." at Ready?, then the READY button 2.5 s later
  6 disrupt    the girl, name, yes; tab hidden 3 s in the explain and 3 s in the dance (song 60 s); out of the picture 5 s (song 90 s)
Outputs in $OUT per scenario n: e6-qa-<n>.mp4, e6-qa-<n>-<k>-<stage>.png, e6-qa-<n>-page.json; e6-proof.log (one VERDICT line per
scenario, the last line = the summary). Never reads a key."""
import base64, json, os, re, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import freeze4_proof as F                                               # noqa: E402
from nova_final_proof import KIDMIC                                     # noqa: E402

OUT, BASE = F.OUT, F.BASE
CAP_S = float(os.environ.get("E6_CAP_S", "420"))
KIDS = {k: os.environ.get("KID_WAV_" + k.upper(), f"/root/kid_{k}.wav") for k in ("name", "chat", "ready", "no")}
SCEN = {"1": dict(tag="happy", replay="dance-kid-mirrored", say=["name", "chat", "ready"]),
        "2": dict(tag="silent", replay="dance-kid-mirrored", say=[]),
        "3": dict(tag="nolow", replay="frozen-body", say=["name", "ready"]),
        "4": dict(tag="close", replay="doc-too-close", say=["name", "ready"]),
        "5": dict(tag="notready", replay="dance-kid-mirrored", say=["name", "no"], button=True),
        "6": dict(tag="disrupt", replay="dance-kid-mirrored", say=["name", "ready"], disrupt=True)}


def b64(p): return base64.b64encode(open(p, "rb").read()).decode() if os.path.exists(p) and os.path.getsize(p) > 2000 else None


def hide(pg, on):
    pg.evaluate("h => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => h }); document.dispatchEvent(new Event('visibilitychange')); }", on)


def run(p, n, sc, kid):
    url = BASE + "/beta/energy6?consent=1&backend=wasm&replay=" + sc["replay"] + "&sync=1"
    ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix="e6chrome-"), executable_path=F.CHROME, headless=False,
        no_viewport=True, permissions=["camera", "microphone"], args=[
        "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-audio-capture={F.SILENCE}",
        f"--window-size={F.W},{F.H}", "--window-position=0,0", "--kiosk", "--no-first-run", "--disable-infobars", "--password-store=basic", "--no-sandbox", "--noerrdialogs"])
    ctx.add_init_script(KIDMIC)
    pg = ctx.pages[0] if ctx.pages else ctx.new_page(); con = []
    pg.on("console", lambda m: con.append(f"[{m.type}] {m.text}")); pg.on("pageerror", lambda e: con.append(f"[pageerror] {e}"))
    pg.goto(url); t0 = time.time()
    pg.wait_for_function("() => !document.getElementById('play').disabled || document.getElementById('banner').style.display === 'block'", timeout=240000)
    print(f"[{n} {sc['tag']}] ready after", round(time.time() - t0, 1), "s", flush=True)
    rec = F.recorder_start(os.path.join(OUT, f"e6-qa-{n}.mp4")); time.sleep(1.0)
    pg.mouse.click(*pg.evaluate("() => { const r = document.getElementById('play').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }"))
    H = lambda k, re_='': f"e.kind==='{k}'" + (f"&&/{re_}/.test(e.detail)" if re_ else "")
    cnt = lambda k, m: f"(window.__e2.LOG.filter(x=>x.kind==='{k}').length>={m})"
    marks = [("check", H('check-start'), 1.2), ("hello", H('lead', 'step GREET'), 2.0), ("name", H('screen', '4-name'), 1.8),
             ("explain", H('screen', '5-explain'), 2.0), ("energy-bar", H('magic', 'bar slid in'), 0.8), ("bar", H('drop', 'armed'), 0.6), ("lower", H('line', 'e6_lower'), 1.0),
             ("win", H('drop-win'), 0.15), ("cheer", H('line', 'own words: win'), 1.6), ("pass", H('line', 'e6_woo'), 0.8),
             ("ready", H('ready-open'), 0.4), ("go", H('line', 'e6_go'), 1.0), ("zoom", H('nova-show', 'zoom'), 0.2), ("dance", H('count', 'DANCE'), 3.0),
             ("card", H('card'), 0.6), ("fire", H('FIRE'), 0.5), ("face-1", H('face-on'), 1.2), ("face-2", cnt('face-on', 2), 1.2), ("face-3", cnt('face-on', 3), 1.2),
             ("face-4", cnt('face-on', 4), 1.2), ("paused", H('pause'), 0.6), ("back", H('back-in-frame'), 0.4), ("confetti", H('magic', 'confetti'), 0.3),
             ("goodbye", H('goodbye'), 2.5), ("result", H('result'), 2.5)]
    seen, k_, t_end, said, done = set(), 0, time.time() + CAP_S, {}, {}
    while time.time() < t_end:
        L = pg.evaluate("() => window.__e2?.LOG || []")
        for name, cond, wait in marks:
            if name in seen: continue
            if pg.evaluate(f"() => (window.__e2?.LOG || []).some(e => {cond})"):
                seen.add(name); k_ += 1; time.sleep(wait); F.shot(pg, f"e6-qa-{n}-{k_:02d}-{name}.png")
        has = lambda k, s='': any(e["kind"] == k and s in e["detail"] for e in L)
        sayk = lambda key: pg.evaluate("b => window.__kidSay(b)", kid[key]) if kid.get(key) else None
        if "name" in sc["say"] and "name" not in said and has("lead", "greeting played"): time.sleep(0.8); said["name"] = sayk("name")
        if "chat" in sc["say"] and "chat" not in said and has("screen", "5-explain"): time.sleep(0.6); said["chat"] = sayk("chat")
        if "ready" in sc["say"] and "ready" not in said and has("ready-open"): time.sleep(0.9); said["ready"] = sayk("ready")
        if "no" in sc["say"] and "no" not in said and has("ready-open"): time.sleep(0.9); said["no"] = sayk("no")
        if sc.get("button") and "button" not in done and "no" in said and has("ready-open") and not has("ready-done"):
            time.sleep(2.5 + (said["no"] or 0)); done["button"] = 1
            pg.mouse.click(*pg.evaluate("() => { const r = document.getElementById('readyBtn').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }"))
        if sc.get("disrupt"):
            st = pg.evaluate("() => window.__e2.songT ?? null")
            if "hide1" not in done and has("screen", "5-explain"): time.sleep(0.8); done["hide1"] = 1; hide(pg, True); time.sleep(3); F.shot(pg, f"e6-qa-{n}-hidden-intro.png"); hide(pg, False)
            if "hide2" not in done and st and st > 60 and has("screen", "9-dance"): done["hide2"] = 1; hide(pg, True); time.sleep(3); F.shot(pg, f"e6-qa-{n}-hidden-dance.png"); hide(pg, False)
            if "blank" not in done and st and st > 90: done["blank"] = 1; pg.evaluate("() => { window.__e2.blankUntil = performance.now() + 5000; }")
        if "result" in seen: break
        if any(e["kind"] == "FATAL" for e in L): F.shot(pg, f"e6-qa-{n}-fatal.png"); break
        time.sleep(0.3)
    time.sleep(3)
    data = pg.evaluate("() => ({ log: window.__e2.LOG, sid: window.__e2.SL?.sid, drop: window.__e2.drop })")
    F.recorder_stop(rec); pg.goto("about:blank"); time.sleep(2); ctx.close()
    with open(os.path.join(OUT, f"e6-qa-{n}-page.json"), "w") as fh: json.dump({**data, "said": said, "done": done, "console": con[-200:]}, fh)
    L = data["log"]; kk = lambda kind: [e for e in L if e["kind"] == kind]
    vol = subprocess.run(["ffmpeg", "-i", os.path.join(OUT, f"e6-qa-{n}.mp4"), "-vn", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    mean = next((l.split("mean_volume:")[1].strip() for l in vol.splitlines() if "mean_volume" in l), "?")
    her = [json.loads(e["detail"]).get("text", "") for e in kk("lead-her")]
    errs = [c for c in con if "pageerror" in c]
    chk = {"reply_ms": [json.loads(e["detail"])["ms"] for e in kk("reply-time")], "reply_steps": [json.loads(e["detail"])["step"] for e in kk("reply-time")],
           "name": [e["detail"] for e in kk("name-check")], "her": her, "moments": [json.loads(e["detail"])["kind"] for e in kk("moment")],
           "drop": data.get("drop"), "backups": [e["detail"][:90] for e in kk("lead") if "backup" in e["detail"]], "pause": len(kk("pause")), "resume": len(kk("resume")),
           "back": len(kk("back-in-frame")), "wide_lost": len(kk("wide-lost")), "fatal": [e["detail"] for e in kk("FATAL")], "errors": errs[:5],
           "banned": [h for h in her if re.search(r"\b(great job|good job|amazing|awesome|perfect|i love dancing|wrong|bad)\b", h, re.I)],
           "result": (kk("result") or [{"detail": "{}"}])[-1]["detail"][:300], "mean_db": mean, "sid": data.get("sid")}
    ok = bool(kk("result")) and not kk("FATAL") and not errs and bool(kk("goodbye-said"))
    print(f"[{n} {sc['tag']}] CHECKS", json.dumps(chk), flush=True)
    print(f"VERDICT {n} {sc['tag']} {'PASS' if ok else 'FAIL'}: screens {[e['detail'] for e in kk('screen')]} | sid {data.get('sid')}", flush=True)
    return ok


def main():
    from playwright.sync_api import sync_playwright
    kid = {k: b64(p) for k, p in KIDS.items()}
    print("kid lines:", {k: bool(v) for k, v in kid.items()}, flush=True)
    res = {}
    with sync_playwright() as p:
        for n in [x.strip() for x in os.environ.get("E6_SCEN", "1").split(",") if x.strip() in SCEN]:
            try: res[n] = run(p, n, SCEN[n], kid)
            except Exception as e: print(f"[{n}] FAILED {type(e).__name__}: {str(e)[:200]}", flush=True); res[n] = False
    print("VERDICT", "PASS" if res and all(res.values()) else "FAIL", ": QA", json.dumps(res), flush=True)
    return 0 if res and all(res.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
