#!/usr/bin/env python3
"""tools/pod/own_proof.py -- runs ON THE POD (NF_PROOF_PAGE=own, tools/pod/nova_final_pod.sh): the pod's own Chrome plays Energy Dance
OWN (/beta/energy-own, docs/NOVA-ENERGY-OWN-2026-12-06.md) start to result WITH her live brain and live face:
  the camera = the recorded test girl (?replay=dance-kid-mirrored&sync=1 - she follows the song clock, so she swings / goes low
  in the intro turns), the microphone = the proof's stand-in (tools/pod/nova_final_proof.py KIDMIC): when her live face starts
  listening after "are you ready to dance?", the child's recorded "Yes! I am ready!" (/root/kid_ready.wav, OpenAI TTS ash) is
  played into the page's microphone - the page's real path: bridge mic -> brain -> her live answer.
NO --autoplay-policy flag (the sound must start from the Play tap, as on a laptop). Recorded with the tab's sound (x11grab +
PulseAudio). Outputs in $OUT: own-proof.mp4, own-proof-<n>-<stage>.png, own-proof-page.json, own-proof.log (last line = verdict).
Never reads or prints a key."""
import base64, glob, json, os, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import freeze4_proof as F                                               # noqa: E402
from nova_final_proof import KIDMIC                                     # noqa: E402

OUT, BASE = F.OUT, F.BASE
URL = BASE + "/beta/energy-own?consent=1&backend=wasm&replay=" + os.environ.get("OWN_REPLAY", "dance-kid-mirrored") + "&sync=1"
CAP_S = float(os.environ.get("OWN_CAP_S", "420"))
KID = os.environ.get("KID_WAV_READY", "/root/kid_ready.wav")


