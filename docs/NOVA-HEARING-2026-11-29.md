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
