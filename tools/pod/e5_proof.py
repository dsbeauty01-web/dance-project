#!/usr/bin/env python3
"""tools/pod/e5_proof.py -- runs ON THE POD (NF_PROOF_PAGE=energy5, tools/pod/nova_final_pod.sh): the pod's own Chrome plays Nova Energy
Dance v5 (/beta/energy5, docs/NOVA-ENERGY-DANCE-v5-2026-12-07.md) start to result WITH her live brain (?intro=page-energy5) - a copy of
e4_proof.py. The camera = the recorded test girl (dance-kid-mirrored, sync=1); the microphone = the proof's stand-in (KIDMIC): her name
after the greeting ("Hi Nova! My name is Shuki."), "Yes! I love dancing." WHILE she tries the squat under the gold bar (v4 error 4: Nova
must not answer it with a chat line), "Yes! I am ready!" at "Are you ready to dance?". Recorded with the tab's sound.
Outputs in $OUT: e5-proof.mp4, e5-proof-<n>-<stage>.png, e5-proof-page.json, e5-proof.log (last line = verdict). Never reads a key."""
import base64, glob, json, os, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import freeze4_proof as F                                               # noqa: E402
from nova_final_proof import KIDMIC                                     # noqa: E402

OUT, BASE = F.OUT, F.BASE
URL = BASE + "/beta/energy5?consent=1&backend=wasm&replay=" + os.environ.get("E5_REPLAY", "dance-kid-mirrored") + "&sync=1"
CAP_S = float(os.environ.get("E5_CAP_S", "480"))
KIDS = {k: os.environ.get("KID_WAV_" + k.upper(), f"/root/kid_{k}.wav") for k in ("name", "chat", "ready")}


def b64(p): return base64.b64encode(open(p, "rb").read()).decode() if os.path.exists(p) and os.path.getsize(p) > 2000 else None


