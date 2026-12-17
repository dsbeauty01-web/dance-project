#!/usr/bin/env python3
"""MUSIC2 game check (plan 2026-11-29 packages A + C + P). Reads a freeze4 page log - the rig's page.json, or a pod's
rtlk.log [PAGE] lines - and prints, freeze by freeze: the cut against the table, the audio drift, the result; every line of
hers; every moment her voice was heard OUTSIDE a speak window (a violation: from a card to a hold-end she is silent); and
the ending's numbers against the judge's own results.
usage: game_check.py <page.json | rtlk.log> [rtlk.log]      exit 0 = all green"""
import json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BEAT = 60 / 129.2
# 2026-11-30: 8 freezes (Refael) - the same table as shared/music-engine.js FREEZE_TIMELINE (the 11-table's #1-#7, the long
# final on the 11-table's #8 cut), the song ends at the final hold-end + the 3 s outro
TABLE = [11.761, 23.835, 35.445, 48.448, 60.987, 64.702, 77.705, 89.779]
HOLD = [2.5] * 7 + [5.0]; TRICK = 5; SONG_END = 89.779 + 5.0 + 3.0


def load(p):
    if p.endswith(".json"): return json.load(open(p))["log"]
    L = []
    for ln in open(p, encoding="utf-8", errors="replace"):
        m = re.match(r"\[PAGE\]\s+(\S+)\s+(\S+)\s?(.*)$", ln.rstrip("\n"))
        if m:
            try: L.append({"t": float(m.group(1)), "kind": m.group(2), "detail": m.group(3)})
            except ValueError: pass
    return L


def main():
    L = load(sys.argv[1]); brain = sys.argv[2] if len(sys.argv) > 2 and os.path.exists(sys.argv[2]) else None
    fails = []
    mus = []
    for e in L:
        if e["kind"] == "music" and str(e["detail"]).startswith("{"):
            try: mus.append((e["t"], json.loads(e["detail"])))
            except Exception: pass
    if not mus: print("NO music lines - is this a music2 run?"); sys.exit(2)
    off = sorted(et - d["t"] for et, d in mus)[len(mus) // 2]          # page t = song t + off
    print("page t = song t + %.3f s" % off)
    print("\n #  table     fired     late_ms  drift_ms  outcome")
    def js(x):
        try: return json.loads(x)
        except Exception:                        # a pod log line cut short: read the fields that made it
            d = {}
            for k, v in re.findall(r'"(\w+)":("[^"]*"|[-\d.]+|true|false|null)', x): d[k] = json.loads(v)
            return d
    res = [js(str(e["detail"])[7:]) for e in L if e["kind"] == "judge" and str(e["detail"]).startswith("freeze {")]
    for k, (et, d) in enumerate(mus):
        n = d.get("n", k + 1); r = next((x for x in res if x.get("n") == n), {})
        print("%2d  %7.3f  %8.3f  %7s  %8s  %s%s" % (n, TABLE[n - 1], d["t"], d.get("late_ms"), d.get("drift_ms"), r.get("outcome", "?"), " (silver)" if r.get("almost") else ""))
        # the AUDIO cut is scheduled sample-exact at start (test/music_render_test.py); this is the page's VISUAL event:
        # late_ms = how long after the cut the page handled it. [CLI-FILL] live bar 100 ms (one busy frame of a slow browser)
        if d.get("late_ms") is None or d["late_ms"] > 100: fails.append("freeze %d visual event %s ms after the cut" % (n, d.get("late_ms")))
    if len(mus) != len(TABLE): fails.append("%d freezes, want %d" % (len(mus), len(TABLE)))
    drifts = [abs(d["drift_ms"]) for _, d in mus if d.get("drift_ms") is not None]
    print("drift |max| %s ms" % (max(drifts) if drifts else "?"))
    # her voice intervals (page t) -> song t
    iv, on = [], None
    for e in L:
        if e["kind"] == "her-voice":
            if e["detail"] == "start": on = e["t"]
            elif e["detail"] == "end" and on is not None: iv.append((on - off, e["t"] - off)); on = None
    W = []
    for i in range(len(TABLE) - 1):
        nxt = TABLE[i + 1] if i + 1 == TRICK else TABLE[i + 1] - 8 * BEAT
        W.append((TABLE[i] + HOLD[i] + 0.3, nxt - 1.0))
    song_end = SONG_END
    viol = []
    TOL = 0.35   # [CLI-FILL] her voice meter reports 'end' up to ~0.3 s after the last sample (100 ms polls, 0.008 rms)
    for a, b in iv:
        if b < 0 or a > song_end: continue
        inside = any(a >= w0 - 0.05 and b <= w1 + TOL for w0, w1 in W)
        if not inside: viol.append((round(a, 2), round(b, 2)))
    lines = [(e["t"] - off, e["detail"]) for e in L if e["kind"] == "line" and 0 <= e["t"] - off <= song_end]
    print("\nher game lines (song t):")
    for t, x in lines: print("  %7.2f  %s" % (t, x))
    print("her voice in the song (song t):", [(round(a, 2), round(b, 2)) for a, b in iv if 0 <= a <= song_end])
    print("VOICE-WINDOW VIOLATIONS: %d %s" % (len(viol), viol))
    if viol: fails.append("%d voice-window violations" % len(viol))
    d_viol = [e for e in L if e["kind"] == "director" and "VIOLATION" in str(e["detail"])]
    if d_viol: print("director-flagged:", [str(e["detail"])[:80] for e in d_viol])
    # ending truth
    end = next((json.loads(e["detail"]) for e in L if e["kind"] == "ending" and str(e["detail"]).startswith("{")), None)
    st = sum(1 for r in res if r.get("outcome") == "star"); sv = sum(1 for r in res if r.get("almost"))
    print("\njudge: %d stars, %d silver of %d | ending: %s" % (st, sv, len(res), json.dumps(end) if end else "NOT REACHED"))
    if not end: fails.append("ending not reached")
    elif end.get("stars") != st or end.get("silvers") != sv: fails.append("ending numbers differ from the judge")
    for e in L:
        if e["kind"] == "ending" and not str(e["detail"]).startswith("{"): print("  ending:", e["detail"])
    if brain:
        B = open(brain, encoding="utf-8", errors="replace").read()
        print("\nbrain [DIRECTOR]:", len(re.findall(r"\[DIRECTOR\]", B)), "lines;", "late dropped:", len(re.findall(r"late line dropped", B)),
              "| dropped game lines:", len(re.findall(r"dropped game line", B)), "| answers waited:", len(re.findall(r"waits for the next speak window", B)))
        for ln in B.splitlines():
            if "[DIRECTOR]" in ln and "speak window" not in ln: print("  ", ln[:160])
    print("\nGAME CHECK:", "all green" if not fails else "FAIL: " + " | ".join(fails)); sys.exit(1 if fails else 0)


if __name__ == "__main__": main()
