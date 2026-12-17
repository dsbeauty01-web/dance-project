#!/usr/bin/env python3
# SCRIPT16 v2 pre-flight (Refael 2026-12-16: "a launcher not dependent on LLM mistakes"). Code-checked rules: every law of the
# live intro is ASSERTED in the files before a pod is allowed to boot. Any FAIL = no pod, no link, no money spent.
import re, sys, pathlib
R = pathlib.Path(__file__).resolve().parents[2]
ok = True
import subprocess, sys as _sys
def law(name, cond):
    global ok
    print(("PASS  " if cond else "FAIL  ") + name)
    ok = ok and cond
brain = brain_now = (R / "pod/rt_lk.py").read_text()
law("brain: her per-step goals exist (LEAD_STEP_S16 NAME + PICK)", 'LEAD_STEP_S16 = {' in brain and '"NAME":' in brain.split('LEAD_STEP_S16')[1][:4000] and '"PICK":' in brain.split('LEAD_STEP_S16')[1][:4000])
law("brain: the goals are wired into her prompt switch", "s16 and step in LEAD_STEP_S16" in brain and 'lead.get("s16", False)' in brain)
law("brain: the page's ?script=16 reaches the brain", 'lead["s16"] = _s16' in brain)
law("brain: the v1 answer-killer is GONE (voice first law)", "script16: the page owns the intro" not in brain)
law("brain: no verdict = she answers anyway (never a monologue)", 'lead["verdict"] = "answer"' in brain and "script16: live - her own answer goes out" in brain)
law("brain: nudge notes registered for BOTH games", brain.count('"s16quiet"') >= 1 and "LEAD_GEN.update(S16_GEN); LEAD_GEN_E7.update(S16_GEN)" in brain)
law("brain: 'freeze'/'energy' can never be dropped as noise", "keeping a game word the filter wanted to drop" in brain)
law("brain: no 13 s 'I'm right here' filler in the intro", "no 'I'm right here' filler" in brain or "not _s16" in brain.split("SILENCE_RETRY_S")[1][:200])
for pg in ("beta/freeze4.html", "beta/energy7.html"):
    s = (R / pg).read_text()
    blk = s.split("SCRIPT16 v3 (Refael 2026-12-17 01:00")[1].split("async function leadIntro")[0] if "SCRIPT16 v3 (Refael 2026-12-17 01:00" in s else ""
    law(pg + ": v3 block present (v1/v2 gone)", bool(blk) and "SCRIPT16 v2 (Refael" not in s and "word for word, no free chat" not in s)
    law(pg + ": greeting = 'Hi! I'm Nova, your AI dance teacher! What's your name?'", "your AI dance teacher! What's your name?" in s)
    law(pg + ": she answers every kid turn live (s16Wait -> leadAnswer)", "leadAnswer();     // LIVE" in blk)
    law(pg + ": the two games are Freeze / Energy Groove (words + buttons)", "Energy Groove" in blk and "groov" in blk)
    law(pg + ": pick caught 3 ways (words + her echo + tap)", "onKid: s16Pick" in blk and "onHer: s16Echo" in blk and "s16.tap" in blk)
    law(pg + ": NO timeout / auto-pick / auto-start anywhere", "NO timeout" in blk and "pick = pick ||" not in blk and "no pick in 20 s" not in s)
    law(pg + ": challenge-or-game question with buttons", "challenge first, or play the game?" in blk and "'choice'" in blk)
    law(pg + ": the game starts ONLY by voice 'go' or the Go button", "s16.go" in blk and "s16Go(" in blk and "s16GoEcho(" in blk)
    law(pg + ": the other game's page opens only AFTER her cheer is heard", blk.index("is heard to the end") < blk.index("location.href"))
    law(pg + ": nudges: quiet / choice / go", "'s16quiet'" in blk and "'s16pickq'" in blk and "'s16choice'" in blk and "'s16go'" in blk)
