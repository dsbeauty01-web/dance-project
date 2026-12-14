# Real-life network + noise for a live avatar app (research, 2026-12-14)

Web research by a sub-agent for Nova (LiveKit WebRTC, OpenAI Realtime voice, Ditto lips from a pod). Vendor claims are marked.

## Headline
- Independent listener-side study (arXiv 2611.19118, Nov 2026): OpenAI realtime median **2,445 ms** to first sound at the
  listener (p95 4.8 s); LiveKit stack 3,090 ms, Pipecat 2,616 ms. Ours (v8, last-word clock): 2.3-3.6 s spoken, 1.6-1.9 s typed.
  Realistic target: **1.2-1.5 s p50 + an instant acknowledgement sound** (we already play "Ooh/Mm-hm" at kid-quiet).
- Our own breakdown (rtlk.log, v8 run 1): kid speech_stopped -> OpenAI first audio about 0.7 s; the rest is the lips pipeline
  (Ditto delay line 26 frames about 1.04 s + transport). Typed turns (no VAD) 1.6-1.9 s = the engine floor today.

## Top changes (ranked)
1. Kid-friendly turn detection: LiveKit multimodal turn detector (min 0.3 s, max 2.5 s) or OpenAI `semantic_vad` eagerness low.
   Independent: 0.2 s-silence setups cut people off 513 times vs 43 for LiveKit's detector. (docs.livekit.io/agents/build/turns/turn-detector)
2. Agent-side noise cancellation (Krisp VIVA / LiveKit BVC); not also in the browser. Vendor: 3.5x fewer false voice detections.
3. App music through Nova's WebRTC track (server mix): Chromium AEC does not cancel Web Audio / <audio> playback.
4. Interruption mode adaptive, min 0.5 s, resume_false_interruption 2 s (coughs and "uh-huh" don't cut her off).
5. Audio first: Opus red + dtx; H.264 simulcast 640x360@500 kbps/20 fps + 320x180@150 kbps/15 fps;
   degradationPreference "maintain-framerate" (lips need frames more than pixels).
6. adaptiveStream + dynacast in the browser.
7. TURN/TLS on 443 for UDP-blocked networks (don't force relay globally).
8. Keep preemptive generation; cached ack within 300 ms.
9. OpenAI noise_reduction far_field (test: one report of latency spikes with semantic_vad).
10. Warm start: wait for the avatar to join before the first word; track playback latency.

## Degradation ladder (designed; no vendor publishes one)
- Good (>3 Mbps, <1 % loss): 360p 20-25 fps, full lips.
- Medium (1-3 Mbps, 1-3 %): 180p 15 fps, lips stay, audio protected.
- Bad (<1 Mbps or >5 %): pause video, her idle clip / still with voice glow, voice goes on. (energy7 v8b weak start = this rung.)
- Dropped: "Nova is listening..." card, SDK reconnect, replay or apologise after 10 s.

## Test plan
- Shaping with tc netem / Network Link Conditioner / clumsy. Profiles: A 5 Mbps/40 ms/1 %, B 2 Mbps/100 ms+-30/3 %,
  C 1 Mbps/200 ms/5 %, D UDP blocked, E 10 s drop. Note: our pod cannot run netem (not permitted); the v8 CDP throttle did
  hit her picture (0-3 fps), but the agent's sources say DevTools throttling does not shape WebRTC - QUESTION, re-check.
- Noise: TV, child babble, cafe, the app's own music mixed into recorded kid lines at 0/5/10 dB.
- Metrics (listener side): last word -> first sound p50/p95, false interruptions/min, missed turns, WebRTC freezeCount,
  jitterBufferDelay, packetsLost, A/V offset, reconnect time.

Sources: arxiv.org/pdf/2611.19118 · docs.livekit.io/agents/build/turns/turn-detector · developers.openai.com/api/docs/guides/realtime-vad ·
docs.livekit.io/transport/media/noise-cancellation · krisp.ai/blog/improving-turn-taking-of-ai-voice-agents-with-background-voice-cancellation ·
dev.to/focused_dot_io/echo-cancellation-with-web-audio-api-and-chromium-mh3 · docs.livekit.io/agents/logic/turns/tuning ·
docs.livekit.io/transport/media/advanced · docs.livekit.io/deploy/admin/firewall · docs.livekit.io/agents/models/avatar ·
medium.com/@ggarciabernardo/the-live-avatar-landscape-apis-transport-and-subjective-evaluation-of-10-leading-providers-5b5b6e8a54dc
