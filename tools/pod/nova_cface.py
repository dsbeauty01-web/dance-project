#!/usr/bin/env python3
"""tools/pod/nova_cface.py -- runs ON THE POD (NF_CFACE=1): intro C's PICTURE, checked with no brain and no voice model.

Why: 2026-12-03 the OpenAI account ran out of credit in the middle of job 1, so a run with her live voice brain was not
possible. What this checks needs none of it: the face server (real SoulX on the GPU), the real LiveKit room, the pod's own
Chrome, and her recorded arrival line (/root/line_en.wav, her real voice) fed straight to the face server.

  1. pictures a second the BROWSER presents, per track, same browser, same minute:
       `nova-face-video`  (the game tile's track, as it always was)  vs  `nova-intro-video` (the close-up track, job 1a)
     and when the page's warm gate (>= 22 a second on three checks 0.5 s apart, beta/freeze4.html WARM) would have opened.
  2. the hole after her opener word (job 1d): her line fed as 0.30 s, then the rest 0.35 s later, 3 times; and whole, 2 times.
  3. lips vs voice on the close-up (mouth-box motion vs her voice level in the browser).
  4. the look with the LIVE picture: screenshots talking / quiet / the step back / the tile / the step in, and a screen recording.
The page is test/closeup_harness.html?live=1 (shared/face-closeup.js + shared/face-pip.js, the same modules the game page uses).
Never reads or prints a key."""
import io, json, os, sys, time, urllib.request, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import freeze4_proof as F                                               # noqa: E402

OUT, BASE, FACE = F.OUT, F.BASE, F.FACE
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
LINE = os.environ.get("CFACE_LINE", "/root/line_en.wav")
R = {"t0": time.time(), "phases": []}


def get(path, method="GET"):
    try: return json.loads(urllib.request.urlopen(urllib.request.Request(FACE + path, method=method), timeout=120).read())
    except Exception as e: return {"error": str(e)[:120]}


def post_wav(a):
    b = io.BytesIO()
    with wave.open(b, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())
    bnd = "NFC"; d = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.wav\"\r\nContent-Type: audio/wav\r\n\r\n").encode() + b.getvalue() + f"\r\n--{bnd}--\r\n".encode()
    urllib.request.urlopen(urllib.request.Request(FACE + "/humanaudio", data=d, method="POST", headers={"Content-Type": f"multipart/form-data; boundary={bnd}"}), timeout=20).read()


def load_line():
    if not os.path.isfile(LINE):                                         # the boot makes it with ffmpeg; no ffmpeg = a broken boot
        print("cface FAILED: her recorded line is missing:", LINE, flush=True); sys.exit(3)
    with wave.open(LINE) as w: a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    on = np.where(np.abs(a) > 0.02)[0]                                   # from her first sound
    return a[max(0, on[0] - 160):] if len(on) else a


