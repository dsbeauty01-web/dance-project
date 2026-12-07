#!/usr/bin/env python3
"""tools/energy2_voice.py - Nova's BAKED voice for Energy Dance 2 (plan docs/NOVA-ENERGY-DANCE-REBUILD-PLAN-2026-12-06.md
sections 3 + 10 #6/#7; build brief 2026-12-06: "no live AI talk in this game; baked intro, 3 outros, ~15 reactions").

    set -a; . /root/.maya/host.env; set +a
    python3 tools/energy2_voice.py samples                       # 3 takes of the intro's first line -> audio/energy2/samples/
    python3 tools/energy2_voice.py build [--voice V] [key ...]   # every line in LINES -> audio/energy2/<V>/<key>.mp3 + lines.json
    tools/energy2_media.sh V                                     # the intro video cut on V's own word times

SWAP THE VOICE (fix 6, 2026-12-06) - every voice is its own folder, nothing is overwritten:
  1. build it once (the two commands above, V = el_jessica or oai_shimmer; ~560 characters, < $0.05 of transcription);
  2. try it: add &voice=V to the game link;   3. keep it: write V as "default" in audio/energy2/voice.json (one word).
The page reads audio/energy2/<V>/ and media/energy2-intro-<V>.mp4 only, never the provider. Valf = the default until
Refael picks. For the intro the build also stores the word times (whisper-1 word timestamps) the video cuts use.

Every clip: silence trimmed (-45 dB) -> peak -3 dB -> mp3 44.1 kHz mono 128k. Then transcribed back (gpt-4o-mini-transcribe)
and its words compared with the line (v3 can add or drop words); a clip whose words differ is re-made once, then reported.
Measured per clip (written to lines.json / samples.json): duration, speaking rate (syllables per second of voiced speech) and
pitch (median F0 and the p10-p90 range in semitones, a numpy autocorrelation pitch track) - "most excited and young" =
higher F0, wider range, faster rate.  Keys are read from the environment and never printed."""
import json, os, re, subprocess, sys, urllib.request, wave
import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "audio", "energy2")

# The candidates (build brief: "ElevenLabs v3/expressive in 2 young-girl voices + OpenAI TTS shimmer with an excited style").
# Voice ids from GET /v1/voices on this account (2026-12-06): the two whose labels say young + cute.
TAKES = {
    "el_valf":    {"provider": "el", "voice_id": "XvLoeRMiL61xTijlXYxl", "name": "Valf - High-Pitched, Cute Anime (young, cute)"},
    "el_jessica": {"provider": "el", "voice_id": "cgSgspJ2msm6clMCkdW9", "name": "Jessica - Playful, Bright, Warm (young, cute)"},
    "oai_shimmer": {"provider": "oai", "voice": "shimmer", "name": "OpenAI gpt-4o-mini-tts shimmer, excited instructions"},
}
VOICE = json.load(open(os.path.join(OUT, "voice.json")))["default"] if os.path.exists(os.path.join(OUT, "voice.json")) else "el_valf"   # the default voice (audio/energy2/voice.json)

OAI_STYLE = ("Voice: a super excited, bubbly young girl of about nine, bursting with energy, big smile, fast and bouncy, "
             "high and bright, like she can't wait to dance. American English.")
EL_SETTINGS = {"stability": 0.0, "similarity_boost": 0.75, "use_speaker_boost": True}   # v3: 0.0 = "Creative" (most expressive)

SAMPLE = "Hiii! I'm Nova! Ready to dance with me?"      # the intro's first line (build brief)

