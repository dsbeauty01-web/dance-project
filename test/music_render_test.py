#!/usr/bin/env python3
"""MUSIC2 acceptance (plan package A): the page's audio engine (shared/music-engine.js, rendered offline in headless Chrome)
against the ear-approved render (tools/render_freeze_ticks.py, TICKS=1). At every cut and every tick group the two must line
up within 30 ms (cross-correlation lag), and the hold must be the bare beat (no silence, melody stripped).
Writes test/evidence/music2/ (both wavs + a json). Run: python3 test/music_render_test.py"""
import base64, json, os, subprocess, sys, threading, http.server, functools
import numpy as np, soundfile as sf
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(R, "test", "evidence", "music2"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(R, "tools")); import render_freeze_ticks as RT
SR = 44100
ref_path = os.path.join("/tmp", "music2_ref.wav")
subprocess.run([sys.executable, os.path.join(R, "tools", "render_freeze_ticks.py"), os.path.join(R, "freezegame", "animal-freeze-song.mp3"),
                os.path.join(R, "freezegame", "sting_freeze.mp3"), ref_path], check=True, env=dict(os.environ, TICKS="1"))
ref, _ = sf.read(ref_path)
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
H = functools.partial(Q, directory=R)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); port = srv.server_address[1]; threading.Thread(target=srv.serve_forever, daemon=True).start()
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", headless=True, args=["--no-sandbox", "--no-proxy-server"])
    pg = b.new_page(); pg.goto(f"http://127.0.0.1:{port}/test/music_render.html"); pg.wait_for_function("window.ready === true")
    d = pg.evaluate("() => window.render(false)"); b.close()
if d.get("error"): print("FAIL engine assets missing:", d["error"]); sys.exit(1)
page = np.frombuffer(base64.b64decode(d["b64"]), dtype=np.int16).astype(np.float32) / 32767
sf.write("/tmp/music2_page_engine_render.wav", page, SR)   # kept out of the repo (11 MB)
n = min(len(page), len(ref)); page, ref = page[:n], ref[:n]
def lag_ms(t, half=0.45, maxlag=0.06):
    a, b_ = int((t - half) * SR), int((t + half) * SR); x, y = page[a:b_], ref[a:b_]
    L = int(maxlag * SR); best, arg = -1e18, 0
    X = np.fft.rfft(x, 2 * len(x)); Y = np.fft.rfft(y, 2 * len(y)); c = np.fft.irfft(X * np.conj(Y))
    c = np.concatenate([c[-L:], c[:L + 1]]); k = int(np.argmax(c)) - L
    corr = float(np.max(c) / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-9))
    return k / SR * 1000, corr
rows, fails = [], 0
for c in d["sched"]["cuts"]:
    lm, cr = lag_ms(c["at"]); lt, ct = lag_ms(c["at"] - 2.5 * RT.BEAT, 0.3) if not c["trick"] else (None, None)
    mid = page[int((c["at"] + 0.8) * SR):int((c["at"] + 1.8) * SR)]; ref_mid = ref[int((c["at"] + 0.8) * SR):int((c["at"] + 1.8) * SR)]
    rms_p, rms_r = float(np.sqrt(np.mean(mid ** 2))), float(np.sqrt(np.mean(ref_mid ** 2)))
    ok = abs(lm) <= 30 and cr > 0.6 and (lt is None or (abs(lt) <= 30 and ct > 0.5)) and rms_p > 0.02 and 0.5 < rms_p / max(rms_r, 1e-9) < 2.0
    fails += not ok
    rows.append({"n": c["i"] + 1, "cut": c["at"], "cut_lag_ms": round(lm, 2), "cut_corr": round(cr, 3), "ticks_lag_ms": None if lt is None else round(lt, 2),
                 "ticks_corr": None if ct is None else round(ct, 3), "hold_rms_page": round(rms_p, 4), "hold_rms_ref": round(rms_r, 4), "ok": ok})
for r in rows: print(("PASS " if r["ok"] else "FAIL ") + json.dumps(r))
whole = float(np.corrcoef(page[::7], ref[::7])[0, 1]); print("whole-song correlation page vs approved render:", round(whole, 4))
json.dump({"rows": rows, "whole_corr": whole}, open(os.path.join(OUT, "music2_compare.json"), "w"), indent=1)
print("MUSIC2 RENDER:", "all green" if not fails else f"{fails} FAIL"); sys.exit(1 if fails else 0)
