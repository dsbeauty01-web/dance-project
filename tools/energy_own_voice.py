#!/usr/bin/env python3
"""tools/energy_own_voice.py - Nova's BAKED close-up lines for Energy Dance "own" (Refael's version, 2026-12-06,
docs/NOVA-ENERGY-OWN-2026-12-06.md). Same voice and recipe as Energy Dance 2's default (audio/energy2/voice.json = oai_shimmer:
OpenAI gpt-4o-mini-tts, voice shimmer, the excited OAI_STYLE of tools/energy2_voice.py) - the live brain speaks shimmer too
(pod/rt_lk.py LEAD_VOICE), so the baked and the live Nova are one voice.

    set -a; . /root/.maya/host.env; set +a
    python3 tools/energy_own_voice.py            # every line -> audio/energy-own/<key>.mp3 + <key>.wav (16 kHz, for the lips bake)

Each clip: trimmed, peak -3 dB, transcribed back and word-checked (tools/energy2_voice.py, unchanged). The lips are baked on
the pod from the .wav files (tools/pod/own_bake.py, SoulX-FlashHead on her close-up still). Keys never printed."""
import json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import energy2_voice as V                                                     # tts / finish / measure / transcribe

OUT = os.path.join(V.ROOT, "audio", "energy-own")
# key -> line. v1 (2026-12-06, keys i_/t_/g_/n_/k_): Refael's first script, 2 moves - kept on disk (bakes are treasure).
# v2 = the review of 2026-12-06 (keys f_*): ONE move in the intro (SWING; GO LOW comes as a card in the dance), shorter, faster
# (target >= 3 syllables/s, measured below as lines.json always did: syllables / clip seconds), a baked fast "yes" answer.
# Never negative; f_go claims nothing the camera did not see (truth gate).
LINES = {
    "f_hello": "Hiii! This is OUR song! Copy me!",          # Refael OK 2026-12-06
    "f_swing": "Swing your hands, like this!",
    "f_turn":  "Your turn! Swing, swing!",
    "f_got":   "Yes! You got it!",
    "f_go":    "Woo! Okay!",
    "f_ready": "Are you ready to dance?",
    "f_start": "You're ready! Let's dance!",
    "f_yes":   "Yesss! Let's dance!",                     # review fix 2: played within 0.5 s of a clear yes
    # v3 (plan approved by Refael 2026-12-07, "intro about the GAME", ~20 s Play -> dancing): hello, the meter, ONE move (GO LOW)
    # with the child's turn, then the live "Are you ready?" (f_ready / f_yes kept). SWING = a card in the dance.
    "h_hello": "Hi! I'm Nova! Today we DANCE together!",
    "h_meter": "When the music plays, you move, and this bar fills up... all the way to FIRE!",
    "h_low":   "Can you go LOW? Like this!",
    "h_turn":  "Your turn! Go low!",
    "h_got":   "Yes! So low!",
    "h_start": "I think you're ready!",
}
V1 = {"i_hello", "i_swing", "t_swing", "g_swing", "i_low", "t_low", "g_low", "n_next", "i_ready", "k_start"}
# v2 voice style: the same excited shimmer girl, told to run the words together (v1 measured 1.5-2.5 syllables/s: pauses between
# the sentences). [CLI-FILL]
FAST_STYLE = V.OAI_STYLE + (" Talk FAST and breathless with excitement: no pauses between the sentences, the words tumble out "
                            "quickly, like an excited kid who can't wait.")
PAD_IN, PAD_OUT = 0.15, 0.15      # bake input silence (review: ~0.15 s; v1 had 0.4 / 0.6 s and her mouth hung open in the pads)
GAP_MAX = 0.12                    # inner pauses longer than this are cut to it (speed) [CLI-FILL; -35 dB: her breaths sit at -40..-35]
TAKES_V2, SYL_TARGET, TEMPO_MAX = 3, 3.0, 1.2   # v2: best of 3 takes (fastest with the words right); if still < 3 syl/s a pitch-
                                                # kept speed-up (ffmpeg atempo) of at most x1.2 [CLI-FILL: above it the voice warbles]


