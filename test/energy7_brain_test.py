"""test/energy7_brain_test.py - pod/rt_lk.py Energy Dance v7 prompt variant (2026-12-13). python3 test/energy7_brain_test.py
Loads only the prompt constants and the two pure functions (the brain module needs its pod env)."""
import ast, os, sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pod", "rt_lk.py"), encoding="utf-8").read()
mod = ast.parse(src)
NAMES = {"LEAD_CORE", "LEAD_STEP", "LEAD_GEN", "LEAD_CORE_E4", "LEAD_STEP_E4", "LEAD_GEN_E4", "LEAD_V5_RULES", "LEAD_V6_RULES", "LEAD_E7_FACT", "LEAD_E7_NAME_LAW", "LEAD_E7_NAME_NOW", "LEAD_E7_CHAT_NOW",
         "LEAD_CORE_E7", "LEAD_STEP_E7", "LEAD_GEN_E7", "TURN_SILENCE_MS", "LEAD_E7_OOB", "LEAD_E7_STYLE", "LEAD_E7_NEVER", "LEAD_E7_EXAMPLES", "LEAD_VOICE", "LEAD_VOICE_E7", "LEAD_SPEED"}
keep = []
for n in mod.body:
    if isinstance(n, ast.FunctionDef) and n.name in ("_e4", "_e7_core", "lead_gen_text", "lead_instructions", "lead_e7_gen_payload", "lead_voice"): keep.append(n)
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
for k in ("light", "selfanswer", "steer", "win", "pass", "go", "back", "ready", "readyclose"):
    check(bool(G(k, "energy7")) and "shoulder" not in G(k, "energy7").lower(), f"GEN {k}: exists, no shoulder")
# 2026-12-13 camera check after the intro: the bar result = a cheer only; the Ready question comes at the end of the camera check
check("name" in G("win", "energy7") and "ready" not in G("win", "energy7").lower() and "no question" in G("win", "energy7"), "GEN win: her cheer with the name, no ready question (the check comes first)")
check("ready" not in G("pass", "energy7").lower().replace("already", "") and "no question" in G("pass", "energy7"), "GEN pass: okay + the dance is coming, no ready question")
check("knees" in G("back", "energy7") and "step back" in G("back", "energy7"), "GEN back: step back so she sees the knees (camera check)")
check("ready for the big fast dance" in G("ready", "energy7") and "head to knees" in G("ready", "energy7"), "GEN ready: she sees all of the child, then the ready question")
check("arms" in G("readyclose", "energy7") and "never that you see their knees" in G("readyclose", "energy7") and "ready" in G("readyclose", "energy7"), "GEN readyclose: close mode = arms dance (truth: no knees claim), then the ready question")
check(G("go", "energy7") and "let's go!" in G("go", "energy7"), "GEN go: 'let's go!' (the READY button / quiet)")
P = ns["lead_e7_gen_payload"](G("win", "energy7"), "Shuki", None)
check(P["conversation"] == "none" and "'Shuki'" in P["input"][0]["content"][0]["text"] and "big, FAST dance" in P["instructions"], "GEN out of band: persona + note + caught name")
Q = ns["lead_e7_gen_payload"](G("go", "energy7"), None, "Yes, I am ready.")
check("say no name" in Q["input"][0]["content"][0]["text"] and 'just said: "Yes, I am ready."' in Q["input"][0]["content"][0]["text"], "GEN go: no name, the child's own words")
# Freeze v4 is untouched
check(I("CHAT") == ns["LEAD_CORE"] + ns["LEAD_STEP"]["CHAT"] and "shoulder" in I("CHAT"), "Freeze v4 prompt unchanged (shoulder light)")
check(G("win") == ns["LEAD_GEN"]["win"] and G("win", "energy4") == ns["LEAD_GEN_E4"]["win"], "Freeze / energy4 led lines unchanged")
check(I("CHAT", variant="energy4") == ns["LEAD_CORE_E4"] + ns["LEAD_STEP_E4"]["CHAT"], "energy4 prompt unchanged")

# ── 2026-12-13 "ALIVE" round (Refael: "it's shit" - dead one-word answers): the energy7 voice rules ──
import re, hashlib, json
C7 = ns["LEAD_CORE_E7"]
ex = re.findall(r"child: (.+?) -> Nova: (.+)", ns["LEAD_E7_EXAMPLES"])
check(4 <= len(ex) <= 6, f"4-6 few-shot examples ({len(ex)})")
for kid_, her in ex:
    w = len(re.findall(r"[A-Za-z']+", her)); sents = len([x for x in re.split(r"[.!?]+", her) if x.strip()])
    check(6 <= w <= 18 and 1 <= sents <= 3, f"example at the target length ({w} words, {sents} sentence parts): {her}")
    kw = [x.lower() for x in re.findall(r"[A-Za-z']+", kid_) if len(x) > 3 and x.lower() not in ("name", "what", "your", "have", "with", "that", "this")]
    check(not kw or any(k in her.lower() for k in kw) or "?" in kid_, f"example echoes the child's own word: {kid_} -> {her}")