def main():
    from playwright.sync_api import sync_playwright
    kid = base64.b64encode(open(KID, "rb").read()).decode() if os.path.exists(KID) and os.path.getsize(KID) > 2000 else None
    print("kid line:", KID, bool(kid), flush=True)
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix="ownchrome-"), executable_path=F.CHROME, headless=False,
            no_viewport=True, permissions=["camera", "microphone"], args=[
            "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-audio-capture={F.SILENCE}",
            f"--window-size={F.W},{F.H}", "--window-position=0,0", "--kiosk", "--no-first-run", "--disable-infobars", "--password-store=basic", "--no-sandbox", "--noerrdialogs"])
        ctx.add_init_script(KIDMIC)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page(); con = []
        pg.on("console", lambda m: con.append(f"[{m.type}] {m.text}")); pg.on("pageerror", lambda e: con.append(f"[pageerror] {e}"))
        pg.goto(URL); t0 = time.time()
        pg.wait_for_function("() => !document.getElementById('play').disabled || document.getElementById('banner').style.display === 'block'", timeout=240000)
        print("ready after", round(time.time() - t0, 1), "s", flush=True)
        rec = F.recorder_start(os.path.join(OUT, "own-proof.mp4")); time.sleep(1.0)
        F.shot(pg, "own-proof-0-start.png")
        pg.mouse.click(*pg.evaluate("() => { const r = document.getElementById('play').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }"))
        # v2 (review 2026-12-06): one move (SWING), the fast yes on her tile, the light HUD
        marks = [("check", "e.kind==='check-start'", 1.0), ("hello", "e.kind==='bake'&&/h_hello/.test(e.detail)", 1.4), ("meter", "e.kind==='intro-meter'", 0.2),
                 ("demo-low", "e.kind==='demo'&&/low/.test(e.detail)", 1.2), ("turn-low", "e.kind==='turn'&&/low/.test(e.detail)", 0.5),
                 ("got-low", "e.kind==='got-it'&&/low/.test(e.detail)", 0.15), ("g-low", "e.kind==='bake'&&/h_got/.test(e.detail)", 0.6),
                 ("ready-q", "e.kind==='bake'&&/f_ready/.test(e.detail)", 0.8),
                 ("listen", "e.kind==='ready-open'", 0.3), ("kid", "e.kind==='ready-kid'||e.kind==='fast-yes-heard'", 0.1), ("her-answer", "e.kind==='ready-her-voice'", 0.6),
                 ("fast-yes-tile", "e.kind==='tile-say'", 0.5), ("count", "e.kind==='count'&&/\"n\":2/.test(e.detail)", 0.0), ("tile-talk", "e.kind==='live-say'", 1.6),
                 ("fire", "e.kind==='FIRE'", 0.5), ("ending", "e.kind==='live-say'&&/ending/.test(e.detail)", 2.5), ("result", "e.kind==='result'", 2.5)]
        seen, n, t_end, said = set(), 0, time.time() + CAP_S, None
        while time.time() < t_end:
            L = pg.evaluate("() => window.__e2?.LOG || []")
            for name, cond, wait in marks:
                if name in seen: continue
                if pg.evaluate(f"() => (window.__e2?.LOG || []).some(e => {cond})"):
                    seen.add(name); n += 1; time.sleep(wait); F.shot(pg, f"own-proof-{n:02d}-{name}.png")
            if kid and said is None and any(e["kind"] == "ready-open" for e in L):
                time.sleep(0.9); said = pg.evaluate("b => window.__kidSay(b)", kid); print("kid said 'Yes! I am ready!' dur", said, flush=True)
            if "result" in seen: break
            if any(e["kind"] == "FATAL" for e in L): F.shot(pg, "own-proof-fatal.png"); break
            time.sleep(0.3)
        time.sleep(4)
        data = pg.evaluate("() => ({ log: window.__e2.LOG, sid: window.__e2.SL?.sid, kidMic: window.__kidMic, slog: window.__e2.SL?.S && { sent: window.__e2.SL.S.sent, failed: window.__e2.SL.S.failed, on: window.__e2.SL.S.on, lastErr: window.__e2.SL.S.lastErr } })")
        F.recorder_stop(rec)
        pg.goto("about:blank"); time.sleep(2)
        ctx.close()
    with open(os.path.join(OUT, "own-proof-page.json"), "w") as fh: json.dump({**data, "console": con[-300:]}, fh)
    L = data["log"]; k = lambda kind: [e for e in L if e["kind"] == kind]
    vol = subprocess.run(["ffmpeg", "-i", os.path.join(OUT, "own-proof.mp4"), "-vn", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    mean = next((l.split("mean_volume:")[1].strip() for l in vol.splitlines() if "mean_volume" in l), "?")
    sdir = os.environ.get("NOVA_SESSIONS_DIR", "/workspace/sessions"); files = glob.glob(os.path.join(sdir, "*", f"*{data.get('sid')}*"))
    summ = next((json.load(open(f)) for f in files if f.endswith(".summary.json")), {})
    print("ready:", [e["detail"] for e in L if e["kind"].startswith("ready")][:8], flush=True)
    print("live:", [e["detail"] for e in L if e["kind"] in ("live-ready", "live-missing", "live-say", "ending")][:20], flush=True)
    print("session files on the volume:", files, flush=True)
    print("summary:", json.dumps(summ)[:1500], flush=True)
    ok = bool(k("result")) and not k("FATAL") and not k("audio-fail") and bool(k("ready-her-voice") or k("fast-yes")) and not k("live-missing")
    print("v2:", {"intro_time": [e["detail"] for e in k("intro-time")], "fast_yes": [e["detail"] for e in k("fast-yes")], "tile": [e["detail"] for e in k("tile-size")][:2],
                  "fps_relax": [e["detail"] for e in k("fps-relax")][:3], "said_live": len(k("live-say")), "dance_end": [e["detail"] for e in k("dance-end")]}, flush=True)
    print(f"VERDICT {'PASS' if ok else 'FAIL'}: screens {sorted(seen)} | got-it {[e['detail'] for e in k('got-it')]} | ready {k('ready') and k('ready')[-1]['detail']} | "
          f"live lines {len(k('live-say'))} | recording mean volume {mean} | session {data.get('sid')} lines {summ.get('lines')} ended={summ.get('ended')}", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