def norm(s): return ["okay" if w == "ok" else "yes" if re.fullmatch(r"yes+", w) else w for w in re.findall(r"[a-z']+", s.lower().replace("hiii", "hi"))]


def tighten(mp3):
    """cut every inner pause to GAP_MAX (the start/end trim is energy2_voice.finish's)."""
    tmp = mp3 + ".g.mp3"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", mp3, "-af",
                    f"silenceremove=stop_periods=-1:stop_threshold=-35dB:stop_duration={GAP_MAX}:stop_silence={GAP_MAX}",
                    "-ar", "44100", "-ac", "1", "-b:a", "128k", tmp], check=True)
    os.replace(tmp, mp3)


def main():
    os.makedirs(OUT, exist_ok=True); meta = {"voice": "oai_shimmer", "style": V.OAI_STYLE, "style_v2": FAST_STYLE, "lines": {}}
    keys = sys.argv[1:] or list(LINES)
    base_style = V.OAI_STYLE
    old = json.load(open(os.path.join(OUT, "lines.json"))) if os.path.exists(os.path.join(OUT, "lines.json")) else {"lines": {}}
    meta["lines"] = old.get("lines", {})
    for k in keys:
        text = LINES[k]; raw = os.path.join(OUT, k + ".raw.mp3"); mp3 = os.path.join(OUT, k + ".mp3")
        V.OAI_STYLE = base_style if k in V1 else FAST_STYLE
        tempo = 1.0
        if k in V1:
            for attempt in (1, 2):
                V.tts("oai_shimmer", text, text, raw); V.finish(raw, mp3)
                heard = V.transcribe(mp3); ok = norm(heard) == norm(text)
                if ok: break
        else:
            best = None
            for attempt in range(1, TAKES_V2 + 1):
                tk = os.path.join(OUT, f"{k}.take{attempt}.mp3")
                V.tts("oai_shimmer", text, text, raw); V.finish(raw, tk); tighten(tk)
                h = V.transcribe(tk); good = norm(h) == norm(text); r = V.measure(tk, text)["syl_per_s"]
                print("  take", attempt, r, "syl/s", "ok" if good else "words differ", flush=True)
                if good and (best is None or r > best[0]): best = (r, tk, h, attempt)
            if best is None: best = (0, tk, h, attempt)
            os.replace(best[1], mp3); heard, ok, attempt = best[2], norm(best[2]) == norm(text), best[3]
            for a in range(1, TAKES_V2 + 1):
                f = os.path.join(OUT, f"{k}.take{a}.mp3")
                if os.path.exists(f): os.remove(f)
            r = V.measure(mp3, text)["syl_per_s"]
            if r < SYL_TARGET:
                tempo = round(min(TEMPO_MAX, SYL_TARGET / max(r, 0.1)), 3); tmp = mp3 + ".t.mp3"
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", mp3, "-af", f"atempo={tempo}", "-ar", "44100", "-ac", "1", "-b:a", "128k", tmp], check=True)
                os.replace(tmp, mp3); heard = V.transcribe(mp3); ok = norm(heard) == norm(text)
        if os.path.exists(raw): os.remove(raw)
        # the lips bake input: 16 kHz mono with closed-mouth silence in and out (v2: PAD_IN / PAD_OUT; v1 was 0.4 / 0.6 s)
        pi, po = (0.4, 0.6) if k in V1 else (PAD_IN, PAD_OUT)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", mp3, "-af", f"adelay={int(pi * 1000)},apad=pad_dur={po}", "-ar", "16000", "-ac", "1",
                        os.path.join(OUT, k + ".wav")], check=True)
        meta["lines"][k] = {"text": text, "heard": heard, "words_ok": ok, "attempts": attempt, "tempo": tempo, "pad_in_s": pi, "pad_out_s": po, **V.measure(mp3, text)}
        print(k, "ok" if ok else "WORDS DIFFER", meta["lines"][k]["dur_s"], "s |", heard, flush=True)
    json.dump(meta, open(os.path.join(OUT, "lines.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
