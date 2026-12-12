#!/usr/bin/env python3
"""tools/pod/e6_proof.py -- runs ON THE POD (NF_PROOF_PAGE=energy6, tools/pod/nova_final_pod.sh): the pod's own Chrome plays Nova Energy
Dance v6 "on Ditto" (/beta/energy6, docs/NOVA-ENERGY-DANCE-v6-2026-12-12.md) start to result WITH her live brain (?intro=page-energy6), her
live Ditto lips (talk) and her live SoulX face (dance moments) - a copy of e5_proof.py. The camera = the recorded test girl
(dance-kid-mirrored, sync=1); the microphone = KIDMIC: her name after the greeting, "Yes! I love dancing." while Nova explains (must get
no answer), "Yes! I am ready!" at "Are you ready?". Recorded with the tab's sound.
Outputs in $OUT: e6-proof.mp4, e6-proof-<n>-<stage>.png, e6-proof-page.json, e6-proof.log (last line = verdict). Never reads a key."""
import base64, glob, json, os, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import freeze4_proof as F                                               # noqa: E402
from nova_final_proof import KIDMIC                                     # noqa: E402

OUT, BASE = F.OUT, F.BASE
URL = BASE + "/beta/energy6?consent=1&backend=wasm&replay=" + os.environ.get("E6_REPLAY", "dance-kid-mirrored") + "&sync=1"
CAP_S = float(os.environ.get("E6_CAP_S", "480"))
KIDS = {k: os.environ.get("KID_WAV_" + k.upper(), f"/root/kid_{k}.wav") for k in ("name", "chat", "ready")}


def b64(p): return base64.b64encode(open(p, "rb").read()).decode() if os.path.exists(p) and os.path.getsize(p) > 2000 else None


