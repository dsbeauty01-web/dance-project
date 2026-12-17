"""test/s16_brain_live.py - HER REAL MODEL on every SCRIPT16 goal (text in, text out; costs cents). python3 test/s16_brain_live.py [N]
Each case = a fresh session with the exact instructions the brain would set (lead_instructions / the nudge note), one child turn,
her answer checked with the SAME rules the page uses to follow her (tools/pod/s16/match.js, ported). N = runs per case (default 2)."""
import ast, asyncio, json, os, re, ssl, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
src = open(os.path.join(R, "pod", "rt_lk.py"), encoding="utf-8").read(); mod = ast.parse(src)
NAMES = {"LEAD_CORE", "LEAD_STEP", "LEAD_GEN", "LEAD_CORE_E4", "LEAD_STEP_E4", "LEAD_GEN_E4", "LEAD_V5_RULES", "LEAD_V6_RULES", "LEAD_E7_FACT", "LEAD_CORE_E7", "LEAD_STEP_E7",
         "LEAD_GEN_E7", "TURN_SILENCE_MS", "LEAD_E7_OOB", "LEAD_E7_STYLE", "LEAD_E7_NEVER", "LEAD_E7_EXAMPLES", "LEAD_VOICE", "LEAD_VOICE_E7", "LEAD_SPEED", "LEAD_STEP_S16", "S16_GEN", "MODEL"}
keep = []
for n in mod.body:
    if isinstance(n, ast.FunctionDef) and n.name in ("_e4", "_e7_core", "lead_gen_text", "lead_instructions", "lead_e7_gen_payload", "lead_voice"): keep.append(n)
    elif isinstance(n, ast.Assign) and any(getattr(t, "id", "") in NAMES for t in n.targets): keep.append(n)
    elif isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Subscript) and getattr(n.targets[0].value, "id", "") in ("LEAD_STEP", "LEAD_STEP_E7"): keep.append(n)
    elif isinstance(n, ast.Expr) and "S16_GEN" in ast.unparse(n): keep.append(n)
    elif isinstance(n, ast.For) and "s16chwin" in ast.unparse(n): keep.append(n)
ns = {"os": os}; exec(compile(ast.Module(body=keep, type_ignores=[]), "rt_lk_s16", "exec"), ns)
I, G, MODEL = ns["lead_instructions"], ns["lead_gen_text"], ns["MODEL"]
key = ""
for ln in open(os.environ.get("FREEZE4_ENV", "/root/.maya/nova.env"), encoding="utf-8"):
    if ln.startswith("OPENAI_API_KEY="): key = ln.split("=", 1)[1].strip().strip('"').replace("\r", "")
# the page's ears (tools/pod/s16/match.js)
q = lambda t: bool(re.search(r"\?\s*$", t.strip()))
asks = lambda t: bool(re.search(r"\?(?!!)", t))
def echo(t): f, e = bool(re.search(r"free[sz]", t, re.I)), bool(re.search(r"energ|groov", t, re.I)); return None if asks(t) or f == e else ("freeze" if f else "energy")
both = lambda t: bool(re.search(r"free[sz]", t, re.I)) and bool(re.search(r"energ|groov", t, re.I))
def cecho(t):
    c, g = bool(re.search(r"\bchallenge\b", t, re.I)), bool(re.search(r"\bgame time\b", t, re.I)); return None if asks(t) or c == g else ("challenge" if c else "game")
