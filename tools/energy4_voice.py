#!/usr/bin/env python3
"""tools/energy4_voice.py - Nova Energy Dance v4 (beta/energy4.html): the few FIXED lines that are played through her live Ditto
lips (pod/rt_lk.py "lead-baked"): the level-drop ladder ("Lower, lower!" at 8 s, "Woo! Let's dance!" at 16 s) and the fast yes
("Yesss! Let's dance!" = Energy OWN's f_yes, copied, not re-made). Plan: /home/claude/work/NOVA-ENERGY-DANCE-v4-PLAN.md
("Fixed lines: OpenAI TTS shimmer, played through Ditto so her lips move").

Same voice and recipe as Energy OWN v2 (tools/energy_own_voice.py: gpt-4o-mini-tts shimmer, the excited FAST_STYLE, best of 3
takes word-checked, inner pauses cut, <= x1.2 pitch-kept speed-up below 3 syl/s). Outputs in audio/energy4/:
  <key>.mp3  the page's offline copy (?live=0 plays it "in the air")
  <key>.pcm  24 kHz mono s16le = the brain's own voice format (rt_lk.py engine_q -> Ditto), 0.10 s closed-mouth silence in/out
  lines.json text / heard / measures

    set -a; . /root/.maya/host.env; set +a; python3 tools/energy4_voice.py
Keys are never printed."""
import json, os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import energy_own_voice as O                                                  # the v2 recipe (tts / finish / tighten / measure)
V = O.V

OUT = os.path.join(V.ROOT, "audio", "energy4")
LINES = {"e4_lower": "Lower, lower!",          # plan screen 4: 8 s with no drop seen (said ONCE)
         "e4_woo": "Woo! Let's dance!"}        # plan screen 4: 16 s - the pass, claims nothing (truth gate)
COPY = {"e4_yes": "f_yes"}                     # plan screen 5: the fast yes = Energy OWN's baked "Yesss! Let's dance!"
PAD = 0.10                                     # [CLI-FILL] closed mouth in/out of a played line (Ditto: DITTO_PASTE_GATE closes it in silence)


def pcm(mp3, out):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", mp3, "-af", f"adelay={int(PAD * 1000)},apad=pad_dur={PAD}",
                    "-ar", "24000", "-ac", "1", "-f", "s16le", out], check=True)


def main():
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
        if best is None: best = (0, tk, h, a)
        os.replace(best[1], mp3)
        for a in range(1, O.TAKES_V2 + 1):
            f = os.path.join(OUT, f"{k}.take{a}.mp3")
            if os.path.exists(f): os.remove(f)
        if os.path.exists(raw): os.remove(raw)
        tempo, heard = 1.0, best[2]
        r = V.measure(mp3, text)["syl_per_s"]
        if r < O.SYL_TARGET:
            tempo = round(min(O.TEMPO_MAX, O.SYL_TARGET / max(r, 0.1)), 3); tmp = mp3 + ".t.mp3"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", mp3, "-af", f"atempo={tempo}", "-ar", "44100", "-ac", "1", "-b:a", "128k", tmp], check=True)
            os.replace(tmp, mp3); heard = V.transcribe(mp3)
        pcm(mp3, os.path.join(OUT, k + ".pcm"))
        meta["lines"][k] = {"text": text, "heard": heard, "words_ok": O.norm(heard) == O.norm(text), "take": best[3], "tempo": tempo, **V.measure(mp3, text)}
        print(k, meta["lines"][k]["words_ok"], meta["lines"][k]["dur_s"], "s |", heard, flush=True)
    own = json.load(open(os.path.join(V.ROOT, "audio", "energy-own", "lines.json")))["lines"]
    for k, src in COPY.items():
        shutil.copy(os.path.join(V.ROOT, "audio", "energy-own", src + ".mp3"), os.path.join(OUT, k + ".mp3"))
        pcm(os.path.join(OUT, k + ".mp3"), os.path.join(OUT, k + ".pcm"))
        meta["lines"][k] = {**own[src], "copied_from": "audio/energy-own/" + src + ".mp3"}
        print(k, "copied from", src, flush=True)
    json.dump(meta, open(os.path.join(OUT, "lines.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