def main():
    from playwright.sync_api import sync_playwright
    kid = {k: b64(p) for k, p in KIDS.items()}
    print("kid lines:", {k: bool(v) for k, v in kid.items()}, flush=True)
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix="e6chrome-"), executable_path=F.CHROME, headless=False,
            no_viewport=True, permissions=["camera", "microphone"], args=[
            "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-audio-capture={F.SILENCE}",
            f"--window-size={F.W},{F.H}", "--window-position=0,0", "--kiosk", "--no-first-run", "--disable-infobars", "--password-store=basic", "--no-sandbox", "--noerrdialogs"])
        ctx.add_init_script(KIDMIC)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page(); con = []
        pg.on("console", lambda m: con.append(f"[{m.type}] {m.text}")); pg.on("pageerror", lambda e: con.append(f"[pageerror] {e}"))
        pg.goto(URL); t0 = time.time()
        pg.wait_for_function("() => !document.getElementById('play').disabled || document.getElementById('banner').style.display === 'block'", timeout=240000)
        print("ready after", round(time.time() - t0, 1), "s", flush=True)
        rec = F.recorder_start(os.path.join(OUT, "e6-proof.mp4")); time.sleep(1.0)
        F.shot(pg, "e6-proof-00-start.png")
        pg.mouse.click(*pg.evaluate("() => { const r = document.getElementById('play').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }"))
        H = lambda k, re_='': f"e.kind==='{k}'" + (f"&&/{re_}/.test(e.detail)" if re_ else "")
        marks = [("check", H('check-start'), 1.2), ("hello", H('lead', 'step GREET'), 2.0), ("name", H('lead-kid', 'NAME'), 1.0), ("name-ok", H('screen', '4-name'), 1.8),
                 ("explain", H('screen', '5-explain'), 2.0), ("energy-bar", H('magic', 'bar slid in'), 0.8), ("bar", H('drop', 'armed'), 0.6), ("lower", H('line', 'e6_lower'), 1.0),
                 ("win", H('drop-win'), 0.15), ("cheer", H('line', 'own words: win'), 1.6), ("pass", H('line', 'e6_woo'), 0.8),
                 ("ready", H('ready-open'), 0.4), ("go", H('line', 'e6_go'), 1.0), ("zoom", H('nova-show', 'zoom'), 0.2), ("count", H('count', '"n":2'), 0.0), ("dance", H('count', 'DANCE'), 3.0),
                 ("card", H('card'), 0.6), ("fire", H('FIRE'), 0.5), ("face-1", H('face-on'), 1.2), ("face-2", "(window.__e2.LOG.filter(x=>x.kind==='face-on').length>=2)", 1.2),
                 ("face-3", "(window.__e2.LOG.filter(x=>x.kind==='face-on').length>=3)", 1.2), ("face-4", "(window.__e2.LOG.filter(x=>x.kind==='face-on').length>=4)", 1.2),
                 ("confetti", H('magic', 'confetti'), 0.3), ("goodbye", H('goodbye'), 2.5), ("result", H('result'), 2.5)]
        seen, n, t_end, said = set(), 0, time.time() + CAP_S, {}
        while time.time() < t_end:
            L = pg.evaluate("() => window.__e2?.LOG || []")
            for name, cond, wait in marks:
                if name in seen: continue
                if pg.evaluate(f"() => (window.__e2?.LOG || []).some(e => {cond})"):
                    seen.add(name); n += 1; time.sleep(wait); F.shot(pg, f"e6-proof-{n:02d}-{name}.png")
            has = lambda k, s='': any(e["kind"] == k and s in e["detail"] for e in L)
            if kid["name"] and "name" not in said and has("lead", "greeting played"):
                time.sleep(0.8); said["name"] = pg.evaluate("b => window.__kidSay(b)", kid["name"]); print("kid said its name, dur", said["name"], flush=True)
            if kid["chat"] and "chat" not in said and has("screen", "5-explain"):
                time.sleep(0.6); said["chat"] = pg.evaluate("b => window.__kidSay(b)", kid["chat"]); print("kid talked while she explains, dur", said["chat"], flush=True)
            if kid["ready"] and "ready" not in said and has("ready-open"):
                time.sleep(0.9); said["ready"] = pg.evaluate("b => window.__kidSay(b)", kid["ready"]); print("kid said 'Yes! I am ready!', dur", said["ready"], flush=True)
            if "result" in seen: break
            if any(e["kind"] == "FATAL" for e in L): F.shot(pg, "e6-proof-fatal.png"); break
            time.sleep(0.3)
        time.sleep(4)
        data = pg.evaluate("() => ({ log: window.__e2.LOG, sid: window.__e2.SL?.sid, kidMic: window.__kidMic, drop: window.__e2.drop, slog: window.__e2.SL?.S && { sent: window.__e2.SL.S.sent, failed: window.__e2.SL.S.failed } })")
        F.recorder_stop(rec)
        pg.goto("about:blank"); time.sleep(2)
        ctx.close()
    with open(os.path.join(OUT, "e6-proof-page.json"), "w") as fh: json.dump({**data, "said": said, "console": con[-300:]}, fh)
    L = data["log"]; k = lambda kind: [e for e in L if e["kind"] == kind]
    vol = subprocess.run(["ffmpeg", "-i", os.path.join(OUT, "e6-proof.mp4"), "-vn", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    mean = next((l.split("mean_volume:")[1].strip() for l in vol.splitlines() if "mean_volume" in l), "?")
    sdir = os.environ.get("NOVA_SESSIONS_DIR", "/workspace/sessions"); files = glob.glob(os.path.join(sdir, "*", f"*{data.get('sid')}*"))
    summ = next((json.load(open(f)) for f in files if f.endswith(".summary.json")), {})
    print("lead:", [e["detail"][:160] for e in L if e["kind"] in ("lead", "lead-her", "lead-kid", "drop-win", "drop-bar")][:60], flush=True)
    print("ready:", [e["detail"][:160] for e in L if e["kind"].startswith("ready") or e["kind"] == "fast-yes-heard"][:8], flush=True)
    print("dance/goodbye:", [e["detail"][:160] for e in L if e["kind"] in ("moment", "moment-wait", "face-on", "face-off", "face-over-card", "live-missing", "goodbye", "goodbye-said", "play-to-dance", "wide-lost", "live-face")][:80], flush=True)
    print("session files on the volume:", files, flush=True)
    print("summary:", json.dumps(summ)[:1500], flush=True)
    greeted = any("greeting played=true" in e["detail"] for e in k("lead"))
    her = [e["detail"] for e in L if e["kind"] in ("lead-her",)]
    import re as _re
    ban = [h for h in her if _re.search(r"\b(great job|good job|amazing|awesome|perfect|i love dancing)\b", h, _re.I)]
    rt = [json.loads(e["detail"]) for e in k("reply-time")]
    print("CHECKS", json.dumps({"her_lines": her[:40], "banned": ban, "reply_ms": [r["ms"] for r in rt], "reply_steps": [r["step"] for r in rt], "moments": [e["detail"] for e in k("moment")],
                                "face_on": [e["detail"] for e in k("face-on")], "face_over_card": len(k("face-over-card")), "name_check": [e["detail"] for e in k("name-check")],
                                "dropped_turns": [e["detail"] for e in k("lead-kid") if "dropped" in e["detail"]], "wide_lost": len(k("wide-lost"))}), flush=True)
    ok = bool(k("result")) and not k("FATAL") and not k("audio-fail") and greeted and bool(k("ready-done")) and bool(k("goodbye-said"))
    p2d = k("play-to-dance")
    print(f"VERDICT {'PASS' if ok else 'FAIL'}: screens {[e['detail'] for e in k('screen')]} | drop {data.get('drop')} | name {[e['detail'] for e in k('lead-kid')][:2]} | "
          f"play->dance {p2d[-1]['detail'] if p2d else None} | moments {len(k('moment'))} | reply {[json.loads(e['detail'])['ms'] for e in k('reply-time')]} | recording mean volume {mean} | session {data.get('sid')} lines {summ.get('lines')} ended={summ.get('ended')}", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
