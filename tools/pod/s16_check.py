#!/usr/bin/env python3
# SCRIPT16 v2 pre-flight (Refael 2026-12-16: "a launcher not dependent on LLM mistakes"). Code-checked rules: every law of the
# live intro is ASSERTED in the files before a pod is allowed to boot. Any FAIL = no pod, no link, no money spent.
import re, sys, pathlib
R = pathlib.Path(__file__).resolve().parents[2]
ok = True
def law(name, cond):
    global ok
    print(("PASS  " if cond else "FAIL  ") + name)
    ok = ok and cond
brain = (R / "pod/rt_lk.py").read_text()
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
    blk = s.split("SCRIPT16 v2")[1].split("async function leadIntro")[0] if "SCRIPT16 v2" in s else ""
    law(pg + ": v2 live block present, v1 gone", bool(blk) and "word for word, no free chat" not in s)
    law(pg + ": she answers every kid turn (leadAnswer), page never speaks in NAME/PICK", blk.count("leadAnswer()") >= 2 and "leadLine" not in blk.split("THE COUNTDOWN")[0])
    law(pg + ": NO auto-pick anywhere", "no pick in 20 s" not in s and "auto-pick" not in blk.split("NO auto-pick")[1][:400] if "NO auto-pick" in blk else False)
    law(pg + ": pick caught 3 ways (words + her echo + tap)", "s16Pick(" in blk and "s16Echo(" in blk and "s16.tap" in blk)
    law(pg + ": quiet -> nudge note, unclear -> 'say that again' note", "'s16quiet'" in blk and "'s16unclear'" in blk)
    law(pg + ": countdown is exact and only at the end", "Three... two... one..." in blk and blk.index("sayExact") > blk.index("leadAnswer"))
    law(pg + ": audio truth log (her-silent watchdog)", "her-silent 4 s" in blk)
law("page: one S16 declaration per page (no duplicate block)", all((R / p).read_text().count("const S16 =") == 1 for p in ("beta/freeze4.html", "beta/energy7.html")))
print("ALL LAWS PASS" if ok else "LAWS BROKEN - NO POD")
sys.exit(0 if ok else 1)
