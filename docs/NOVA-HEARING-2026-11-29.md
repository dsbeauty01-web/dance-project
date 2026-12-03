# Nova hearing, 2026-11-29 (Refael's cafe play on pod n0ghbu0vlmqjje: "Rafi" -> "Roxy", Yiddish, "By faith")

Measured on his own turns, cut from the play recording (his microphone is in it; clips kept outside the repo).

| what | finding |
|---|---|
| his microphone | peaks -4.5 .. -9.5 dB with no boost: loud and clear |
| live boost | the peak envelope fell 3 % per chunk, so in every pause the boost climbed to x8 and lifted the cafe to speech level |
| transcriber, clean clips | whisper-1: "Hi, I'm Rafi" / "My name is Rafi." / "Rafi" (3 of 3). gpt-4o-transcribe: "Rusty" / Hebrew letters / "grafi" |
| noise reduction | was near_field (headset); a laptop microphone is far_field |

Fixes (pod/rt_lk.py): MIC_ENV_DECAY 0.999 under LIVE2 (no pumping); NOVA_NR far_field; in the intro the second ear is
whisper-1 (NAME EAR); a realtime reading that is unsure or not words waits up to 1.5 s for whisper, and THE SURER EAR WINS
(whisper counts from -0.6 and with no-speech <= 0.5); both unsure and no shared word = noise (silent). Prompt: never ask
the name again once she has it; never talk about herself while waiting for the name.

Rig, his three real clips as the child (test/hear_rig scenarios rafi, rafi1, rafi2):
| clip | before (live play) | after |
|---|---|---|
| "Hi, I'm Rafi" | "Roxy" | "Raffi", she says "Rafi" |
| "Rafi" | "By faith" | "Rafi" (whisper -0.51 over realtime "Cafe" -3.07) |
| "My name is Rafi." | dropped as Yiddish, "say that again?" | still wrong in 1 run of 3 ("Andi Serafi."): the realtime ear was sure of a wrong reading |

Not proven on a pod or in a cafe. Limits are [CLI-FILL] from these few clips.

# Loud room, 2026-12-03: the microphone gate (rig only, no pod, no real cafe)

Cafe scenario before (`test/hear_rig` cafe, babble -36 dBFS under the child): the game reached in 1 of 7 runs (5 on 2026-11-30,
2 today); the babble held the voice detector open for 12-45 s and his name came back as other sentences.
Fix in `pod/rt_lk.py`, inside the existing loud-room mode only (`NOVA_ROOM_GATE=0` = off): a piece of microphone is passed on
when it is 10 dB over the room's own median level of the last 10 s (or within 0.7 s after such a piece, or one piece before);
otherwise silence is sent. It starts as soon as 1 s of microphone says the room is loud. A quiet room is never gated.

| rig runs today | reached the game | right name |
|---|---|---|
| cafe, before | 0 of 2 | 1 of 2 heard, no game |
| cafe, gate from her greeting (first try) | 1 of 3 | 0 of 1 that reached |
| cafe, gate from the first second, hang 0.3 s | 4 of 4 (31-40 s) | 2 of 4 ("Hi" alone was taken as his turn twice) |
| cafe, hang 0.7 s (the committed value) | 3 of 4 (34-36 s) | 3 of 4 (Shuki, Shuki, "Shiki"); the 4th heard "It's your reflection" and waited |
| quiet (normal), before / after | 1 of 1 / 3 of 3 | first sound 3.74 s / 3.55-3.58 s, name right each time |

Not done: `cafeloud` (-30 dBFS) and `namenoise` were not rerun; no pod check; no real cafe; the "come closer / say it once
more" line for a loud room was not built. [CLI-FILL] 10 dB, 0.7 s, 10 s median.
