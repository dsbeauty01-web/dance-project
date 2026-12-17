#!/usr/bin/env python3
"""2026-11-30: for every clip the rig child said, the time from his LAST WORD (the clip's last sample over -35 dBFS) to HER FIRST
SOUND after it (the page's own 'her-voice start', i.e. her voice audible in the browser). Sounds that are not words
(noise_short, hum, breath, garble*) are listed but are not 'his last word'.
usage: answer_latency.py <page.json> <kid_dir>"""
import array, json, sys, wave, os
L = json.load(open(sys.argv[1]))["log"]; KID = sys.argv[2]
def last_word(w):
    f = wave.open(os.path.join(KID, w + ".wav")); a = array.array("h", f.readframes(f.getnframes())); sr = f.getframerate()
    idx = [i for i, v in enumerate(a) if abs(v) > 580]
    return (idx[-1] / sr) if idx else 0.0
NOISE = ("noise_short", "hum", "breath", "garble1")
starts = [e["t"] for e in L if e["kind"] == "her-voice" and e["detail"] == "start"]
kids = [e for e in L if e["kind"] == "rig-kid" and not str(e["detail"]).startswith("(")]
for i, e in enumerate(kids):
    w = str(e["detail"]).split(" ")[0]; end = e["t"] + last_word(w)
    if w in NOISE: print("  %6.2f  %-20s (a sound, not a word)" % (e["t"], w)); continue
    nxt = kids[i + 1]["t"] if i + 1 < len(kids) and kids[i + 1]["detail"].split(" ")[0] not in NOISE else 1e9
    her = next((t for t in starts if t > end), None)
    print("  %6.2f  %-20s last word at %6.2f -> her first sound %s" % (e["t"], w, end,
          ("%6.2f = %.2f s" % (her, her - end)) + (" (after his next clip)" if her > nxt else "") if her is not None else "NONE"))
