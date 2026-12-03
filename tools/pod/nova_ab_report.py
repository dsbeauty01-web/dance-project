#!/usr/bin/env python3
"""tools/pod/nova_ab_report.py <evidence dir> -- the INTRO A/B numbers from one pod's files (tools/pod/nova_ab.py output).
Runs on the operator's machine. Every number is read from the files; nothing is estimated.

Per child turn (a recorded line the stand-in child said in the intro):
  kid_end        = the page time his clip started + the clip's last sample over -35 dBFS (hear rig rule, answer_latency.py)
  first sound    = the first frame after kid_end where the probe's voice level (the sound really playing in the browser,
                   her live voice track) is over 0.01                                  -> "child stops -> her first sound"
  hum            = the page's own log line `react hum ...` (a listening sound is a short clip, not her live voice track)
  first lips     = the first frame from 0.5 s before that sound where the mouth-box motion is over the quiet level
                   (1.5 x the 95th percentile of the motion while she is silent, tools/pod/freeze4_measure.py's rule),
                   2 frames of 3                                                       -> "child stops -> first moving lips"
  lips - voice   = first lips minus first sound (+ = lips after the voice)
The mouth box is on her Ditto body in arm A (#novaWide) and on the SoulX face in arm B (#face: the same live stream the big
window shows). Late chunks / underruns / voice holes = the face server's own counters, after minus before each run.
"""
import json, os, re, sys, glob
import numpy as np

DIRS = sys.argv[1:]; D = DIRS[0]


def load(tag): return json.load(open(os.path.join(D, f"ab-{tag}-page.json")))


def onsets(t, v, on=0.01, off=0.008, quiet_ms=400):
    out, last_loud = [], -1e9
    for i in range(len(t)):
        if v[i] > on and t[i] - last_loud >= quiet_ms: out.append(t[i])
        if v[i] > off: last_loud = t[i]
    return out


def lips_after(t, m, thr, t_from):
    idx = np.where(t >= t_from)[0]
    for i in idx:
        w = m[i:i + 3]
        if len(w) and m[i] > thr and (w > thr).sum() >= 2: return t[i]
    return None


