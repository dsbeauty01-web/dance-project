#!/usr/bin/env python3
"""tools/e7_coral_voice.py - 2026-12-13 Energy v7 voice pick (Refael by ear: /home/claude/work/voice-pick/B.mp3 = OpenAI coral).
Her live energy7 voice is coral (pod/rt_lk.py lead_voice); every FIXED sound beta/energy7.html plays is re-made here in the SAME voice
and the SAME excited style as B.mp3 (tools/e7_voice_pick.py: gpt-4o-mini-tts, voice coral, its STYLE "Voice:" line).

What energy7 plays that is fixed (2026-12-13, grep of the page + its modules): only her instant listening sounds - shared/smart-react.js
REACT.clips (ooh, mmhm, uhhuh, mmm). No line goes through her lips baked (the page never calls leadBaked; "no baked lines at all",
docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md); the body check, "Lower, lower!", the dance moments are all her live voice.
Same keys and file names as audio/react/s_*.mp3 (shimmer, kept for Freeze v4 and the other games), in audio/energy7_coral/.
Each clip: silence trimmed (-45 dB) and peak -6.8 dB, exactly like the s_* clips it replaces; mp3 44.1 kHz mono.

    set -a; . /root/.maya/host.env; set +a; python3 tools/e7_coral_voice.py [key ...]      (keys are never printed)"""
import os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import energy2_voice as V                                                     # post / key
import e7_voice_pick as P                                                     # B.mp3's voice + style

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "audio", "energy7_coral")
VOICE = os.environ.get("E7_VOICE") or P.PICKS["B"]   # 2026-12-14: E7_VOICE=marin re-makes the same sounds in another voice (-> audio/energy7_<voice>/)
_PICK = P.PICKS["B"]
_fix_out = lambda o: o if VOICE == _PICK else o.replace("energy7_coral", "energy7_" + VOICE)                                                          # "coral" - the founder's pick
BASE_STYLE = P.STYLE.split(" This line bursts")[0]                            # B.mp3's "Voice:" line (its own line's burst note dropped)
SOUNDS = {"s_ooh": ("Ooh!", "a quick, delighted, curious 'Ooh!' - she loves what she just heard; short, about half a second"),
          "s_mmhm": ("Mm-hm!", "a happy, closed-mouth 'Mm-hm!' - yes, I'm listening"),
          "s_uhhuh": ("Uh-huh!", "a quick, bright 'Uh-huh!' - go on, I'm listening"),
          "s_mmm": ("Mmm!", "a warm, smiling, closed-mouth 'Mmm!' - interested; short, about half a second"),
          # ENERGY v8 (law 13: >= 8 variants of every canned sound, never the same file twice running) - 8 more, each a different colour
          "s_ooh2": ("Oooh!", "a longer, amazed 'Oooh!' - she is impressed; under one second"),
          "s_ooh3": ("Wow!", "a quick, surprised, delighted 'Wow!' - one short word, about half a second"),
          "s_mmhm2": ("Mm-hmm!", "a soft, nodding 'Mm-hmm!' - warm, encouraging, keep going"),
          "s_mmhm3": ("Mhm!", "a tiny bright 'Mhm!' - quick, friendly, very short"),
          "s_uhhuh2": ("Ah!", "a bright, interested 'Ah!' - she is listening closely; one short sound, about half a second"),
          "s_uhhuh3": ("Yeah?", "a curious rising 'Yeah?' - tell me more; short"),
          "s_mmm2": ("Hmm!", "a playful, interested 'Hmm!' with a smile - intrigued; short"),
          "s_mmm3": ("Oh!", "a light, happy 'Oh!' - she just understood something fun; very short")}
TMP = "/tmp/e7_coral_voice"


def finish(raw, mp3, peak_db=-6.8):
    trim = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,areverse,"
            "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse")
    tmp = raw + ".t.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", raw, "-af", trim, "-ar", "44100", "-ac", "1", tmp], check=True)
    peak = float(re.search(r"max_volume: (-?[\d.]+) dB", subprocess.run(["ffmpeg", "-i", tmp, "-af", "volumedetect", "-f", "null", "-"],
                                                                          capture_output=True, text=True).stderr).group(1))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp, "-af", f"volume={peak_db - peak:.2f}dB", "-ar", "44100", "-ac", "1",
                    "-b:a", "96k", mp3], check=True)
    os.remove(tmp)
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp3],
                                capture_output=True, text=True).stdout)


def main(keys):
    global OUT; OUT = _fix_out(OUT); os.makedirs(OUT, exist_ok=True); os.makedirs(TMP, exist_ok=True)
    auth = {"Authorization": "Bearer " + V.key("OPENAI_API_KEY")}
    for k in keys:
        text, how = SOUNDS[k]
        raw, mp3 = os.path.join(TMP, k + ".raw.mp3"), os.path.join(OUT, k + ".mp3")
        b = V.post("https://api.openai.com/v1/audio/speech", auth,
                   {"model": "gpt-4o-mini-tts", "voice": VOICE, "input": text, "response_format": "mp3",
                    "instructions": BASE_STYLE + " This is only a short listening sound while a child talks: " + how + ". Just this one sound, nothing else."})
        open(raw, "wb").write(b); d = finish(raw, mp3); os.remove(raw)
        print(k, VOICE, "%.2f s" % d, os.path.getsize(mp3), "bytes", flush=True)
    try: os.rmdir(TMP)
    except OSError: pass


if __name__ == "__main__":
    main(sys.argv[1:] or list(SOUNDS))
