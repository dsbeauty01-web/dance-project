# Lips from a vendor: can they give Nova lips with a small delay? (2026-12-16)

Budget (founder, 2026-12-16): D <= 400 ms = great, D <= 800 ms = OK, D > 800 ms = fail.
D = time from SENDING the first audio of a word to the first video frame where her mouth opens for it.

## Short answer
- **Nothing was measured today.** No key exists for any vendor (searched `/root/.maya/*.env`, `/root/.nova`, the repo, other
  worktrees, env vars). `/root/.refael-marketing/.env` does not exist. Simli has an account (opened 2026-10-29), but its API key
  is not saved anywhere I can reach.
- Even with a key, this cloud box blocks UDP, and all four vendors send the video back over WebRTC (LiveKit/Daily). So the real
  measurement has to run in **the founder's Chrome**. I built a one-click page for that (below).
- All four vendors take OUR audio stream and play voice + lips together. On paper all four could make the 800 ms budget. None of them has an
  official, measured number for our use.

## Per vendor

| Vendor | D | Takes our audio? | Face / body | Nova (Pixar girl) as the face? | Price | Verdict |
|---|---|---|---|---|---|---|
| **Simli** (Trinity-2) | **not measured** (no key here; WebRTC is blocked here). Published: none official; a third-party listing says "under 300 ms" | Yes: PCM16 16 kHz mono, `sendAudioData()`, or `listenToMediastreamTrack()`, which can take OpenAI's WebRTC voice track directly. `ClearBuffer()` / `SKIP` for barge-in | Waist-up, torso + both hands, from ONE photo; 768x768 default (min 512); camera moves live | QUESTION: the docs ask for "a person facing the camera, head >= 15 % of image height". Cartoons are not mentioned. A new face takes ~4 h and uses one "Trinity-2 generation" from the plan quota. Accounts made after 2026-10-26 (ours) get Trinity-2 only | Unclear: ~$0.05/min pay-as-you-go plus a free 50 min/month and a $10 credit (third-party listing); another review says $0.009/min. Not confirmed on simli.com | **Test first**: the account exists, the free minutes cover the test, and the page is ready |
| **BeyondPresence** (Speech-to-Video) | **not measured** (no key). Published: "250 ms from audio input to HD avatar video output" (their docs); a review says "sub-100 ms" | Yes: "the agent's spoken response audio", through their LiveKit / ElevenLabs integrations | Custom avatar is trained from **video footage of a person**, sent to their support | QUESTION: it needs footage, and cartoons are not mentioned. We would have to send a rendered Nova clip and ask | S2V = 50 credits/min. Free plan 40 min/month. Starter $49/mo (280 min), extra $0.175/min. Scale extra $0.0875/min | Best published latency, but the hardest custom face |
| **HeyGen LiveAvatar** (Lite mode) | **not measured** (no key). Published: no number ("low latency"); an independent review rates it "Medium" | Yes: WebSocket `agent.speak`, PCM16 **24 kHz** base64 (OpenAI's own rate). But they **recommend ~1 s chunks**, which risks a delay of ~1 s | Custom from a 2-min continuous video or a photo | Video avatars need **live webcam consent** from the person (non-Enterprise plans), so it can't be a video avatar of Nova. A photo avatar: QUESTION | Lite = 1 credit/min, extra $0.09-0.10/credit. Free 10 credits/month. Essential $99/mo | Weakest fit: the 1 s chunks and the consent rule |
| **LemonSlice CWM-1** | **not measured** (no key, and the API is paid-only). Published: 471 ms to the first new frame after an interruption (their claim) | Yes: WebSocket JSON, PCM16 base64, 16 or 24 kHz, 80-100 ms chunks, `audio_end`. Video + audio come back in a LiveKit/Daily room | One image becomes a live character; framing standing / bust / sitting / portrait. **Output only 368x560** | **Yes, on paper**: "from humanoid to animal ... photorealistic to animated", with cartoon mascots listed and a `"cartoon"` model option. The only vendor that says a Pixar-style face works | API needs a paid plan: Starter $8/mo (41 min), then $0.22/min; "as low as $0.048/min" at scale | Best fit for Nova's face, but low resolution and 471 ms is only a claim |

Nobody publishes a number on the same clock as ours (sent word -> mouth opens). Every figure above is the vendor's own claim or a third party's.

## What I built so the test takes 2 minutes in Chrome
`docs/lips-vendor/simli-delay-test.html` is one file with her real voice built in (`media/light/her_voice_intro.wav`, 15.4 s,
converted to 16 kHz). Double-click it in Chrome, then:
1. Paste the Simli API key (it is not saved) and press **Connect**. Default face = Simli's stock Trinity-2 face; paste a Nova faceId later.
2. Click on her mouth in the video (a yellow box appears).
3. Press **Send her voice**. The page streams her voice at real-time pace in 40 ms chunks, like the live OpenAI stream.

**Method:** the page finds 8 word starts in her voice (sound after >= 300 ms of quiet: 0.05, 2.80, 3.91, 5.03, 7.65, 9.24, 10.68,
14.06 s). For every video frame it uses Chrome's exact frame display time (`requestVideoFrameCallback`) and measures motion inside
the mouth box. The threshold comes from 3 s of the idle face before she speaks. D = the first frame above that threshold after the word was
sent. It also measures when Simli's returned SOUND starts, so we see lips-vs-sound sync (sound must never lead by > ~40 ms).
Result = median over the words, with the verdict GREAT / OK / FAIL. It downloads two files: `simli-proof-*.webm` and `simli-delay-log-*.json`.

TRUE-LOOK note: the .webm is a recording of Simli's own video + audio tracks, not a screen capture. It is still re-encoded once by
Chrome (12 Mbps). Simli does not hand us an original file, so this is the closest to "what was actually published". Label it so.
The page also runs with the "p2p" option and a 20 / 188 ms chunk option, to compare transports.

Checked here: the page loads, the Simli SDK (simli-client@3.2.0) imports, and it finds the same 8 word starts as my offline check.
**Not checked here:** the connect and measure part (no key, no UDP).

## What the founder must do (per vendor, nothing was created or paid)
- **Simli:** log in at simli.com, copy the API key, paste it into the test page in Chrome, and run it. Cost: free minutes. Optional: save
  the key as `SIMLI_API_KEY=` in `/root/.maya/nova.env` for later sessions. To try Nova's face: upload `tools/pod/assets/nova_face_ref.png` in
  "Create Avatar" (~4 h, uses one Trinity-2 generation) and paste the faceId into the page.
- **BeyondPresence:** open a free account (40 free S2V minutes), make an API key, and ask support whether a stylised (Pixar) character
  can be trained from a rendered clip. I did not do this: it needs a new account.
- **HeyGen LiveAvatar:** a free account gives 10 credits = 10 Lite minutes. Only worth it if the Simli and LemonSlice tests fail.
- **LemonSlice:** buy Starter ($8/month, card needed) to get API access, then upload Nova's image. I did not do this: it needs payment.

## QUESTIONS (voice-first rule: lips must never make the brain or turn-taking wait)
1. **Who plays her voice?** With a vendor, the vendor's stream plays her voice (in sync with the lips), so the OpenAI voice element in
   `shared/voice-first.js` (`t.audioEl`, line 47) must be muted. That is a change to the voice core. It only touches playback, not
   the brain. OK to make it (with the rule "vendor fails -> unmute at once + red banner")?
2. **Turn-taking clock.** OpenAI's `output_audio_buffer.started/stopped` (voice-first.js lines 109-111) fire when OpenAI plays,
   not when the child hears her (that is D later). The page could treat her as "done" while her last words are still coming out
   of the vendor. Should the page's her-start / her-stop and barge-in use the vendor's playback events instead? The brain itself
   never waits either way.
3. **HeyGen's ~1 s chunk advice** would make the lips wait for ~1 s of her voice, which is over the 800 ms budget. Is smaller chunks
   allowed by them? Only a test can tell.
4. **Simli and Nova's cartoon face:** their docs describe a "person" photo. If Trinity-2 rejects or distorts the Pixar face, Simli is
   out for Nova (even if D is fast).

## ONE recommendation
**Run `docs/lips-vendor/simli-delay-test.html` in Chrome today with the existing Simli account.** It costs $0, takes 2 minutes and gives the first
real D on our clock. If D <= 800 ms, upload Nova's face to Simli (4 h) and run it again with her face. If Simli's D fails, or it
can't take a cartoon face, the next step is LemonSlice Starter ($8): the only vendor that says animated faces work. Run the
same method on it (the page needs a small LemonSlice variant).

## Files
- `docs/lips-vendor/simli-delay-test.html`: the test page (self-contained, her voice embedded)
- `tools/lips-vendor/simli-delay-test.template.html`: the same page without the embedded voice (source)
- `docs/lips-vendor/her_voice_intro_16k.pcm`: her voice as raw PCM16 16 kHz mono (what is sent)
- No proof clip yet. It is made by the page when run.

## Sources
- Simli + OpenAI Realtime (dev.to): https://dev.to/simli_ai/how-to-build-low-latency-ai-video-avatars-for-real-time-interactions-5a7
- Simli JS SDK: https://docs.simli.com/api-reference/javascript.md · simli-client@3.2.0 typings on jsDelivr
- Simli WebSocket spec (SKIP, PLAY_IMMEDIATE): https://docs.simli.com/api-reference/websockets/peer_to_peer.md
- Simli LipsyncStream (legacy pure WebSocket, >= 250 ms chunks): https://docs.simli.com/api-reference/endpoint/LipsyncStream
- Simli audio format: https://docs.simli.com/api-reference/audio-info.md · Create avatar: https://docs.simli.com/api-reference/create-avatar.md · Trinity-2: https://docs.simli.com/api-reference/trinity-2.md
- Simli price (third party): https://o-mega.ai/agents/simli
- Provider comparison: https://medium.com/@ggarciabernardo/the-live-avatar-landscape-apis-transport-and-subjective-evaluation-of-10-leading-providers-5b5b6e8a54dc
- BeyondPresence: https://docs.bey.dev/integrations/speech-to-video.md · https://docs.bey.dev/learn/faqs · https://makerstack.co/reviews/beyond-presence-review/
- LiveAvatar: https://docs.liveavatar.com/docs/lite-mode/connectors/openai-realtime.md · https://docs.liveavatar.com/docs/lite-mode/lifecycle.md · https://docs.liveavatar.com/docs/credits-and-subscriptions · https://help.heygen.com/en/articles/12758866-liveavatar-faq
- LemonSlice: https://lemonslice.com/docs/websocket.md · https://lemonslice.com/pricing · https://docs.livekit.io/agents/models/avatar/plugins/lemonslice.md · https://lemonslice.com/cwm-1 (via skill lemonslice-cwm1-lessons)