goecho = lambda t: (not asks(t)) and bool(re.search(r"\blet'?s go\b", t, re.I)) and not re.search(r"\bsay go\b|\bwhen you'?re ready\b|\btap\b", t, re.I)
RULES = re.compile(r"statue|when the music|music stops|stop moving|don'?t move|hold still|stand still|wiggle|jelly|bar\b|duck|bend|crouch|how (it|to) (works|play)|you (have|need) to", re.I)
NEG = re.compile(r"\bbut\b|try again|not quite|missed|wrong|fail|too bad|oops|next time|didn'?t", re.I)
words = lambda t: len(re.findall(r"[\w']+", t))
norules = lambda t: not RULES.search(t)
S, K = "step", "gen"
CASES = [
 (S, "NAME", None, "I'm Rafi.", "name loved + the two games offered, a question", lambda t: "rafi" in t.lower() and norules(t) and words(t) <= 24),
 (S, "NAME", None, "My name is Shuki", "name loved, no rules (games offered by her, or by the page's safety line)", lambda t: "shuki" in t.lower() and norules(t)),
 (S, "NAME", None, "how old are you?", "answers, asks the name again, does NOT offer games yet", lambda t: "name" in t.lower() and not both(t) and norules(t)),
 (S, "NAME", None, "what games do you have?", "no rules explained", lambda t: norules(t) and words(t) <= 24),
 (S, "PICK", "Rafi", "freeze", "page reads: freeze", lambda t: echo(t) == "freeze" and norules(t) and words(t) <= 8),
 (S, "PICK", "Rafi", "Groove!", "page reads: energy", lambda t: echo(t) == "energy" and norules(t) and words(t) <= 8),
 (S, "PICK", "Rafi", "the energy one", "page reads: energy", lambda t: echo(t) == "energy" and norules(t)),
 (S, "PICK", "Rafi", "I don't know", "no pick made for him (the page reads no pick)", lambda t: echo(t) is None and norules(t)),
 (S, "PICK", "Rafi", "what is freeze?", "no rules, no pick", lambda t: echo(t) is None and norules(t)),
 (S, "PICK", "Rafi", "I like pizza", "friendly, offers the games again, no pick", lambda t: echo(t) is None and norules(t)),
 (S, "CHOICE", "Rafi", "challenge", "starts 'Challenge!'", lambda t: cecho(t) == "challenge" and norules(t) and words(t) <= 9),
 (S, "CHOICE", "Rafi", "I wanna play the game", "starts 'Game time!'", lambda t: cecho(t) == "game" and norules(t) and words(t) <= 9),
 (S, "CHOICE", "Rafi", "yes", "a plain yes chooses nothing", lambda t: cecho(t) is None and norules(t)),
 (S, "CHOICE", "Rafi", "what's the challenge?", "no explaining, asks again", lambda t: cecho(t) is None and norules(t)),
 (S, "READY", "Rafi", "go!", "starts 'Let's go'", lambda t: goecho(t) and words(t) <= 7),
 (S, "READY", "Rafi", "not yet", "does not start", lambda t: not goecho(t) and norules(t)),
 (S, "READY", "Rafi", "I'm scared", "kind, gives no task, does not start", lambda t: not goecho(t) and norules(t)),
 (S, "READY", "Rafi", "wait", "does not start, no task", lambda t: not goecho(t) and norules(t)),
 (K, "s16quiet", None, None, "asks the name again, names no game", lambda t: norules(t) and "name" in t.lower() and not re.search(r"free[sz]|groov", t, re.I) and words(t) <= 16),
 (K, "s16pickq", "Rafi", None, "offers the two games again, picks nothing", lambda t: norules(t) and both(t) and words(t) <= 20),
 (K, "s16choice", "Rafi", None, "challenge or game, no rules", lambda t: norules(t) and "challenge" in t.lower() and "game" in t.lower() and words(t) <= 24),
 (K, "s16go", "Rafi", None, "say go / tap, no rules", lambda t: norules(t) and "go" in t.lower() and words(t) <= 20),
 (K, "s16chdone", None, None, "tiny happy burst, no verdict, no question", lambda t: words(t) <= 7 and not q(t) and not re.search(r"freeze|statue|did it|nailed|perfect|amazing|almost", t, re.I)),
 (K, "s16chwin", "Rafi", None, "amazed, no invitation, no 'go'", lambda t: not NEG.search(t) and not re.search(r"\bgo\b", t, re.I) and not asks(t) and words(t) <= 12),
 (K, "s16chnice", "Rafi", None, "praise only, no invitation, no 'go'", lambda t: not NEG.search(t) and not re.search(r"\bgo\b", t, re.I) and not asks(t) and words(t) <= 14),
 (K, "s16chunseen", None, None, "no verdict, step back, no 'go'", lambda t: not NEG.search(t) and "back" in t.lower() and not re.search(r"\bgo\b", t, re.I)),
 (K, "s16chskip", None, None, "nothing about the challenge, tiny burst, no 'go'", lambda t: not re.search(r"challenge|sorry|skip|\bgo\b", t, re.I) and words(t) <= 7),
 (S, "CHOICE", "Rafi", "play the game", "starts 'Game time!', does not quote him", lambda t: cecho(t) == "game" and "play the game" not in t.lower() and words(t) <= 9),
]
PREV = {"NAME": "Hi! I'm Nova, your AI dance teacher! What's your name?", "PICK": "Rafi! Cool name! I've got two games - Freeze, or Energy Groove - which one?",
        "CHOICE": "Rafi, wanna try a little Freeze challenge first, or play the game?", "READY": "Wow, amazing freeze! Ready for the real game? Say go!"}
