#!/usr/bin/env python3
"""2026-11-30 rig sounds for the loud-room and noise-after-the-name scenarios (written into $HEAR_RIG_DIR/kid/, 48 kHz mono):
  cafe.wav        30 s of cafe: 6 overlapping voices (the 48 kHz phrase clips in the kid dir, time-REVERSED so no word can be understood - the usual
                  way to build speech babble), pink noise and a few cup clinks. [CLI-FILL] babble -32 dBFS RMS, pink -44 dBFS,
                  clinks -20 dBFS peak: a busy cafe under a child's voice at about -20 dBFS RMS (about 12 dB under him).
  noise_short.wav 0.45 s of that babble (voices, no words) at -12 dBFS peak - the kind of sound
                  that was heard as "Thank you" right after "My name is Lolo." in Refael's play (pod t3btfj2idupvch, utt 4).
usage: python3 make_room.py [kid_dir]"""
import array, math, os, random, sys, wave
R = os.path.dirname(os.path.abspath(__file__)); KID = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.environ.get("HEAR_RIG_DIR", "/tmp/nova-hear-rig"), "kid")
SR = 48000; rnd = random.Random(1130)
def load(p):
    w = wave.open(p); assert w.getframerate() == SR and w.getnchannels() == 1, p
    return [x / 32768.0 for x in array.array("h", w.readframes(w.getnframes()))]
def save(p, x):
    w = wave.open(p, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(array.array("h", [max(-32767, min(32767, int(v * 32767))) for v in x]).tobytes()); w.close()
def rms(x): return math.sqrt(sum(v * v for v in x) / max(1, len(x)))
def db(v): return 20 * math.log10(max(v, 1e-9))
def pink(n):
    b = [0.0] * 3; out = []
    for _ in range(n):
        w = rnd.uniform(-1, 1); b[0] = 0.99765 * b[0] + w * 0.0990460; b[1] = 0.96300 * b[1] + w * 0.2965164; b[2] = 0.57000 * b[2] + w * 1.0526913
        out.append(b[0] + b[1] + b[2] + w * 0.1848)
    return out
def scale_to(x, target_db, peak=False):
    cur = max(abs(v) for v in x) if peak else rms(x); g = 10 ** (target_db / 20) / max(cur, 1e-9); return [v * g for v in x]
N = SR * 30
# the phrase clips at 48 kHz in the kid dir (test/phrases holds other rates; the README copies 48 kHz versions there)
clips = [load(os.path.join(KID, f)) for f in sorted(os.listdir(KID)) if f.endswith(".wav") and f not in ("cafe.wav", "noise_short.wav", "music.wav")
         and not f.startswith(("he_", "real_", "silence"))]
babble = [0.0] * N
for voice in range(6):                                     # six talkers, each an endless chain of reversed phrases with pauses
    t = rnd.randint(0, SR)
    while t < N:
        c = list(reversed(rnd.choice(clips))); g = rnd.uniform(0.6, 1.0)
        for i, v in enumerate(c):
            if t + i < N: babble[t + i] += v * g
        t += len(c) + rnd.randint(int(0.1 * SR), int(0.8 * SR))
babble = scale_to(babble, -32); pk = scale_to(pink(N), -44)
cafe = [a + b for a, b in zip(babble, pk)]
for _ in range(5):                                         # cup clinks: a 3 kHz ring, 120 ms
    t = rnd.randint(0, N - SR); f = rnd.uniform(2600, 3400)
    for i in range(int(0.12 * SR)): cafe[t + i] += 0.1 * math.exp(-i / (0.025 * SR)) * math.sin(2 * math.pi * f * i / SR)
for i in range(int(0.05 * SR)):                            # a seamless loop
    a = i / (0.05 * SR); cafe[i] = cafe[i] * a + cafe[N - int(0.05 * SR) + i] * (1 - a)
save(os.path.join(KID, "cafe.wav"), cafe)
# the short noise: 0.45 s of the cafe's own babble (from 7.2 s), at -12 dBFS peak (live utt 4 peaked at 25 % = -12 dBFS). Chosen by
# probing gpt-4o-transcribe (the realtime ear's model) 2026-11-30: this chunk -> 'Jalowiec' mean logprob -3.18 (unsure, like
# the live "Thank you" -2.60); a plain noise burst never started the server VAD and a backwards "ok" came back as 'Ekvo' -0.62
x = cafe[int(7.2 * SR):int(7.65 * SR)]
x = [a * min(1.0, i / (0.01 * SR), (len(x) - i) / (0.03 * SR)) for i, a in enumerate(x)]
x = scale_to(x, -12, peak=True) + [0.0] * int(0.05 * SR)
save(os.path.join(KID, "noise_short.wav"), x)
print("cafe.wav %.0f s, RMS %.1f dBFS (babble -32, pink -44) | noise_short.wav %.2f s, peak -12 dBFS -> %s" % (N / SR, db(rms(cafe)), len(x) / SR, KID))