def xcorr(t, v, m, t0, t1, bin_ms=20, span=1000):
    sel = (t >= t0) & (t <= t1)
    if sel.sum() < 100: return None
    g = np.arange(t0, t1, bin_ms); a = np.interp(g, t[sel], v[sel]); b = np.interp(g, t[sel], m[sel])
    a = a - a.mean(); b = b - b.mean()
    if a.std() < 1e-9 or b.std() < 1e-9: return None
    best, lag = -9, 0
    for k in range(-span // bin_ms, span // bin_ms + 1):
        x = a[max(0, -k):len(a) - max(0, k)]; y = b[max(0, k):len(b) - max(0, -k)]
        c = float((x * y).mean() / (a.std() * b.std()))
        if c > best: best, lag = c, k * bin_ms
    return lag, round(best, 2)


def dcount(a, b, k): return (b.get(k) or 0) - (a.get(k) or 0) if isinstance(a, dict) and isinstance(b, dict) else None


def tlines(path, lo, hi):
    out = []
    try:
        with open(os.path.join(D, path), "rb") as f: f.seek(lo); blob = f.read(max(0, hi - lo)).decode("utf-8", "replace")
    except Exception: return out
    for l in blob.split("\n"):
        m = re.search(r"\[T\] (\d{13}) (\S+)(.*)", l)
        if m: out.append((int(m.group(1)), m.group(2), m.group(3).strip()))
    return sorted(out)


def run(tag):
    J = load(tag); M, L, P = J["meta"], J["log"], J["probe"]
    arm = M["arm"]; T0 = M["page_t0"]
    t = np.array(P["t"]); v = np.array(P["v"]); m = np.array(P["mw"] if arm == "A" else P["mf"])
    lt = lambda e: T0 + e["t"] * 1000
    shown = next((lt(e) for e in L if e["kind"] == "lead" and str(e["detail"]).startswith("reveal ")), t[0])
    game = next((lt(e) for e in L if e["kind"] == "stage" and e["detail"] == "game"), t[-1])
    intro = (t >= shown) & (t <= game)
    sil = intro & (v < 0.004)
    thr = float(np.percentile(m[sil], 95)) * 1.5 if sil.sum() > 50 else None
    hv = [lt(e) for e in L if e["kind"] == "her-voice" and e["detail"] == "start"]
    hums = [(lt(e), str(e["detail"])) for e in L if e["kind"] == "react" and str(e["detail"]).startswith("hum ")]
    res = {"tag": tag, "arm": arm, "scenario": M["scenario"], "reached_game": M["reached_game"], "probe_fps": round(intro.sum() / max(1e-3, (game - shown) / 1000), 1),
           "mouth_quiet_thr": round(thr, 3) if thr else None, "turns": [], "her_lines": []}
    for k in M["kids"]:
        end = k["t_start_ms"] + k["last_word_s"] * 1000
        nxt = next((x["t_start_ms"] for x in M["kids"] if x["t_start_ms"] > k["t_start_ms"]), game + 15000)
        kw = (t >= k["t_start_ms"]) & (t <= end)
        over = bool(kw.sum() and float((v[kw] > 0.01).mean()) > 0.10)      # her live voice was playing while he spoke: he talked into her line
        i = np.where((t > end) & (v > 0.01) & (t < nxt))[0]
        snd = float(t[i[0]]) if (len(i) and not over) else None
        lips = lips_after(t, m, thr, snd - 500) if (snd and thr) else None
        hum = next((h for h in hums if end - 500 < h[0] < (snd or nxt)), None)
        logv = next((x for x in hv if end < x < nxt), None)
        res["turns"].append({"wav": k["wav"], "step": k["step"], "over_her": over, "kid_end_to_first_sound_ms": round(snd - end) if snd else None,
                             "kid_end_to_page_her_voice_ms": round(logv - end) if logv else None,
                             "kid_end_to_first_lips_ms": round(lips - end) if lips else None, "lips_minus_voice_ms": round(lips - snd) if (lips and snd) else None,
                             "hum": hum[1] if hum else None, "kid_end_to_hum_ms": round(hum[0] - end) if hum else None})
    for o in onsets(t[intro], v[intro]):                              # every line of hers in the intro: lips vs voice at its start
        lp = lips_after(t, m, thr, o - 500) if thr else None
        if lp is not None and lp - o < 2000: res["her_lines"].append(round(lp - o))
    res["xcorr_lag_ms"] = xcorr(t, v, m, shown, game)
    a, b = M.get("face_before", {}), M.get("face_after", {})
    res["server"] = {k: dcount(a, b, k) for k in ("underruns", "wide_chunks_late", "pip_chunks_late", "voice_holes", "voice_holes_midline", "pub_late_frames", "speech_chunks", "lines")}
    bf = (b.get("arrive_to_publish_by_face") or {}); af = (a.get("arrive_to_publish_by_face") or {})
    key = "wide" if arm == "A" else "pip_intro"
    n_new = (bf.get(key, {}).get("n") or 0) - (af.get(key, {}).get("n") or 0)
    res["arrive_to_publish_ms"] = (bf.get(key, {}).get("all") or [])[-n_new:] if n_new > 0 else []
    res["server"]["pip_fast_cuts"] = dcount(a, b, "pip_fast_cuts")
    res["render_ms"] = {"p50": b.get("wide_render_ms_p50" if arm == "A" else "render_ms_p50"), "p95": b.get("wide_render_ms_p95" if arm == "A" else "render_ms_p95")}
    # the pod's own clock: voice detector -> first voiced frame on air -> the browser played her voice
    B = tlines("rtlk.log", M.get("rtlk0", 0), M.get("rtlk1", 0)); Fl = tlines("face.log", M.get("face0", 0), M.get("face1", 0))
    stops = [x[0] for x in B if x[1] == "kid.speech_stopped"]; pod = []
    for i, s0 in enumerate(stops):
        end = stops[i + 1] if i + 1 < len(stops) else s0 + 30000
        f1 = lambda name, src, pred=None: next((x[0] - s0 for x in src if s0 < x[0] < end and x[1] == name and (pred is None or pred(x[2]))), None)
        row = {"render_voiced": f1("face.render_voiced", Fl), "pub_voiced": f1("face.pub_voiced", Fl), "page_her_voice": f1("page.her-voice", B, lambda d: d.endswith("start"))}
        if row["pub_voiced"] is not None: pod.append(row)
    res["pod_clock_from_detector_ms"] = pod
    res["react"] = [(round(e["t"], 1), str(e["detail"])[:90]) for e in L if e["kind"] == "react" and str(e["detail"]).startswith(("hum", "no hum"))]
    return res


def med(xs):
    xs = sorted(x for x in xs if x is not None)
    return xs[len(xs) // 2] if xs else None


def main():
    global D
    R = []
    for D in DIRS:                                                     # one or more pods' evidence folders
        pod = os.path.basename(os.path.normpath(D)).replace("go-", "")[:6]
        for tg in sorted(os.path.basename(p)[3:-10] for p in glob.glob(os.path.join(D, "ab-*-page.json"))):
            try: r = run(tg)
            except Exception as e: r = {"tag": tg, "arm": tg[0], "error": repr(e)[:200]}
            r["tag"] = tg + "@" + pod; R.append(r)
    json.dump(R, open(os.path.join(DIRS[0], "ab_report.json"), "w"), indent=1)
    print("| run | child line | child stops -> her first sound | -> first moving lips | lips - voice | listening sound |\n|---|---|---|---|---|---|")
    for r in R:
        if "error" in r: print(f"| {r['tag']} | ERROR {r['error']} | | | | |"); continue
        for x in r["turns"]:
            if x["over_her"]: print(f"| {r['tag']} | {x['wav']} ({x['step']}) | not counted: he spoke inside a pause of hers, she was still talking | | | - |"); continue
            print(f"| {r['tag']} | {x['wav']} ({x['step']}) | {x['kid_end_to_first_sound_ms']} ms | {x['kid_end_to_first_lips_ms']} ms | {x['lips_minus_voice_ms']} ms | {(x['hum'] or '-') + (' at +%d ms' % x['kid_end_to_hum_ms'] if x['hum'] else '')} |")
    print()
    print("| arm | turns | first sound median (min-max) | first lips median | lips - voice per turn (median) | lips - voice, all her lines (median, n) | late chunks | underruns | voice holes (mid-line) | voice arrives -> on air p50 |\n|---|---|---|---|---|---|---|---|---|---|")
    for arm in ("A", "B", "C"):
        rr = [r for r in R if r.get("arm") == arm and "error" not in r]
        T = [x for r in rr for x in r["turns"] if not x["over_her"]]; s = [x["kid_end_to_first_sound_ms"] for x in T if x["kid_end_to_first_sound_ms"] is not None]
        hl = [y for r in rr for y in r["her_lines"]]; a2p = [y for r in rr for y in r["arrive_to_publish_ms"]]
        late = sum((r["server"].get("wide_chunks_late" if arm == "A" else "pip_chunks_late") or 0) for r in rr)
        print(f"| {arm} | {len(T)} | {med(s)} ms ({min(s) if s else None}-{max(s) if s else None}) | {med([x['kid_end_to_first_lips_ms'] for x in T])} ms | {med([x['lips_minus_voice_ms'] for x in T])} ms | {med(hl)} ms, n={len(hl)} | {late} | "
              f"{sum((r['server'].get('underruns') or 0) for r in rr)} | {sum((r['server'].get('voice_holes') or 0) for r in rr)} ({sum((r['server'].get('voice_holes_midline') or 0) for r in rr)}) | {med(a2p)} ms (n={len(a2p)}) |")
    print()
    print("| arm | replies on the pod clock | detector -> her voice reaches the face | -> first voiced picture on air | -> the browser plays her voice | face engine part (reaches face -> on air), median (min-max) |\n|---|---|---|---|---|---|")
    for arm in ("A", "B", "C"):
        pc = [y for r in R if r.get("arm") == arm and "error" not in r for y in r["pod_clock_from_detector_ms"] if y["render_voiced"] is not None]
        eng = [y["pub_voiced"] - y["render_voiced"] for y in pc]
        print(f"| {arm} | {len(pc)} | {med([y['render_voiced'] for y in pc])} ms | {med([y['pub_voiced'] for y in pc])} ms | {med([y['page_her_voice'] for y in pc])} ms | {med(eng)} ms ({min(eng) if eng else None}-{max(eng) if eng else None}) |")
    print()
    for r in R:
        if "error" in r: continue
        print(r["tag"], "| probe fps", r["probe_fps"], "| xcorr lag", r["xcorr_lag_ms"], "| server", r["server"], "| pod clock", r["pod_clock_from_detector_ms"])
        for x in r["react"]: print("    react", x)


if __name__ == "__main__": main()
