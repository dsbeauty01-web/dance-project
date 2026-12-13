"""test/energy7_brain_test.py - pod/rt_lk.py Energy Dance v7 prompt variant (2026-12-13). python3 test/energy7_brain_test.py
Loads only the prompt constants and the two pure functions (the brain module needs its pod env)."""
import ast, os, sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pod", "rt_lk.py"), encoding="utf-8").read()
mod = ast.parse(src)
NAMES = {"LEAD_CORE", "LEAD_STEP", "LEAD_GEN", "LEAD_CORE_E4", "LEAD_STEP_E4", "LEAD_GEN_E4", "LEAD_V5_RULES", "LEAD_V6_RULES", "LEAD_E7_FACT",
         "LEAD_CORE_E7", "LEAD_STEP_E7", "LEAD_GEN_E7", "TURN_SILENCE_MS", "LEAD_E7_OOB"}
keep = []
for n in mod.body:
    if isinstance(n, ast.FunctionDef) and n.name in ("_e4", "lead_gen_text", "lead_instructions", "lead_e7_gen_payload"): keep.append(n)
    elif isinstance(n, ast.Assign) and any(getattr(t, "id", "") in NAMES for t in n.targets): keep.append(n)
    elif isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Subscript) and getattr(n.targets[0].value, "id", "") in ("LEAD_STEP", "LEAD_STEP_E7"): keep.append(n)
    elif isinstance(n, ast.Assert): keep.append(n)
ns = {"os": os}; exec(compile(ast.Module(body=keep, type_ignores=[]), "rt_lk_e7", "exec"), ns)
ok_n = fail = 0
def check(c, m):
    global ok_n, fail
    print(("PASS " if c else "FAIL ") + m); ok_n += c; fail += (not c)
I, G = ns["lead_instructions"], ns["lead_gen_text"]
for st in ("NAME", "CHAT", "LIGHT", "GO", "READY"):
    t = I(st, variant="energy7")
    check("shoulder" not in t.lower(), f"energy7 {st}: no shoulder anywhere")
    check("big, FAST dance" in t, f"energy7 {st}: she knows the big, FAST dance comes next")
check("big, FAST dance together" in I("CHAT", variant="energy7") and "gold bar" in I("CHAT", variant="energy7"), "CHAT: her answer brings the big fast dance, then the gold bar")
check("let's go!" in I("READY", variant="energy7"), "READY: her one answer to the yes ends with 'let's go!'")
for k in ("light", "selfanswer", "steer", "win", "pass", "go"):
    check(bool(G(k, "energy7")) and "shoulder" not in G(k, "energy7").lower(), f"GEN {k}: exists, no shoulder")
check("ready for the big fast dance" in G("win", "energy7") and "name" in G("win", "energy7"), "GEN win: her cheer with the name + the ready question")
check(G("go", "energy7") and "let's go!" in G("go", "energy7"), "GEN go: 'let's go!' (the READY button / quiet)")
P = ns["lead_e7_gen_payload"](G("win", "energy7"), "Shuki", None)
check(P["conversation"] == "none" and "'Shuki'" in P["input"][0]["content"][0]["text"] and "big, FAST dance" in P["instructions"], "GEN out of band: persona + note + caught name")
Q = ns["lead_e7_gen_payload"](G("go", "energy7"), None, "Yes, I am ready.")
check("say no name" in Q["input"][0]["content"][0]["text"] and 'just said: "Yes, I am ready."' in Q["input"][0]["content"][0]["text"], "GEN go: no name, the child's own words")
# Freeze v4 is untouched
check(I("CHAT") == ns["LEAD_CORE"] + ns["LEAD_STEP"]["CHAT"] and "shoulder" in I("CHAT"), "Freeze v4 prompt unchanged (shoulder light)")
check(G("win") == ns["LEAD_GEN"]["win"] and G("win", "energy4") == ns["LEAD_GEN_E4"]["win"], "Freeze / energy4 led lines unchanged")
check(I("CHAT", variant="energy4") == ns["LEAD_CORE_E4"] + ns["LEAD_STEP_E4"]["CHAT"], "energy4 prompt unchanged")
print("\nALL PASS" if not fail else f"\n{fail} FAILED"); sys.exit(1 if fail else 0)
