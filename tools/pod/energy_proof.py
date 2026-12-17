#!/usr/bin/env python3
"""tools/pod/energy_proof.py -- runs ON THE POD (2026-12-06, NF_ENERGY_PROOF=1 in tools/pod/nova_final_pod.sh): a real Chrome on the
pod's virtual screen plays Energy Dance (/beta/energy, served by pod/rt_lk.py) start to result, the child = the recorded test girl
(?replay=dance-kid-mirrored&sync=1), recorded WITH the tab's sound (x11grab + PulseAudio, freeze4_proof.recorder_start).

NO --autoplay-policy flag here (unlike the older proofs): the song must start from the Play tap alone, as on a real laptop.
The page's own session log goes to the pod by itself (shared/session-log.js -> POST /slog) and lands on Nova's volume
(NOVA_SESSIONS_DIR) - this proof does not write it; it only checks it arrived. Outputs in $OUT:
  energy-proof.mp4 (the run with sound), energy-proof-<n>-<stage>.png, energy-proof-page.json (page log + console),
  energy-proof.log (this script; last line = the one-line verdict). Never reads or prints a key.
"""
import glob, json, os, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import freeze4_proof as F                                               # noqa: E402

OUT, BASE = F.OUT, F.BASE
URL = BASE + "/beta/energy?consent=1&backend=wasm&replay=" + os.environ.get("EP_REPLAY", "dance-kid-mirrored") + "&sync=1"
CAP_S = float(os.environ.get("EP_CAP_S", "330"))


def main():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix="epchrome-"), executable_path=F.CHROME, headless=False,
            no_viewport=True, permissions=["camera"], args=[
            "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--window-size={F.W},{F.H}", "--window-position=0,0",
            "--kiosk", "--no-first-run", "--disable-infobars", "--password-store=basic", "--no-sandbox", "--noerrdialogs"])
        pg = ctx.pages[0] if ctx.pages else ctx.new_page(); con = []
        pg.on("console", lambda m: con.append(f"[{m.type}] {m.text}")); pg.on("pageerror", lambda e: con.append(f"[pageerror] {e}"))
        pg.goto(URL); t0 = time.time()
        pg.wait_for_function("() => !document.getElementById('play').disabled || document.getElementById('banner').style.display === 'block'", timeout=180000)
        print("ready after", round(time.time() - t0, 1), "s", flush=True)
        rec = F.recorder_start(os.path.join(OUT, "energy-proof.mp4")); time.sleep(1.0)
        pg.mouse.click(*pg.evaluate("() => { const r = document.getElementById('play').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }"))   # a real click = a user gesture
        marks = [("check", "e.kind==='screen'&&e.detail==='check'"), ("intro", "e.kind==='intro-card'"), ("count", "e.kind==='count'&&/\"n\":2/.test(e.detail)"),
                 ("dance", "e.kind==='card'"), ("bonus", "e.kind==='bonus'"), ("combo", "e.kind==='combo'"), ("star", "e.kind==='star'"), ("fire", "e.kind==='FIRE'"),
                 ("outro", "e.kind==='screen'&&e.detail==='sOutro'"), ("result", "e.kind==='result'")]
        seen, n, t_end = set(), 0, time.time() + CAP_S
        while time.time() < t_end:
            for name, cond in marks:
                if name in seen: continue
                if pg.evaluate(f"() => (window.__e2?.LOG || []).some(e => {cond})"):
                    seen.add(name); n += 1; time.sleep(0.4 if name != "result" else 2.5); F.shot(pg, f"energy-proof-{n}-{name}.png")
            if "result" in seen: break
            if pg.evaluate("() => (window.__e2?.LOG || []).some(e => e.kind === 'FATAL')"): F.shot(pg, "energy-proof-fatal.png"); break
            time.sleep(0.3)
        time.sleep(4)                                                  # the final batch + its summary
        data = pg.evaluate("() => ({ log: window.__e2.LOG, sid: window.__e2.SL?.sid, slog: window.__e2.SL?.S && { sent: window.__e2.SL.S.sent, failed: window.__e2.SL.S.failed, on: window.__e2.SL.S.on, lastErr: window.__e2.SL.S.lastErr } })")
        F.recorder_stop(rec)
        pg.goto("about:blank"); time.sleep(2)                           # pagehide -> sendBeacon
        ctx.close()
    with open(os.path.join(OUT, "energy-proof-page.json"), "w") as fh: json.dump({**data, "console": con[-200:]}, fh)
    L = data["log"]; k = lambda kind: [e for e in L if e["kind"] == kind]
    vol = subprocess.run(["ffmpeg", "-i", os.path.join(OUT, "energy-proof.mp4"), "-vn", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    mean = next((l.split("mean_volume:")[1].strip() for l in vol.splitlines() if "mean_volume" in l), "?")
    sdir = os.environ.get("NOVA_SESSIONS_DIR", "/workspace/sessions"); files = glob.glob(os.path.join(sdir, "*", f"*{data.get('sid')}*"))
    summ = next((json.load(open(f)) for f in files if f.endswith(".summary.json")), {})
    res = (k("result") or [{}])[-1].get("detail")
    print("audio:", json.dumps([e["detail"] for e in L if e["kind"] in ("audio-ok", "audio-fail")])[:600], flush=True)
    print("session files on the volume:", files, flush=True)
    print("summary:", json.dumps({x: summ.get(x) for x in ("lines", "ended", "screens", "audio_ok", "fps", "voice_lines", "errors")})[:900], flush=True)
    ok = bool(k("result")) and not k("FATAL") and not k("audio-fail") and len(files) >= 2 and summ.get("ended")
    print(f"VERDICT {'PASS' if ok else 'FAIL'}: screens {sorted(seen)} | result {res} | recording mean volume {mean} | session {data.get('sid')} "
          f"lines on the volume {summ.get('lines')} ended={summ.get('ended')} | page sender {data.get('slog')}", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
