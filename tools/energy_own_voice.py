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
# key -> line. Refael's script (2026-12-06): "This is our song! We swing... swing your hands... and go low, right?" - excited,
# short, 2 moves, each with the child's turn. Never negative (n_next claims nothing the camera did not see - truth gate).
LINES = {
    "i_hello": "Hiii! Ooh, this is OUR song! I'll show you two moves!",
    "i_swing": "First, we swing! Swing your hands, like this!",
    "t_swing": "Your turn! Swing, swing, swing!",
    "g_swing": "Yes! You got it!",
    "i_low":   "Now... we go low! Like this!",
    "t_low":   "Your turn! Go low, low, low!",
    "g_low":   "Whoa, so low! Yes!",
    "n_next":  "Woo! Okay, next one!",
    "i_ready": "Okay... are you ready to dance?",
    "k_start": "I think you're ready! Let's dance!",
}


def norm(s): return ["okay" if w == "ok" else w for w in re.findall(r"[a-z']+", s.lower().replace("hiii", "hi"))]


def main():
    os.makedirs(OUT, exist_ok=True); meta = {"voice": "oai_shimmer", "style": V.OAI_STYLE, "lines": {}}
    keys = sys.argv[1:] or list(LINES)
    old = json.load(open(os.path.join(OUT, "lines.json"))) if os.path.exists(os.path.join(OUT, "lines.json")) else {"lines": {}}
    meta["lines"] = old.get("lines", {})
    for k in keys:
        text = LINES[k]; raw = os.path.join(OUT, k + ".raw.mp3"); mp3 = os.path.join(OUT, k + ".mp3")
        for attempt in (1, 2):
            V.tts("oai_shimmer", text, text, raw); V.finish(raw, mp3)
            heard = V.transcribe(mp3); ok = norm(heard) == norm(text)
            if ok: break
        os.remove(raw)
        # the lips bake input: 16 kHz mono, 0.4 s of silence before and 0.6 s after (closed mouth in and out) [CLI-FILL]
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", mp3, "-af", "adelay=400,apad=pad_dur=0.6", "-ar", "16000", "-ac", "1",
                        os.path.join(OUT, k + ".wav")], check=True)
        meta["lines"][k] = {"text": text, "heard": heard, "words_ok": ok, "attempts": attempt, **V.measure(mp3, text)}
        print(k, "ok" if ok else "WORDS DIFFER", meta["lines"][k]["dur_s"], "s |", heard, flush=True)
    json.dump(meta, open(os.path.join(OUT, "lines.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
