#!/usr/bin/env python3
"""Splice the SCRIPT16 intro (tools/pod/s16/*.js) into both game pages. One source for both pages.
   usage: build.py [--check]   (--check = fail if a page differs from the sources)"""
import sys, pathlib, re
H = pathlib.Path(__file__).parent; R = H.parents[2]
src = {k: (H / (k + ".js")).read_text() for k in ("head", "match", "flow", "challenge", "intro")}
A, B = "/* ── SCRIPT16 v3 (Refael 2026-12-17 01:00", "async function leadIntro(tAsk){"
C0, C1 = "/* THE CHALLENGE, on this game's own engine", "async function script16Intro(tAsk){"
bad = 0
for pg in ("beta/freeze4.html", "beta/energy7.html"):
    p = R / pg; s = p.read_text()
    assert s.count(A) == 1 and s.count(B) == 1 and s.count(C0) == 1 and s.count(C1) == 1, pg + ": markers"
    a, b = s.index(A), s.index(B); blk = s[a:b]
    new = src["head"] + src["match"] + src["flow"] + src["challenge"] + src["intro"]
    out = s[:a] + new + s[b:]
    # the page boot asks for the first line under the right goal (NAME, or CHOICE on the page he was sent to)
    out2 = out.replace("leadStep('NAME'); leadLine('greet', LEAD_L.greet, { step: 'GREET' })", "leadStep(S16 ? S16_STEP0 : 'NAME', S16 ? S16_KID0 : null); leadLine('greet', LEAD_L.greet, { step: 'GREET' })")
    assert "leadStep('NAME'); leadLine('greet'" not in out2, pg + ": boot greeting"
    # the camera hands the challenge the RAW frame (the engine gates the joints itself, like the game)
    out2 = out2.replace("if (window.__s16fz && k) window.__s16fz(k, t);", "if (window.__s16fz) window.__s16fz(frame, t);")
    assert "window.__s16fz(k, t)" not in out2, pg + ": frame hook"
    if out2 != s:
        if "--check" in sys.argv: print("DIFFERS:", pg); bad = 1
        else: p.write_text(out2); print("spliced", pg, len(new), "chars")
    else: print("same", pg)
sys.exit(bad)
