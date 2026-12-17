#!/usr/bin/env python3
"""tools/pod/s16_robot.py - THE ROBOT CHILD (2026-12-17). Runs ON THE POD, in the pod's own Chrome (the same one the proof uses), and plays
the SCRIPT16 intro end to end against the real brain, the real face server and the real page - so the founder is never the first tester.
  camera  = a recorded child (?replay=, the proof's clips)        child's words = typed turns (kid-input: a typed turn is the child's
  turn exactly as if spoken) and taps on the intro's own buttons.
It MEASURES, never judges the look (Law 14): step order, her reply time per turn (turn sent -> her first sound), the pictures of her the
browser really presented each second (page fps probe) while she talks and while she listens, every live<->clip swap (steady), the
challenge result, page errors, backups. Output: $OUT/s16_robot.json + s16_robot_<n>-page.json + a line per event on stdout.
Exit 0 = every scenario reached the game with the expected result."""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import freeze4_proof as F                                               # noqa: E402
from playwright.sync_api import sync_playwright                         # noqa: E402
OUT = F.OUT
# what the child does: (wait-for, action). wait-for = a named condition below; action = ("say", text) | ("tap", button label part)
SCEN = [
    dict(name="1 freeze: words, challenge held, go by voice", page="freeze4", replay="frozen-body", expect_challenge=r"held",
         steps=[("greeted", ("say", "Rafi")), ("pick_open", ("say", "freeze")), ("choice_open", ("say", "challenge")), ("go_open", ("say", "go"))]),
    dict(name="2 freeze: taps only, child keeps dancing in the hold", page="freeze4", replay="dance-hype", expect_challenge=r"moved|almost|noshow",
         steps=[("greeted", ("say", "My name is Mia")), ("pick_open", ("tap", "Freeze")), ("choice_open", ("tap", "Challenge")), ("go_open", ("tap", "GO"))]),
    dict(name="3 freeze: straight to the game", page="freeze4", replay="frozen-body", expect_challenge=None,
         steps=[("greeted", ("say", "Dana")), ("pick_open", ("say", "freeze")), ("choice_open", ("say", "play the game"))]),
    dict(name="4 the other game: energy picked on the Freeze page", page="freeze4", replay="frozen-body", expect_challenge=None, other="energy7",
         steps=[("greeted", ("say", "Rafi")), ("pick_open", ("say", "energy groove")), ("choice_open", ("say", "play the game"))]),
]
STATE = """() => { const L = window.freeze4Log || [], now = (performance.now() - (window.freeze4T0 || 0)) / 1000;
  const last = k => L.filter(e => e.kind === k).slice(-1)[0], lead = L.filter(e => e.kind === 'lead').map(e => String(e.detail));
  const hv = last('her-voice'), ln = last('line'), bar = document.getElementById('s16pick');
  return { now, n: L.length, path: location.pathname,
    herOn: !!hv && hv.detail === 'start', herQuietS: hv && hv.detail === 'end' ? now - hv.t : (hv ? 0 : 99),
    lastAskS: ln ? now - ln.t : 99,
    first: lead.some(d => d.startsWith('first line played=')), step: (lead.filter(d => d.startsWith('s16 step ')).slice(-1)[0] || '').slice(9),
    done: lead.some(d => d.startsWith('s16 done')), bar: bar && bar.style.display !== 'none' ? Array.from(bar.querySelectorAll('button')).map(b => b.textContent).join('|') : '',
    banner: (() => { const b = document.getElementById('banner'); return b && !b.classList.contains('hidden') ? b.textContent.slice(0, 160) : ''; })(),
    kin: !!document.querySelector('.kin input') }; }"""
