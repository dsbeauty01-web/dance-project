# How the big players order voice-to-voice, script and lips (2026-12-15)

Refael's question: lips are the hardest part, the script is what we want her to do, voice-to-voice is the base - in what order,
so that lips and script never disturb the voice? Sources: official docs only (links at the end).

## 1. What every official stack does (LiveKit, Pipecat, Tavus, Azure, NVIDIA ACE)

1. **ONE conversation engine is the boss.** It owns listening, turn-taking, interruptions and the brain (LLM or speech-to-speech).
   Tavus names it a layer of its own ("Conversational Flow ... decides when to speak and when to listen"); LiveKit calls it the session.
2. **The lips are a SINK after the voice.** The finished voice audio goes INTO the avatar, and the avatar sends voice + face out
   together, in sync. LiveKit: the session sends "its audio output to the avatar worker instead of to the room"; Pipecat: Simli
   "sits downstream of TTS" and receives the audio frames. The avatar never decides what she says or when.
3. **Interruption = clear the avatar's buffer**, nothing else (Pipecat: an InterruptionFrame clears Simli's audio buffer).
4. **The avatar must be up before the first word** (LiveKit `wait_for_join()`: "avoids a few seconds of audio with no video at the start").
5. **The script is conversation STATE inside the prompt**, not code that fights her answers. OpenAI's realtime guide: split the talk into
   phases, each with a goal, how to respond and a concrete "exit when"; on each phase change send a `session.update` with only that
   phase's instructions. Sample phrases are anchors, "DO NOT ALWAYS USE THESE EXAMPLES". Unclear audio: "Only respond to clear audio",
   ask again. LiveKit does the same with agents / tasks / handoffs.

## 2. What we did against this (Refael's play, 2026-12-15)

| Rule | Ours | Result |
|---|---|---|
| One boss | THREE bosses: the page (steps, its own lines), our brain (guards, kills), the voice model | two lines in one ms = two voices; "statue" then "I pick Energy" |
| Lips = sink | right shape (voice goes through the face machine), but the machine is a rented GPU in Romania through a proxy, zero playout buffer | flicker on cafe wifi |
| Interruption = clear | our guards kill and REMAKE her answer | 4 s name reply |
| Script = prompt states | page keyword lists judge the child ("Breathe" is not a game word) | Freeze lost |

**Correction of my own claim earlier today:** I said "voice should skip the lips". Wrong for real lips: every stack routes the voice
THROUGH the avatar so mouth and sound stay in sync. The real rule is: the avatar is a dumb, fast sink; nothing in between may change,
kill or race her speech.

## 3. The fixed order for every build (Nova light, Nova pro, Zara, clients)

1. **Voice-to-voice**: one engine (OpenAI Realtime) does listening + turn-taking + answers. Nobody else cancels or remakes.
2. **Script**: phases as prompt states (goal / say / exit when), swapped with `session.update`. Page game events (bar caught, song
   ended) are FACTS sent to her, not lines forced over her. Scripted words only through ONE queue (one mouth). [shared/voice-first.js]
3. **Lips**: a sink. Light = mouth drawn in the browser from her voice (no GPU). Pro = her audio into the lip engine, synced A/V out,
   up before her first word, buffer cleared on interruption. If the lip engine fails: the light mouth, never silence.

## 4. Ready engines that already work as a sink (plug into LiveKit / Pipecat)

Tavus (Phoenix face), HeyGen LiveAvatar, Simli, Anam, Hedra, Beyond Presence, bitHuman, Runway Characters, SpatialReal.
Our own Ditto pod stays only for the look we cannot buy; the per-minute prices are in RESEARCH-cheapest-quality-avatars-2026-12-07.

## Sources
- LiveKit virtual avatar overview: https://docs.livekit.io/agents/models/avatar.md
- LiveKit logic & structure (agents, tasks, workflows): https://docs.livekit.io/agents/logic.md
- LiveKit community, avatar flow: https://community.livekit.io/t/clarity-on-avatar-plugin-flows-text-audio-streaming/954
- Pipecat Simli service: https://docs.pipecat.ai/server/services/video/simli
- Tavus CVI overview: https://docs.tavus.io/sections/conversational-video-interface/overview-cvi
- Azure real-time avatar: https://learn.microsoft.com/en-us/azure/ai-services/speech-service/text-to-speech-avatar/real-time-synthesis-avatar
- OpenAI realtime prompting guide: https://developers.openai.com/cookbook/examples/realtime_prompting_guide
- NVIDIA ACE: https://docs.nvidia.com/ace/latest
