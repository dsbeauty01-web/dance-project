#!/usr/bin/env python3
"""tools/energy6_voice.py - Nova Energy Dance v6 "on Ditto" (beta/energy6.html, plan /home/claude/work/nova-ditto-plan.html).

ONE voice everywhere (plan error 4): her live brain speaks OpenAI shimmer; every FIXED line is the same shimmer (gpt-4o-mini-tts,
the excited FAST_STYLE of tools/energy_own_voice.py, best of 3 takes word-checked) and is played THROUGH her Ditto lips by the
brain (pod/rt_lk.py "lead-baked", reads /workspace/audio/energy6/<key>.pcm). Same recipe as tools/energy4_voice.py.
  e6_go     "Yesss! Let's go!"         plan screen 7 (yes / READY button, at once)
  e6_lower  "Lower, lower!"            plan screen 6 (8 s, no head under the bar yet)  - copied from audio/energy4 (same voice)
  e6_woo    "Woo! Let's dance!"        plan screen 6 (16 s, the pass)                   - copied from audio/energy4 (same voice)
  t6_*      lip-test lines (STEP 1 of the plan): the real intro lines, played through the live face server on the pod
Outputs: <key>.mp3 (offline page), <key>.pcm (24 kHz s16le, the brain's format), <key>.wav (48 kHz mono, the pod lip test).
    set -a; . /root/.maya/host.env; set +a; python3 tools/energy6_voice.py      (keys are never printed)"""
import json, os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import energy_own_voice as O
V = O.V

OUT = os.path.join(V.ROOT, "audio", "energy6")
LINES = {"e6_go": "Yesss! Let's go!",
         "t6_hello": "Hiii! I'm Nova! What's your name?",
         "t6_explain": "When the music plays, we dance and fill the ENERGY bar!",
         "t6_bar": "See the gold bar? Get your head under it!"}
# smart hums (skill nova-smart-reactions: in HER voice, closed-mouth sounds, played in the air at once while her lips stay closed)
HUMS = {"h6_mmhm": "Mm-hmm!", "h6_mmm": "Mmmm!", "h6_hmm": "Hmm!"}
COPY = {"e6_lower": "audio/energy4/e4_lower.mp3", "e6_woo": "audio/energy4/e4_woo.mp3"}
COPY_TEXT = {"e6_lower": "Lower, lower!", "e6_woo": "Woo! Let's dance!"}
PAD = 0.10                                     # as energy4_voice.py: closed mouth in/out of a played line


def pcm(mp3, out):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", mp3, "-af", f"adelay={int(PAD * 1000)},apad=pad_dur={PAD}",
                    "-ar", "24000", "-ac", "1", "-f", "s16le", out], check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", out,
                    "-ar", "48000", "-ac", "1", out[:-4] + ".wav"], check=True)


def hums():
    V.OAI_STYLE = O.FAST_STYLE + " This is only a short, warm, closed-mouth listening hum - lips together."
    meta = json.load(open(os.path.join(OUT, "lines.json")))
    for k, text in HUMS.items():
        raw, mp3 = os.path.join(OUT, k + ".raw.mp3"), os.path.join(OUT, k + ".mp3")
        V.tts("oai_shimmer", text, text, raw); V.finish(raw, mp3); os.remove(raw)
        meta["lines"][k] = {"text": text, "hum": True, **V.measure(mp3, text)}; print(k, meta["lines"][k]["dur_s"], flush=True)
    json.dump(meta, open(os.path.join(OUT, "lines.json"), "w"), indent=1)


def main():
    if sys.argv[1:] == ["hums"]: return hums()
    os.makedirs(OUT, exist_ok=True)
    meta = {"voice": "oai_shimmer", "style": O.FAST_STYLE, "pad_s": PAD, "lines": {}}
    V.OAI_STYLE = O.FAST_STYLE
    for k, text in LINES.items():
        raw, mp3, best = os.path.join(OUT, k + ".raw.mp3"), os.path.join(OUT, k + ".mp3"), None
        for a in range(1, O.TAKES_V2 + 1):
            tk = os.path.join(OUT, f"{k}.take{a}.mp3")
            V.tts("oai_shimmer", text, text, raw); V.finish(raw, tk); O.tighten(tk)
            h = V.transcribe(tk); good = O.norm(h) == O.norm(text); r = V.measure(tk, text)["syl_per_s"]
            print(" ", k, "take", a, r, "syl/s", "ok" if good else "words differ: " + h, flush=True)
            if good and (best is None or r > best[0]): best = (r, tk, h, a)
            if good and a >= 2: break
        if best is None: best = (0, tk, h, a)
        os.replace(best[1], mp3)
        for a in range(1, O.TAKES_V2 + 1):
            f = os.path.join(OUT, f"{k}.take{a}.mp3")
            if os.path.exists(f): os.remove(f)
        if os.path.exists(raw): os.remove(raw)
        pcm(mp3, os.path.join(OUT, k + ".pcm"))
        meta["lines"][k] = {"text": text, "heard": best[2], "words_ok": O.norm(best[2]) == O.norm(text), "take": best[3], **V.measure(mp3, text)}
        print(k, meta["lines"][k]["words_ok"], meta["lines"][k]["dur_s"], "s |", best[2], flush=True)
    for k, src in COPY.items():
        shutil.copy(os.path.join(V.ROOT, src), os.path.join(OUT, k + ".mp3")); pcm(os.path.join(OUT, k + ".mp3"), os.path.join(OUT, k + ".pcm"))
        meta["lines"][k] = {"text": COPY_TEXT[k], "copied_from": src}
    json.dump(meta, open(os.path.join(OUT, "lines.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
