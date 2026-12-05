#!/usr/bin/env python3
"""tools/energy_voice.py — Nova's PRE-MADE lines for Energy Dance (plan docs/NOVA-ENERGY-DANCE-PLAN-v2-2026-12-05.md section 6:
"MOVE SCHOOL: only the move word on the card. THE DANCE: pre-made lines in her voice (shimmer)").

Made exactly like her listening sounds audio/react/s_*.mp3 (commit dacab70): gpt-realtime-2, voice shimmer, speed 1.05,
instructions = the LEAD_CORE "Voice:" line of pod/rt_lk.py (the same voice she speaks with live under the lead intro).
Each line: "Say exactly this, nothing else: <line>", 24 kHz PCM -> silence trimmed (-45 dB) -> peak -6.8 dB (like the
s_* clips) -> mp3 44.1 kHz mono 96k = audio/energy/<key>.mp3. Then every clip is transcribed back (gpt-4o-mini-transcribe)
and compared with its line: a clip whose words differ is reported (and re-made once).

    set -a; . /root/.maya/host.env; set +a; python3 tools/energy_voice.py [key ...]

The key is read from the environment and never printed."""
import asyncio, base64, json, os, re, subprocess, sys, wave
import websockets

KEY = os.environ["OPENAI_API_KEY"]
VOICE_LINE = ("Voice: a bright, sweet, young girl of about eleven - light and soft, a happy smile in every word, gentle and warm, "
              "never sharp, never loud, never harsh, playful and natural, American English.")   # pod/rt_lk.py LEAD_CORE
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "audio", "energy")
# key -> the words she says (the page shows the same words in CAPITALS; beta/lib/energy-game.js LINES + move-school.js SCHOOL_LINES)
LINES = {
    "card_swing": "Swing!", "card_low": "Go low!", "card_sky": "Sky!",
    "got_swing": "Yes! Swing!", "got_low": "Yes! Low!", "got_sky": "Yes! Sky!", "nice": "Ooh, nice try!",
    "studio": "Come to my studio!", "warm": "Show me your wiggle!",
    "move_swing": "Big swing!", "move_low": "You went low!", "move_sky": "Hands to the sky!",
    "fire": "You're on fire!", "energy": "Wow, so much energy!",
    "tip_sky": "Now reach the sky!", "tip_low": "Now go low!", "tip_swing": "Now swing with me!",
}


async def say(line, wav):
    async with websockets.connect("wss://api.openai.com/v1/realtime?model=gpt-realtime-2",
                                  additional_headers={"Authorization": "Bearer " + KEY}, max_size=None) as ws:
        await ws.send(json.dumps({"type": "session.update", "session": {"type": "realtime", "instructions": VOICE_LINE, "reasoning": {"effort": "minimal"},
            "audio": {"output": {"format": {"type": "audio/pcm", "rate": 24000}, "voice": "shimmer", "speed": 1.05}}, "output_modalities": ["audio"]}}))
        await ws.send(json.dumps({"type": "conversation.item.create", "item": {"type": "message", "role": "user",
            "content": [{"type": "input_text", "text": "Say exactly this, nothing else: " + line}]}}))
        await ws.send(json.dumps({"type": "response.create"}))
        pcm, usage = b"", None
        while True:
            m = json.loads(await ws.recv())
            if m["type"] == "response.output_audio.delta": pcm += base64.b64decode(m["delta"])
            if m["type"] == "response.done": usage = m["response"].get("usage"); break
            if m["type"] == "error": print("error", line, m.get("error", {}).get("message")); break
    with wave.open(wav, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
    return usage


def finish(wav, mp3):
    trim = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse"
    tmp = wav + ".t.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wav, "-af", trim, tmp], check=True)
    peak = float(re.search(r"max_volume: (-?[\d.]+) dB", subprocess.run(["ffmpeg", "-i", tmp, "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr).group(1))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp, "-af", f"volume={-6.8 - peak:.2f}dB", "-ar", "44100", "-ac", "1", "-b:a", "96k", mp3], check=True)
    os.remove(tmp)
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp3], capture_output=True, text=True).stdout)


def heard(mp3):
    r = subprocess.run(["curl", "-s", "-m", "60", "https://api.openai.com/v1/audio/transcriptions", "-H", "Authorization: Bearer " + KEY,
                        "-F", "model=gpt-4o-mini-transcribe", "-F", "language=en", "-F", "file=@" + mp3], capture_output=True, text=True)
    try: return json.loads(r.stdout).get("text", "")
    except Exception: return "?" + r.stdout[:80]


norm = lambda s: re.sub(r"[^a-z ]", "", s.lower().replace("'", "")).split()


async def main(keys):
    os.makedirs(OUT, exist_ok=True); work = "/tmp/energy_voice"; os.makedirs(work, exist_ok=True)
    report = {}
    for attempt in range(2):
        todo = [k for k in keys if report.get(k, {}).get("ok") is not True]
        if not todo: break
        usages = await asyncio.gather(*[say(LINES[k], f"{work}/{k}.wav") for k in todo])
        for k, u in zip(todo, usages):
            d = finish(f"{work}/{k}.wav", f"{OUT}/{k}.mp3"); h = heard(f"{OUT}/{k}.mp3")
            report[k] = {"line": LINES[k], "heard": h, "ok": norm(h) == norm(LINES[k]), "s": round(d, 2), "attempt": attempt + 1,
                         "out_tokens": (u or {}).get("output_tokens")}
    for k in keys: print(json.dumps({"key": k, **report[k]}))
    with open(os.path.join(work, "report.json"), "w") as fh: json.dump(report, fh, indent=1)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:] or list(LINES)))