check("NEVER a one-word answer" in C7 and "ONE or TWO short sentences" in C7, "style: 1-2 short sentences, never one word")
check("ECHO THE CHILD" in C7 and "EXCITED" in C7, "style: echo their words + excitement in the text")
for ban in ("Awesome", "Great job", "Amazing", "Nice to meet you", "I'm happy you're here", "Let's groove"):
    lines = [l for l in ns["LEAD_E7_NEVER"].splitlines() if ban.lower() in l.lower()]
    check(bool(lines) and all("->" in l and l.split("->")[1].strip() for l in lines), f"ban '{ban}' is paired with a replacement")
for her in [h for _, h in ex]:
    check(not re.search(r"\b(awesome|great job|good job|amazing|perfect)\b", her, re.I), f"no banned praise in an example: {her}")
check("magic light" not in C7.lower() and all("magic light" not in I(st, variant="energy7").lower() for st in ("NAME", "CHAT", "LIGHT", "GO", "READY")), "energy7: no leftover Freeze light line")
check("WAIT LAW" in C7 and "TRUTH LAW" in C7 and "NAME LAW" in C7, "energy7 keeps the intro laws")
# the repeated hello on the gold bar / win (pod 347hbacwsjde0j runs 2 + 4) - the fix of 1c41a13 + this round, checked
for k in ("light", "win", "pass", "go", "steer", "selfanswer", "back", "ready", "readyclose"):
    P = ns["lead_e7_gen_payload"](G(k, "energy7"), "Shuki", "Yes, I love dancing.")
    check(P["conversation"] == "none" and len(P["input"]) == 1, f"GEN {k}: out of band, nothing of the conversation in view (no hello to blend with)")
    check("NEVER greet again" in P["instructions"] and "happy you're here" in P["instructions"] and "nice to meet you" in P["instructions"], f"GEN {k}: the no-hello rule is in her instructions")
