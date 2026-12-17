#!/usr/bin/env python3
"""tools/pod/nova_multi_report.py <evidence dir> -- the NOVA-MULTI numbers from one pod's files (tools/pod/nova_multi.py and
nova_multi_child.py output). Runs on the operator's machine. Every number is read from the files; nothing is estimated.

Per child session (m-<run>-s<seat>-page.json):
  child stops -> her first sound   the intro A/B's rule (tools/pod/nova_ab_report.py): the page time his clip started + the
                                   clip's last sample over -35 dBFS, to the first probe frame where the sound really playing
                                   in the browser (her live voice track) is over 0.01. A turn he spoke into her voice is dropped.
  late pieces / underruns / holes  the seat's face-server counters, after minus before the session
  draw time                        the face server's own ms per 0.96 s piece during the session (p50 / p95 / max)
  on its slot                      share of draws that started within 40 ms of the child's slot (the scheduler)
  pictures per second              published by the pod (counter / seconds) and shown by the browser (the video element's counter)
  lips vs voice                    best-fit shift between the browser's voice level and the SoulX mouth-box motion, intro only
                                   (+ = lips after the voice), with the fit's strength
  voice speed                      (merge 2026-12-03) each of her lines over 1 s: its length heard in the browser / its length as
                                   the seat's face server published it (m-pub-s<seat>-face_published_<tag>.mp4, needs ffmpeg);
                                   lines = voiced runs separated by 1.5 s of silence; given only when both sides have the same lines
Per run: GPU memory / GPU busy / CPU load from the pod's load.txt (one line every 2 s) between the run's start and end.
"""
import json, os, re, sys, glob
import numpy as np

D = sys.argv[1] if len(sys.argv) > 1 else "."