def quiet(s, sec=1.0): return (not s["herOn"]) and s["herQuietS"] >= sec and s["lastAskS"] >= sec
COND = {
    "greeted":     lambda s: s["first"] and s["step"] == "NAME" and quiet(s),
    "pick_open":   lambda s: s["step"] == "PICK" and "Freeze" in s["bar"] and quiet(s),
    "choice_open": lambda s: s["step"] == "CHOICE" and "Challenge" in s["bar"] and quiet(s, 1.2),
    "go_open":     lambda s: s["step"] == "READY" and "GO" in s["bar"] and quiet(s, 1.2),
}
def stats(v):
    v = sorted(v); n = len(v)
    return None if not n else {"n": n, "min": v[0], "p10": v[int(n * .1)], "p50": v[n // 2], "max": v[-1]}
def analyse(data):
    L = data.get("log") or []; out = {}
    lead = [(e["t"], str(e["detail"])) for e in L if e["kind"] == "lead"]
    out["steps"] = [d[9:] for _, d in lead if d.startswith("s16 step ")]
    out["pick"] = next((d for _, d in lead if d.startswith("s16 pick ")), None)
    out["choice"] = next((d for _, d in lead if d.startswith("s16 choice ")), None)
    out["challenge"] = next((d for _, d in lead if d.startswith("s16 challenge result") or "CHALLENGE DROPPED" in d or d.startswith("s16 challenge dropped")), None)
    out["done"] = next((d for _, d in lead if d.startswith("s16 done")), None)
    out["backups"] = [d for _, d in lead if "backup" in d.lower() or "no played-out" in d]
    hv = [(e["t"], e["detail"]) for e in L if e["kind"] == "her-voice"]
    talk = []; t0 = None
    for t, d in hv:
        if d == "start": t0 = t
        elif d == "end" and t0 is not None: talk.append((t0, t)); t0 = None
    # reply time: the child's turn was sent (typed) -> her next first sound
    rep = []
    for e in L:
        if e["kind"] == "typed":
            nx = next((t for t, d in hv if d == "start" and t > e["t"]), None)
            try: txt = json.loads(e["detail"]).get("text")
            except Exception: txt = str(e["detail"])[:30]
            rep.append({"said": txt, "reply_ms": None if nx is None else round((nx - e["t"]) * 1000)})
    out["replies"] = rep
    out["her_lines"] = [json.loads(e["detail"]).get("text") if str(e["detail"]).startswith("{") else str(e["detail"]) for e in L if e["kind"] == "lead-her"]
    out["exact_lines"] = [str(e["detail"]) for e in L if e["kind"] == "line"]
    fps = []
    for e in L:
        if e["kind"] == "fps" and str(e["detail"]).startswith("{"):
            d = json.loads(e["detail"]); d["t"] = e["t"]; fps.append(d)
    wide = [f for f in fps if f.get("stage") == "wide"]
    in_talk = lambda t: any(a - 0.2 <= t - 0.5 <= b + 0.2 for a, b in talk)     # the probe's second ends at t
    out["fps_wide_talking"] = stats([f["wide"] for f in wide if in_talk(f["t"])])
    out["fps_wide_listening"] = stats([f["wide"] for f in wide if not in_talk(f["t"])])
    out["fps_seconds_under_15_talking"] = sum(1 for f in wide if in_talk(f["t"]) and f["wide"] < 15)
    out["wide_res"] = sorted({f.get("wideRes") for f in wide if f.get("wideRes")})
    out["wide_dropped_total"] = max([f.get("wideDropped") or 0 for f in wide] or [0])
    out["steady_swaps"] = [json.loads(e["detail"]) | {"t": round(e["t"], 1)} for e in L if e["kind"] == "steady" and str(e["detail"]).startswith("{")]
    out["talk_s"] = round(sum(b - a for a, b in talk), 1)
    return out
def run(p, i, sc):
    b = F.browser(p); ctx, pg, logs = F.page_of(b); res = {"name": sc["name"], "events": []}
    ev = lambda *a: (res["events"].append([round(time.time() - t0, 1)] + list(a)), print("S%d" % i, round(time.time() - t0, 1), *a, flush=True))
    url = f"{F.BASE}/beta/{sc['page']}?replay={sc['replay']}&checked=1&facewait=40&lang=en&script=16&fpsprobe=1"
    t0 = time.time(); pg.goto(url); time.sleep(4)
    try: pg.click("#go", timeout=15000)
    except Exception as e: ev("no Play button", str(e)[:80])
    k = 0; ok = False; hopped = False; t_end = time.time() + 170; last_step = None; pages = [sc["page"]]
    while time.time() < t_end:
        try: s = pg.evaluate(STATE)
        except Exception as e: time.sleep(0.5); continue                      # the page is changing (the other game)
        cur = "energy7" if "energy7" in s["path"] else "freeze4"
        if cur != pages[-1]:
            pages.append(cur); hopped = True; ev("page changed to", cur)
            try: F.dump(pg, logs, f"s16_robot_{i}b")                                    # (the first page's log went with it; the second starts here)
            except Exception: pass
        if s["step"] != last_step: last_step = s["step"]; ev("step", s["step"], "buttons:", s["bar"])
        if s["banner"]: ev("RED BANNER", s["banner"]); break
        if s["done"]: ok = True; ev("reached the game"); break
        if k < len(sc["steps"]):
            cond, (how, what) = sc["steps"][k]
            # on the page he was sent to there is no NAME / PICK: its first line IS the choice question
            if COND[cond](s) or (cond == "choice_open" and hopped and s["first"] and s["step"] == "CHOICE" and quiet(s, 1.2)):
                if how == "say":
                    pg.fill(".kin input", what); pg.press(".kin input", "Enter"); ev("child says", what)
                else:
                    pg.click(f"#s16pick button:has-text('{what}')"); ev("child taps", what)
                k += 1; time.sleep(0.6)
        time.sleep(0.15)
    if ok: time.sleep(6)                                                             # a few seconds of the game start
    tag = f"s16_robot_{i}"
    try:
        data = F.dump(pg, logs, tag); res.update(analyse(data))
        F.shot(pg, tag + "-end.png")
    except Exception as e: res["dump_error"] = str(e)[:120]
    res["page_errors"] = [l[:200] for l in logs if l.startswith("[pageerror]")][:8]
    res["reached_game"] = ok; res["pages"] = pages; res["steps_done"] = k
    exp = sc.get("expect_challenge")
    ch = res.get("challenge") or ""
    res["challenge_ok"] = (exp is None and not ch) or (exp is not None and bool(re.search(exp, ch)))
    res["other_ok"] = (sc.get("other") is None) or (pages[-1] == sc["other"] and not any("What's your name" in x for x in (res.get("exact_lines") or [])))
    res["pass"] = bool(ok and res["challenge_ok"] and res["other_ok"] and not res["page_errors"])
    try: b.close()
    except Exception: pass
    return res
def main():
    only = [int(x) for x in os.environ.get("S16_ROBOT_ONLY", "").split(",") if x.strip()]
    allr = []
    with sync_playwright() as p:
        for i, sc in enumerate(SCEN, 1):
            if only and i not in only: continue
            try: r = run(p, i, sc)
            except Exception as e: r = {"name": sc["name"], "pass": False, "crash": str(e)[:300]}
            allr.append(r)
            print("RESULT", json.dumps({k: r.get(k) for k in ("name", "pass", "reached_game", "steps", "pick", "choice", "challenge", "replies", "fps_wide_talking", "fps_wide_listening",
                                                              "fps_seconds_under_15_talking", "wide_res", "steady_swaps", "backups", "page_errors", "her_lines", "crash")}), flush=True)
            json.dump(allr, open(os.path.join(OUT, "s16_robot.json"), "w"), indent=1)
            time.sleep(3)
    good = sum(1 for r in allr if r.get("pass"))
    print("S16 ROBOT: %d of %d scenarios pass" % (good, len(allr)), flush=True); sys.exit(0 if good == len(allr) and allr else 1)
if __name__ == "__main__": main()