# key -> (v3 text with audio tags, the plain words for the transcript check). Plan 3 + 10 #6; never negative words.
LINES = {
    # BODY CHECK (plan 2 row 1, 10 #1): voice + picture, the text on screen is only a label (10 #3)
    "bc_step_back": ("[excited] Step back, step back! I wanna see your knees!", "Step back, step back! I wanna see your knees!"),
    "bc_closer":    ("[playful] Ooh, come a little closer!", "Ooh, come a little closer!"),
    "bc_found":     ("[excited] I see you! Yaaay!", "I see you! Yay!"),
    "bc_close_mode": ("[cheerful] Okay! Just dance with your arms!", "Okay! Just dance with your arms!"),
    # INTRO (~15 s, plan 3): the first sentence is SAMPLE
    "intro": ("[excited] Hiii! I'm Nova! Ready to dance with me? [laughs] Three moves! SWING! ... GO LOW! ... and... SKY! "
              "[excited] Let's GO!",
              "Hi! I'm Nova! Ready to dance with me? Three moves! Swing! Go low! And sky! Let's go!"),
    # OUTROS by stars (plan 3)
    "outro_3": ("[excited] WOW! You were on FIRE! See you tomorrow!", "Wow! You were on fire! See you tomorrow!"),
    "outro_2": ("[excited] So much energy! [laughs] Again?", "So much energy! Again?"),
    "outro_1": ("[cheerful] That was fun! Let's dance again!", "That was fun! Let's dance again!"),
    # REACTION BANK (plan 10 #6): triggered by what the camera sees, max 1 per 4 s
    "r_swing":   ("[excited] Big SWING!", "Big swing!"),
    "r_swing2":  ("[excited] Swing it!", "Swing it!"),
    "r_low":     ("[excited] So LOW!", "So low!"),
    "r_low2":    ("[playful] Down, down, down!", "Down, down, down!"),
    "r_sky":     ("[excited] To the SKY!", "To the sky!"),
    "r_sky2":    ("[excited] Reach up high!", "Reach up high!"),
    "r_fire":    ("[excited] You're on FIRE!", "You're on fire!"),
    "r_fire2":   ("[excited] FIRE! Wooo!", "Fire! Woo!"),
    "r_energy":  ("[excited] Wow, so much energy!", "Wow, so much energy!"),
    "r_gold":    ("[cheerful] Yes! Keep going!", "Yes! Keep going!"),
    "r_back":    ("[excited] There you are!", "There you are!"),
    "r_jump":    ("[excited] Whoa, big jump!", "Whoa, big jump!"),
    "r_star":    ("[excited] A star! Yay!", "A star! Yay!"),
    "r_together": ("[excited] Together with me!", "Together with me!"),
    "r_nextmove": ("[playful] Watch me... and copy!", "Watch me and copy!"),
    # LEAD-IN + COMBO (2026-12-06 fix pass, Refael: "no prep intro to the music and the dance", "the game doesn't feel alive"):
    # r_ready plays as the song's warm-up bars start (before the 4-3-2-1 count on the music); r_combo when the child keeps
    # the energy up on the beat (the combo counter). Never negative.
    "r_ready":   ("[excited] Get ready... here we go!", "Get ready, here we go!"),
    "r_combo":   ("[excited] Yes! On the beat!", "Yes! On the beat!"),
}


def key(n):
    v = (os.environ.get(n) or "").strip()   # host.env may have CRLF line ends (a \r in the header broke the request 2026-12-07)
    if not v: sys.exit(f"{n} missing (source /root/.maya/host.env)")
    return v


def post(url, headers, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={**headers, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r: return r.read()


def tts(take, text, plain, raw):
    T = TAKES[take]
    if T["provider"] == "el":
        b = post(f"https://api.elevenlabs.io/v1/text-to-speech/{T['voice_id']}?output_format=mp3_44100_128",
                 {"xi-api-key": key("ELEVENLABS_API_KEY")}, {"text": text, "model_id": "eleven_v3", "voice_settings": EL_SETTINGS})
    else:
        b = post("https://api.openai.com/v1/audio/speech", {"Authorization": "Bearer " + key("OPENAI_API_KEY")},
                 {"model": "gpt-4o-mini-tts", "voice": T["voice"], "input": plain, "instructions": OAI_STYLE, "response_format": "mp3"})
    open(raw, "wb").write(b)


def finish(raw, mp3):
    trim = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,areverse,"
            "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse")
    tmp = raw + ".t.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", raw, "-af", trim, "-ar", "44100", "-ac", "1", tmp], check=True)
    peak = float(re.search(r"max_volume: (-?[\d.]+) dB", subprocess.run(["ffmpeg", "-i", tmp, "-af", "volumedetect", "-f", "null", "-"],
                                                                          capture_output=True, text=True).stderr).group(1))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp, "-af", f"volume={-3.0 - peak:.2f}dB", "-ar", "44100", "-ac", "1", "-b:a", "128k", mp3], check=True)
    os.remove(tmp)


def pcm16k(mp3):
    b = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", mp3, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.int16).astype(np.float32) / 32768


def measure(mp3, plain):
    """duration, voiced seconds, syllables/s over voiced time, median F0 and p10-p90 range (semitones)."""
    x = pcm16k(mp3); sr = 16000; hop, win = 160, 640
    f0, voiced = [], 0
    for i in range(0, len(x) - win, hop):
        fr = x[i:i + win]; e = np.sqrt(np.mean(fr ** 2))
        if e < 0.02: continue
        fr = fr - fr.mean(); ac = np.correlate(fr, fr, "full")[win - 1:]
        lo, hi = sr // 700, sr // 120                    # 120-700 Hz: a child/young woman's voice
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] / (ac[0] + 1e-9) > 0.45: f0.append(sr / k); voiced += 1
    f0 = np.array(f0)
    syl = sum(max(1, len(re.findall(r"[aeiouy]+", w.lower().rstrip("e")) or [1])) for w in re.findall(r"[A-Za-z']+", plain))
    dur = len(x) / sr; vs = voiced * hop / sr
    st = 12 * np.log2(np.percentile(f0, 90) / np.percentile(f0, 10)) if len(f0) > 5 else 0
    return {"dur_s": round(dur, 2), "voiced_s": round(vs, 2), "syllables": syl, "syl_per_s": round(syl / max(dur, 0.1), 2),
            "f0_median_hz": round(float(np.median(f0)), 1) if len(f0) else None, "f0_range_st": round(float(st), 1)}