def med(xs):
    xs = sorted(x for x in xs if x is not None)
    return xs[len(xs) // 2] if xs else None


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else None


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


def vlines(tt, on, gap_ms=1500):
    idx = np.where(on)[0]; out = []
    if not len(idx): return out
    s = idx[0]
    for i in range(1, len(idx)):
        if tt[idx[i]] - tt[idx[i - 1]] > gap_ms: out.append((tt[s], tt[idx[i - 1]])); s = idx[i]
    out.append((tt[s], tt[idx[-1]])); return [(a, b) for a, b in out if b - a > 300]


def voice_speed(t, v, mp4):
    """her lines' length in the browser / as published; None when the published file is missing or the lines do not pair up"""
    import subprocess
    if not os.path.exists(mp4): return None
    a = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", mp4, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout
    x = np.frombuffer(a, np.int16).astype(np.float32) / 32768; n = len(x) // 640
    if not n or not len(t): return None
    lv = np.array([np.sqrt((x[i * 640:(i + 1) * 640] ** 2).mean()) for i in range(n)])
    B = [(b - a) / 1000 for a, b in vlines(t, v > 0.01)]; Pb = [(b - a) / 1000 for a, b in vlines(np.arange(n) * 40.0, lv > 0.01)]
    if len(B) != len(Pb): return {"lines_browser": len(B), "lines_published": len(Pb)}
    r = [b / p for b, p in zip(B, Pb) if p > 1.0]
    return {"n": len(r), "median": round(float(np.median(r)), 3), "min": round(float(min(r)), 3), "max": round(float(max(r)), 3)} if r else None


def tlines(path, lo, hi):
    out = []
    try:
        with open(os.path.join(D, path), "rb") as f: f.seek(lo); blob = f.read(max(0, hi - lo)).decode("utf-8", "replace")
    except Exception: return out
    for l in blob.split("\n"):
        m = re.search(r"\[T\] (\d{13}) (\S+)(.*)", l)
        if m: out.append((int(m.group(1)), m.group(2), m.group(3).strip()))
    return sorted(out)


def child(path):
    J = json.load(open(path)); M, L, P = J["meta"], J["log"], J["probe"] or {"t": [], "v": [], "mf": [], "ft": [], "fn": []}
    T0 = M.get("page_t0") or 0; t = np.array(P["t"], float); v = np.array(P["v"], float); m = np.array(P["mf"], float)
    lt = lambda e: T0 + e["t"] * 1000
    shown = next((lt(e) for e in L if e["kind"] == "lead" and str(e["detail"]).startswith("reveal ")), t[0] if len(t) else 0)
    game = next((lt(e) for e in L if e["kind"] == "stage" and e["detail"] == "game"), t[-1] if len(t) else 0)
    ended = next((lt(e) for e in L if e["kind"] == "ending"), t[-1] if len(t) else 0)
    r = {"tag": M["tag"], "seat": M["seat"], "goodbye": M.get("goodbye"), "stop": M.get("stop"), "reached_game": M.get("reached_game"), "banner": M.get("banner"),
         "run_s": M.get("run_s"), "intro_s": round((game - shown) / 1000, 1) if M.get("reached_game") else None, "turns": []}
    kids = M.get("kids") or []
    for k in kids:
        end = k["t_start_ms"] + k["last_word_s"] * 1000
        nxt = next((x["t_start_ms"] for x in kids if x["t_start_ms"] > k["t_start_ms"]), end + 15000)
        kw = (t >= k["t_start_ms"]) & (t <= end)
        over = bool(kw.sum() and float((v[kw] > 0.01).mean()) > 0.10)
        i = np.where((t > end) & (v > 0.01) & (t < nxt))[0]
        snd = float(t[i[0]]) if (len(i) and not over) else None
        r["turns"].append({"wav": k["wav"], "step": k["step"], "over_her": over, "first_sound_ms": round(snd - end) if snd else None})
    r["lips"] = xcorr(t, v, m, shown, game) if len(t) else None
    r["voice_speed"] = voice_speed(t, v, os.path.join(D, "m-pub-s%s-face_published_%s.mp4" % (M["seat"], "".join(c for c in M["tag"] if c.isalnum()))))
    ft, fn = np.array(P.get("ft") or [], float), np.array(P.get("fn") or [], float)
    def fps(a, b):
        s = (ft >= a) & (ft <= b)
        return round(float((fn[s][-1] - fn[s][0]) / ((ft[s][-1] - ft[s][0]) / 1000)), 1) if s.sum() > 4 and ft[s][-1] > ft[s][0] else None
    r["browser_fps_intro"], r["browser_fps_game"] = fps(shown, game), fps(game, ended)
    a, b = M.get("face_before") or {}, M.get("face_after") or {}
    d = lambda key: (b.get(key) or 0) - (a.get(key) or 0)
    npc = d("chunks"); sl = b.get("slot") or {}
    rm = (sl.get("render_ms_tail") or [])[-npc:] if npc > 0 else []; off = (sl.get("render_start_off_ms") or [])[-npc:] if npc > 0 else []
    secs = max(1e-3, (M.get("t_wall1") or 0) - (M.get("t_wall0") or 0))
    r["server"] = {"pieces": npc, "speech_pieces": d("speech_chunks"), "late": d("pip_chunks_late"), "underruns": d("underruns"), "holes_midline": d("voice_holes_midline"),
                   "fast_cuts": d("pip_fast_cuts"), "slot_holds": (sl.get("holds") or 0) - ((a.get("slot") or {}).get("holds") or 0),
                   "draw_p50": med(rm), "draw_p95": pct(rm, .95), "draw_max": max(rm) if rm else None, "draw_n": len(rm),
                   "on_slot_pct": round(100 * sum(1 for o in off if min(o, 960 - o) <= 40) / len(off)) if off else None,
                   "published_fps": round(d("frames_published") / secs, 1), "pub_late_frames": d("pub_late_frames")}
    # the pod's own clock: the brain's voice detector -> her voice reaches the face server -> first voiced picture on air
    B = tlines(M.get("rtlk", ""), M.get("rtlk0", 0), M.get("rtlk1", 0)); Fl = tlines(M.get("facelog", ""), M.get("face0", 0), M.get("face1", 0))
    stops = [x[0] for x in B if x[1] == "kid.speech_stopped"]; pod = []
    for i, s0 in enumerate(stops):
        e = stops[i + 1] if i + 1 < len(stops) else s0 + 30000
        f1 = lambda name: next((x[0] - s0 for x in Fl if s0 < x[0] < e and x[1] == name), None)
        row = {"render_voiced": f1("face.render_voiced"), "pub_voiced": f1("face.pub_voiced")}
        if row["pub_voiced"] is not None and row["render_voiced"] is not None: pod.append(row)
    r["pod_clock"] = {"n": len(pod), "to_face_ms": med([x["render_voiced"] for x in pod]), "to_air_ms": med([x["pub_voiced"] for x in pod]),
                      "engine_ms": med([x["pub_voiced"] - x["render_voiced"] for x in pod]), "engine_max_ms": max([x["pub_voiced"] - x["render_voiced"] for x in pod], default=None)}
    return r


def load_window(t0, t1):
    rows = []
    try:
        for l in open(os.path.join(D, "load.txt")):
            p = l.replace(",", " ").split()
            if len(p) >= 4 and t0 <= float(p[0]) <= t1: rows.append((float(p[1]), float(p[2]), float(p[3])))
    except Exception: pass
    if not rows: return None
    u, m_, c = zip(*rows)
    return {"gpu_busy_mean": round(sum(u) / len(u)), "gpu_busy_max": round(max(u)), "gpu_mem_max_mib": round(max(m_)), "cpu_load_mean": round(sum(c) / len(c), 1), "cpu_load_max": round(max(c), 1), "samples": len(rows)}


def main():
    R = json.load(open(os.path.join(D, "multi_runs.json"))); out = {"faces": R.get("faces"), "runs": [], "engine": R.get("engine"), "banners": R.get("banners")}
    print("## faces loaded (one after another)\n\n| seat | ready | seconds to load | GPU memory after (MiB, busy %) |\n|---|---|---|---|")
    for f in R.get("faces", []): print(f"| {f['seat']} | {f['ok']} | {f['load_s']} | {(f.get('gpu_after') or {}).get('mem_mib_util_pct')} |")
    for run in R.get("runs", []):
        if "children" not in run: print(f"\n## run {run.get('name')}: NOT RUN ({run.get('error')})"); continue
        kids = []
        for c in run["children"]:
            p = os.path.join(D, f"m-{run['name']}-s{c['seat']}-page.json")
            try: kids.append(child(p))
            except Exception as e: kids.append({"tag": f"{run['name']}-s{c['seat']}", "seat": c["seat"], "error": repr(e)[:200]})
        lw = load_window(run["t0"], run["t1"]); out["runs"].append({"name": run["name"], "n": run["n"], "stagger_s": run.get("stagger_s"), "load": lw, "children": kids})
        print(f"\n## run {run['name']}: {run['n']} child(ren) at once (Play taps {run.get('stagger_s')} s apart)\n")
        print(f"GPU/CPU during the run: {lw}\n")
        print("| seat | reached the goodbye | clean turns | child stops -> her first sound, median (min-max) | late pieces | underruns | holes mid-sentence | draw ms p50 / p95 / max | draws on the slot | pictures/s published | pictures/s in the browser (intro / game) | lips vs voice (shift, fit) | voice speed | intro s |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for k in kids:
            if "error" in k: print(f"| {k['seat']} | ERROR {k['error']} |"); continue
            T = [x["first_sound_ms"] for x in k["turns"] if not x["over_her"] and x["first_sound_ms"] is not None and x["step"] != "GAME"]; s = k["server"]
            print(f"| {k['seat']} | {k['goodbye']} ({k['stop']}) | {len(T)} of {sum(1 for x in k['turns'] if x['step'] != 'GAME')} | {med(T)} ms ({min(T) if T else None}-{max(T) if T else None}) | {s['late']} of {s['pieces']} | {s['underruns']} | {s['holes_midline']} | "
                  f"{s['draw_p50']} / {s['draw_p95']} / {s['draw_max']} | {s['on_slot_pct']} % | {s['published_fps']} | {k['browser_fps_intro']} / {k['browser_fps_game']} | {k['lips']} | {k.get('voice_speed')} | {k['intro_s']} |")
        allT = [x["first_sound_ms"] for k in kids if "error" not in k for x in k["turns"] if not x["over_her"] and x["first_sound_ms"] is not None and x["step"] != "GAME"]
        print(f"\nall children of this run: {len(allT)} clean turns, child stops -> her first sound median {med(allT)} ms (min {min(allT) if allT else None}, max {max(allT) if allT else None})")
        for k in kids:
            if "error" in k: continue
            print(f"  seat {k['seat']} turns: " + "; ".join(f"{x['wav']}({x['step']})={'spoke into her voice' if x['over_her'] else x['first_sound_ms']}" for x in k["turns"]) + f" | pod clock {k['pod_clock']} | fast cuts {k['server']['fast_cuts']} slot holds {k['server']['slot_holds']}")
    for e in R.get("engine") or []:
        lw = load_window(e["t0"], e["t1"])
        print(f"\n## engine-only run {e['name']}: {e['n']} face(s), talk={e.get('talk', 'all')} ({e.get('line_s')} s of voice, {e.get('gap_s', 1.6)} s quiet), {e['secs']} s (no child, no OpenAI voice)\n\nGPU/CPU during the run: {lw}\n")
        print("| seat | lines fed | pieces (speech) | late pieces | underruns (after speech) | holes mid-sentence | draw ms p50 / p95 / max | draws on the slot | pictures/s published (sent late) | idle pictures dropped / held for the slot | voice reaches the face -> on air, first piece of each line (ms) |\n|---|---|---|---|---|---|---|---|---|---|---|")
        for c in e["seats"]:
            rm, off = c["render_ms"], c["render_start_off_ms"]
            a2p = c.get("arrive_to_publish_ms") or []; firsts = [x for i, x in enumerate(a2p) if i == 0 or x < a2p[i - 1]]   # a new line = the delay drops back
            ua = sum(1 for u in c.get("underrun_log") or [] if len(u) > 2 and u[2] == "after-speech")
            print(f"| {c['seat']} | {c['lines_fed']} | {c['pieces']} ({c['speech_pieces']}) | {c['late_pieces']} | {c['underruns']} ({ua if c.get('underrun_log') is not None else '?'}) | {c['voice_holes_midline']} | {med(rm)} / {pct(rm, .95)} / {max(rm) if rm else None} | "
                  f"{round(100 * sum(1 for o in off if min(o, 960 - o) <= 40) / len(off)) if off else None} % | {c['pictures_per_s']} ({c.get('pub_late_frames')}) | {c.get('slot_cut_frames')} / {c.get('slot_hold_frames')} | {sorted(firsts)} |")
    print("\n## router (what the page showed)\n")
    for b in R.get("banners") or []: print(f"- {b.get('tag')}: asked s={b.get('asked')} via seat {b.get('via_seat')} -> banner {b.get('banner')}, address ...{str(b.get('url'))[-45:]}, words: {str(b.get('text'))[:160]!r}")
    json.dump(out, open(os.path.join(D, "multi_report.json"), "w"), indent=1)


if __name__ == "__main__": main()