_fz = (R / "beta/freeze4.html").read_text()
law("freeze challenge = ONE REAL ROUND of the game engine on his body (createFreezeGame + raw-frame hook)", "createFreezeGame({ tune, pace: { rounds: 1" in _fz and "if (window.__s16fz) window.__s16fz(frame, t);" in _fz and "mini.feed(frame, t)" in _fz and "new Hold(J, t0" not in _fz)
_f = subprocess.run(["node", str(R / "tools/pod/s16/test_freeze.mjs")], capture_output=True, text=True) if True else None
law("freeze challenge: the real-engine test passes (" + (_f.stdout.strip().splitlines() or ["no output"])[-1] + ")", _f.returncode == 0)
law("energy challenge = the gold bar (placeBar + createLowBeat + DROP)", "placeBar()" in (R / "beta/energy7.html").read_text().split("SCRIPT16 v3 (Refael 2026-12-17 01:00")[1])
law("flicker: a stutter holds her last frame (fallback only under 2 fps / 3 s)", "badFps: 2, freezeMs: 3000" in (R / "shared/live-steady.js").read_text())
law("brain: v3 goals CHOICE + READY exist", '"CHOICE":' in brain_now and '"READY":' in brain_now)
law("brain: nudges never explain rules", "NEVER " in brain_now.split("S16_GEN = {")[1][:600] and '"s16go"' in brain_now)
law("brain: her intro answer goes out at once (no 0.6 s page wait)", "0.05 if _s16 else LEAD_VERDICT_S" in brain_now)
law("page: one S16 declaration per page (no duplicate block)", all((R / p).read_text().count("const S16 =") == 1 for p in ("beta/freeze4.html", "beta/energy7.html")))
# v4 (2026-12-17): the intro has ONE source and its own tests - a page edited by hand, or a failing flow test, blocks the pod
law("page: both pages carry exactly the tested source (tools/pod/s16/build.py --check)", subprocess.run([_sys.executable, str(R / "tools/pod/s16/build.py"), "--check"], capture_output=True).returncode == 0)
_t = subprocess.run(["node", str(R / "tools/pod/s16/test.mjs")], capture_output=True, text=True)
law("flow: the offline test of the whole intro passes (" + (_t.stdout.strip().splitlines() or ["no output"])[-1] + ")", _t.returncode == 0)
for pg in ("beta/freeze4.html", "beta/energy7.html"):
    s = (R / pg).read_text()
    law(pg + ": the page he is sent to never greets again (first line = the question, goal CHOICE)", "if (S16_PICK0) LEAD_L.greet =" in s and "leadStep(S16 ? S16_STEP0 : 'NAME'" in s and "leadStep('NAME'); leadLine('greet'" not in s)
    law(pg + ": his name never travels in a URL", "searchParams.set('kidname'" not in s and "sessionStorage.setItem('s16kid'" in s)
    law(pg + ": LIVE FIRST - a broken or hung challenge is dropped, she goes on", "Promise.race([s16Challenge(), sleep(40000)" in s and "s16ChallengeOff()" in s)
    law(pg + ": after a challenge she reacts in two beats, in her own words (no fixed result line)", "'s16chdone'" in s and "'s16chwin'" in s and "'s16chnice'" in s and "wiggly snowman" not in s and "Nice try!" not in s)
    law(pg + ": 'the game' = the go (no second ready question)", "his choice IS the go" in s)
law("brain: her reaction notes exist; the 'almost' one is praise only", all(k in brain_now for k in ('"s16chdone"', '"s16chwin"', '"s16chnice"', '"s16chunseen"', '"s16chskip"', '"s16pickq"')) and "Praise only, never a" in brain_now)
law("brain: after the name step her goal carries the caught name", "Never ask their name again." in brain_now)
law("page: her question can never be read as his decision (a real '?' anywhere = still asking)", "const s16Asks = t =>" in (R / "beta/freeze4.html").read_text() and "if (s16Asks(t)) return null;" in (R / "beta/freeze4.html").read_text())
law("page: the invitation after a challenge is the exact line 'Ready for the real game? Say go, or tap Go!' (she never says a bare 'Go!')", all("Ready for the real game? Say go, or tap Go!" in (R / p).read_text() for p in ("beta/freeze4.html", "beta/energy7.html")))
law("brain: her challenge verdicts carry no invitation and never the word 'go'", all("never the word 'go'" in brain_now.split('"%s":' % k)[1][:520] for k in ("s16chwin", "s16chnice", "s16chunseen", "s16chskip")))
print("ALL LAWS PASS" if ok else "LAWS BROKEN - NO POD")
sys.exit(0 if ok else 1)