def main():
    from playwright.sync_api import sync_playwright
    kid = {k: b64(p) for k, p in KIDS.items()}
    print("kid lines:", {k: bool(v) for k, v in kid.items()}, flush=True)
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix="e5chrome-"), executable_path=F.CHROME, headless=False,
            no_viewport=True, permissions=["camera", "microphone"], args=[
            "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-audio-capture={F.SILENCE}",
            f"--window-size={F.W},{F.H}", "--window-position=0,0", "--kiosk", "--no-first-run", "--disable-infobars", "--password-store=basic", "--no-sandbox", "--noerrdialogs"])
        ctx.add_init_script(KIDMIC)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page(); con = []
        pg.on("console", lambda m: con.append(f"[{m.type}] {m.text}")); pg.on("pageerror", lambda e: con.append(f"[pageerror] {e}"))
        pg.goto(URL); t0 = time.time()
        pg.wait_for_function("() => !document.getElementById('play').disabled || document.getElementById('banner').style.display === 'block'", timeout=240000)
        print("ready after", round(time.time() - t0, 1), "s", flush=True)
        rec = F.recorder_start(os.path.join(OUT, "e5-proof.mp4")); time.sleep(1.0)
        F.shot(pg, "e5-proof-00-start.png")
        pg.mouse.click(*pg.evaluate("() => { const r = document.getElementById('play').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }"))
        H = lambda k, re_='': f"e.kind==='{k}'" + (f"&&/{re_}/.test(e.detail)" if re_ else "")
        marks = [("check", H('check-start'), 1.2), ("hello", H('lead', 'step GREET'), 2.0), ("name", H('lead-kid', 'NAME'), 1.0), ("name-ok", H('line', '\\? Hi '), 1.5),
                 ("explain", H('line', 'ENERGY bar'), 2.2), ("demo", H('nova-clip', '"why":"demo"'), 2.6), ("bar", H('drop', 'armed'), 1.0), ("again", H('nova-clip', '"why":"again"'), 2.6),
                 ("win", H('drop-win'), 0.15), ("cheer", H('line', 'YESSS'), 1.6), ("pass", H('line', 'e4_woo'), 0.8),
                 ("ready", H('ready-open'), 0.4), ("yes", H('line', 'e4_yes'), 0.9), ("count", H('count', '"n":2'), 0.0), ("dance", H('count', 'DANCE'), 3.0),
                 ("card", H('card'), 0.6), ("fire", H('FIRE'), 0.5), ("air-line", H('live-say'), 1.0), ("goodbye", H('goodbye'), 2.5), ("result", H('result'), 2.5)]
        seen, n, t_end, said = set(), 0, time.time() + CAP_S, {}
        while time.time() < t_end:
            L = pg.evaluate("() => window.__e2?.LOG || []")
            for name, cond, wait in marks:
                if name in seen: continue
                if pg.evaluate(f"() => (window.__e2?.LOG || []).some(e => {cond})"):
                    seen.add(name); n += 1; time.sleep(wait); F.shot(pg, f"e5-proof-{n:02d}-{name}.png")
            has = lambda k, s='': any(e["kind"] == k and s in e["detail"] for e in L)
            if kid["name"] and "name" not in said and has("lead", "greeting played"):
                time.sleep(0.8); said["name"] = pg.evaluate("b => window.__kidSay(b)", kid["name"]); print("kid said its name, dur", said["name"], flush=True)
            if kid["chat"] and "chat" not in said and has("drop", "armed"):
                time.sleep(1.2); said["chat"] = pg.evaluate("b => window.__kidSay(b)", kid["chat"]); print("kid talked while trying the squat, dur", said["chat"], flush=True)
            if kid["ready"] and "ready" not in said and has("ready-open"):
                time.sleep(0.9); said["ready"] = pg.evaluate("b => window.__kidSay(b)", kid["ready"]); print("kid said 'Yes! I am ready!', dur", said["ready"], flush=True)
            if "result" in seen: break
            if any(e["kind"] == "FATAL" for e in L): F.shot(pg, "e5-proof-fatal.png"); break
            time.sleep(0.3)
        time.sleep(4)
        data = pg.evaluate("() => ({ log: window.__e2.LOG, sid: window.__e2.SL?.sid, kidMic: window.__kidMic, drop: window.__e2.drop, slog: window.__e2.SL?.S && { sent: window.__e2.SL.S.sent, failed: window.__e2.SL.S.failed } })")
        F.recorder_stop(rec)
        pg.goto("about:blank"); time.sleep(2)
        ctx.close()
    with open(os.path.join(OUT, "e5-proof-page.json"), "w") as fh: json.dump({**data, "said": said, "console": con[-300:]}, fh)
    L = data["log"]; k = lambda kind: [e for e in L if e["kind"] == kind]
    vol = subprocess.run(["ffmpeg", "-i", os.path.join(OUT, "e5-proof.mp4"), "-vn", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    mean = next((l.split("mean_volume:")[1].strip() for l in vol.splitlines() if "mean_volume" in l), "?")
    sdir = os.environ.get("NOVA_SESSIONS_DIR", "/workspace/sessions"); files = glob.glob(os.path.join(sdir, "*", f"*{data.get('sid')}*"))
    summ = next((json.load(open(f)) for f in files if f.endswith(".summary.json")), {})
    print("lead:", [e["detail"][:160] for e in L if e["kind"] in ("lead", "lead-her", "lead-kid", "drop-win", "drop-bar")][:60], flush=True)
    print("ready:", [e["detail"][:160] for e in L if e["kind"].startswith("ready") or e["kind"] == "fast-yes-heard"][:8], flush=True)
    print("air/goodbye:", [e["detail"][:160] for e in L if e["kind"] in ("live-say", "live-missing", "goodbye", "goodbye-said", "play-to-dance", "wide-lost", "nova-clip")][:80], flush=True)
    print("session files on the volume:", files, flush=True)
    print("summary:", json.dumps(summ)[:1500], flush=True)
    greeted = any("greeting played=true" in e["detail"] for e in k("lead"))
    said_dance = json.loads(k("result")[-1]["detail"]).get("said", []) if k("result") else []
    gaps = [round(b["songT"] - a["songT"], 1) for a, b in zip(said_dance, said_dance[1:])]
    her = [e["detail"] for e in L if e["kind"] in ("lead-her",)]
    import re as _re
    ban = [h for h in her if _re.search(r"\b(great job|good job|amazing|awesome|perfect|i love dancing)\b", h, _re.I)]
    print("CHECKS", json.dumps({"her_lines": her[:40], "banned": ban, "dance_lines": len(said_dance), "gaps": gaps, "name_lines": [e["detail"] for e in L if e["kind"] == "line" and "? Hi " in e["detail"]],
                                "name_check": [e["detail"] for e in k("name-check")], "kid_in_drop": [e["detail"] for e in k("lead-kid") if '"LIGHT"' in e["detail"]], "banned_logs": [e["detail"] for e in L if e["kind"].startswith("BANNED")]}), flush=True)
    ok = bool(k("result")) and not k("FATAL") and not k("audio-fail") and greeted and bool(k("ready-done")) and bool(k("goodbye-said"))
    p2d = k("play-to-dance")
    print(f"VERDICT {'PASS' if ok else 'FAIL'}: screens {[e['detail'] for e in k('screen')]} | drop {data.get('drop')} | name {[e['detail'] for e in k('lead-kid')][:2]} | "
          f"play->dance {p2d[-1]['detail'] if p2d else None} | air lines {len(k('live-say'))} | recording mean volume {mean} | session {data.get('sid')} lines {summ.get('lines')} ended={summ.get('ended')}", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