def transcribe(mp3):
    import uuid
    bnd = uuid.uuid4().hex; data = open(mp3, "rb").read()
    body = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"model\"\r\n\r\ngpt-4o-mini-transcribe\r\n"
            f"--{bnd}\r\nContent-Disposition: form-data; name=\"language\"\r\n\r\nen\r\n"
            f"--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.mp3\"\r\nContent-Type: audio/mpeg\r\n\r\n").encode() + data + f"\r\n--{bnd}--\r\n".encode()
    req = urllib.request.Request("https://api.openai.com/v1/audio/transcriptions", data=body,
                                 headers={"Authorization": "Bearer " + key("OPENAI_API_KEY"), "Content-Type": f"multipart/form-data; boundary={bnd}"})
    with urllib.request.urlopen(req, timeout=60) as r: return json.loads(r.read())["text"]


def word_times(mp3):
    """the intro's move words (start, end in s) - whisper-1 word timestamps; tools/energy2_media.sh cuts the video on them"""
    import uuid
    bnd = uuid.uuid4().hex; data = open(mp3, "rb").read()
    f = lambda k, v: f"--{bnd}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n"
    body = (f("model", "whisper-1") + f("language", "en") + f("response_format", "verbose_json") + f("timestamp_granularities[]", "word")
            + f"--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.mp3\"\r\nContent-Type: audio/mpeg\r\n\r\n").encode() + data + f"\r\n--{bnd}--\r\n".encode()
    req = urllib.request.Request("https://api.openai.com/v1/audio/transcriptions", data=body,
                                 headers={"Authorization": "Bearer " + key("OPENAI_API_KEY"), "Content-Type": f"multipart/form-data; boundary={bnd}"})
    with urllib.request.urlopen(req, timeout=60) as r: W = json.loads(r.read())["words"]
    out, ws = {}, [(re.sub(r"[^a-z']", "", w["word"].lower()), w["start"], w["end"]) for w in W]
    for i, (w, a, b) in enumerate(ws):
        n = ws[i + 1][0] if i + 1 < len(ws) else ""
        if w == "swing" and "swing" not in out: out["swing"] = [a, b]
        if w == "go" and n == "low": out["go_low"] = [a, ws[i + 1][2]]
        if w == "and" and "go_low" in out and "and" not in out: out["and"] = [a, b]
        if w == "sky": out["sky"] = [a, b]
        if w == "let's" and n == "go": out["lets_go"] = [a, ws[i + 1][2]]
    need = {"swing", "go_low", "and", "sky", "lets_go"} - set(out)
    if need: sys.exit(f"intro word times: {sorted(need)} not heard - listen to {mp3}")
    out["end"] = round(len(pcm16k(mp3)) / 16000, 2); out["how"] = "whisper-1 word timestamps"
    return out


def words(s):
    w = re.findall(r"[a-z']+", s.lower().replace("hiii", "hi").replace("yaaay", "yay").replace("wooo", "woo"))
    return [re.sub(r"(.)\1{2,}", r"\1", x) for x in w]


def one(take, text, plain, mp3):
    raw = mp3 + ".raw"
    for attempt in (1, 2):
        tts(take, text, plain, raw); finish(raw, mp3); os.remove(raw)
        heard = transcribe(mp3); ok = words(heard) == words(plain)
        if ok or attempt == 2: return {"heard": heard, "words_ok": ok, "attempts": attempt, **measure(mp3, plain)}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "samples"
    if mode == "samples":
        d = os.path.join(OUT, "samples"); os.makedirs(d, exist_ok=True); res = {}
        for t in TAKES:
            mp3 = os.path.join(d, f"intro_line1_{t}.mp3")
            res[t] = {"voice": TAKES[t]["name"], "file": os.path.relpath(mp3, ROOT), **one(t, "[excited] " + SAMPLE, SAMPLE, mp3)}
            print(t, json.dumps(res[t]))
        json.dump({"line": SAMPLE, "takes": res}, open(os.path.join(d, "samples.json"), "w"), indent=1)
    else:
        args = sys.argv[2:]; voice = VOICE
        if "--voice" in args: i = args.index("--voice"); voice = args[i + 1]; del args[i:i + 2]
        if voice not in TAKES: sys.exit(f"unknown voice {voice}: one of {list(TAKES)}")
        d = os.path.join(OUT, voice); os.makedirs(d, exist_ok=True); keys = args or list(LINES)
        idx = os.path.join(d, "lines.json"); meta = json.load(open(idx)) if os.path.exists(idx) else {"lines": {}}
        meta["voice"] = voice; meta["voice_name"] = TAKES[voice]["name"]; meta["folder"] = os.path.relpath(d, ROOT)
        for k in keys:
            text, plain = LINES[k]; mp3 = os.path.join(d, f"{k}.mp3")
            meta["lines"][k] = {"text": plain, **one(voice, text, plain, mp3)}
            if k == "intro": meta["lines"][k]["words"] = word_times(mp3)
            print(k, json.dumps(meta["lines"][k]))
            json.dump(meta, open(idx, "w"), indent=1)


if __name__ == "__main__":
    main()