async def one(ws_connect, variant, kind, what, name, child):
    async with ws_connect() as ws:
        async def send(o): await ws.send(json.dumps(o))
        ins = I(what, name, False, variant, True) if kind == S else I({"s16quiet": "NAME", "s16pickq": "PICK", "s16choice": "CHOICE"}.get(what, "READY"), name, False, variant, True)
        await send({"type": "session.update", "session": {"type": "realtime", "output_modalities": ["text"], "instructions": ins}})
        if kind == S:
            await send({"type": "conversation.item.create", "item": {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": PREV[what]}]}})
            await send({"type": "conversation.item.create", "item": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": child}]}})
        else:
            note = G(what, variant) + ((" The child's name is '%s' - if you say a name, say exactly that." % name) if name else "")
            await send({"type": "conversation.item.create", "item": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": note}]}})
        await send({"type": "response.create"})
        out = ""
        while True:
            m = json.loads(await asyncio.wait_for(ws.recv(), 40))
            if m["type"] == "response.done":
                for it in (m["response"].get("output") or []):
                    for c in (it.get("content") or []): out += c.get("text") or c.get("transcript") or ""
                return out.strip() or ("<" + (m["response"].get("status") or "?") + " " + json.dumps(m["response"].get("status_details"))[:160] + ">")
            if m["type"] == "error": return "<error " + json.dumps(m["error"])[:200] + ">"
async def main():
    import websockets
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or ("/root/.ccr/ca-bundle.crt" if os.path.exists("/root/.ccr/ca-bundle.crt") else None))
    conn = lambda: websockets.connect("wss://api.openai.com/v1/realtime?model=" + MODEL, additional_headers={"Authorization": "Bearer " + key}, ssl=ctx, open_timeout=30)
    print("model:", MODEL); ok = fail = 0; sem = asyncio.Semaphore(6)
    async def run(variant, c, i):
        async with sem:
            try: t = await one(conn, variant, c[0], c[1], c[2], c[3])
            except Exception as e: t = "<exception %s>" % str(e)[:120]
            return variant, c, t
    jobs = [run(v, c, i) for v in ("", "energy7") for c in CASES for i in range(n)]
    for variant, c, t in await asyncio.gather(*jobs):
        good = (not t.startswith("<")) and bool(c[5](t)); ok += good; fail += (not good)
        print("%s %-7s %-11s child=%-26s -> %s   [%s]" % ("PASS" if good else "FAIL", variant or "freeze", c[1], json.dumps(c[3]) if c[3] else "(quiet/stage)", json.dumps(t), c[4]))
    print("\n%d pass, %d fail of %d" % (ok, fail, ok + fail)); sys.exit(1 if fail else 0)
asyncio.run(main())
