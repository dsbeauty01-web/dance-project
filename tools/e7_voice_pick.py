#!/usr/bin/env python3
"""tools/e7_voice_pick.py - 2026-12-13 Energy v7 fix 4 (Refael picks her voice BY EAR). Three short samples of the SAME line, the same
excited instruction (the LEAD_CORE "Voice:" line of pod/rt_lk.py + "bursting with joy"), three OpenAI voices that also exist in the
realtime API (so the pick can be her LIVE voice, session voice = NOVA_VOICE on the pod):
  A = shimmer (her voice today), B = coral, C = marin.
Made with gpt-4o-mini-tts (/v1/audio/speech); the live realtime voice of the same name sounds close, not identical (QUESTION: confirm the
pick on the pod). Cost: 3 short lines = cents. Outputs /home/claude/work/voice-pick/{A,B,C}.mp3 + picks.txt (which letter is which voice).
    set -a; . /root/.maya/host.env; set +a; python3 tools/e7_voice_pick.py      (keys are never printed)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import energy2_voice as V                                                     # post / key / finish (trim + -3 dB peak)

OUT = os.environ.get("VOICE_PICK_OUT", "/home/claude/work/voice-pick")
LINE = "Hiii! I'm Nova! What's your name? Ooh, I love that name!"
STYLE = ("Voice: a bright, bubbly, EXCITED young girl of about eleven - a big happy smile in every word, upbeat and full of energy, "
         "sparkly and playful, quick and lively, never flat, never sleepy, never sad; still warm and sweet, never sharp, never harsh, "
         "natural American English. This line bursts with joy: a stretched happy 'Hiii!', a delighted 'Ooh!'.")   # = LEAD_CORE Voice line + the burst
PICKS = {"A": "shimmer", "B": "coral", "C": "marin"}


def main():
    os.makedirs(OUT, exist_ok=True)
    for letter, voice in PICKS.items():
        raw, mp3 = os.path.join(OUT, letter + ".raw.mp3"), os.path.join(OUT, letter + ".mp3")
        b = V.post("https://api.openai.com/v1/audio/speech", {"Authorization": "Bearer " + V.key("OPENAI_API_KEY")},
                   {"model": "gpt-4o-mini-tts", "voice": voice, "input": LINE, "instructions": STYLE, "response_format": "mp3"})
        open(raw, "wb").write(b); V.finish(raw, mp3); os.remove(raw)
        print(letter, voice, os.path.getsize(mp3), "bytes", flush=True)
    with open(os.path.join(OUT, "picks.txt"), "w") as f:
        f.write("Same line, same excited instruction (gpt-4o-mini-tts):\n  \"%s\"\n" % LINE)
        for letter, voice in PICKS.items(): f.write("%s.mp3 = OpenAI %s%s\n" % (letter, voice, " (her voice today)" if voice == "shimmer" else ""))


if __name__ == "__main__":
    main()