for k in ("win", "pass", "go", "back", "ready", "readyclose"): check("No hello" in G(k, "energy7") or "no hello" in G(k, "energy7"), f"GEN {k}: the stage note itself says no hello")
lg = src[src.index("async def lead_gen(kind, kill, step, gid"):src.index("async def lead_baked(")]
check('if lead["variant"] == "energy7":' in lg and "_gt = lead_e7_gen_payload(_gt, name, said)" in lg and "await _speak_send(_gt, None" in lg, "brain: every energy7 led line goes out of band (lead_gen -> lead_e7_gen_payload -> _speak_send)")
sp = src[src.index("async def _speak_send("):src.index("async def speak_now(")]
check("isinstance(instructions, dict)" in sp and "payload = dict(instructions)" in sp, "brain: _speak_send sends the out-of-band payload as is")
check('spoken_line if lead["variant"] == "energy7" else LEAD_LIGHT_NONAME' in src, "brain: an energy7 step line never falls back to the Freeze shoulder line")
# Freeze v4's own prompt: byte for byte the text of 1c41a13 (sha256 of LEAD_CORE + LEAD_STEP + LEAD_GEN)
blob = ns["LEAD_CORE"] + json.dumps(ns["LEAD_STEP"], sort_keys=True) + json.dumps(ns["LEAD_GEN"], sort_keys=True)
check(hashlib.sha256(blob.encode()).hexdigest() == "51bf8d58625d84fac5d52ef8702ef22a4df6e35897c58be6e04c82014855f854", "Freeze v4 prompt byte-identical to 1c41a13")
# 2026-12-13 camera check AFTER the intro (Refael: "the camera check isn't needed before the intro, it's needed for the game")
pg = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "beta", "energy7.html"), encoding="utf-8").read()
b_ = pg[pg.index("async function begin(){"):]
check("const READY_BEAT_MS = 0;" in pg and "await sleep(Math.max(0, READY_BEAT_MS" in b_, "page: no camera beat before Nova (READY_BEAT_MS 0)")
m_ = b_[b_.index("const barRes"):]                                       # 2026-12-14: the back-from-Freeze path (FROMF) runs its own dance first
check(m_.index("await leadIntro(tAsk)") < m_.index("await cameraCheck(barRes)") < m_.index("await readyTurn()") < m_.index("await runDance()"), "page order: intro -> camera check -> Ready -> dance")
f_ = b_[b_.index("if (FROMF){ await leadPlayed"):]
check(f_.index("await danceBreak()") < f_.index("await nextGame('energy', true)") < f_.index("await cameraCheck('pass')") < f_.index("await runDance()"), "back from Freeze: break -> 'Energy now?' -> camera check -> dance")
check("if (BREAK_ON) await danceBreak();" in pg and "nextGame('freeze', BREAK_ON)" in pg, "after Energy: the dance break, then 'Freeze now?'")
check("if (BREAK.on) return;" in pg, "the dance break never scores")
cc = pg[pg.index("async function cameraCheck(res){"):pg.index("/* ── READY? (energy6 screen 7,")]
check("leadMake('back'" in cc and "pass ? 'ready' : 'readyclose'" in cc and "E7.readyAsk = { key" in cc, "camera check: 'back' nudges in her live voice, then her Ready question (ready / readyclose)")
check("cheerOut()" in cc and "leadPlayedAt.has(E7.cheer.key)" in cc, "camera check: her cheer is never cut (her check lines wait for it to play out)")
check(all(G(k, "energy7") for k in ("back", "ready", "readyclose")), "every led line kind the camera check asks for exists in LEAD_GEN_E7")
check("const B = CHECK || PRE_BODY;" in pg and "closeMode = CHECK ? !CHECK.bck.S.pass" in pg, "dance: calm / base / close mode from the camera check")
check("E7.cheer = { key: last" in pg and "leadMake(res === 'win' ? 'win' : 'pass', { step: 'GO' })" in pg, "GO: the bar result is a cheer only (no Ready question in it)")
# 2026-12-13 voice pick (Refael by ear: B.mp3 = coral): energy7's live voice = coral, Freeze v4 / other lead pages unchanged (shimmer)
V_ = ns["lead_voice"]
check(V_("energy7") == "coral", "voice: energy7 live voice = coral")
check(V_("") == "shimmer" and V_("") == ns["LEAD_VOICE"], "voice: Freeze v4 (variant '') keeps shimmer")
check(all(V_(v) == "shimmer" for v in ("energy4", "energy5", "energy6")), "voice: energy4/5/6 keep shimmer")
check(ns["LEAD_SPEED"] == 1.05, "voice: same speed 1.05 for energy7 (session speed is not per variant)")
check('voice=(_voice or (lead_voice(lead["variant"]) if _lead else None))' in src, "brain: the session voice comes from lead_voice(variant)")

# 2026-12-14 (pod finy23ehq23p9q: "Hi Shooky! Lovely to meet you!" after her greeting): no 'hi' in the name example, a name-answer law
assert "hi Shuki" not in ns["LEAD_E7_EXAMPLES"], "the name example must not teach a second hi"
assert "NEVER 'hi'" in ns["LEAD_CORE_E7"] and "lovely to meet you" in ns["LEAD_CORE_E7"], "the name-answer law is in her brain"
print("PASS brain: no second hi in the name answer (example + law)")
assert "glad you're here" in ns["LEAD_STEP_E7"]["NAME"] and "NO 'hi'" in ns["LEAD_STEP_E7"]["NAME"], "the name ban is in the NAME turn note"
print("PASS brain: the NAME turn note itself bans a second hi / glad you're here")
assert "FREEZE" in ns["LEAD_STEP_E7"]["PICK"] and "ENERGY" in ns["LEAD_GEN_E7"]["pick"] and ns["LEAD_GEN_E7"]["pickauto"], "game pick step + lines"
print("PASS brain: the shared intro asks Freeze or Energy (PICK step, pick / pickauto lines)")
assert "nameok" in ns["LEAD_GEN_E7"] and "nice to meet you" in ns["LEAD_GEN_E7"]["nameok"], "controlled name line (pod NAME-GUARD)"
print("PASS brain: a controlled name line exists for the NAME-GUARD")
# 2026-12-15 far-player hearing: a clear short word while she waits is kept when whisper heard nothing
rt_ = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pod", "rt_lk.py")).read()
check("EARS_CLEAR_CONF" in rt_ and 'tr("hear.clear")' in rt_ and 'owe["cur"] is None' in rt_[rt_.index("EARS_CLEAR and _intro_ear"):][:400], "clear short word kept only while she waits and owes no answer")
check("awesome" in ns["LEAD_STEP_E7"]["CHAT"] and "NEVER" in ns["LEAD_STEP_E7"]["CHAT"], "CHAT answer: their word + feeling, no awesome")
print("\nALL PASS" if not fail else f"\n{fail} FAILED"); sys.exit(1 if fail else 0)