def main():
    from playwright.sync_api import sync_playwright
    line = load_line(); dur = len(line) / 16000; R["line_s"] = round(dur, 2)
    with sync_playwright() as p:
        b = F.browser(p); ctx, pg, logs = F.page_of(b)
        html = open(os.path.join(REPO, "test", "closeup_harness.html"), "rb").read()
        pg.route("**/test/closeup_harness.html*", lambda route, req: route.fulfill(status=200, body=html, headers={"Content-Type": "text/html"}))
        def mark(w):
            R["phases"].append([round(time.time() - R["t0"], 2), w]); print(w, flush=True)
            try: pg.evaluate("w => window.H.mark(w)", w)
            except Exception as e: print("mark failed:", str(e)[:120], flush=True)
        R["face_before"] = get("/")
        pg.goto(BASE + "/test/closeup_harness.html?live=1")
        try: pg.wait_for_function("window.H && window.H.m.marks.some(x => String(x[1]).startsWith('room joined') || String(x[1]).startsWith('LIVE ERROR'))", timeout=20000)
        except Exception as e: print("the check page did not come up:", str(e)[:120], "| console:", logs[-6:], flush=True)
        R["page_up"] = pg.evaluate("() => window.H ? window.H.m.marks : null"); print("page:", R["page_up"], flush=True)
        if not R["page_up"] or any(str(x[1]).startswith("LIVE ERROR") for x in R["page_up"]):
            F.shot(pg, "cface-page-not-up.png")
            with open(os.path.join(OUT, "cface-console.log"), "w") as fh: fh.write("\n".join(logs) + "\n")
            b.close(); print("cface FAILED: the check page did not join the room", flush=True); sys.exit(3)
        time.sleep(2)
        rec = F.recorder_start(os.path.join(OUT, "cface.mp4")); time.sleep(1)
        # 1a) the game tile's own track, as a default page gets it in the game (no intro=): the "before" in this browser
        R["mode_pip"] = get("/face_mode?m=pip"); mark("face_mode pip (default page, game)"); time.sleep(14)
        F.shot(pg, "cface-0-default-tile-track.png")
        # 1b) an intro-face page asks: the close-up track is published now
        R["mode_intro"] = get("/face_mode?m=pip&intro=1&fast=1"); mark("face_mode pip intro=1 fast=1 (the page's ask)"); time.sleep(16)
        F.shot(pg, "cface-1-closeup-quiet.png")
        # 3) her whole line, twice: lips vs voice, late pieces
        for k in range(2):
            mark(f"line whole {k + 1}"); post_wav(line); time.sleep(1.6); F.shot(pg, f"cface-2-closeup-talking-{k + 1}a.png"); time.sleep(1.2); F.shot(pg, f"cface-2-closeup-talking-{k + 1}b.png"); time.sleep(dur + 1.5)
        # 2) the opener case: 0.30 s, the rest 0.35 s later (in 0.2 s pieces, faster than real time, as the brain sends it)
        cut = int(0.30 * 16000)
        for k in range(3):
            mark(f"line opener-split {k + 1}"); post_wav(line[:cut]); time.sleep(0.35)
            for i in range(cut, len(line), 3200): post_wav(line[i:i + 3200]); time.sleep(0.04)
            time.sleep(dur + 3.0)
        R["face_mid"] = get("/")
        # JOB 2 (game lines): how long the tile's face takes to put a short game line on air - today's game (m=pip) against
        # the fast start in the game (m=pip&intro=0&fast=1). A 0.9 s line (one SoulX piece), 12 times each, at random moments.
        import random
        rnd = random.Random(7); short = line[:int(0.9 * 16000)]
        for name, q in (("game_today", "/face_mode?m=pip"), ("game_fast", "/face_mode?m=pip&intro=0&fast=1")):
            get("/face_mode?m=wide"); time.sleep(1.0); R["mode_" + name] = get(q); time.sleep(3.0)
            n0 = get("/").get("arrive_to_publish_ms", {}).get("n", 0); mark("game lines " + name)
            for k in range(12): post_wav(short); time.sleep(3.2 + rnd.random() * 0.96)
            st = get("/"); n1 = st.get("arrive_to_publish_ms", {}).get("n", 0)
            R["a2p_" + name] = st.get("arrive_to_publish_by_face", {}).get("pip", {}).get("all", [])[-(n1 - n0):] if n1 > n0 else []
            R["cuts_" + name] = st.get("pip_fast_cuts")
            print(name, "arrive -> on air ms:", R["a2p_" + name], flush=True)
        get("/face_mode?m=wide"); time.sleep(1.0); get("/face_mode?m=pip&intro=1&fast=1"); time.sleep(3.0)
        # 4) the step back, the tile, the step in - with the live picture (frames are cut from cface.mp4)
        pg.evaluate("() => document.getElementById('novaPane').classList.add('listening')"); time.sleep(0.6); F.shot(pg, "cface-3-closeup-listening.png")
        pg.evaluate("() => document.getElementById('novaPane').classList.remove('listening')"); time.sleep(0.6)
        for k in range(2):
            mark(f"step back {k + 1}"); pg.evaluate("() => { window.H.out(); }"); time.sleep(0.25); F.shot(pg, f"cface-4-step-back-{k + 1}-mid.png"); time.sleep(1.2); F.shot(pg, f"cface-5-game-tile-{k + 1}.png")
            get("/face_mode?m=pip&intro=0"); time.sleep(2.0)                                      # the game of an intro-face page
            post_wav(line[:int(1.6 * 16000)]); time.sleep(1.2); F.shot(pg, f"cface-5-game-tile-{k + 1}-talking.png"); time.sleep(2.0)
            get("/face_mode?m=pip&intro=1&fast=1")
            mark(f"step in {k + 1}"); pg.evaluate("() => { window.H.in(); }"); time.sleep(0.25); F.shot(pg, f"cface-6-step-in-{k + 1}-mid.png"); time.sleep(1.2); F.shot(pg, f"cface-7-closeup-again-{k + 1}.png")
            time.sleep(1.0)
        mark("end"); time.sleep(1.0)
        F.recorder_stop(rec)
        data = pg.evaluate("() => window.H.data()")
        b.close()
    R["face_after"] = get("/"); R["finish"] = get("/finish?tag=cface", "POST")
    R["mode_wide"] = get("/face_mode?m=wide"); time.sleep(1.5); R["face_end"] = get("/")       # the page left: the pod is a default pod again
    with open(os.path.join(OUT, "cface-page.json"), "w") as fh: json.dump({"run": R, "page": data}, fh)
    with open(os.path.join(OUT, "cface-console.log"), "w") as fh: fh.write("\n".join(logs) + "\n")
    fa = R["face_after"]
    print("cface done", json.dumps({k: fa.get(k) for k in ("intro_track", "intro_tracks", "intro_frames", "pip_tail_cuts", "pip_fast_cuts", "voice_holes", "pip_chunks_late", "error")}), "tracks after the page left:", R["face_end"].get("intro_track"), flush=True)


if __name__ == "__main__": main()
