#!/usr/bin/env python3
"""test/session_log_test.py - the game session log, end to end, no pod (2026-12-06).

The REAL pod handler (the "SESSION LOGS" block of pod/rt_lk.py, executed as is) + the repo served on the same origin, then a
headless Chrome plays beta/energy2.html (?replay=dance-kid-mirrored&sync=1) until the dance's first move card, and the tab is
CLOSED mid-game (the case of Refael's play: nobody pressed anything, the pod went away). Checks:
  1. batches arrived DURING the play (before the tab closed), in order, with the meta line (screen size, browser);
  2. the tab close sent the rest (sendBeacon on pagehide): the last line is 'pagehide';
  3. <game>-<sid>.summary.json reads in one look: screens reached, audio ok, fps, voice lines, no errors;
  4. tools/pod/nova_sessions.one_look() prints it in one line.
    python3 test/session_log_test.py            (exit 0 = all pass)
"""
import asyncio, glob, json, os, re, sys, tempfile, time
from aiohttp import web

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SD = tempfile.mkdtemp(prefix="slog-"); os.environ["NOVA_SESSIONS_DIR"] = SD
src = open(os.path.join(ROOT, "pod", "rt_lk.py"), encoding="utf-8").read()
block = src[src.index("# ── SESSION LOGS"):src.index("app = web.Application(middlewares=[cors_mw])")]
G = {"os": os, "time": time, "web": web}; exec(block, G)
fails = 0
def check(ok, msg):
    global fails; fails += 0 if ok else 1; print(("  ok   " if ok else "  FAIL ") + msg, flush=True)

async def main():
    app = web.Application(); app.router.add_post("/slog/{sid}", G["slog_post"])
    async def files(req):
        p = os.path.normpath(os.path.join(ROOT, req.match_info["p"]))
        if not p.startswith(ROOT): return web.Response(status=403)
        if not os.path.splitext(p)[1]: p += ".html"
        return web.FileResponse(p) if os.path.isfile(p) else web.Response(status=404)
    app.router.add_get("/{p:.*}", files)
    run = web.AppRunner(app); await run.setup(); site = web.TCPSite(run, "127.0.0.1", 0); await site.start()
    port = site._server.sockets[0].getsockname()[1]
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        br = await p.chromium.launch(executable_path="/usr/bin/google-chrome", headless=True, args=["--no-sandbox", "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
        ctx = await br.new_context(viewport={"width": 1884, "height": 922}); pg = await ctx.new_page()
        await pg.goto(f"http://127.0.0.1:{port}/beta/energy2.html?consent=1&backend=wasm&replay=dance-kid-mirrored&sync=1")
        await pg.wait_for_function("() => !document.getElementById('play').disabled", timeout=120000)
        b = await pg.query_selector("#play"); bb = await b.bounding_box(); await pg.mouse.click(bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2)
        await pg.wait_for_function("() => (window.__e2.LOG || []).some(e => e.kind === 'card')", timeout=120000)
        sid = await pg.evaluate("() => window.__e2.SL.sid")
        await asyncio.sleep(3.5)                                   # one more batch interval
        mid = glob.glob(os.path.join(SD, "*", f"energy-{sid}.jsonl"))
        n_mid = sum(1 for _ in open(mid[0])) if mid else 0
        await pg.close(); await asyncio.sleep(1.5); await ctx.close(); await br.close()   # the tab is closed mid-game
    await run.cleanup()
    print("\nSESSION LOG (end to end, the real pod handler)")
    check(bool(mid) and n_mid > 30, f"lines on disk DURING the play, before the tab closed: {n_mid} ({mid[0] if mid else 'no file'})")
    if not mid: return
    rows = [json.loads(l) for l in open(mid[0])]; ev = [r for r in rows if "_meta" not in r]; meta = next((r["_meta"] for r in rows if "_meta" in r), {})
    check(meta.get("screen", {}).get("w") == 1884 and "Chrome" in meta.get("ua", ""), f"meta line: screen {meta.get('screen')} browser {meta.get('ua', '')[:40]}...")
    ts = [e["t"] for e in ev]; check(all(a <= b + 0.01 for a, b in zip(ts, ts[1:])), "lines in time order (batches never interleave)")
    kinds = {e["kind"] for e in ev}
    check({"page", "preload", "play", "screen", "check-done", "intro-card", "song-start", "count", "card", "say", "audio-ok", "state"} <= kinds, f"every kind of decision is there: {sorted(kinds)}")
    st = [json.loads(e["detail"]) for e in ev if e["kind"] == "state"]
    check(st and all("audio" in s and "fps" in s for s in st), f"state lines every 5 s with fps + audio state: {len(st)} (last {json.dumps(st[-1])[:200] if st else ''})")
    check(ev[-1]["kind"] == "pagehide", f"the tab close sent the rest (sendBeacon on pagehide): last line = {ev[-1]['kind']}")
    sm = json.load(open(mid[0][:-6] + ".summary.json"))
    check([s[1] for s in sm["screens"]] == ["check", "sIntro", "sDance"] and "pagehide" in sm["how_it_ended"] and sm["audio_ok"] is True and sm["fps"] and not sm["errors"],
          f"summary in one look: screens {sm['screens']}, audio_ok {sm['audio_ok']}, fps {sm['fps']}, voice lines {sm['voice_lines']}, errors {sm['errors']}")
    sys.path.insert(0, os.path.join(ROOT, "tools", "pod")); import nova_sessions as NS
    line = NS.one_look(mid[0][:-6] + ".summary.json"); print("   ", line); check("energy" in line and "audio_ok=True" in line, "nova_sessions.one_look prints it in one line")

asyncio.run(main())
print(f"\n{fails} FAILED" if fails else "\nALL PASS"); sys.exit(1 if fails else 0)
