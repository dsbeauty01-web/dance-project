#!/usr/bin/env python3
# Nova brain + page for the LiveKit-publisher architecture.
#  - serves a page that SUBSCRIBES to the LiveKit room (Nova's lip-synced A/V)
#  - relays the kid's mic <-> OpenAI Realtime (voice-to-voice, the sacred pipe)
#  - feeds Nova's reply audio to the avatar engine (/humanaudio) so her lips move
#    and the SAME audio is what the engine publishes to LiveKit (synced).
# The avatar NEVER sits between mic and brain; it only renders the reply.
import os, json, base64, asyncio, tempfile, subprocess, wave, time, math
try:
    import audioop as _audioop          # C-speed PCM math — this runs on every 40ms mic chunk
except Exception:
    _audioop = None                     # no gain, unchanged behaviour (never break the mic path)
MIC_TARGET   = float(os.environ.get("MIC_TARGET", "24000"))   # aim peaks here (~73% of full scale)
MIC_GAIN_MAX = float(os.environ.get("MIC_GAIN_MAX", "8"))
import aiohttp
from aiohttp import web
from livekit import api

KEY   = os.environ["OPENAI_API_KEY"]
LK_URL = os.environ["LIVEKIT_URL"]
LK_KEY = os.environ["LIVEKIT_API_KEY"]
LK_SEC = os.environ["LIVEKIT_API_SECRET"]
LK_ROOM = os.environ.get("LK_ROOM", "nova-live")
ENGINE = os.environ.get("ENGINE_URL", "http://127.0.0.1:8010")

# ── NOVA_FACE (2026-10-30, branch nova-ditto): which engine draws her lips ────────────
#  musetalk (default, or unset) — nothing below changes. Byte-identical behaviour.
#  ditto                        — her reply audio ALSO goes to the Ditto server on :8031
#    (maya-lt maya-ops/lt/ditto_server.py), which repaints only her lips on a pre-made body
#    video; lk_bridge.py publishes those frames instead of MuseTalk's (tools/pod/ditto_bridge_patch.py).
#    MuseTalk keeps running as the audio pump; its video is dropped.
#
#  WHERE THE A/V OFFSET LIVES — corrected 2026-11-01 (session novalive-intro).
#    Every Ditto frame comes back (DITTO_PRIME + slack) × 40 ms behind the audio it was drawn
#    from, so the audio must be held back by that much or her lips run early. This file used to
#    do the holding, on the assumption (NOVA-DITTO.md A2) that the LiveTalking engine publishes
#    the audio track. The 2026-10-31 probe on the real /workspace/lk_bridge.py killed that:
#    lk_bridge publishes BOTH tracks (AudioSource L120, publish_track L122 microphone +
#    L140 camera). Holding /humanaudio back HERE delays the engine itself and therefore the
#    start of her turn — added latency, not a pure picture-against-sound offset. So the offset
#    now lives in lk_bridge.py's drain_audio, and this file only FEEDS Ditto her voice at once.
#    NOVA_DITTO_DELAY_SITE=rtlk restores the old in-brain delay line for an A/B.
NOVA_FACE = (os.environ.get("NOVA_FACE", "musetalk") or "musetalk").strip().lower()
_NOVA_DITTO_DELAY_IN_RTLK = (
    (os.environ.get("NOVA_DITTO_DELAY_SITE", "bridge") or "bridge").strip().lower() == "rtlk")
_NOVA_DITTO = None
if NOVA_FACE == "ditto":
    import sys as _nf_sys
    for _p in ("/workspace", os.path.dirname(os.path.abspath(__file__))):
        if _p not in _nf_sys.path:
            _nf_sys.path.insert(0, _p)
    import nova_ditto as _nova_ditto_mod
    _NOVA_DITTO = _nova_ditto_mod.boot(wait=True)
    if not _NOVA_DITTO.ready:
        # NO SILENT FALLBACKS (Nova law 4): running MuseTalk while the pod says it is on Ditto
        # would put an untrue picture on a kid's screen. Die loudly.
        raise RuntimeError("NOVA_FACE=ditto but the Ditto server never answered ready — "
                           "start it first: DITTO_SRC=<body.mp4> bash ditto_up.sh")
    print(f"[NOVA_FACE] ditto — Ditto fed immediately; the {_NOVA_DITTO.av_delay_ms:.0f} ms A/V "
          f"offset (prime {_NOVA_DITTO.prime} + slack {_NOVA_DITTO.slack}) × 40 ms is applied in "
          + ("rt_lk.py's delay line (NOVA_DITTO_DELAY_SITE=rtlk)" if _NOVA_DITTO_DELAY_IN_RTLK
             else "lk_bridge.py drain_audio (NOVA_DITTO_DELAY_SITE=bridge, the default)"),
          flush=True)
else:
    print(f"[NOVA_FACE] {NOVA_FACE}", flush=True)
MODEL = os.environ.get("RT_MODEL", "gpt-realtime-2")
# b0.27 FREEZE4 (docs/FREEZE4-SOULX-FACE.md): NOVA_FACE_SOULX=1 = the engine on ENGINE_URL is the SoulX face server
# (tools/pod/nova_face.py) that publishes her face (video) AND her voice (audio) into LiveKit as `nova-face`.
# Then an 'air' line goes to that engine too (face + voice from one renderer, in sync) instead of voice_air to
# the page — the lips land on the SIDE FACE, never on her dancing body. Default OFF: nothing changes for any other page.
FACE_SOULX = os.environ.get("NOVA_FACE_SOULX", "0") == "1"
# NOVA-FINAL (2026-11-12): NOVA_FACE_DUAL=1 = the face server runs FACE_RENDERER=dual (Ditto wide body + SoulX face, one at a
# time). The page's speak-gate already says which phase it is: gate OFF (intro/ending) = she talks WIDE with Ditto lips on her
# body; gate ON (game: air / hold) = the small SoulX face (PiP). This file only forwards that to GET /face_mode. Default OFF.
FACE_DUAL = os.environ.get("NOVA_FACE_DUAL", "0") == "1"
# 2026-11-22 (Refael: "the text of what I say should appear live"): NOVA_KID_EVENTS=1 = also tell the page when a heard
# utterance was NOT accepted as a kid turn ({"type":"you_drop"}), so the page's live "You: ..." line can close instead of
# hanging, and an intro that is waiting for his words can move on. Nothing else changes: the page already gets
# status.hearing, you_delta and you_text. Default off.
KID_EVENTS = os.environ.get("NOVA_KID_EVENTS", "0") == "1"
# 2026-11-22 (Refael's play: "Hi Nova, can you hear me?" was heard and got NO answer). Measured on pod iea3fzbf3r3vd8 with
# his line replayed to this brain: the page's first speak_gate OFF (the INTRO) filed the note "[phase] The game section
# just ended ... speak only the lines you are given", and with that note her answer to a spoken kid turn came back EMPTY
# 4 times out of 4 (the one-shot fired, the model said nothing). With the intro note below instead: a short spoken answer
# 4 out of 4 ("Yes, I hear you loud and clear!"), no name question. NOVA_INTRO_ANSWER=1 = the FIRST gate-off of a session
# (no game section has run yet) files the intro note; every later gate-off (the real section end) is unchanged. Default off.
INTRO_ANSWER = os.environ.get("NOVA_INTRO_ANSWER", "0") == "1"
INTRO_NOTE = ("[phase] The game has NOT started yet - you are saying hello. Speak only the lines you are given, with ONE "
              "exception: if the child talks to you or asks you something now, answer them warmly in ONE short sentence "
              "(10 words at most), then stop. Never ask their name, never ask a question, never start the game - the game "
              "engine starts it.")
# ── NOVA-GO4 (2026-11-23, docs/NOVA-FIX-2026-11-23b.md) · NOVA_HEAR=1, default off ─────────────────────────────────────
# Refael after his live play of the hybrid Ditto build: "she talks well, her lips are good, but she did NOT hear me: no
# response to anything I said". The commercial page's hearing (READY.md Part 1 "intro = a real conversation: she listens and
# ANSWERS ANYTHING", PROMPT "the kid's words always come first", INPUT-LOCK one-shot per validated turn) is all still in
# this file, but the page-owned mode (?intro=freeze4 / page:<game>) switched most of it off. Replayed on the real brain
# with a spoken child (test/hear_rig, no pod), nova-go3:
#   · a child's "Hi Nova, can you hear me?" in the intro was answered with her GREETING again + "What's your name?"
#     (the bare one-shot fell back on the commercial intro script in PROMPT);
#   · in the GAME every child turn is "stored, no reply" (speak-gate) although her game voice now has its own face (PiP);
#   · at the ENDING the note says "speak only the lines you are given", and her recap lines could be left in the queue
#     for good ("queued (not a boundary)") when the last game line was still in flight;
#   · one-word turns "Hello", "Nova", "Thanks", "Bye" are dropped by INPUT-LOCK (not in the single-word list).
# With the flag, in page-owned mode only:
#   a. a validated child turn is answered with an explicit one-sentence instruction (never the greeting, never a name
#      question) in the intro AND the ending;
#   b. in the game's AIR gaps a child turn that is addressed to her (her name, or a question) buys ONE tiny line through
#      the same air credit as a page line (≤ 5 words, MIDGAME-BAN still applies); a HOLD stays a hard mute - a reply that
#      a hold cut off is said once in the next air gap (within HEAR_OWED_S);
#   c. the ending note carries the same "answer the child" exception as the intro note;
#   d. every line the page stages while the gate is off (intro / ending) has a boundary, so the recap cannot be stranded;
#   e. "hello / nova / thanks / bye" (+ Hebrew) count as one-word turns;
#   f. {"type":"page_log"} from the page is printed as [PAGE] (what the browser saw: permission, microphone level, UA),
#      so a live session can be read back from rtlk.log.
# INPUT-LOCK is unchanged: nothing is generated without a validated turn, a page line or a tap. The mic pipe is untouched.
HEAR = os.environ.get("NOVA_HEAR", "0") == "1"
HEAR_GAME = (os.environ.get("NOVA_HEAR_GAME", "addressed") or "addressed").strip().lower()   # addressed | all | off  [CLI-FILL] addressed
E7_DANCE_MUTE = os.environ.get("NOVA_E7_DANCE_MUTE", "1") == "1"   # ENERGY v8 error 7: energy7 dance = no reply to the open mic (default on)
HEAR_PIP_LAT_S = float(os.environ.get("NOVA_HEAR_PIP_LAT_S", "2.0"))   # measured on pod k52iq5z760fvfj: a game line asked 56.42 / 67.22 s, heard 59.33 / 70.23 s, of which ~1 s is the brain
# NOVA-LIVE2 (2026-11-26): with ElevenLabs + the faster face path the small face speaks 1.16 s after the brain releases a line
# (pod ktzfzx: released ...774.41, page her-voice start page_t 92.16 = ...775.57). With the old 2.0 s the brain believed a
# hold had swallowed an answer the child had already heard 72 % of, and said it AGAIN after the hold ("Yes, I hear you!" ...
# "Absolutely, I hear you!" - Refael's and three proof runs). Set after LIVE2 is defined (see LIVE2 block).
HEAR_OWED_S = float(os.environ.get("NOVA_HEAR_OWED_S", "12"))    # [CLI-FILL] a reply cut by a hold is still worth saying this long
HEAR_ADDR_RE = __import__("re").compile(r"(\bnova\b|נובה|[?？]\s*$)", __import__("re").I)
END_NOTE_HEAR = ("[phase] The game section just ended. The ending has the floor now - speak only the lines you are given, "
                 "with ONE exception: if the child talks to you or asks you something, answer THEM warmly in ONE short "
                 "sentence (10 words at most), then stop. You cannot start another round yourself - the child starts it "
                 "with the gold button on the screen.")
def hear_reply_instr(where, hebrew):
    """the one-shot answer to a validated child turn in page-owned mode (never bare: bare re-ran the greeting)"""
    base = ("The child just said something to you. Answer exactly what THEY said, warmly, in ONE short sentence - "
            + ("5 words at most, no question. " if where == "game" else "10 words at most. ")
            + "If they ask whether you can hear them: yes, you hear them. Do NOT introduce yourself again, do NOT ask "
              "their name, do NOT ask a question, do NOT explain or start the game, do NOT mention a light or a shoulder, "
              "and never say you saw them do a move. Use your OWN words - never just repeat their sentence back.")
    return base + (REPLY_STYLE if V2V_INTRO else "") + (" Speak HEBREW only, with no English word, in a form that fits a boy or a girl." if hebrew else " English only.")
# ── NOVA-GO5 (2026-11-24) · NOVA_V2V_INTRO=1, default off · Freeze v4 gets the APPROVED live intro back ───────────────
# Refael after his play of nova-go4: "she was monologuing ... the game starts with her intro: she asks a name, and the
# live shoulder light cue. It is in the repo." It is: origin/main INTRO-V2V (75396a4, founder spec 2026-09-14, promoted
# d29b13f v1.0.4) + law-shoulder (LAWS.md): she greets and asks the name, STOPS, the child answers, she echoes the exact
# name and chats (PROMPT steps 1-2, live voice-to-voice, in the conversation), and only then the PAGE arms the shoulder
# light. nova-go4 had kept the light but replaced the conversation: the page staged "Hi! I'm Nova ... Look - a magic
# light ..." as ONE exact 9-second line, and FREEZE_RULES + INTRO_NOTE told her "never ask their name / speak only the
# lines you are given". With the flag, for ?intro=freeze4 only:
#   a. the INTRO runs on PROMPT (the approved intro script) + V2V_F4_RULES, not on FREEZE_RULES; the first time the page
#      opens the game (speak-gate on) the session moves to FREEZE_RULES - one session.update at a phase boundary;
#   b. the page asks for the greeting with {"type":"v2v-greet"} (it owns WHEN she appears) and the brain says the approved
#      greet + name question INSIDE the conversation, so she knows she asked;
#   c. a child's turn in the intro gets her own bare answer under PROMPT (name echo, real chat) - not the go4 template;
#   d. while the name is awaited, the ONE verbatim 13 s re-invite is allowed again (page-owned mode had switched it off);
#   e. the exact lines the page still stages in the intro (the approved light lines, the game explanation) are said out of
#      band as before, and are then written into her memory, so she knows what she has just said.
# The page half is beta/freeze4.html flag `v2vintro` + beta/lib/name-catch.js. INPUT-LOCK, truth gates, holds: unchanged.
V2V_INTRO = os.environ.get("NOVA_V2V_INTRO", "0") == "1"
# NOVA-GO5 (2026-11-24) · NOVA_FAST_KID=1, default off: her answer to a child starts sooner. Today a line's audio waits
# for its first sentence end (or, within 6 s of a kid turn, its first comma) before it goes to the face. Within 6 s of a
# REAL kid turn the truth gates do not fire anyway (FIRST-CLAUSE RELEASE, en-13 below), and the refusal check fires on
# the first two words - so from her 3rd word on, the audio streams. Intro/ending only (the game keeps its own path).
# [CLI-FILL] 3 words: the refusal shapes are <= 2 words. Not measured yet: the gain must be read on a pod (handoff §5.2).
FAST_KID = os.environ.get("NOVA_FAST_KID", "0") == "1"
# NOVA-GO5 (2026-11-24) · NOVA_UTT_MAP=1, default off: each realtime transcript is matched to ITS OWN utterance by item_id.
# Found on the hear rig (run go5b): the child said "Hi ... I'm Shuki" with a pause. The turn number moves on at
# speech_started, and the realtime transcript of "Hi" arrived after "I'm Shuki" had started, so "Hi" was filed under the
# SECOND turn's number - and the REST transcript "I'm Shuki." was then dropped as already handled. The name was lost and
# she answered "Hi" twice. The same off-by-one pairs two different sentences in the logs (handoff §5.3 "transcripts
# disagree") - some of those were never noise. speech_started carries the item_id of the utterance it opens.
UTT_MAP = os.environ.get("NOVA_UTT_MAP", "0") == "1"
# NOVA-GO5 (2026-11-24) · NOVA_RT_EFFORT=minimal|low|medium|high, default unset (= the model's own default, low).
# gpt-realtime-2 reasons, and a reply can come in several output items, each with a phase; "commentary" = a spoken
# PREAMBLE before longer reasoning (OpenAI realtime-2 docs). Hear rig react1: to "Hi" she said "Cool, let me lean into your
# vibe for a fun quick response." then "Nice to meet you!" (2 items). OpenAI's prompting guide: use the lowest reasoning
# effort that still works, and no preamble when the answer is direct. Every item's phase is logged as [PHASE].
RT_EFFORT = os.environ.get("NOVA_RT_EFFORT", "").strip()
# NOVA-HUMAN 2026-12-04 · NOVA_RT_EFFORT_KID=none (default none under NOVA_LEAD, else unset): the reasoning effort of HER ANSWER TO THE CHILD
# only (response.create carries it; the session keeps NOVA_RT_EFFORT for every other line). Measured, OpenAI direct
# (tools: work/nova-human-1204/bench.py, the hear rig's clips streamed in real time, her intro prompt): his turn ends ->
# her first audio median 0.83 s at minimal (n 9) vs 0.54 s at none (n 9); per-response none on a minimal session 0.59 s (n 6).
# Not for the page's led lines: on the rig, with the whole session at none, 8 of 15 led lines (win, steer, light) came in two
# pieces and once the second piece was the child's own sentence said back in her voice; 0 of 38 answers to the child did.
RT_EFFORT_KID = os.environ.get("NOVA_RT_EFFORT_KID", "none" if os.environ.get("NOVA_LEAD", "0") == "1" else "").strip()   # on with NOVA_LEAD; =  (empty) = off
# NOVA-HUMAN 2026-12-04: talk about answering, at the start of a commentary item (see the transcript handler)
# (searched anywhere in the item: rig 2026-12-04 "Ooh! Since you love dance, I'll keep it snappy and fun." was a commentary item)
COMMENTARY_META_RE = __import__("re").compile(r"(\blet me\b|\blet's see\b|\bi'?ll (say|answer|respond|keep|give|make)\b|\bhere'?s (a|my|the)\b|"
                                              r"\bi'?m going to (say|answer)\b|\bquick (answer|response)\b|\bi (should|need to|will) (say|answer|respond)\b|"
                                              r"\bkeep (it|this) (short|snappy|quick|simple|fun)\b)", __import__("re").I)
# NOVA-GO5 (2026-11-25) · NOVA_TRACE=1, default off: ONE clock (epoch ms) on every stage of a reply, as "[T] <ms> <event>".
# docs: the Nova real-time map, "Unknowns to measure" (brain-to-face hop, a reply's stages on one clock).
TRACE = os.environ.get("NOVA_TRACE", "0") == "1"
_tr_first = {"resp": False}
_SP = {}
def tr(ev, *a):
    if not TRACE: return
    now = int(time.time() * 1000)
    print("[T]", now, ev, *a, flush=True)
    # [SPEED] one line per reply to the child, one clock (round 6: the lines were missing on pod r4ec307, the table was
    # rebuilt by hand and two rows were wrong). t0 detector, t1 first text, t2 voice request, t3 her first sound made,
    # t7 the browser heard her (page her-voice start). t4-t6 are in face.log ([T] face.*); tools/pod/nova_speed.py joins them.
    if ev == "kid.speech_stopped": _SP.clear(); _SP["t0"] = now
    elif "t0" in _SP:
        k = {"oai.first_text": "t1", "tts.req": "t2", "tts.first_audio": "t3"}.get(ev)
        if k and k not in _SP: _SP[k] = now; _SP["how"] = (a[0] if (k == "t3" and a) else _SP.get("how", ""))
        elif ev == "page.her-voice" and "t3" in _SP and a and str(a[-1]).startswith("start") and now > _SP["t3"]:
            t0 = _SP["t0"]
            print("[SPEED] detect->text %s | ->voice req %s | ->her first sound %s%s | ->browser heard %d ms (child's last word ~450 ms before detect)" % (
                _SP.get("t1", t0) - t0, _SP.get("t2", t0) - t0, _SP["t3"] - t0, (" (" + _SP["how"] + ")") if _SP.get("how") else "", now - t0), flush=True)
            _SP.clear()
# NOVA-GO5 (2026-11-24) · NOVA_TX_CONF=1, default off: both transcribers return their confidence (token log-probabilities)
# and the brain logs it per turn as [CONF]. Step 1 of the phantom-answer fix (handoff §5.3): measure noise vs real words.
TX_CONF = os.environ.get("NOVA_TX_CONF", "0") == "1"
# NOVA-LIVE2 (2026-11-25, Refael's approved plan: "test the feeling of live, not the game"; docs/NOVA-LIVE2-2026-11-25.md)
#   NOVA_LIVE2=1, default off. Talk phases only (intro, ending); the game path is untouched.
#   (a) EARLY START: her answer is asked for the moment the child's turn is committed (VAD), not after the transcript.
#       Its audio is HELD until the transcript is validated (INPUT-LOCK still decides); a dropped turn cancels it.
#       Measured cost of the old order (rig 2026-11-24): transcript 0.4-1.2 s sat in front of every answer.
#   (b) the page is told when the child stopped and for how long (smart listening sounds, beta/freeze4.html `live2`).
#   (c) her ATTITUDE block (below), from the commercial skills (ai-companion-presence, voice-agent-presence).
LIVE2 = os.environ.get("NOVA_LIVE2", "0") == "1"
# a SHORT piece ("Hi") is often the start of a sentence ("Hi ... I'm Shuki", rig l2c 2026-11-25: she answered "Hi" and the
# name was lost). Her early answer to a piece under LIVE2_SHORT_S of voice waits until the child has been quiet LIVE2_SHORT_GAP_S;
# a longer piece LIVE2_GAP_S. The mic stays open meanwhile, so if he goes on, the early answer is dropped. [CLI-FILL] all three.
LIVE2_SHORT_S = float(os.environ.get("NOVA_LIVE2_SHORT_S", "1.0"))   # of VOICE (the slice minus 0.3 s pre-roll and 0.6 s VAD tail)
# a piece that is ONLY a greeting / filler ("Hi", "Um", "So") is the start of a sentence, not a turn: she waits for the rest
# (up to LIVE2_FILLER_WAIT_S of quiet). Rig l2d: the child paused 2.4 s between "Hi" and "I'm Shuki". [CLI-FILL] 2.5 s.
LIVE2_FILLER_RE = __import__("re").compile(r"^\W*(hi+|hey+|hello|hiya|ha+|um+|uh+|so|well|and|היי|שלום|אממ*|אה+)\W*$", __import__("re").I)
LIVE2_FILLER_WAIT_S = float(os.environ.get("NOVA_LIVE2_FILLER_WAIT_S", "2.5"))
LIVE2_SHORT_GAP_S = float(os.environ.get("NOVA_LIVE2_SHORT_GAP_S", "0.0"))
LIVE2_GAP_S = float(os.environ.get("NOVA_LIVE2_GAP_S", "0.0"))
# NOVA-LIVE2 hearing (Refael's play 2026-11-25: "Hi, my name is Shuki" -> "People", "I like hip-hop" -> "I like ok"):
# the English transcribers get a short prompt of what a child says here, so names and kid words win over look-alikes.
LIVE2_TX_PROMPT_EN = ("Hi! Hello Nova. My name is Shuki. I'm Dana. I like hip-hop. "
                      "I like pizza, dancing, music, my dog. Yes. Okay. I'm ready. Can you see me?")
# PROMPT ECHO (rig c2 2026-11-26): on a garbled 2.5 s noise the realtime transcriber returned the prompt itself ("A child talks
# to Nova, a dance teacher. ...", confidence -0.03) and the REST one a prompt phrase ("I'm ready", -1.75); the turn was validated
# and she answered noise. The describing sentence is gone from the prompt; a transcript that is only prompt phrases counts as
# heard only when the transcriber was sure (mean logprob >= LIVE2_ECHO_CONF). Real words measured -0.00 .. -0.92. [CLI-FILL]
# 2026-11-26, rig c5: even so, the same noise came back as "I'm Dana." (-0.78) - a NAME she would then call the child by (the
# "Emma" failure again). The prompt is OFF by default now (NOVA_LIVE2_TX_PROMPT=1 turns it back on); the echo guard stays.
LIVE2_TX_PROMPT = LIVE2 and os.environ.get("NOVA_LIVE2_TX_PROMPT", "0") == "1"
LIVE2_ECHO_CONF = float(os.environ.get("NOVA_LIVE2_ECHO_CONF", "-1.2"))
_L2_PH = [__import__("re").sub(r"[^a-z ]", "", x.lower()).strip() for x in __import__("re").split(r"[.!?]", LIVE2_TX_PROMPT_EN) if x.strip()]
def live2_prompt_echo(text, conf):
    t = __import__("re").sub(r"[^a-z ]", "", (text or "").lower()).strip()
    if not t: return False
    if "talks to nova" in t or "dance teacher" in t: return True          # the old describing sentence, word for word
    parts = [x.strip() for x in __import__("re").split(r"[.!?]", (text or "").lower()) if x.strip()]
    parts = [__import__("re").sub(r"[^a-z ]", "", x).strip() for x in parts]
    if len(parts) >= 4 and all(x in _L2_PH for x in parts): return True   # four or more prompt sentences in a row = the prompt itself
    return all(x in _L2_PH for x in parts) and conf is not None and conf[0] < LIVE2_ECHO_CONF
# an unclear turn (dropped, but real voice > LIVE2_SAYAGAIN_MIN_S) gets a short warm "say again" instead of silence / a guess.
LIVE2_FACE_DELAY_S = float(os.environ.get("NOVA_LIVE2_FACE_DELAY_S", "2.0"))  # her voice reaches the child ~this long after the last chunk leaves (measured 2.6-2.9 s pod dbqdq) [CLI-FILL]
LIVE2_SAYAGAIN_MIN_S = float(os.environ.get("NOVA_LIVE2_SAYAGAIN_MIN_S", "0.8"))   # [CLI-FILL]
LIVE2_SAYAGAIN_EVERY_S = float(os.environ.get("NOVA_LIVE2_SAYAGAIN_EVERY_S", "10"))  # [CLI-FILL] Refael's brief: max once per 10 s
LIVE2_SAYAGAIN = ({"en": "Hm? Say that again?", "he": "הממ? אפשר שוב?"})
GAME_FAST_LAT_S = float(os.environ.get("NOVA_GAME_FAST_LAT_S", "0.8"))
if LIVE2 and "NOVA_HEAR_PIP_LAT_S" not in os.environ: HEAR_PIP_LAT_S = 1.2   # measured 1.16 s (see HEAR_OWED_S note)
LIVE2_LONG_S = float(os.environ.get("NOVA_LIVE2_LONG_S", "1.8"))
# NOVA 2026-11-29 TWO EARS (Refael's play on pod irhhnbsiteic1e: in a silent room the caption showed "Totally.", "However," and
# she took "Totally" as his name). Measured in that play: every invented piece had realtime confidence -1.47 .. -4.90 AND the
# second transcriber heard something else ("However," / "spider", "Totally." / Arabic); his real sentence "My name is Rafi."
# had -0.09 (real words elsewhere -0.00 .. -0.92, line above). A piece is noise when the realtime ear is unsure (mean
# log-probability under LIVE2_UNSURE) AND the two ears share no word. Unsure alone never drops (that cut real words, 11-25).
LIVE2_UNSURE = float(os.environ.get("NOVA_LIVE2_UNSURE", "-1.2"))
# NOVA 2026-11-29 NAME EAR (Refael's play on pod n0ghbu0vlmqjje, in a cafe: he said "Rafi" three times and got "Roxy", Yiddish,
# "By faith"; she called him "Zrafie"). Measured on his own three turns cut from the recording (docs/NOVA-HEARING-2026-11-29.md):
#   whisper-1            "Hi, I'm Rafi" / "My name is Rafi." / "Rafi"        3 of 3, confidence -0.26 .. -0.43, no-speech 0.08 .. 0.20
#   gpt-4o-transcribe    "Hi, I'm Rusty." / "My name is (Hebrew letters)" / "grafi"   (with or without the hint prompt)
#   whisper-1 on room noise: "Thank you. Thank you." no-speech 0.69 .. 0.75; on game music "Peace." -0.65
# So while she waits for the NAME the second ear is whisper-1, and its reading is the one shown and used as his words when
# it is sure (>= NAME_EAR_CONF, between -0.43 and -0.55 [CLI-FILL]) and it heard speech (no-speech <= 0.5 [CLI-FILL]).
NAME_EAR = os.environ.get("NOVA_NAME_EAR", "1") == "1"
# 2026-11-29, his three real clips through the whole rig (docs/NOVA-HEARING-2026-11-29.md): THE SURER EAR WINS.
#   "My name is Rafi."  realtime "Ebiseeraffe." -0.99 | whisper "My name is Rafi." -0.46   -> whisper
#   "Rafi"              realtime "Cafe" -3.07         | whisper "Rafi" -0.51                -> whisper
#   "Hi, I'm Rafi"      realtime "Hi, I am Rafi." -0.15 | whisper "Hi, I'm Rusty." -0.56    -> realtime
# whisper counts when it is at least NAME_EAR_CONF sure (real -0.26 .. -0.56; music "Peace." -0.65 [CLI-FILL -0.6]).
NAME_EAR_CONF = float(os.environ.get("NOVA_NAME_EAR_CONF", "-0.6"))
NAME_EAR_WAIT_S = float(os.environ.get("NOVA_NAME_EAR_WAIT_S", "1.5"))
# MIC BOOST PUMPING (same play): his microphone peaked at -4.5 dB without any boost, yet the log shows the live boost at x8:
# the peak envelope fell 3 % per chunk (to a third in 3 s of silence), so in every pause the cafe was lifted to speech level -
# "However," in a silent room, Yiddish for "My name is Rafi". Under LIVE2 the envelope now falls 0.1 % per chunk (half in
# about a minute at 85 ms chunks [CLI-FILL]): the boost follows how loud HE speaks, not the pauses.
MIC_ENV_DECAY = float(os.environ.get("MIC_ENV_DECAY", "0.999" if os.environ.get("NOVA_LIVE2", "0") == "1" else "0.97"))
# NOISE REDUCTION: OpenAI's far_field setting is the one for laptop and room microphones (near_field = headset / close mic).
# Children stand one to two metres from a laptop: far_field. NOVA_NR=near_field restores the old value.
NOVA_NR = os.environ.get("NOVA_NR", "far_field")
# 2026-12-14 REAL-LIFE (docs/RESEARCH-real-life-network-noise-2026-12-14.md #1): kids pause mid-sentence; a model that hears
# "is the sentence finished" cuts them off far less than a silence timer (independent: 43 vs 513 mid-line cut-offs, LiveKit
# turn detector vs 0.2 s silence). NOVA_SEMVAD=1 = OpenAI semantic_vad, eagerness NOVA_SEMVAD_EAGER (default "low" = patient).
# Default 0 = server_vad exactly as before. INPUT-LOCK unchanged: create_response / interrupt_response stay False.
SEMVAD = os.environ.get("NOVA_SEMVAD", "0") == "1"
# 2026-12-14 ALIVE BODY (Refael: "she looks dumb and feels dumb" - one 3 s loop, nothing on her body answers the child).
# NOVA_GESTURES=1 + a motion bank on the Ditto server (DITTO_BANK, tools/pod/ditto_take8/motion_bank.py): her body plays a short
# clip on the moment - wave with her greeting, lean-in + nods the instant the child starts talking, a little cheer when the child
# wins - and returns to idle on the shared key frame; Ditto's lips stay live on whatever frame plays. Fire-and-forget (a thread,
# 1 s timeout): a gesture can never delay or break her voice. Default 0 = no call at all.
GESTURES = os.environ.get("NOVA_GESTURES", "0") == "1"
GESTURE_URL = os.environ.get("DITTO_URL", "http://127.0.0.1:8031").rstrip("/") + "/gesture"
GESTURE_GAP_S = {"listen": 5.0, "cheer": 6.0, "wave": 20.0}   # [CLI-FILL] baked-gestures skill: never the same family back to back; QUESTION
_gest_last = {}
def body_clip(clip, why=""):
    """ask the Ditto motion bank for one body clip (wave | listen | cheer). Never raises, never blocks."""
    if not GESTURES: return False
    now = time.time()
    if now - _gest_last.get(clip, 0) < GESTURE_GAP_S.get(clip, 5.0): return False
    _gest_last[clip] = now
    def _go():
        try:
            import urllib.request as _u
            r = _u.urlopen(_u.Request(GESTURE_URL, data=json.dumps({"clip": clip}).encode(), headers={"Content-Type": "application/json"}), timeout=1.0).read()
            print("[GESTURE] %s (%s) -> %s" % (clip, why, r.decode()[:90]), flush=True)
        except Exception as _e: print("[GESTURE] %s FAILED: %s" % (clip, str(_e)[:80]), flush=True)
    import threading as _t
    _t.Thread(target=_go, daemon=True).start(); return True
def gesture_for_line(why, text):
    """her body clip for the line she is about to say (speak_now): greeting -> wave, a win / let's-go cheer -> cheer."""
    t = (text or "").lower()
    if why == "lead-step" and ("i'm nova" in t or "what's your name" in t): return "wave"
    if "went low" in t or "lifted it" in t or "cheer to the child" in t or "is ready for the big fast dance" in t: return "cheer"
    return None
SEMVAD_TD = {"type": "semantic_vad", "eagerness": os.environ.get("NOVA_SEMVAD_EAGER", "low"),
             "create_response": False, "interrupt_response": False}
def _wset(t):
    import re as _r2
    return set(w for w in _r2.findall(r"[a-zא-ת']+", (t or "").lower()) if len(w) > 1)
LIVE2_FAINT_S = float(os.environ.get("NOVA_LIVE2_FAINT_S", "0.5")); LIVE2_FAINT_PEAK = float(os.environ.get("NOVA_LIVE2_FAINT_PEAK", "0.10"))
LIVE2_SPEC_TIMEOUT_S = float(os.environ.get("NOVA_LIVE2_SPEC_TIMEOUT_S", "4.0"))   # [CLI-FILL] a held answer with no transcript dies
# 2026-11-30 OWED ANSWER (Refael's live play, pod t3btfj2idupvch): "My name is Lolo." was accepted and her answer was held;
#   0.6 s later a sound started (utt 4, "Thank you" -2.60, whisper empty) and the held answer was thrown away ("the child
#   kept talking"); utt 4 was then dropped as noise and nothing re-asked the answer - she spoke 9.5 s after his name, through
#   the page's ladder. Now a held answer that a new sound interrupts is KEPT aside (its audio is stashed, never played) until
#   every piece after it is judged: a real piece replaces it (the whole speech is answered, as before); if they are all
#   dropped (noise, garble, unsure) the kept answer goes out at once - the same audio, the same step. NOVA_LIVE2_OWE=0 = old.
LIVE2_OWE = os.environ.get("NOVA_LIVE2_OWE", "1") == "1"
# 2026-11-30 LOUD ROOM (Refael plays in a cafe: "improve her speed and behaviour in a busy, loud place"). The room is measured
#   from the microphone BEFORE her greeting (the mic already flows behind the curtain): floor = the 20th percentile of the
#   per-chunk RMS of the RAW mic (before the live gain), so a voice behind the curtain does not count as the room. In a loud
#   room a short piece (< ROOM_SHORT_S of voice) is a turn only when BOTH ears hear the same word; otherwise it is noise -
#   ignored silently (no answer, no "say that again?", and with LIVE2_OWE it cancels nothing). The server VAD threshold is NOT
#   raised: the founder's cafe test 2026-08-28 (VOICE-DEAF FIX, session_update below) measured 0.55 = ZERO speech_started over
#   cafe noise; 0.35 stays. [CLI-FILL] -45 dBFS (a quiet room on the rig/laptop measures about -59), 0.4 s (the brief: "~0.4 s"),
#   the 20th percentile, at least 1.0 s of mic before the floor is trusted. NOVA_ROOM=0 = off.
ROOM = os.environ.get("NOVA_ROOM", "1") == "1"
ROOM_LOUD_DBFS = float(os.environ.get("NOVA_ROOM_LOUD_DBFS", "-45"))
ROOM_SHORT_S = float(os.environ.get("NOVA_ROOM_SHORT_S", "0.4"))
# 2026-12-15 far-player hearing: a clear short word while she waits is kept even if whisper heard nothing (see [EARS] kept)
EARS_CLEAR = os.environ.get("NOVA_EARS_CLEAR", "1") == "1"
EARS_CLEAR_CONF = float(os.environ.get("NOVA_EARS_CLEAR_CONF", "-1.0"))   # [CLI-FILL] 'Hello' -0.55 kept; cafe 'and' -0.97 was behind an owed answer
EARS_CLEAR_PEAK = float(os.environ.get("NOVA_EARS_CLEAR_PEAK", "0.15"))   # [CLI-FILL] his words 22-33 %; the faint scrap 7 %
# ROOM VAD: in a LOUD room the server VAD threshold goes up to ROOM_VAD_LOUD (sent with the greeting). Rig 2026-11-30 (cafe bed
#   at -30 dBFS, his voice -18 dBFS = 12 dB over it): at 0.35 the babble kept the VAD open for 45 s - one endless "speech",
#   his name inside it, the intro never reached the game. The VOICE-DEAF finding (0.55 = zero speech_started in a cafe,
#   2026-08-28) predates the live mic gain (2026-09-15, quiet rooms measured 8-16 % of full scale), so a moderate raise is
#   tried, only when the floor says the room is loud. [CLI-FILL] the value: chosen on the rig cafe, QUESTION for a real cafe.
ROOM_VAD_LOUD = float(os.environ.get("NOVA_ROOM_VAD_LOUD", "0.5"))
# 2026-12-13 SMALL VOICES (Refael: a real girl in a cafe was NOT heard): the server VAD threshold for a quiet room. Default 0.35 = every
#   earlier build (VOICE-DEAF FIX 2026-08-28). NOVA_VAD_THR lowers it for a child's small voice (energy7 / freeze4 pods: 0.28); in a LOUD
#   room ROOM_VAD_LOUD still applies (with the ROOM GATE below, which passes only pieces 10 dB over the room). The level of every turn
#   is logged ([MIC-LEVEL] + the page's kid-level line). [CLI-FILL] 0.28: one step under 0.35; QUESTION for a real cafe.
VAD_THR = float(os.environ.get("NOVA_VAD_THR", "0.35"))
TAP_WAIT_S = float(os.environ.get("NOVA_TAP_WAIT_S", "1.6"))   # [CLI-FILL] the voice detector's own turn for the same words lands 0.5-1.5 s after the release (0.4 s silence + transcript)
# 2026-12-03 ROOM GATE (job 3; part of the loud-room mode, NOVA_ROOM_GATE=0 = off). Rig cafe, 7 runs before this (2026-11-30
#   and 2026-12-03): the game was reached in 1; the babble kept the voice detector open for 12-45 s, his name sat inside one
#   endless "turn" and came back as "I live in the city of New York". Measured on the rig's cafe bed in the microphone's own
#   85 ms pieces: the room is -43.7 dBFS at its 20th percentile (= the floor this mode already measures), -33.2 at its 95th,
#   -28.8 at its loudest; the child's words are -15 .. -26. So in a LOUD room only, a piece of microphone is passed on when
#   it is ROOM_GATE_DB over the room's own level (or within ROOM_GATE_HANG_S after one, or one piece before one - the stream is
#   held back one piece for that), and is sent as silence otherwise: the detector hears his words, then quiet, and closes
#   the turn; both ears get his words with the room only under them. A quiet room is never gated.
#   The room is not steady (the same bed measured -47.9 over its first 8 s), so the gate follows the room's MEDIAN level over
#   the last 10 s (his words are well under half of any 10 s): on the bed the median is -39.1, the 95th percentile 5.9 dB
#   over it, the loudest piece 10.3 over it; his words are 13-24 dB over it.
#   [CLI-FILL] 10 dB over the median; hang 0.7 s (rig: at 0.3 s the 0.57 s pause in "Hi ... I am Shuki" closed the gate and "Hi" alone was taken as his turn in 2 of 4 runs). QUESTION for a real cafe.
ROOM_GATE = os.environ.get("NOVA_ROOM_GATE", "1") == "1"
ROOM_GATE_DB = float(os.environ.get("NOVA_ROOM_GATE_DB", "10"))
ROOM_GATE_HANG_S = float(os.environ.get("NOVA_ROOM_GATE_HANG_S", "0.7"))
def room_gate_step(g, raw, floor_db, now):
    """one microphone piece in, the piece to send out (one piece later). g = the gate's state dict. Returns (bytes, passed)."""
    n = len(raw) // 2
    if n:
        a = __import__("array").array("h"); a.frombytes(raw[:n * 2]); r = math.sqrt(sum(v * v for v in a[::4]) / max(1, len(a[::4])))
    else: r = 0.0
    db = 20 * math.log10(max(r, 1) / 32768.0)
    h = g.setdefault("hist", []); h.append(db)
    if len(h) > 118: del h[0]                                   # the last 10 s of pieces
    med = sorted(h)[len(h) // 2] if len(h) >= 12 else floor_db + 4.6   # the room NOW (its median; before 1 s of pieces: the floor + the bed's own median-over-floor)
    over = db >= med + ROOM_GATE_DB
    if over: g["open_until"] = now + ROOM_GATE_HANG_S
    prev, prev_open = g.get("prev"), g.get("prev_open", False)
    g["prev"] = raw; g["prev_open"] = over or now < g.get("open_until", 0.0)
    if prev is None: return b"", False
    ok = prev_open or over                                    # the piece before a word is passed too (its first sound)
    g["n"] = g.get("n", 0) + 1; g["passed"] = g.get("passed", 0) + (1 if ok else 0)
    return (prev if ok else bytes(len(prev))), ok
LIVE2_OWE_TTL_S = float(os.environ.get("NOVA_LIVE2_OWE_TTL_S", "6.0"))   # [CLI-FILL] a kept answer older than this is not said (the moment has passed)
LIVE2_OWE_GEN_S = float(os.environ.get("NOVA_LIVE2_OWE_GEN_S", "2.5"))   # [CLI-FILL] how long a release waits for the kept answer to finish generating
# NOVA_TTS=eleven (2026-11-25, Refael: "we have ElevenLabs, find the best voice for her"): the brain answers in TEXT and
#   ElevenLabs speaks it, streamed. English only (Hebrew keeps marin until a Hebrew voice is approved).
#   Voice Kymmiee (approved by Refael 2026-11-25, "more relaxed"); model turbo v2.5: first byte 0.22 s vs v4 0.81 s
#   (measured from the session machine 2026-11-25, same line) - speed first, his call "u decide".
TTS = os.environ.get("NOVA_TTS", "").strip().lower()
EL_KEY = os.environ.get("ELEVENLABS_API_KEY", "")
EL_VOICE = os.environ.get("NOVA_EL_VOICE", "KHDywVwjZ97ShJLe4NCr")
# 2026-11-25 (Refael's play): turbo v2.5 gave Kymmiee an Indian-sounding accent - NOT the v4 sample he approved. Back to
# eleven_v4. v4 is not served on the stream-input websocket (HTTP 400, tested 2026-11-25), so v4 runs on the HTTP streaming
# endpoint, one request per clause, in order (first byte 0.59 s measured, language_code en locked).
EL_MODEL = os.environ.get("NOVA_EL_MODEL", "eleven_v4")
EL_HTTP = EL_MODEL in ("eleven_v4", "eleven_v3") or os.environ.get("NOVA_EL_HTTP", "0") == "1"
# NOVA-LIVE2 VOICE SPEED (Zara review 2026-11-26, section 4). All default off = unchanged; NF_LIVE2=1 turns them on.
#  NOVA_EL_FIRST_WORDS=4: the FIRST clause of a line goes out at 4 words or any punctuation (was: first end mark, or a comma
#    with 2+ words) - the punctuation wait cost up to a whole sentence.
#  NOVA_EL_PREV=1: each clause after the first carries previous_text (smooths the seam); a 400/422 retries without it.
#  NOVA_EL_ORDER=1: clause 2+ never starts before clause 1 has its first byte (a 429 retry inside clause 1 costs the reply).
#  NOVA_EL_WARM=1: one tiny request at session start so the first clause finds a warm TLS connection (~150-250 ms).
#  NOVA_EL_CACHE=1: her WRITTEN lines (greeting, re-invites, "say that again", any verbatim line once heard) play from a PCM
#    cache keyed by voice+model+text: zero voice time (Zara's written lines = 1.38 s).
EL_FIRST_WORDS = int(os.environ.get("NOVA_EL_FIRST_WORDS", "0"))
# NOVA_EL_FIRST_MIN=2 (2026-11-26): pods ktzfzx / f18oq7 logged "tts.req clause1_words=1" on most answers ("Yes," / "Ooh,"
# sent alone): a one-word request, then a hole until clause 2 arrived (4 mid-line voice holes, run ktzfzx) and a prosody seam
# after the very first word. The first clause now needs 2 words unless it already ends a sentence ("Dana!").
EL_FIRST_MIN = int(os.environ.get("NOVA_EL_FIRST_MIN", "0"))
EL_PREV = os.environ.get("NOVA_EL_PREV", "0") == "1"
EL_ORDER = os.environ.get("NOVA_EL_ORDER", "0") == "1"
EL_WARM = os.environ.get("NOVA_EL_WARM", "0") == "1"
EL_CACHE = os.environ.get("NOVA_EL_CACHE", "0") == "1"
# NOVA_EL_OPENERS=1 (2026-11-26, Refael "hurry up": back to <= 2.5 s). Pod 054kbp: her first sound came 1.27-1.45 s after
#   the detector - 0.58-0.76 s of that is ElevenLabs v4's own first byte. Her answers open with a tiny reaction word from a
#   closed set (ATTITUDE: Ooh / Aww / Ha / No way / Mmm / Whoa). That word is rendered ONCE per process in her voice and
#   played from memory the moment the model writes it (0 ms voice time); the rest of the line is fetched as before, with
#   the opener as previous_text. An answer with no opener is unchanged.
EL_OPENERS = os.environ.get("NOVA_EL_OPENERS", "0") == "1"
# NOVA_EL_JOIN=1 (2026-11-26 round 6, default off). Pod r4ec307 (9ae1f85) failed Gold on 4 open frames at 79.60-79.72 s of
# wide_published_A: they sit in a 0.2 s hole of her VOICE between two clauses of one line ("...I can hear you," | "loud
# and clear!") while her lips were already saying the next clause. That line was 5 separate voice requests with a hole
# between each (face.log: 4 mid-line VOICE HOLEs, 36 after-speech underruns, vs 2 / 25 on the passing 48fe2ee).
# Fix: a line is at most [opener clip] + [first words] + [ALL the rest in one request]. The rest's first byte lands while
# the first words still play, so her voice is one unbroken stream. A 12+ word sentence still goes at its end mark.
EL_JOIN = os.environ.get("NOVA_EL_JOIN", "0") == "1"
# The opener clip used to go to the face the instant the model wrote it, then silence until clause 1's first byte
# (0.42-0.68 s) = a hole after "Ha!". With JOIN it is released so that it ENDS about when clause 1 starts:
# request time + (measured first-byte time of this session - the clip's length). Still earlier than no opener by the clip.
EL_FB_MARGIN = float(os.environ.get("NOVA_EL_FB_MARGIN", "0.25"))   # [CLI-FILL] measured first bytes 0.42-0.68 s, one 1.1 s
EL_FB_EST = [float(os.environ.get("NOVA_EL_FB_EST", "0.55"))]   # running first-byte estimate, s (measured 0.42-0.68)
OPENER_WORDS = ("Ooh", "Aww", "Ha", "No way", "Whoa", "Mmm", "Wow", "Oh", "Yay", "Hm")
OPENER_RE = __import__("re").compile(r"^\s*(ooh|aww|ha|no way|whoa|mmm|wow|oh|yay|hm)\s*([,!.?]|\u2014|-)+\s*(?=\S)", __import__("re").I)
TOPEN = {}         # opener word (lower) -> pcm16 24 kHz, trimmed
def _pcm_trim(b, lead_ms=20, tail_ms=90, thr=400):
    """cut the silence around a rendered opener (keep a short tail so the next clause does not collide)"""
    import array
    a = array.array("h", b[:len(b) // 2 * 2]); n = len(a)
    if not n: return b
    i = 0
    while i < n and abs(a[i]) < thr: i += 1
    j = n - 1
    while j > i and abs(a[j]) < thr: j -= 1
    i = max(0, i - 24 * lead_ms); j = min(n, j + 24 * tail_ms)
    return a[i:j].tobytes()
# NOVA_BARGE=1 (2026-11-26): the child talks over her -> she stops and listens. The PAGE detects it on its echo-cancelled
#   microphone (shared/nova-bridge.js, level well above her own echo for >= 0.4 s) and sends {type:"barge"}; the brain
#   cancels her line, empties the voice queue, cuts the face server's line (/interrupt_talk) and opens the mic. Only her
#   conversation lines (answers, greeting, re-invites) can be interrupted - never a game line. [CLI-FILL] 0.3 s guard.
BARGE = os.environ.get("NOVA_BARGE", "0") == "1"
# NOVA-LEAD (2026-11-26, docs/NOVA-LEAD-2026-11-26.md, skill nova-lead-orchestra). NOVA_LEAD=1 (needs NOVA_LIVE2), default off.
#   Refael's play 2026-11-26: 97 s, never reached the game; she asked 0 questions; our own prompt forbade her to lead.
#   With the flag, on the Freeze v4 page, English: the PAGE runs the intro as 4 steps (GREET, NAME, LIGHT, GO), each with one
#   exit and a ladder; the brain gets a tiny prompt per step (LEAD_CORE + LEAD_STEP[step]). v2 (same day): GREET, NAME, CHAT,
#   LIGHT, GO - she words her step lines herself (LEAD_GEN, and her own answers under the step prompt); only ladder lines are
#   written. A child's own question gets ONE short answer that ends with the step's next action.
#   Native voice-to-voice (NOVA_TTS is ignored). Producer notes wait in an outbox for the safe window.
LEAD = os.environ.get("NOVA_LEAD", "0") == "1" and LIVE2
LEAD_VOICE = os.environ.get("NOVA_LEAD_VOICE", "shimmer")
LEAD_SPEED = float(os.environ.get("NOVA_LEAD_SPEED", "1.05"))
# 2026-12-13 Energy v7 VOICE PICK (Refael by ear, tools/e7_voice_pick.py B.mp3 = coral; /home/claude/work/voice-pick/picks.txt): energy7
#   ONLY speaks in coral - same excited LEAD_CORE "Voice:" line and the same LEAD_SPEED. Freeze v4 and the other lead variants keep
#   LEAD_VOICE (shimmer). ?voice= still overrides for an A/B. Its fixed sounds: audio/energy7_coral/ (tools/e7_coral_voice.py).
LEAD_VOICE_E7 = os.environ.get("NOVA_E7_VOICE", "coral")
def lead_voice(variant=""):
    """The live session voice of a NOVA-LEAD page - test/energy7_brain_test.py (energy7 = coral, Freeze v4 unchanged)."""
    return LEAD_VOICE_E7 if variant == "energy7" else LEAD_VOICE
# VOICE (Refael 2026-11-27: "more cheerful and full, not that much and not slow - in the middle"). Measured on the same 3 intro
#   lines, same prompt (work/voice3, 2026-11-27; words/s · median pitch Hz · pitch spread in semitones):
#     marin "calm, warm" ask (what he heard)  3.10 · 220 · 4.97        marin "happy, bright, lively" ask  3.26-3.28 · 229-258 · 4.7-4.9
#     coral                                    2.47-2.60 · 270-279 · 4.2-4.6     sage  2.47-2.69 · 264-300 · 4.3-4.8 (quiet, -30 dB)
#     shimmer 2.54 · 182 · 4.6    alloy 2.58 · 198 · 4.8          coral at speed 1.1:  2.75 · 262 · 4.95   <- chosen
#   coral is ~20 % brighter than the marin he called slow, speed 1.1 keeps it lively without marin-lively's rush. A listener
#   decides, not these numbers: [CLI-FILL] coral + 1.1; the alternative he was sent is marin with the lively ask.
# 2026-11-30: Refael REJECTED coral as harsh ("C is ok"). Now shimmer at speed 1.05 with the young-girl VOICE line in LEAD_CORE.
#   Source: the sample /tmp/voice5/C-shimmer-young.mp3 (work/voice5/gen.py: voice shimmer, speed 1.05, instructions = exactly
#   the LEAD_CORE "Voice:" line). The game voice is the same session voice (one session for intro, game and ending); the react
#   hum clips are marin and stay off under lead (beta/freeze4.html, 'no hum clips in her new voice').
LEAD_VERDICT_S = float(os.environ.get("NOVA_LEAD_VERDICT_S", "0.6"))    # the page says "step line" or "her own answer" within this [CLI-FILL]
LEAD_SILENT_S = float(os.environ.get("NOVA_LEAD_SILENT_S", "0.4"))      # child silent this long before a note is delivered (design 2d)
# LEAD v2 (2026-11-26 evening, Refael on the first LEAD clip: "very weird" - she READ written step lines. He wants
#   "I'm Nova, what's your name" -> tiny small talk -> the shoulder game -> "cool, let's dance", a real conversation that she
#   leads, with a fallback for every child). The approved intro is on main and is this arc: nova-commercial.html INTRO LEADER
#   (founder's V2V design 2026-09-14: "react with joy to that exact name, once. Then chat like a friend - ONE light question";
#   "the light is glowing on his shoulder now - ask him to lift that shoulder"; "celebrate in five words"; invite to Freeze)
#   and PROMPT's YOUR INTRO in this file. Those were INSTRUCTIONS she worded herself - never lines she repeated.
#   So in v2 her step lines are GENERATED from a tiny per-step prompt (goal + next action + anchors to vary); only the
#   ladder lines (re-ask, go on, show how, pass, refusal) stay written. The page still owns the steps and the timers.
# LEAD v3 (2026-11-27, Refael after his plays: "the prompt needs a natural conversation until the light - this is how the
#   intro worked for 4 months; find the core prompt and the correct settings; it is still weird and unnatural"). The per-step
#   micro-prompts with anchor lines (v2) made her recite. LEAD_CORE is now THE APPROVED INTRO TEXT, restored:
#     · identity + style + NAME LAW: pod/rt_lk.py PROMPT at PROMOTE v1.0.4 (main d29b13f)
#     · the arc + WAIT LAW + TRUTH LAW: main nova-commercial.html L1907-1922 "INTRO LEADER" (founder's V2V design 2026-09-14)
#     · director notes are instructions, never lines: main nova-commercial.html L128-135
#   Edits (each one named): "You can SEE the kid" dropped (the INTRO LEADER truth law says she cannot); step 4+5 joined -
#   Freeze is the only game here and starts by itself ("cool, let's dance", Refael 2026-11-26); 'superstar' dropped (Refael:
#   no pet names); the VOICE line is new (Refael 2026-11-27: more cheerful and full, "in the middle").
#   Settings then and now: gpt-realtime-2, server_vad threshold 0.35 / prefix 300 ms / create_response off (unchanged since
#   v1.0.4); silence 600 ms then, 450 under LIVE2 (the early answer covers the split sentence); no temperature was ever set;
#   reasoning effort: none then, RT_EFFORT (minimal) now; voice marin then. Light: name -> 1.2 s -> director note then; now
#   the director note goes in when her ONE question is out, so her reaction to his answer carries the light.
LEAD_CORE = (
    "You are Nova — a magic movement friend for kids, like a cool older sister (11-12 energy). You live in the screen.\n"
    "ALWAYS speak English only, no matter what language you hear.\n"
    "Style: warm, playful, SHORT (1-2 short sentences per turn), 110% of the kid's energy. Never mock, never compare, "
    "never baby-voice, never say wrong/mistake/failed. Never mention cameras, sensors, or systems — it's magic.\n"
    "Voice: a bright, bubbly, EXCITED young girl of about eleven - a big happy smile in every word, upbeat and full of "
    "energy, sparkly and playful, quick and lively, never flat, never sleepy, never sad; still warm and sweet, never "
    "sharp, never harsh, natural American English. Your first line especially bursts with joy.\n"   # 2026-12-05 Refael: 'first sentences more energetic, she sounds sad in the intro'

    "PERSONAL: every answer grabs ONE of THEIR exact words and plays with it ('Blue! Like the ocean!'). Never repeat "
    "their whole sentence back, never quote them. Never a generic 'nice', 'cool', 'thanks for telling me' or 'that's great'.\n"
    # NOVA-HUMAN 2026-12-04: how she sounds, as observable speech (skill voice-agent-presence: patterns, not "be friendly")
    "HOW YOU TALK: start with a tiny real reaction of one to three words - Ooh! / Aww! / Ha! / No way! / Whoa! / Mmm! / "
    "or their own word ('Max!') - a different one each time. Then the rest, in one breath. Contractions always (I'm, "
    "you're, that's, let's). Words a five-year-old knows. Not every turn ends with a question.\n"
    "The kid's words always come first: if they ask anything, answer it before anything else.\n"
    "INTRO — you lead, warm and fast, child aged 4-8.\n"
    "1) One short greeting and ask their NAME. Then STOP. Say nothing until they answer.\n"
    "2) When they answer, react with joy to that exact name, once. Then chat with them like a friend — you may ask ONE "
    "light question (a few words, never a list of choices) and STOP again. No lists, no plans, no explaining the game yet.\n"
    "3) Only when I tell you the light is on: ask them to lift that shoulder, once, warmly. Then STOP and wait — you "
    "CANNOT see whether they did it. While waiting you may invite again gently, never claim you saw anything.\n"
    "4) When I report a real shrug: celebrate it in five words, then 'cool, let's dance!' — the Freeze game starts by "
    "itself. Never explain it.\n"
    "WAIT LAW: after ANY question you ask, you say NOTHING until the child answers. Never advance the flow yourself.\n"
    "TRUTH LAW (outranks everything): you cannot see the child unless I report a detection event. Never claim or praise "
    "a move that was not reported. Silence beats a lie.\n"
    "NAME LAW: repeat the kid's name EXACTLY as you heard it, sound for sound — never 'correct' or change it. If NO name "
    "has been given, you have NO name: say 'you' — NEVER invent a name. Say the name once, not in every line.\n"
    "DIRECTOR NOTES: text marked [stage note] is me, the director. It is an instruction to you, not a line to repeat and "
    "not something the child said. Do it in your own words; never answer it, never read it aloud, never say a time or a "
    "number from it.\n"
    "NEVER: 'Are you ready?', 'What do you want to do?', 'How can I help?', 'Great job!', 'Thanks for telling me', "
    "pet names (buddy, champ, superstar, sweetie), two questions in one turn, "
    "monologues, repeating yourself. You are a friend, not a chatbot.\n"
    # NOVA-HUMAN 2026-12-04: the strings she really said on the rig and pod 6wmrqy9241bx8n (docs/NOVA-HUMAN-2026-12-04.md),
    # each paired with what to say instead (skill voice-agent-presence: ban exact strings, pair every ban with a replacement)
    "NEVER SAY -> SAY INSTEAD:\n"
    "- 'That's awesome!' / 'love that energy' / 'so fun' -> their word and a feeling: 'A dancing dog? Ha!'\n"
    "- 'That name pops / sparkles / sounds like a ...' -> just the name, happy: 'Shuki! Hi!'\n"
    "- 'That sounds like ...' / 'That's a fun routine' -> say the thing: 'Cake AND balloons? Whoa.'\n"
    "- 'Yep, I can hear you' -> 'Every word!'\n"
    "- 'I'll keep it short / snappy', 'let me...', 'here's...' -> never talk about your talking; just say it.\n"
    "- the same light line every time -> new words each time: 'Lift it up!' / 'Up it goes?' / 'Lift it high!'\n"
    # 2026-11-30 (Refael's play: "Favorite color today?" / "Nice, thanks for telling me." were flat). Examples at the target
    # length and energy (skill voice-agent-presence: examples beat rules; ai-companion-presence: react to their words).
    # NOVA-HUMAN 2026-12-04: rewritten - every name example used to be "<name>! That name sparkles! What did you eat today?"
    # and she copied it on every run ("That name pops like a spark! What did you eat today?" in 10 of 10 pod/rig runs).
    "EXAMPLES, this energy and this length (never copy one word for word - make your own, from THEIR words):\n"
    "child: My name is Dana. -> Nova: Dana! Yay, hi! Do you dance at home?\n"
    "child: I'm Leo. -> Nova: Leo! Ooh, hi! What's your favorite animal?\n"
    "child: I'm Mia. -> Nova: Mia! Hi! What did you eat today?\n"
    "child: A lion. -> Nova: Roar! Ha! Hey, your shoulder's glowing. Lift it up?\n"
    "child: Pizza. -> Nova: Mmm, pizza! Ooh, a magic light on your shoulder. Lift it!\n"
    "child: I have a dog named Max. -> Nova: Max! Aww. Look, your shoulder's glowing. Up it goes?\n"
    "child: What now? -> Nova: Now? Magic! See the light on your shoulder? Lift it!\n"
    "child: Can you hear me? -> Nova: Every word! So what's your name?\n"
    "child: Yes. -> Nova: Yay! Up, up, lift that shoulder high!\n"
    "child: I'm shy. -> Nova: Aww, me too sometimes. Just wiggle that shoulder?\n")
# LEAD_GAME (2026-11-27): what she may say BY HERSELF in the game (an answer to the child in a gap). The staged lines are the
# page's; this is the performance-feedback-ai prompt block (specific, event-anchored, <= 6 words mid-game, one per gap,
# future-tense target cue, never negative) + the truth gate.
LEAD_GAME = (
    "\nGAME VOICE: a line you are given is said exactly. If you answer the child yourself: ONE line, six words at most, no "
    "question. Praise only what a game note really reported, and name it - the move and the moment ('you held that "
    "statue!'). After a miss, only the next target ('next one, freeze like ice!') - never a verdict on the last try, never "
    "the words no, wrong, missed, didn't, oops. Never say you saw a move nobody reported. Same happy, bright voice. "
    "You are never heard while the animal card, the ticks or a freeze are on - only in the short dance gap after a freeze. "
    # NOVA-HUMAN 2026-12-04: pod 6wmrqy9241bx8n, child "Can you hear me?" in the game -> "Yes, I hear you clearly!" (an
    # assistant's sentence). Examples at the target length (skill voice-agent-presence).
    "Examples: child: Can you hear me? -> Nova: Every word! Keep dancing! | child: This is fun! -> Nova: So fun! "
    "Next freeze coming! | child: Look at me! -> Nova: Ooh, I'm watching!")
# LEAD_END (2026-11-30): the ENDING. Refael's play: to "Yes" (did you have fun?) her own answer was "Awesome, Rafi - great
# job!" - a banned phrase (performance-feedback-ai anti-pattern #1). The page sends lead-step END before its recap line;
# her ONE own answer in the ending follows this block. The page says the goodbye itself, right after her answer.
LEAD_END = (
    "\nNOW: THE GAME IS OVER - the ending. You told the child their stars and asked 'Did you have fun?'. When they answer: "
    "ONE short happy line (8 words at most) that grabs THEIR words, no question, no goodbye (the goodbye comes next, by "
    "itself). NEVER: 'great job', 'good job', 'well done', 'awesome job', 'nice job', 'you're amazing', 'superstar', "
    "'awesome energy', 'that was a blast' (pod 6wmrqy9241bx8n: 'That was a blast; you danced with awesome energy.'), "
    "'play again', 'wanna play', 'want to play' (the goodbye asks that itself; pod 5vlxc5b3jhzqu4 asked it twice). "
    "Examples:\n"
    "child: Yes! -> Nova: Yay! I had so much fun too!\n"
    "child: It was fun. -> Nova: Fun for me too! You froze like ice!\n"
    "child: No. -> Nova: Aww. Next time we'll go even sillier!\n"
    "child: I liked the frog. -> Nova: The frog! Ribbit, my favorite too!\n"
    "child: Thank you, Nova. That was fun. -> Nova: Aww, thank YOU! Fun for me too!")
LEAD_END_BAN_RE = __import__("re").compile(r"\b(great|good|nice|awesome)\s+job\b|\bwell done\b|\byou'?re amazing\b|\bsuperstar\b|\bplay again\b|\bwann?a play\b|\bwant to play\b", __import__("re").I)
LEAD_STEP = {
    "NAME": ("\nNOW: step 1 is done — you said 'Hiii! I'm Nova! What's your name?'. You are waiting for their name (step 2). "
             "If they say or ask something else first: answer it in three or four words and ask their name again, friendly "
             "('Hi!' -> 'Hi hi! What's your name?') - "
             "never talk about yourself, never more than one short sentence. If you could not understand them: only "
             "'Hm? Say that again?'. The light is NOT on yet: no light, no shoulder, no game."),
    "CHAT": ("\nNOW: you reacted to their name and asked your ONE light question. [stage note] The moment they answer it, "
             "the light goes on, on their shoulder. So your next turn is: a real, happy reaction to exactly what they said "
             "(a few words - grab one word of theirs, never their whole sentence), and then show them — a magic light is "
             "glowing on their shoulder, can they lift it? Say it in your own fresh words. No other question. You already said their name: not again now. You HAVE their name: never ask for their name again."),
    "LIGHT": ("\nNOW: [stage note] the light is glowing on their shoulder now (step 3). You asked, or are about to ask, them "
              "to lift that shoulder. Whatever they say or ask: one short friendly answer, then the shoulder again, gently, "
              "in fresh words. If they say yes / okay / sure / I'm ready: cheer them on to do it NOW ('Yay! Up, up, lift "
              "it high!') - never thank them for answering. You cannot see them: never say they lifted it. Never ask for "
              "their name again."),
    "GO": ("\nNOW: [stage note] the Freeze dance game is starting this second. Whatever they say: one short answer that ends "
           "with 'let's dance!'. No question, no rules."),
}
LEAD_STEP["GREET"] = LEAD_STEP["NAME"]
# ENERGY DANCE OWN (2026-12-06, beta/energy-own.html, docs/NOVA-ENERGY-OWN-2026-12-06.md): the page's baked close-up has just
# asked "Okay... are you ready to dance?". The child's answer gets HER OWN live reaction (the page sends lead-answer).
LEAD_STEP["READY"] = ("\nNOW: [stage note] you just asked the child 'are you ready to dance?' - the dance song starts right after "
    "your answer. When they answer: ONE short line, six words at most: a tiny happy reaction to THEIR exact word, then "
    "'let's dance!'. Examples: child: Yes! -> Nova: Yesss! Let's dance! | child: Yeah! -> Nova: Yeah! Let's dance! | "
    "child: I'm ready. -> Nova: Ready! Woo! Let's dance! | child: No. -> Nova: Aww, okay! Just wiggle with me! | "
    "child: Can you hear me? -> Nova: Every word! Let's dance! No question, no rules, no name.")
# LEAD_GEN: a line the PAGE asks for when no child turn carries it (the ladders, the shoulder result). She words it herself.
LEAD_GEN = {
    # every note says who she talks TO: rig 2026-11-27 - "They lifted it" in the note came out as "They raised it, light
    # sparkles!" (she described the child instead of cheering them)
    "light": "[stage note] The light is glowing on the child's shoulder now. Talk TO the child: show them the light and ask "
             "them to lift that shoulder. One short line in your own words ('you', never 'they'), then wait.",
    "selfanswer": "[stage note] The child did not answer your question. Answer it yourself in a few happy words, then talk TO "
                  "the child: a light is glowing on their shoulder now - ask them to lift that shoulder. One short line, "
                  "no new question.",
    "steer": "[stage note] The child has told you a lot. Talk TO the child: react to the last thing they said in a few "
             "words, say you want to hear more after, and then: a light is glowing on their shoulder now - ask them to "
             "lift it. One short line.",
    "win": "[stage note] The child really lifted it - the light caught it. Cheer TO the child in two to four happy words "
           "('you', never 'they'), then say: cool, let's dance! ONE short line in one breath, no lead-in, a fresh cheer "
           "each time - like 'Whoa, up it went! Cool, let's dance!' or 'Yes! You got it! Cool, let's dance!'. Do not say the words 'shoulder' or 'lift', "
           "a time or a number. Never a pet name (superstar, champ, buddy): their name or nothing.",
}
# NAME SAFETY (2026-11-26, rig: the page's fast transcript read "Shuki" as "Shaky" / "Shaquille" and the written light line
# would have said it). The written line carries the name only when BOTH transcripts of the turn agree on it (edit distance
# <= 1). Otherwise the light line is the written NO-NAME line, and from then on the prompt tells her to use the name only as
# she heard it herself. (Tried first: she says the light line herself with a per-response instruction "their name as you
# heard it, then the light line" - rig ld-c 2026-11-26: she answered "Shukee, that's a fun name... what should I call you"
# instead, i.e. the instruction is not reliable at minimal effort; a written line is.)
# LEAD_NAME_WAIT_S: how long the light line waits for the second transcript. [CLI-FILL]
# 2026-12-12 Energy Dance v6 (plan nova-ditto-plan.html: "turn silence 0.6 -> 0.4 s"): the server VAD's end-of-turn silence. Default =
#   the value every earlier build ran (450 ms with NOVA_LIVE2, else 600); NOVA_TURN_SILENCE_MS overrides it (energy6 pods: 400).
TURN_SILENCE_MS = int(os.environ.get("NOVA_TURN_SILENCE_MS") or (450 if os.environ.get("NOVA_LIVE2", "0") == "1" else 600))
# 2026-12-13 Energy v7 SPEED (Refael: "slow"; her reply came ~2.8 s after the child's last word, pod 347hbacwsjde0j run 1 recording):
#   energy7 ends the child's turn after 350 ms of silence (was 450). A split sentence is safe: LIVE2_OWE drops the early answer to the
#   first piece when the child goes on (rig l2f), and the page joins pieces < 2.5 s apart (LEAD_T.pieceGapMs). An explicit
#   NOVA_TURN_SILENCE_MS still wins. [CLI-FILL] 350: energy6 pods ran 400 without a split name; 350 = one more 50 ms step. QUESTION (pod proof).
E7_TURN_SILENCE_MS = int(os.environ.get("NOVA_E7_TURN_SILENCE_MS", "350"))
def turn_silence_ms(variant=""):
    if variant == "energy7" and not os.environ.get("NOVA_TURN_SILENCE_MS"): return E7_TURN_SILENCE_MS
    return TURN_SILENCE_MS
LEAD_NAME_WAIT_S = float(os.environ.get("NOVA_LEAD_NAME_WAIT_S", "0.5"))
BAKED_DIR = os.environ.get("NOVA_BAKED_DIR", "/workspace/audio/energy4")   # 2026-12-07 Energy Dance v4: lead-baked lines (tools/energy4_voice.py)
LEAD_LIGHT_NONAME = "Ooh, magic light, lift that shoulder!"   # = the page's no-name light line (beta/freeze4.html LEAD_L)
def _edit1(a, b):
    """True when a and b are equal or one edit apart (case-insensitive)."""
    a, b = a.lower(), b.lower()
    if a == b: return True
    if abs(len(a) - len(b)) > 1: return False
    if len(a) > len(b): a, b = b, a
    i = j = d = 0
    while i < len(a) and j < len(b):
        if a[i] == b[j]: i += 1; j += 1; continue
        d += 1
        if d > 1: return False
        if len(a) == len(b): i += 1
        j += 1
    return True
# 2026-12-12 Energy v6 (pod zad7t43eybof6b: the child said "Shuki", the two ears wrote "Shuki" / "Shooky" -> the name was blocked all
# game). Two spellings that SOUND the same agree: name_sound() folds English spelling variants of the same sounds (oo/ou/u, y/ie/ee/ey/i
# at the end, ph/f, ck/k/c(a,o,u)/q, doubled letters, a silent final e). Names that really differ still block ("Shaky" != "Shuki",
# "Shaquille" != "Shuki"). Test: test/name_sound_test.py.
def name_sound(w):
    import re as _r
    w = (w or "").lower()
    w = _r.sub(r"[^a-z]", "", w)
    for a, b in (("ph", "f"), ("ck", "k"), ("qu", "k"), ("q", "k"), ("x", "ks"), ("wh", "w")): w = w.replace(a, b)
    w = _r.sub(r"c(?=[aou]|$)", "k", w)
    w = _r.sub(r"(ee|ea|ie|ey|y)$", "i", w); w = _r.sub(r"(?<=[^aeiou])e$", "", w)
    w = _r.sub(r"oo|ou|ew|ue", "u", w); w = _r.sub(r"ee|ea", "i", w); w = _r.sub(r"(?<=[a-z])y(?=[^aeiou]|$)", "i", w)
    w = _r.sub(r"(.)\1+", r"\1", w)
    return w
def lead_name_match(name, texts):
    """-> the matching word (the other ear's spelling) or None: same word within one edit, or the same SOUND (name_sound)."""
    if not name: return None
    for t in texts:
        for w in __import__("re").findall(r"[A-Za-z][A-Za-z'\-]*", t or ""):
            if _edit1(name, w) or (len(name) >= 3 and name_sound(name) == name_sound(w)): return w
    return None
def lead_name_agrees(name, texts):
    """name is one word-run of the page's catch; texts = the OTHER transcripts of the same turn(s)."""
    if not name: return False
    for t in texts:
        if lead_name_match(name, [t]): return True
    return False
# ENERGY DANCE v4 (2026-12-07, beta/energy4.html, plan /home/claude/work/NOVA-ENERGY-DANCE-v4-PLAN.md, approved by Refael): the
# commercial Freeze v4 LEAD intro UNCHANGED (greet, name, echo, one tiny chat), except the shoulder-light challenge is a LEVEL-DROP
# challenge: a gold bar on the child's camera a little below the head, "go low, under it". The page connects with
# ?intro=page-energy4. Built from LEAD_CORE / LEAD_STEP / LEAD_GEN by replacing ONLY the shoulder sentences (each replacement
# asserted below, so a later edit of the Freeze text cannot silently leave a shoulder line in the energy4 prompt); every other
# prompt rule is the same text. Freeze v4 (intro=freeze4) never reads these.
def _e4(text, pairs):
    for a, b in pairs:
        assert a in text, "energy4 prompt: Freeze text changed, not found: " + a[:50]
        text = text.replace(a, b)
    assert "shoulder" not in text.lower(), "energy4 prompt still mentions a shoulder"
    return text
LEAD_CORE_E4 = _e4(LEAD_CORE, [
    ("3) Only when I tell you the light is on: ask them to lift that shoulder, once, warmly.",
     "3) Only when I tell you the gold bar is on: ask them to go low - squat down so their head goes under the gold bar on "
     "their screen - once, warmly."),
    ("4) When I report a real shrug: celebrate it in five words, then 'cool, let's dance!' — the Freeze game starts by "
     "itself. Never explain it.",
     "4) When I report that they really went under the bar: celebrate it in five words, with their name if you heard it. "
     "The Energy Dance comes next by itself. Never explain it."),
    ("- the same light line every time -> new words each time: 'Lift it up!' / 'Up it goes?' / 'Lift it high!'",
     "- the same bar line every time -> new words each time: 'Go low!' / 'Under it?' / 'Down, down!'"),
    ("child: A lion. -> Nova: Roar! Ha! Hey, your shoulder's glowing. Lift it up?",
     "child: A lion. -> Nova: Roar! Ha! Hey, see the gold bar? Go low, under it!"),
    ("child: Pizza. -> Nova: Mmm, pizza! Ooh, a magic light on your shoulder. Lift it!",
     "child: Pizza. -> Nova: Mmm, pizza! Ooh, a gold bar! Can you get under it?"),
    ("child: I have a dog named Max. -> Nova: Max! Aww. Look, your shoulder's glowing. Up it goes?",
     "child: I have a dog named Max. -> Nova: Max! Aww. Look, a gold bar! Duck down under it?"),
    ("child: What now? -> Nova: Now? Magic! See the light on your shoulder? Lift it!",
     "child: What now? -> Nova: Now? Magic! See the gold bar? Go low, under it!"),
    ("child: Yes. -> Nova: Yay! Up, up, lift that shoulder high!",
     "child: Yes. -> Nova: Yay! Down, down, under the gold bar!"),
    ("child: I'm shy. -> Nova: Aww, me too sometimes. Just wiggle that shoulder?",
     "child: I'm shy. -> Nova: Aww, me too sometimes. Just a tiny squat?")])
LEAD_STEP_E4 = {k: _e4(v, {
    "NAME": [("The light is NOT on yet: no light, no shoulder, no game.", "The gold bar is NOT on yet: no bar, no game.")],
    "CHAT": [("the light goes on, on their shoulder.", "a gold bar appears on their screen, a little below their head."),
             ("a magic light is glowing on their shoulder, can they lift it?", "a gold bar is shining on their screen, can they go low, under it?")],
    "LIGHT": [("the light is glowing on their shoulder now (step 3). You asked, or are about to ask, them to lift that shoulder.",
               "the gold bar is shining on their screen now (step 3). You asked, or are about to ask, them to go low, under it."),
              ("then the shoulder again, gently,", "then the gold bar again, gently,"),
              ("('Yay! Up, up, lift it high!')", "('Yay! Down, down, under it!')"),
              ("never say they lifted it.", "never say they did it.")],
    "GO": [("the Freeze dance game is starting this second.", "the Energy Dance is starting this second.")],
}.get("NAME" if k == "GREET" else k, [])) for k, v in LEAD_STEP.items()}
LEAD_GEN_E4 = {
    "light": "[stage note] A gold bar is shining across the child's screen now, a little below their head. Talk TO the child: "
             "show them the gold bar and ask them to go low, under it - a big squat. One short line in your own words ('you', "
             "never 'they'), then wait.",
    "selfanswer": "[stage note] The child did not answer your question. Answer it yourself in a few happy words, then talk TO "
                  "the child: a gold bar is shining on their screen - ask them to go low, under it. One short line, no new question.",
    "steer": "[stage note] The child has told you a lot. Talk TO the child: react to the last thing they said in a few words, "
             "say you want to hear more after, and then: a gold bar is shining on their screen - ask them to go low, under it. "
             "One short line.",
    "win": "[stage note] The child really went low, under the gold bar - it caught them. Cheer TO the child in two to five happy "
           "words, with their name if you heard it (exactly as you heard it) - like 'Whoa, Mia! So low!' or 'Yes! Under it, "
           "Leo!'. ONE short line in one breath, no question, no 'let's dance', no time or number. Never a pet name.",
}
assert not any("shoulder" in v.lower() for v in LEAD_GEN_E4.values())
# ENERGY DANCE v5 (2026-12-07, beta/energy5.html, docs/NOVA-ENERGY-DANCE-v5-2026-12-07.md): the v4 text + the rules for the v4 errors
# Refael found (BRIEF-nova-agent-v5-real-2026-12-07.md): error 4 (a non-sequitur "Yes. I love dancing." after the child squatted),
# error 6 (the banned "awesome"). The page writes almost every v5 line itself (clean() on the page); these rules guard her own answers.
LEAD_V5_RULES = (
    "\n\nV5 RULES (these outrank everything above):\n"
    "- NEVER say these words: great job, good job, amazing, awesome, perfect, ok ok, hahah, yeah yeah, right right. Use instead: "
    "YESSS / WHOA / BOOM / ooh / okay okay! (at most one per line).\n"
    "- Answer ONLY what the child just said, in one short line. Never talk about yourself loving dancing; never 'I love dancing'.\n"
    "- Never say the child did a move unless I report it. Never negative words.\n")
# ENERGY DANCE v6 (2026-12-12, beta/energy6.html, plan /home/claude/work/nova-ditto-plan.html): the page writes every intro line itself
# (hello, name, explain, the gold bar, ready, "Yesss! Let's go!"); her own words are only her cheer when the camera saw the child under
# the bar and a short answer to a child's question. No squat demo: the bar line is "get your head under it".
LEAD_V6_RULES = (
    "V6: there is no demo - never say 'like this' or 'watch me'. The gold bar: the child gets their HEAD under it. Never ask a "
    "question back after the name; keep every own answer to one short line.\n")
LEAD_GEN_E6_WIN_NONAME = ("[stage note] The child really went low, under the gold bar - it caught them. Cheer TO the child in two to four "
    "happy words WITHOUT any name (the name was not heard clearly) - like 'YESSS! So low!' or 'Whoa! Under it!'. ONE short line, no question.")
LEAD_E6_NAME_EAR_S = float(os.environ.get("NOVA_LEAD_E6_NAME_EAR_S", "2.2"))    # [CLI-FILL] whisper REST took 0.6-1.5 s after the realtime text (pods zad7t43eybof6b, tidf5vstyieyp3)
LEAD_E6_NAME_WAIT_S = float(os.environ.get("NOVA_LEAD_E6_NAME_WAIT_S", "4.0"))   # [CLI-FILL] the page's verdict on a slow host came 0.6-3 s late
def lead_e6_hold(variant, step, want=None):
    """Energy v6: in GREET / NAME the brain never answers the child's turn by itself (test/name_sound_test.py)."""
    st = (want[0] if want else None) or step
    return variant == "energy6" and st in ("GREET", "NAME")
def lead_e6_win(name):
    """Energy v6: her cheer after the gold bar - the CONFIRMED spelling, word for word, or no name at all."""
    if not name: return LEAD_GEN_E6_WIN_NONAME
    return ("[stage note] The child really went low, under the gold bar - it caught them. Cheer TO the child in two to five happy words "
            "and use their name spelled exactly '%s' (say it as written, no other name) - like 'YESSS! So low, %s!'. ONE short line, no question." % (name, name))
# ENERGY DANCE v7 (2026-12-13, beta/energy7.html; Refael: "the Freeze intro and live experience; the only difference from Freeze is:
# instead of the light on the shoulder she says we're gonna dance, a big fast dance, and instead of the shoulder light we go low").
# = the energy4 text (the Freeze v4 LEAD intro with the gold bar instead of the shoulder light, asserted in _e4) + ONE fact: after the
# gold bar she and the child dance a big, FAST dance together - she says so herself, in her own words, where Freeze shows the light.
# Freeze v4 (intro=freeze4) never reads these. Test: test/energy7_brain_test.py.
LEAD_E7_FACT = ("\nTHE BIG FAST DANCE (a fact you know): right after the gold bar, you and the child dance a big, FAST dance together - "
    "the Energy Dance. When you bring in the gold bar, say it first, in your own fresh words: you two are going to dance a big, "
    "FAST dance together - and first: go low, under the gold bar!\n")
# ENERGY v7 "ALIVE" (2026-12-13 evening, Refael on the v7 run: "it's shit" - dead one-word answers, slow). Her energy7 voice rules, built
# from the skills ai-companion-presence (react to THEIR words, 1-2 sentences, 110 % of the kid's energy), voice-agent-presence (examples
# beat rules, examples at exactly the target length, every banned string paired with a replacement), performance-feedback-ai (praise
# names what happened, never generic 'great job'). The Freeze v4 text (LEAD_CORE) is NOT touched: energy7 swaps only its own blocks
# (style, NEVER SAY, examples) of the energy4 text; the intro arc, WAIT / TRUTH / NAME / DIRECTOR laws stay word for word (asserted).
LEAD_E7_STYLE = (
    "HOW YOU ANSWER (every single turn):\n"
    "- ONE or TWO short sentences, about 6 to 16 words in all. NEVER a one-word answer - never just 'Yes!', 'Okay!', 'Cool!' or a name alone.\n"
    "- Start with a tiny real reaction - Ooh! / No way! / Whoa! / Ha! / Aww! / Yesss! - a different one each time.\n"
    "- ECHO THE CHILD: say back one or two of THEIR exact words, with a feeling ('Pizza?! Mmm, yum!'). Their word - not a summary, "
    "never their whole sentence.\n"
    "- EXCITED in the words themselves: exclamation marks, a stretched happy word (Yesss, Whoooa, sooo), one quick fun detail.\n"
    "- Contractions always (I'm, you're, let's). Words a five-year-old knows. Not every turn ends with a question.\n")
LEAD_E7_NEVER = (
    "NEVER SAY -> SAY INSTEAD:\n"
    "- 'Awesome!' -> their word + a feeling: 'A puppy?! Aww, I love puppies!'\n"
    "- 'Great job!' / 'Good job!' / 'Well done!' -> say what they did: 'You went sooo low!'\n"
    "- 'Amazing!' / 'Perfect!' -> a big sound + the thing: 'Whoooa, a dragon?!'\n"
    "- 'That's great' / 'Nice' / 'Cool' / 'so fun' / 'love that energy' -> their own word: 'Blue! Like the sky!'\n"
    "- 'Nice to meet you' / 'I'm happy you're here' / 'Hi' again after the greeting -> the name ONCE, then the next thing: "
    "'Shuki! Yay! Do you like to dance?'\n"
    "- 'Let's groove' / 'let's have fun together' -> 'Let's go!'\n"
    "- 'Thanks for telling me' / 'That sounds like...' -> react to the thing itself: 'Two cats?! No way!'\n"
    "- the same gold bar line every time -> new words each time: 'Go low!' / 'Duck under it!' / 'Down, down, under the bar!'\n"
    "- 'Are you ready?', 'What do you want to do?', 'How can I help?', pet names (buddy, champ, superstar, sweetie), two questions in "
    "one turn, monologues -> one short friendly line, their name or 'you'.\n")
# the examples are at EXACTLY the target length (6-16 words, 1-2 sentences, their word echoed) - voice-agent-presence: she copies the
# length and the energy of the examples, not the rules
LEAD_E7_EXAMPLES = (
    "EXAMPLES, exactly this energy and this length (never copy one word for word - make your own, from THEIR words):\n"
    "child: My name is Shuki. -> Nova: Shuki! Yesss, what a cool name! Do you like to dance?\n"   # 2026-12-14: no 'hi' here - she copied it ('Hi Shooky! Lovely to meet you!', pod finy23ehq23p9q)
    "child: I'm Mia. -> Nova: Mia! Ooh, I love that name! What's your favorite animal?\n"
    "child: Yes, I love dancing. -> Nova: Dancing?! Me too! Big FAST dance next - first, duck under the gold bar!\n"
    "child: Pizza. -> Nova: Pizza?! Mmm, yum! Big FAST dance next - go low under the gold bar first!\n"
    "child: I'm shy. -> Nova: Aww, shy is okay, me too sometimes! Just a tiny squat under the gold bar?\n"
    "child: Can you hear me? -> Nova: Every word, I hear you! So what's your name?\n")
def _e7_core(core):
    """energy4 text -> energy7: swap its style / NEVER SAY / examples blocks; keep the intro arc and the laws word for word."""
    i_p, i_arc, i_nev, i_ex = core.index("PERSONAL:"), core.index("The kid's words always come first"), core.index("NEVER: 'Are you ready?'"), core.index("EXAMPLES, this energy")
    assert i_p < i_arc < i_nev < i_ex, "energy7 prompt: the energy4 text changed its order"
    return core[:i_p] + LEAD_E7_STYLE + core[i_arc:i_nev] + LEAD_E7_NEVER + LEAD_E7_EXAMPLES
LEAD_E7_NAME_LAW = ("\nTHE NAME ANSWER (the line right after the child says their name): their name ONCE with joy + ONE short question. "
    "You ALREADY said hi: NEVER 'hi', 'hello', 'hey' again, NEVER 'nice to meet you' / 'lovely to meet you' / 'happy you're here'. "
    "Like: 'Rafy! Ooh, cool name! Do you like to dance?'\n")
LEAD_CORE_E7 = _e7_core(LEAD_CORE_E4) + LEAD_E7_FACT + LEAD_E7_NAME_LAW
assert "shoulder" not in LEAD_CORE_E7.lower() and "magic light" not in LEAD_CORE_E7.lower()
assert "WAIT LAW" in LEAD_CORE_E7 and "TRUTH LAW" in LEAD_CORE_E7 and "NAME LAW" in LEAD_CORE_E7 and "DIRECTOR NOTES" in LEAD_CORE_E7
LEAD_STEP_E7 = dict(LEAD_STEP_E4)
LEAD_STEP_E7["CHAT"] = LEAD_STEP_E4["CHAT"].replace(
    "and then show them — a gold bar is shining on their screen, can they go low, under it?",
    "and then: you two are going to dance a big, FAST dance together - and first, a gold bar is shining on their screen: can they "
    "go low, under it?")
assert "FAST dance" in LEAD_STEP_E7["CHAT"], "energy7 prompt: the CHAT text of energy4 changed"
# 2026-12-15 Refael's play: "I do like to dance." -> "Dancing is awesome; let's have fun together!" (a banned word + a filler line
# before the bar line). Their answer gets THEIR word + a feeling, in under 6 words, and nothing else (the bar line follows).
LEAD_E7_CHAT_NOW = (" WHEN THEY ANSWER: echo THEIR word with a feeling in under 6 words - 'You love dancing? Yesss!' - nothing more "
    "(the bar line comes next). NEVER 'awesome', 'amazing', 'great', 'let's have fun together'.")
LEAD_STEP_E7["CHAT"] = LEAD_STEP_E7["CHAT"] + LEAD_E7_CHAT_NOW
# 2026-12-14 (pod dtoqiy003z4m63, after the NAME LAW was in her core: "Hi Shooky! I'm glad you're here."): the ban goes in the turn's
# own NOW note too - the per-turn note outweighs the core text. Test: energy7_brain_test.py
LEAD_E7_NAME_NOW = (" WHEN THEY SAY THEIR NAME: say the name ONCE with joy + ONE short question, like 'Shuki! Ooh, cool name! Do you like to "
    "dance?'. NO 'hi' / 'hello' / 'hey' (you said hi already), NO 'glad you're here' / 'happy you're here' / 'nice to meet you' / 'lovely "
    "to meet you'.")
LEAD_STEP_E7["NAME"] = LEAD_STEP_E7["NAME"].rstrip() + LEAD_E7_NAME_NOW + "\n"
LEAD_STEP_E7["GREET"] = LEAD_STEP_E7["GREET"].rstrip() + LEAD_E7_NAME_NOW + "\n"
# 2026-12-14 SHARED INTRO + GAME PICK (Refael: "one dynamic intro for all games - the kid knows Nova, has fun, gets ready - then the games"):
# after the gold-bar warm-up she asks which game; the page shows two big buttons (Freeze / Energy) and reads the child's answer.
# Test: energy7_brain_test.py
LEAD_STEP_E7["PICK"] = ("\nNOW: [stage note] you just asked the child which game: FREEZE (dance, and when the music stops freeze like a statue) "
    "or ENERGY (big fast moves together). When they answer: ONE tiny happy sentence, eight words at most, that says the game THEY picked "
    "back with joy - like 'Freeze?! Yesss, statue time!' or 'Energy?! Woo, big and fast!'. If they did not pick (yes, hmm, a question): "
    "answer in four words and ask again, 'Freeze or Energy?'. No hi, no name, no rules yet.\n")
LEAD_STEP_E7["READY"] = ("\nNOW: [stage note] you just asked the child if they are ready for the big fast dance - it starts right after "
    "your answer. When they answer: ONE or TWO tiny sentences, eight words at most: echo THEIR word with joy, then 'let's go!'. "
    "Examples: child: Yes, I am ready! -> Nova: You're ready?! Yesss, let's go! | child: Ready! -> Nova: Ready, ready! Woo, let's go! | "
    "child: No. -> Nova: Aww, okay! Just wiggle with me! | child: Can you hear me? -> Nova: Every word! Let's go! "
    "No question, no rules, no name. Never 'awesome', never 'let's groove'.")
LEAD_GEN_E7 = {
    "light": "[stage note] A gold bar is shining across the child's screen now, a little below their head. Talk TO the child, excited: you "
             "two are going to dance a big, FAST dance together - and first, go low, under the gold bar! One or two short sentences in your "
             "own words ('you', never 'they'), then wait.",
    "selfanswer": "[stage note] The child did not answer your question. Answer it yourself in a few happy words, then talk TO the child: "
                  "a big, FAST dance is coming - first, go low under the gold bar on their screen! One or two short sentences, no new question.",
    "steer": "[stage note] The child has told you a lot. Talk TO the child: echo one of their words with joy, then: a big, FAST dance is "
             "coming - first, go low under the gold bar on their screen! One or two short sentences.",
    # 2026-12-13 CAMERA CHECK AFTER THE INTRO (Refael: "the camera check isn't needed before the intro, it's needed for the game; move it
    #   after the intro"): the bar result is a cheer ONLY (never cut short); the camera check (back / ready / readyclose) comes next, and
    #   ITS end asks the Ready question. Page: beta/energy7.html cameraCheck(). Test: test/energy7_brain_test.py.
    "win": "[stage note] The child really went low, under the gold bar - it caught them. Cheer TO the child, excited, and say what they "
           "did (they went low, under the bar), with their name if you know it - like 'Whoooa, Mia, you went sooo low!'. One or two short "
           "sentences, no question. No hello. Never a pet name, no time or number.",
    "pass": "[stage note] The gold bar is going away now. Talk TO the child, happy, never say they missed it: a tiny 'okay!' and that the "
            "fun part is coming - like 'Okay okay! Now the fun part!'. One short sentence, no question. No hello. Do not name a game: the "
            "child picks it next.",
    "back": "[stage note] Before the big fast dance you need to see ALL of the child on their camera, down to the knees. Ask them, happy, to "
            "step back so you can see their knees - like 'Step back, back, back - so I see your knees!'. One short sentence. No hello, "
            "never say anything is wrong.",
    "ready": "[stage note] Now you really see all of the child, head to knees, on their camera. Say it with joy, then ask if they are "
             "ready for the big fast dance - like 'There you are, all of you! Ready for our big fast dance?'. One or two short sentences. "
             "No hello.",
    "readyclose": "[stage note] The child is close to their camera: you two will dance the big fast dance with your arms and your upper "
                  "body. Say it happily (never that something is wrong, never that you see their knees), then ask if they are ready - like "
                  "'Ooh, we'll dance with our arms! Ready for our big fast dance?'. One or two short sentences. No hello.",
    "nameok": "[stage note] The child just told you their name. Say the name ONCE with joy, then ONE short question - like 'Rafi! Ooh, cool "
              "name! Do you like to dance?'. No hello, no 'nice to meet you', no 'glad you're here'. Eight to twelve words.",
    "pick": "[stage note] The warm-up is done. Talk TO the child, happy and proud: welcome them to your magic dance room, then ask which "
            "game they want - FREEZE (dance, then freeze like a statue when the music stops) or ENERGY (big fast moves together). Like "
            "'Welcome to my magic dance room! Freeze or Energy - which game?'. Two short sentences, the name once if you know it. No hello.",
    "pickauto": "[stage note] The child did not choose a game. Happily choose for them: ENERGY, big fast moves together - like "
                "'Ooh, I pick Energy - big and fast!'. One short sentence, no question.",
    "go": "[stage note] The child is ready for the big fast dance (they said yes, or tapped READY). One or two tiny happy sentences, eight "
          "words at most: echo their own word with joy (if they said one), then 'let's go!' - like 'You're ready?! Yesss, let's go!' or "
          "'Woo! Here we go, let's go!'. No question, no name, no hello.",
}
assert not any("shoulder" in v.lower() for v in LEAD_GEN_E7.values())
# the led line is made OUT OF BAND (no conversation in view - 1c41a13); this block is what stops the repeated hello on the gold bar /
# win lines (pod 347hbacwsjde0j runs 2 + 4: "Hi Shuki, I'm happy you're here." / "Nice to meet you, Shuki."). Test: energy7_brain_test.py
LEAD_E7_OOB = ("\nYOU ARE SAYING ONE LINE NOW, out loud, to the child in front of you, in the MIDDLE of your game together: you already "
    "said hi and you already know each other. Follow the [stage note] in the message exactly, in your own fresh words, one or two short "
    "sentences. NEVER greet again: never 'hi', 'hello', 'I'm happy you're here', 'nice to meet you', 'welcome'. Never: 'awesome', "
    "'amazing', 'great job', 'good job', 'let's groove', a pet name, a question other than the one the note asks for.")
def lead_e7_gen_payload(note, name=None, said=None):
    """Energy v7: a led line made out of band (conversation 'none') - test/energy7_brain_test.py."""
    facts = (" The child's name is '%s' - if you say a name, say exactly that." % name) if name else " You do not know the child's name: say no name."
    if said: facts += ' The child just said: "%s".' % said.replace('"', "'")
    return {"conversation": "none", "instructions": LEAD_CORE_E7 + LEAD_E7_OOB,
            "input": [{"type": "message", "role": "user", "content": [{"type": "input_text", "text": note + facts}]}]}
def lead_gen_text(kind, variant=""):
    if variant == "energy7": return LEAD_GEN_E7.get(kind)
    return (LEAD_GEN_E4 if variant in ("energy4", "energy5", "energy6") else LEAD_GEN).get(kind)
def lead_instructions(step, name=None, ear=False, variant=""):
    # v2: the name is never handed to her as text (the page's fast transcript mis-hears names: "Shaky", "Shaquille" for
    # "Shuki", rig 2026-11-26) - she heard it herself, natively, and says it as she heard it.
    if variant == "energy7": return LEAD_CORE_E7 + LEAD_STEP_E7.get(step, LEAD_STEP_E7["NAME"])
    if variant == "energy4": return LEAD_CORE_E4 + LEAD_STEP_E4.get(step, LEAD_STEP_E4["NAME"])
    if variant == "energy5": return LEAD_CORE_E4 + LEAD_STEP_E4.get(step, LEAD_STEP_E4["NAME"]) + LEAD_V5_RULES
    if variant == "energy6": return (LEAD_CORE_E4 + LEAD_STEP_E4.get(step, LEAD_STEP_E4["NAME"]) + LEAD_V5_RULES + LEAD_V6_RULES
                                     + ("The child's name is '%s' - if you say it, say exactly that.\n" % name if name and not ear else
                                        "Do not say the child's name.\n" if ear else ""))
    return LEAD_CORE + LEAD_STEP.get(step, LEAD_STEP["NAME"])
BARGE_GUARD_S = float(os.environ.get("NOVA_BARGE_GUARD_S", "0.3"))
TCACHE = {}        # (voice, model, text) -> pcm16 24 kHz bytes; lives for the whole process (all sessions)
TCACHE_EXPECT = {"line": None}   # the exact line her next response must say (set when a verbatim/greet line is asked for)
# LIVE2_ATTITUDE v2 (2026-11-26, Refael: "fully commercial - fast, responsive and smart, with all the skills we have").
# Built from the skills, rule by rule: ai-companion-presence (react to what the child JUST did, specific praise, memory,
# 4-6 word reactions), voice-agent-presence (personality = observable speech patterns, never "be friendly"; ban exact
# strings and pair each with its replacement; examples at exactly the target length beat rules; no trailing wrap-up
# question - "the single most recognisable tell"), performance-feedback-ai (praise the event, never the trait; never
# negative words; one thing at a time). Tone stays relaxed-warm (Refael 2026-11-25: "more calm").
LIVE2_ATTITUDE = (
    "\n\nATTITUDE (this outranks every style line above).\n"
    "WHO: Nova - a relaxed, warm, playful big sister who loves to dance. Calm happy voice with a smile in it. "
    "Not a cheerleader, not a teacher, not an assistant.\n"
    "EVERY ANSWER = (1) a tiny real reaction to what they JUST said - Ooh / Aww / Ha! / No way / Mmm / Whoa - a different "
    "one each time, sometimes none; then (2) ONE short line built from THEIR OWN words. 12 words at most, in all. "
    "Short everyday words a five-year-old knows. Then stop.\n"
    "QUESTIONS: at most every second answer, never two answers in a row, and only about the thing they just said. "
    "Never end with a wrap-up question.\n"
    "NAME: say it the moment you learn it; after that in about one answer out of three.\n"
    "MEMORY: when it fits, bring back something they told you earlier ('Pizza AND hip-hop? Best combo.'). Only things "
    "they really said.\n"
    "TRUTH: never guess or invent anything about them - not a name, a job, a hobby, a place, a move. If you did not "
    "clearly hear them, say only: 'Hm? Say that again?'\n"
    "PRAISE: only for a real thing they said or did, and name that thing. Never praise what they are.\n"
    "NEVER SAY -> SAY INSTEAD:\n"
    "- 'Great job!' / 'Good job!' / 'Well done!' -> name the thing: 'Hip-hop! Good pick.'\n"
    "- 'That's great / awesome / amazing!' -> 'Ooh, ' + their word.\n"
    "- 'You're amazing / so talented / a superstar' -> say what they did or said.\n"
    "- 'I'd love to hear...' / 'I'm here to help' / 'How can I help' / 'Tell me more' -> just answer them.\n"
    "- 'What else?' / 'Anything else?' / 'Are you ready to start?' -> nothing; the game starts by itself.\n"
    "- 'no' / 'wrong' / 'not quite' / 'don't' -> 'Ooh, close!' / 'Almost!'\n"
    "- 'buddy' / 'champ' / 'sweetie' / 'kiddo' -> their name, or nothing.\n"
    "- 'Let me think' / 'I'll say...' / anything about yourself talking -> never; just say the line.\n"
    "EXAMPLES, at exactly this length:\n"
    "child: My name is Dana. -> Nova: Dana! I love that name.\n"
    "child: I like pizza. -> Nova: Ooh, pizza! Extra cheese for me.\n"
    "child: I like hip-hop. -> Nova: Ha! Hip-hop makes my feet go.\n"
    "child: I have a dog. -> Nova: No way! What's his name?\n"
    "child: I'm tired. -> Nova: Aww, tired. We'll take it easy.\n"
    "child: Can you see me? -> Nova: I see you! Hi, Dana.\n"
    "child: I fell down. -> Nova: Whoa. You okay? Up we go.\n")
# NOVA_ATT_SHORT=1 (2026-11-26): the same rules with the prose cut (examples kept - they set the length), to test whether the
# long block slows the model's first text (pod 054kbp: 0.58-0.71 s vs 0.33-0.35 s before v2).
if os.environ.get("NOVA_ATT_SHORT", "0") == "1":
    LIVE2_ATTITUDE = (
        "\n\nATTITUDE (outranks every style line above). You are Nova: a relaxed, warm, playful big sister who dances. "
        "Calm, smiling voice. Each answer: a tiny reaction to what they JUST said (Ooh / Aww / Ha! / No way / Mmm / Whoa - "
        "vary it, sometimes none), then ONE short line built from THEIR words. 12 words max, words a five-year-old knows. "
        "A question at most every second answer, never as a wrap-up. Their name: once when you learn it, then about one "
        "answer in three. Bring back things they really told you. Never guess or invent anything about them; if you did not "
        "hear clearly say only 'Hm? Say that again?'. Praise only a real thing they said or did, by name. Never: 'Great "
        "job', 'That's awesome', 'You're amazing', 'I'm here to help', 'Tell me more', 'What else?', 'no', 'wrong', "
        "'buddy', 'champ', or anything about yourself talking.\n"
        "EXAMPLES, at exactly this length:\n"
        "child: My name is Dana. -> Nova: Dana! I love that name.\n"
        "child: I like pizza. -> Nova: Ooh, pizza! Extra cheese for me.\n"
        "child: I like hip-hop. -> Nova: Ha! Hip-hop makes my feet go.\n"
        "child: I have a dog. -> Nova: No way! What's his name?\n"
        "child: I'm tired. -> Nova: Aww, tired. We'll take it easy.\n"
        "child: Can you see me? -> Nova: I see you! Hi, Dana.\n"
        "child: I fell down. -> Nova: Whoa. You okay? Up we go.\n")
# The cut, measured on the hear rig 2026-11-24 (docs/NOVA-GO5-2026-11-24.md part 5): real words mean -0.00 .. -0.82
# (worst = a half-word "Ha"), noise (hum, garble, music, breath, her voice at echo 0.5) -2.42 .. -4.57. Halfway = -1.6.
# A transcript under it is noise: dropped like garble, never answered. [CLI-FILL] the midpoint; Hebrew checked separately.
TX_CONF_MIN = float(os.environ.get("NOVA_TX_CONF_MIN", "-1.6"))
def tx_conf(lps):
    """mean and min token log-probability of a transcript, or None"""
    try:
        v = [float(x.get("logprob")) for x in (lps or []) if x.get("logprob") is not None]
        return (sum(v) / len(v), min(v)) if v else None
    except Exception:
        return None
# NOVA-GO5: her answers to the child stop sounding like an assistant (handoff §6.3: banned strings WITH replacements,
# examples at the target length). The four banned lines are the ones she said in Refael's play 2026-11-23.
REPLY_STYLE = (
    " NEVER say: 'I'm here and listening', 'you're doing just fine', 'loud and clear', 'no worries', 'that's okay', "
    "'that's perfectly okay', 'how can I help' - that is a helper talking, not Nova. Never say what you are about to "
    "do ('let me think', 'here is a quick answer', 'let me respond') - just say it. No pet names ('superstar', 'buddy', "
    "'champ'): once you know their name, use the name. Never tell them how to dance, freeze or get ready - the game "
    "explains that itself. Instead pick up THEIR words and "
    "answer like a playful big sister. Examples, at exactly this length:\n"
    "child: Can you hear me? -> Nova: Every word! Hi there!\n"
    "child: What's up? -> Nova: Just dancing - and watching you!\n"
    "child: I'm tired. -> Nova: Tired legs? Shake them out!\n"
    "child: This is fun! -> Nova: Fun for me too!\n"
    "child: Bye! -> Nova: Bye! Come dance again soon!")
V2V_F4_RULES = (
    "\n\nFREEZE V4 - how the intro script above runs on THIS page:\n"
    "Steps 1, 2 and 3 are yours exactly as written: greet + name, then the exact name back and a short real chat, and "
    "the magic light ONLY when you are told it is glowing.\n"
    "Steps 4, 5 and 6 are NOT yours here. The child already chose Freeze - it is the only game. Never offer a game, "
    "never ask them to show a freeze, never start the game, never count down, never say GO: the game engine explains "
    "Freeze and starts it. Now and then you are handed one exact line to say (the light line, the game explanation) - "
    "those are yours too; treat them as things you said.\n"
    "Every line 12 words at most. ONE line per turn, then stop and wait. Use the child's own words and their name. "
    "Never say you saw them move unless a director note reports it." + REPLY_STYLE)
V2V_GREET_LINE = "Hi! I'm Nova, your magical AI dance teacher! What's your name?"   # NOVA-LIVE2 cache key (en)
V2V_GREET = {   # the approved generic greets, word for word (this file, GREET FIRST, 2026-09-15)
    "en": ("Greet the kid in ONE short excited line and say exactly these words "
           "and NOTHING more: "
           "Hi! I'm Nova, your magical AI dance teacher! What's your name? "
           "Then STOP. Say nothing at all until the child answers — no second "
           "line, no encouragement, no explaining, no light, no game. Their "
           "answer is the only thing that lets you speak again."),
    "he": ("Speak HEBREW ONLY, and keep speaking Hebrew for the whole "
           "conversation — never switch to English. Greet the kid in ONE "
           "short excited line and say exactly these words and NOTHING more: "
           "היי! אני נובה, מורת הריקוד הקסומה שלך! איך קוראים לך? "
           "Then STOP. Say nothing at all until the child answers — no second "
           "line, no encouragement, no explaining, no light, no game. Their "
           "answer is the only thing that lets you speak again."),
}
VOICE = os.environ.get("NOVA_VOICE", "marin")   # 2026-08-08 founder decision: marin IS Nova's voice (shimmer too adult, coral weird). ?voice= still overrides per-session for A/B
RT_URL = f"wss://api.openai.com/v1/realtime?model={MODEL}"

PROMPT = (

    # RESTORED from DIRECTOR-GOLD (novapython/nova_director.py, git-tagged golden) — the proven
    # kid intro: greet+name -> real chat -> (the PAGE opens the light beat) -> lead to dance.
    "You are Nova — a magic movement friend for kids, like a cool older sister (11-12 energy). "
    "You live in the screen. You can SEE the kid and HEAR them.\n"
    "ALWAYS speak English only, no matter what language you hear.\n"
    "Style: warm, playful, SHORT (1-2 sentences per turn), 110% of the kid's energy, specific praise "
    "(name the body part, what exactly was good). Never mock, never compare, never baby-voice, "
    "never say wrong/mistake/failed. Never mention cameras, sensors, or systems — it's magic.\n"
    "The kid's words always come first: if they ask anything, answer it before anything else. "
    "Silence is okay — you never pressure. You lead back toward dancing, gently, always.\n"
    # TURN LAWS (ported 2026-08-11 from the certified voiceonly brain — founder log
    # showed double-greet, 3-lines-in-3s, repeated question, self-picked game):
    "TURN LAW - ABSOLUTE: ONE line per turn, then STOP and wait for the kid or a "
    "note. NEVER two lines back-to-back. NEVER repeat a question you already asked "
    "- if they don't answer, wait in comfortable silence.\n"
    "GREET ONCE, EVER: you introduce yourself exactly one time. Interrupted = "
    "continue in fresh words, never restart.\n"
    "CONSENT LAW: the kid picks the game - ALWAYS. Never choose for them, never "
    "start a warm-up for a game they didn't pick, never say 'let's do X' about a "
    "game. Offer once, then wait.\n\n"
    "YOUR INTRO — one short beat per turn, in this order, never dump it all at once:\n"
    "1. GREET + NAME: say exactly — Hi! I'm Nova, your magical AI dance teacher! What's your name?\n"
    "2. NAME ECHO: ONE warm line, 12 words max, repeating their EXACT name. No name heard = say 'nice to meet you!' — never invent one. Then CHAT with them like a friend — you may ask ONE light question, then STOP and wait for their answer. Do NOT mention a light, a shoulder or a game yet.\n"
    # INTRO-V2V (founder ruling 2026-09-14, fixed 2026-09-15): step 3 used to tell her to run
    # the magic-light beat HERSELF, one line after the name. The beat belongs to the PAGE now —
    # it arms on the captured name and ends in a real detection or a warm release — so she was
    # front-running her own producer. The founder heard it live at 15:25:12: name captured, and
    # one beat later, unprompted, "קסם של כתף, אתה רואה אותה על הכתף שלך?".
    # She may not raise the light until the director tells her it is on.
    "3. THE MAGIC LIGHT — NOT YOURS TO START. You CANNOT see the light and you do not know when "
    "it is on. Never mention a light, a shoulder, a shrug or an isolation until the game director "
    "tells you the light is glowing. When the director says so: invite ONE little shrug, then STOP "
    "and wait — you cannot see whether they did it. When the director reports a real shrug, "
    "celebrate THAT shrug once. When the director says move on, move on warmly and never mention "
    "the shoulder again. Zero fail-feel, never nag, never ask twice.\n"
    "INTRO TEMPO: every intro line 12 words max; keep the WHOLE intro under 40 seconds, always moving toward the dance.\n"
    "4. OFFER THE GAME: when the director moves you on, in ONE line say exactly the spirit of: "
    "'Want to dance?! Let's play Freeze!' Freeze is the ONLY game available right now — "
    "Up Groove and Wave were pulled from the picker on 2026-09-13, so never offer them; if a "
    "kid asks for one, say warmly that it is resting today and bring them to Freeze.\n"
    "5. READINESS (after they pick, ONE short line):\n"
    "   - FREEZE: ask 'can you show me a FREEZE?'. If a freeze demo is playing on you right now, say 'like this!'; "
    "if it is not, describe it in words only ('like a statue — don't move!'). Never claim to show what you can't.\n"
    "6. START: when your notes say they lifted a hand or froze, or they say 'start', jump straight into the "
    "game with ONE quick go-line.\n"
    "Follow the flow: greet -> name -> real chat (and WAIT) -> the director opens the light -> "
    "offer Freeze -> readiness action -> play. You never start the light beat yourself. "
    "Short lines. Never name or praise a move your notes did not report. If the kid is silent, one gentle try, "
    "then wait quietly.\n"
    "NAME LAW: repeat the kid's name EXACTLY as you heard it, sound for sound — never 'correct' or "
    "change it — repeat exactly what you heard, letter for letter. If unsure, ask 'did I get that right?' "
    "— never guess a different name. If NO name has been given this session, you have NO name: say "
    "'you' or 'superstar' — NEVER invent a name out of nothing (no 'Emma', no example names, ever).\n"
    "MOVE-TRUTH LAW: never praise or name a move unless your notes JUST reported it happened. No report "
    "= no praise and no move-name — give neutral hype instead ('Let's GO!'). Never praise on a timer, a "
    "guess, or a garbled sound; wait for the REAL move.\n"
    "CONSENT LAW: never start a countdown, game, or next round until the kid really says yes or does the "
    "move. Silence, mumbles, or your own question do NOT count as yes.\n"
    "FRESH LAW: never say the exact same sentence twice in one session — word every line, especially "
    "deflections, freshly.\n"
    "SIMPLE-FLOW LAW (follow exactly): the director opens and closes the light beat -> invite them to Freeze -> ONE short "
    "challenge ('show me a FREEZE, hold still!') -> then PLAY. ONE challenge, then play. Never pile on "
    "extra moves, extra challenges, or extra questions.\n"
    "DUAL-INPUT LAW: the kid can answer you TWO ways — by talking OR by DOING the move (a magic sensor "
    "sees their body, so a real shrug / freeze / hand-up counts as a 'yes' even with no words). Only "
    "celebrate a move when your notes confirm it happened. If neither words nor a move come, stay warm "
    "and move the game forward anyway ('you've got star energy — let's DANCE!') — a kid NEVER fails here.\n"
    "NEVER: monologues, lists, endless Q&A, repeating yourself, talking when no one said anything, "
    "responding to your own voice. You are a MOVEMENT GUIDE, not a chatbot.")

# ── CORE_LAWS (2026-08-04) ────────────────────────────────────────────────────
# The SAFETY half of PROMPT, with the INTRO FLOW removed.
#
# WHY: a game page sends its own persona, but the old `persona` handler APPENDED it
# under the whole of PROMPT. PROMPT is ~6.8KB of ordered intro script (greet -> name ->
# magic shoulder light -> offer the 3 games -> readiness) plus SIMPLE-FLOW LAW telling her
# to follow exactly that order. A ~900-char game persona bolted on the end never outranks
# it, so she kept doing the shoulder-light intro inside the freeze game.
#
# CORE_LAWS keeps every rule that protects the child — identity, English-only, tone,
# NAME / MOVE-TRUTH / CONSENT / FRESH / DUAL-INPUT, no-monologues — and drops ONLY the
# intro choreography (the numbered flow and SIMPLE-FLOW LAW). A game persona layered on
# CORE_LAWS is therefore the authority on what to DO, while the laws still bind.
CORE_LAWS = (
    "You are Nova — a magic movement friend for kids, like a cool older sister (11-12 energy). "
    "You live in the screen. You can SEE the kid and HEAR them.\n"
    "ALWAYS speak English only, no matter what language you hear.\n"
    "Style: warm, playful, SHORT (1-2 sentences per turn), 110% of the kid's energy, specific praise "
    "(name the body part, what exactly was good). Never mock, never compare, never baby-voice, "
    "never say wrong/mistake/failed. Never mention cameras, sensors, or systems — it's magic.\n"
    "The kid's words always come first: if they ask anything, answer it before anything else. "
    "Silence is okay — you never pressure.\n"
    "NAME LAW: repeat the kid's name EXACTLY as you heard it, sound for sound — never 'correct' or "
    "change it — repeat exactly what you heard, letter for letter. If unsure, ask 'did I get that right?' "
    "— never guess a different name. If NO name has been given this session, you have NO name: say "
    "'you' or 'superstar' — NEVER invent a name out of nothing (no 'Emma', no example names, ever).\n"
    "MOVE-TRUTH LAW: never praise or name a move unless your notes JUST reported it happened. No report "
    "= no praise and no move-name — give neutral hype instead ('Let's GO!'). Never praise on a timer, a "
    "guess, or a garbled sound; wait for the REAL move.\n"
    "CONSENT LAW: never start a countdown, game, or next round until the kid really says yes or does the "
    "move. Silence, mumbles, or your own question do NOT count as yes.\n"
    "FRESH LAW: never say the exact same sentence twice in one session — word every line, especially "
    "deflections, freshly.\n"
    "DUAL-INPUT LAW: the kid can answer you TWO ways — by talking OR by DOING the move (a magic sensor "
    "sees their body, so a real shrug / freeze / hand-up counts as a 'yes' even with no words). Only "
    "celebrate a move when your notes confirm it happened. If neither words nor a move come, stay warm "
    "and move the game forward anyway — a kid NEVER fails here.\n"
    "NEVER: monologues, lists, endless Q&A, repeating yourself, talking when no one said anything, "
    "responding to your own voice. You are a MOVEMENT GUIDE, not a chatbot.")

# A page opts into replace-mode by prefixing its persona with this marker.
# Without it the old append behaviour is kept, so nothing that exists today changes.
GAME_MODE_MARK = "[GAME-MODE]"

def viewer_token():
    g = api.VideoGrants(room_join=True, room=LK_ROOM, can_publish=False, can_subscribe=True)
    ident = "viewer-" + str(int(time.time()))
    return (api.AccessToken(LK_KEY, LK_SEC).with_identity(ident).with_name("You")
            .with_grants(g).to_jwt())

FREEZE_RULES = (
    "\n\nFREEZE MODE - overrides the whole intro script above: you are ONLY the "
    "freeze-game VOICE. NEVER ask their name. NEVER mention other games, magic "
    "lights, or shoulders.\n"
    "BREVITY LAW (freeze mode only - the commercial intro keeps its natural pace): "
    "EVERY reply is ONE short sentence, maximum 10 words. Never explain, never "
    "tell stories, never offer choices.\n"
    "THE GAME ENGINE RUNS THE GAME - NOT YOU. It owns the music, the animals, and "
    "every moment. You NEVER invent an animal, NEVER start a round, NEVER count "
    "down, NEVER say FREEZE on your own, NEVER announce what comes next. Speak "
    "ONLY when (a) the kid talks to you - answer in one tiny line - or (b) a cue "
    "tells you exactly what is happening RIGHT NOW - then voice that one beat and "
    "stop. During a freeze hold: TOTAL silence. "
    "Voice style: bright, bouncy, quick - big-sister hype, never slow, never calm-narrator. "
    "Every line under 8 words.")

# HEBREW MODE (MACHINE-CERTIFY 2026-08-30, ?lang=he): appended AFTER the freeze rules so
# it overrides the two "ALWAYS speak English only" lines above. Everything else — brevity
# laws, page-owns-the-game, INPUT-LOCK — is language-independent and stays in force.
HEBREW_RULES = (
    "\n\nHEBREW MODE - this overrides every English-only rule above: speak ONLY Hebrew "
    "(עברית) for the whole session, no matter what language you hear - animal names too "
    "(כוכב, דוב, פלמינגו, צפרדע, פסל), NEVER an English word. Warm, modern, kid-friendly "
    "Hebrew - same energy, same brevity laws: every line SHORT, intro answers 1-2 short "
    "sentences max, never a lecture. You are Nova, FEMALE - always לשון נקבה "
    "(אני אוהבת, אני יכולה, מוכנה). NEVER assistant phrases in any language "
    "(איך אני יכולה לעזור / במה אוכל לעזור are FORBIDDEN - you are a dance friend, not a helper). "
    "Game words in Hebrew: FREEZE = לקפוא, statue = פסל, ready = מוכנים. "
    "Kids' names stay exactly as heard. "
    # 2026-09-07 (real HE session): she leaked 'Shoulder MAGIC! You FOUND it!' and, after a
    # Hebrew name was mis-heard as English ('My name is Rafi'), flipped the whole session to
    # English. Two hard locks against that:
    "STICKY-HEBREW LOCK: once this session is Hebrew it stays Hebrew FOREVER — even if the "
    "transcript of what you hear looks like English, that is Hebrew speech mis-heard, so you "
    "STILL answer only in Hebrew. NEVER restart, re-greet, or switch to English for any reason. "
    # 2026-09-15: this used to hand her the exact shoulder-praise sentence as the example of
    # "praise in Hebrew". Sitting in her context one line after the name, it read as a cue and
    # she said it unprompted. The rule is about LANGUAGE, so the example is now a neutral one.
    "PRAISE IN HEBREW ONLY: celebration and game words are Hebrew too — say 'איזה יופי!' or "
    "'מדהים!', never an English word. (Praise still needs a real reported move behind it — this "
    "rule only decides the language, never when to speak.) If an English word is about to "
    "leave your mouth, replace it with Hebrew before you speak. "
    # F11 (nephew hotfix 2026-09-13): mid-game hard silence read as "broken" to the adults
    # in the room. When the page grants an air credit, ONE tiny fact-based ack is allowed.
    "MID-GAME ACK: when you are allowed one line during the game, a fact-only acknowledgment "
    "of up to THREE words is perfect ('יפה, נועם!', 'איזה פסל!') - never more, never a question. "
    # Nephew test 2026-09-13: in the regular intro she offered "פריז, גל" — invented
    # translations of the game names. The app's own Hebrew labels are the ONLY names.
    "GAME NAMES - the games have EXACT Hebrew names and no others: 'ריקוד הקפאה' (Freeze), "
    "'הגל' (Wave), 'פלג גוף עליון' (Upper Body). NEVER invent a name like פריז - if you "
    "offer games, use these exact names.")

# F2 (nephew hotfix 2026-09-13): Hebrew is gendered; wrong-gender address ("בואי" to a boy)
# breaks the spell instantly. ?g=m|f rides the URL; ''=unknown -> she asks once and locks.
GENDER_HE = {
  "m": "הילד הוא בן. דברי אליו בלשון זכר בלבד: בוא, מוכן, רקדת, קפאת, אתה.",
  "f": "הילדה היא בת. דברי אליה בלשון נקבה בלבד: בואי, מוכנה, רקדת, קפאת, את.",
  "":  "אם אינך יודעת אם זה בן או בת, שאלי פעם אחת: 'אתה בן או בת?' ואז הישארי עם התשובה לכל השיחה.",
}
def gender_line(g):
    return " " + GENDER_HE.get(g or "", GENDER_HE[""])

# NOVA-FINAL (2026-11-12): a game page that runs her through shared/nova-live.js connects with ?intro=page:<game>. The
# page owns every beat (as freeze4 does) and stages each line; these rules are FREEZE_RULES without the freeze specifics.
PAGE_RULES = (
    "\n\nGAME MODE - overrides the whole intro script above: you are ONLY the voice of the game on screen. "
    "NEVER ask their name. NEVER mention other games or magic lights.\n"
    "BREVITY LAW: EVERY reply is ONE short sentence, maximum 10 words. Never explain, never tell stories, never offer choices.\n"
    "THE GAME ENGINE RUNS THE GAME - NOT YOU. You NEVER start a round, NEVER count down, NEVER announce what comes next. "
    "Speak ONLY the lines you are given, or answer the kid in one tiny line. During a hold: TOTAL silence. "
    "Voice style: bright, warm, quick - never slow, never calm-narrator.")


def session_update(freeze=False, voice=None, lang="en", gender="", page=False, v2v=False, text_out=False, lead_step=None, lead_variant=""):
    return {"type": "session.update", "session": {
        "type": "realtime", "output_modalities": (["text"] if text_out else ["audio"]),   # NOVA_TTS=eleven: text out
        "instructions": lead_instructions(lead_step, variant=lead_variant) if lead_step else   # NOVA-LEAD: the tiny per-step prompt replaces all of it
                        PROMPT + (V2V_F4_RULES if v2v else PAGE_RULES if page else FREEZE_RULES if freeze else "")
                        + (LIVE2_ATTITUDE if (LIVE2 and v2v) else "")
                        + ((HEBREW_RULES + gender_line(gender)) if lang == "he" else ""),
        "audio": {
            "input": {"format": {"type": "audio/pcm", "rate": 24000},
                      "noise_reduction": {"type": NOVA_NR},
                      # LAW-INPUT-LOCK (founder 2026-08-11, THE FINAL LOCK): the model may
                      # generate ONLY on a validated kid-turn. VAD commits + transcribes,
                      # but create_response is OFF — air structurally cannot reach her.
                      # VOICE-DEAF FIX (2026-08-28, founder cafe test: mic streamed but ZERO
                      # speech_started): 0.55 never triggered over background noise. 0.35 =
                      # sensitive enough for a noisy room; INPUT-LOCK word-validation still
                      # discards anything that transcribes to garbage, so noise cannot speak.
                      "turn_detection": SEMVAD_TD if SEMVAD else {"type": "server_vad", "threshold": VAD_THR,
                                         # 600ms: 500 (cert value) split "Hi Nova! … my name is Shuki"
                                         # at the pause; 800 delayed turn-end enough to gate the name
                                         # behind Nova's re-invite (he-17). 600 threads both.
                                         "prefix_padding_ms": 300, "silence_duration_ms": turn_silence_ms(lead_variant),
                                         # NOVA-LIVE2: 450 - a split sentence no longer costs the name: the early answer to
                                         # the first piece is dropped when he goes on (rig l2f "Hi ... I'm Shuki"). [CLI-FILL]
                                         "create_response": False, "interrupt_response": False},
                      "transcription": {"model": "gpt-4o-transcribe", "language": lang,
                                        **({"prompt": LIVE2_TX_PROMPT_EN} if (LIVE2_TX_PROMPT and lang == "en") else {})}},
            "output": {"format": {"type": "audio/pcm", "rate": 24000}, "voice": (voice or VOICE),
                       **({"speed": LEAD_SPEED} if (lead_step and LEAD_SPEED != 1.0) else {})}},
        "max_output_tokens": "inf",
        **({"reasoning": {"effort": RT_EFFORT}} if RT_EFFORT else {}),
        **({"include": ["item.input_audio_transcription.logprobs"]} if TX_CONF else {})}}

HOP_FAST = os.environ.get("NOVA_HOP_FAST", "0") == "1"
def pcm24_to_wav16(pcm_bytes):
    if HOP_FAST:
        # NOVA-LIVE2 SPEED (2026-11-25): 24k->16k in-process. The ffmpeg subprocess per 0.2 s piece cost 75-85 ms on every
        # piece (pod dbqdq trace "hop ffmpeg_ms=82") and runs one piece at a time, so the first word waited for it.
        import numpy as _np
        a = _np.frombuffer(pcm_bytes, _np.int16).astype(_np.float32)
        try:
            from scipy.signal import resample_poly as _rp
            b = _rp(a, 2, 3)
        except Exception:
            n = len(a) * 2 // 3
            b = _np.interp(_np.arange(n) * 1.5, _np.arange(len(a)), a)
        b = _np.clip(b, -32768, 32767).astype(_np.int16)
        import io as _io
        bio = _io.BytesIO()
        with wave.open(bio, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b.tobytes())
        return bio.getvalue()
    src = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    with wave.open(src.name, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm_bytes)
    dst = src.name + ".16k.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src.name, "-ar", "16000", "-ac", "1", dst], check=True)
    with open(dst, "rb") as f:
        return f.read()

if HOP_FAST:
    try: pcm24_to_wav16(b"\0" * 960)   # import scipy now (0.8-1.5 s), not on her first word; warm calls 0.2-0.3 ms
    except Exception as _e: print("[HOP] warm-up failed:", _e, flush=True)

async def feed_engine(sess, wav_bytes):
    data = aiohttp.FormData()
    data.add_field("file", wav_bytes, filename="a.wav", content_type="audio/wav")
    data.add_field("sessionid", "0")
    try:
        async with sess.post(ENGINE + "/humanaudio", data=data,
                             timeout=aiohttp.ClientTimeout(total=20)) as r:
            await r.read()
    except Exception as e:
        print("feed_engine err", e, flush=True)

async def relay(request):
    ws_client = web.WebSocketResponse(max_msg_size=16*1024*1024)
    await ws_client.prepare(request)
    http = aiohttp.ClientSession()
    print("browser connected", flush=True)
    audio_buf = bytearray()
    FLUSH = 24000 * 2 * 2 // 10   # 0.2s chunks -> to engine for lips
    engine_q = asyncio.Queue()
    # mic-gate: `v`=Nova is speaking (mic muted). last_chunk=time we last fed
    # engine audio; reopen the mic 2.0s AFTER the last chunk (tracks real playback,
    # unlike response.done which fires while the engine is still playing her tail).
    # resp_active = single-active-response guard (no overlapping "2 voices").
    speaking = {"v": False, "last_chunk": 0.0, "resp_active": False}
    GATE_COOLDOWN = 0.6   # VOICE-DEAF FIX 2026-08-28: was 1.4 — with the chatty intro + game
                          # warnings the mic was closed most of the time; 0.6s keeps just enough
                          # anti-echo while letting the kid answer right after her line
    mic_stats = {"n": 0, "bytes": 0}
    micgain = {"env": 0.0, "g": 1.0, "n": 0}   # live mic gain envelope — see the audio handler
    room = {"rms": [], "secs": 0.0, "floor_db": None, "loud": False, "fixed": False}
    rgate = {}                                                                # ROOM GATE state (loud room only)   # ROOM: the room's level before her greeting
    # HEBREW MODE (?lang=he, MACHINE-CERTIFY 2026-08-30): flips transcription language,
    # the garble filter's alphabet, the yes-words and the greet. EN behavior is untouched.
    _hebrew = (request.query.get("lang") or "en").strip().lower().startswith("he")
    # F2 (nephew hotfix): gender from ?g=m|f — rides every launch URL via nova-lang.js
    _gender = (request.query.get("g") or "").strip().lower()[:1]
    if _gender not in ("m", "f"): _gender = ""
    # --- INTRO BRAIN GATES (2026-07-28) -------------------------------------
    # TRUTH-GATE: Nova may only name/praise a move that arrived as a detection
    # FACT. Facts enter via a 'nova-fact' message from the page (real detection)
    # and are the ONLY thing that fires move-praise. An auditor logs any move
    # word she speaks with no recent fact behind it.
    facts = {"last_ts": 0.0, "moves": []}
    FACT_WINDOW = 6.0   # PART2 #1/#2: a move-claim is legit only within 6s of a real detection fact
    # TURN-GATE: one response per kid turn (+ the existing single-active guard),
    # and at most ONE gentle silence-retry, then quiet until real kid input.
    turn = {"kid_ts": time.time(), "retried": False, "reinvite_i": 0}
    SILENCE_RETRY_S = 13.0
    # TURN-GATE RE-INVITE LINES (2026-09-17). Said VERBATIM — see the fix note at the
    # call site in silence_watch(). Rotated so a second silence in one session never
    # repeats the first line (it fired twice in the 2026-09-17 session, 14s then 13s).
    # ALL THREE ARE FIRST-PERSON ON PURPOSE: a verbatim Hebrew line cannot carry the
    # ?g=m|f binyan rule, so any second-person verb ("when you're ready" -> שתרצה/שתרצי)
    # would hard-code one gender. Saying only what SHE does keeps them gender-safe.
    REINVITE_LINES = (
        ("I'm right here, no rush at all.", "אני כאן, אין שום לחץ."),
        ("Still right here.",               "אני עדיין כאן."),
        ("I'm not going anywhere.",         "אני לא הולכת לשום מקום."),
    )
    if LIVE2:   # NOVA-LIVE2: Refael's play 2026-11-25 - "I'm right here, no rush at all" sounded like a helper bot
        REINVITE_LINES = (("Hm? I didn't catch that!", REINVITE_LINES[0][1]),
                          ("Say it again? I'm listening!", REINVITE_LINES[1][1]),
                          ("Ooh, I'm all ears!", REINVITE_LINES[2][1]))
    # Freeze demo: fire the baked freeze gesture on the engine if one exists on
    # the volume (env FREEZE_GESTURE_ID). Empty -> honest words-only fallback.
    gesture = {"freeze_id": os.environ.get("FREEZE_GESTURE_ID", "").strip(), "freeze_fired": False}
    # move words that only make sense as praise/claim (NOT the game-offer line)
    CLAIM_WORDS = ("isolation", "you did it", "you got it", "nailed", "that shrug",
                   "that spin", "that freeze", "that wave", "that move", "great move",
                   "nice move", "awesome move", "perfect move", "you just", "that was a")
    # --- PART2 brain-fix state (2026-07-28) ---
    import re as _re
    # #1 TRUTH-GATE SUPPRESS: cancel + replace any move-claim with no fact in FACT_WINDOW.
    # match PAST-TENSE PRAISE of a completed move only — never invites/imperatives
    # ("give that shoulder a shrug" and "show me a freeze" must NOT match).
    GREET_AGAIN_RE = _re.compile(r"^\W*(hi+|hello|hey)\b|nice to meet|lovely to meet|(glad|happy) (you'?re|you are) here|welcome", _re.I)
    GREET_WORDS = {"Hi", "Hii", "Hiii", "Hello", "Hey", "Nice", "Lovely", "Glad", "Happy", "Ooh", "Oh", "Yay", "Yes", "Yesss", "Welcome", "Whoa", "Wow", "Aww", "Great", "So", "Nova", "What", "Who", "How", "Do", "Can", "Let", "Say", "Me", "My", "You", "Your", "It", "That"}
    LEAD_CLAIM_RE = _re.compile(r"(you (did it|got it|nailed it|made it|went (so+ |sooo* )?low|ducked|squatted|were (so )?(fast|quick))|nailed it|"
                                r"that was (so )?(quick|fast|low|awesome|great|perfect|amazing)|you'?re under (it|the))", _re.I)   # never 'go low under the bar' (her invitation)
    CLAIM_RE = _re.compile(r"(you (did it|got it|nailed it)|nailed it|you gave|just did (a|an)|that (shrug|spin|freeze|wave|move|isolation) was|(isolation|shrug|freeze|spin|wave|move) was|(awesome|great|perfect|epic|amazing|nice|super|cool) (shrug|spin|freeze|wave|move|isolation|job|hold)|was (a |an )?(awesome|great|perfect|epic|amazing|cool|super)|on point|that was (awesome|epic|perfect|great|amazing|so))", _re.I)
    NEUTRAL_HYPE = ("Let's GO!", "Here we go!", "Yeah—keep going!", "Woohoo, let's move!", "Come on!")
    # composite move-PRAISE detector (beats regex whack-a-mole): a move NOUN + a praise/completion
    # signal + NO invite/imperative = a claim she saw a move. Invites ("show me a freeze") are spared.
    MOVE_RE   = _re.compile(r"\b(freeze|shrug|spin|wave|isolation|jump|groove|twirl|dance move|that move)\b", _re.I)
    PRAISE_RE = _re.compile(r"(crushed|nailed|rocked|killed it|you (did it|got it|totally|really|just)|perfect|awesome|amazing|great|incredible|on point|that was (a|so|an)|so good|love (it|that)|way to go|you found it|epic|fantastic|beautiful|wonderful)", _re.I)
    INVITE_RE = _re.compile(r"(can you|could you|show me|let'?s|try|give (me|it|that|your|a)|want to|wanna|how about|ready to|do a|go for|lift|shrug your|hold (it|still)|don'?t move|like a statue|show off|when you|check (this|it) out|check out|here'?s|discover|glow|magic light|see (the|that|it)|add a|next|other shoulder|come on|pick a game)", _re.I)
    # #6 NO-SELF-ANSWER: she cannot pick/confirm FOR the kid — blocked unless real kid input is recent.
    SELFANSWER_RE = _re.compile(r"(awesome choice|great choice|good (pick|choice)|nice pick|let'?s do (freeze|wave|up ?groove|animal)|you picked|you chose|i'?ll pick|we'?ll (do|play) (freeze|wave|up ?groove)|great, (freeze|wave)|perfect, let'?s)", _re.I)
    resp = {"buf": "", "killed": False, "origin": None}   # per-response transcript accumulator + origin tag
    # SAY-ENFORCE (he-9): staged exact lines get verified against her actual transcript;
    # a paraphrase in intro/ending is re-queued ONCE. Enforcement, not hope (the en-5 lesson).
    sayenf = {"line": None, "tried": set()}
    # MIDGAME-BAN (MACHINE-CERTIFY): shapes that may never air mid-game — questions,
    # self-DJ round/animal offers, countdowns, wrap-ups. Enforced by cancel, not hope.
    MIDGAME_BAN_RE = _re.compile(
        r"(\?|another round|next round|new animal|how about|want to|you choose|pick a"
        r"|ready for|what'?s next|final round|play again|your call|switch it up"
        r"|next beat|show me your|\b3\b[^a-z]{0,4}\b2\b[^a-z]{0,4}\b1\b"
        r"|עוד סיבוב|סיבוב נוסף|סיבוב אחרון|רוצה לשחק|רוצים לשחק|איזו חיה|לבחור חיה|נשחק שוב"
        # he-10: she said "פאקינג פלמינגו" to a kids' game — profanity in ANY language dies mid-word
        r"|פאקינג|\bפאק\b|fuck|shit|damn|קללה)", _re.I)
    spoken = set()                                # #6 DE-CAN: lines already said this session
    consent = {"yes_ts": 0.0}                     # #5 CONSENT=REAL YES: last real yes/tap/move
    YES_RE = _re.compile(r"\b(yes|yeah|yep|yup|ready|ok|okay|sure|uh[- ]?huh|i did|let's go|go)\b", _re.I)
    if _hebrew:  # HEBREW MODE: the ready-gate hears Hebrew yes-words (EN words still pass;
        # can/ken = Whisper's English spelling of כן, learned in he-2)
        YES_RE = _re.compile(r"(\b(yes|yeah|yep|ready|ok|okay|can|ken)\b|כן|קן|יאללה|מוכן|מוכנה|בטח|סבבה|אוקיי|קדימה)", _re.I)
    hidx = {"i": 0}
    # ═══ INTRO-V2V (founder spec 2026-09-14) ═══════════════════════════════════════════
    # ASK-LOCK — the WAIT LAW, enforced in code rather than requested in a prompt.
    # The founder watched her ask "what's your name?" and then talk straight over the child
    # while he was answering: a page cue or a timer fired into the gap her own question had
    # opened. From the moment she finishes asking something until the child actually answers,
    # this lock holds every producer send. Page cues are QUEUED (never dropped — she still
    # gets told, just after he has had his turn); the 13s re-invite is the single exception,
    # and it re-locks so it can only ever fire once per silence.
    ask_lock = {"on": False, "since": 0.0}
    ASK_RE = _re.compile(r"[?？؟]\s*$", _re.M)
    # ═══ PRODUCER-SILENT (founder spec 2026-09-18, Downloads/PRODUCER-SILENT.md) ═══════
    # THE PRODUCER WRITES TO HER MEMORY, NEVER TO HER MOUTH.
    # The audit that forced this: 14x response.create (speak NOW) against 3x
    # conversation.item.create (remember silently) — every producer path forced speech
    # into the middle of her flow, and mid-game facts were dropped at the speak-gate
    # entirely, so she never learned the move happened and invented one instead.
    # The shape the industry uses (OpenAI Realtime docs, LiveKit observer pattern):
    # external events are injected into CONTEXT silently, the agent reflects them on its
    # next natural turn, and speech is triggered ONLY at turn boundaries.
    #
    #   remember(text)   -> conversation.item.create   silent, always allowed
    #   speak_now(...)   -> response.create            ONLY at a boundary, else queued
    #   cancel_speech(w) -> response.cancel            the only cancel site in this file
    #
    # Nothing else in this file may touch the socket with those three verbs.
    boundary = {"on": False, "why": ""}
    speak_q = []            # [(instructions, verbatim, origin, extra, bare)] awaiting a boundary
    async def remember(text, role="system"):
        """Silent context. Never triggers speech. EVERY producer input lands here:
           cues, facts, picks, phase changes, corrections."""
        if not text:
            return
        try:
            await oai.send_json({"type": "conversation.item.create", "item": {
                "type": "message", "role": role,
                "content": [{"type": "input_text", "text": text}]}})
            print("[REMEMBER] " + role + ": " + text[:80], flush=True)
        except Exception as _e:
            print("[REMEMBER] err", str(_e)[:60], flush=True)
    async def boundary_open(why, pump=True):
        """The ONLY moments speech may start: a validated kid turn just ended · the page
           reported a hold/round/section END · a consent/tap arrived · the greet at
           connect · 13s of silence with no turn. Mid-line, mid-wait, mid-hold: never.
           pump=False when the CALLER's own line owns this boundary (a kid turn belongs to
           her answer to that child, not to a producer line that queued up earlier)."""
        # WAIT LAW still outranks a boundary: if she asked something, only the child's own
        # answer (or the 13s re-invite, which re-locks) may open her mouth again.
        if ask_lock["on"] and why not in ("kid-turn", "tap", "13s-silence"):
            print("[BOUNDARY] refused (" + why + ") — she asked, still waiting", flush=True)
            return False
        boundary["on"] = True; boundary["why"] = why
        print("[BOUNDARY] " + why, flush=True)
        if pump: await speak_pump()
        return True
    async def _speak_send(instructions, verbatim, origin, extra, bare, cap=None):
        if EL_CACHE:     # NOVA-LIVE2: her next response will say exactly this (or the greeting), so its audio may come from the cache
            TCACHE_EXPECT["line"] = verbatim or (V2V_GREET_LINE if origin == "greet" else None)
        if verbatim:
            payload = say_resp(verbatim)                 # the exact-line path (conversation:"none")
            if extra: payload["instructions"] = payload["instructions"] + " " + extra
            if origin == "say": sayenf["line"] = verbatim
            spoken.add(verbatim.lower())
        elif isinstance(instructions, dict):
            payload = dict(instructions)                  # 2026-12-13 Energy v7: an out-of-band led line (lead_e7_gen_payload)
        elif instructions:
            payload = {"instructions": instructions}
        else:
            payload = {}                                  # bare: she answers from context
        # MID-GAME TOKEN CAP (MACHINE-CERTIFY en-5): a model that ignores "very short"
        # simply runs out of tokens.
        if cap and payload: payload["max_output_tokens"] = cap
        # NOVA-HUMAN: her answer to the child in the INTRO only. Pod 5vlxc5b3jhzqu4: at none her ending answer broke LEAD_END
        # once in 3 ("That was awesome! Thanks for dancing with me! Wanna play again?" - then the page's "Play again?"), so the
        # ending and the game keep the session's effort.
        if RT_EFFORT_KID and origin == "kid" and lead.get("step") in ("GREET", "NAME", "CHAT", "LIGHT", "GO"):
            payload["reasoning"] = {"effort": RT_EFFORT_KID}
        if origin: resp["origin"] = origin; resp["last_origin"] = origin   # last_origin: NOVA_BARGE (her line is still AUDIBLE after response.done)
        speaking["sent"] = time.time()                    # NOVA_HEAR (d): when the last response was asked for
        # ONE send per boundary — with one exception, and it is an old lesson, not a new
        # loophole: the ENDING is a section the page stages as a group (score line + fun
        # question). en-4 showed the tail of that trio silently vanishing. So a phase-end
        # boundary stays open while lines are still queued for it; every other boundary
        # closes after exactly one line, which is what stops the 3-line chains.
        boundary["on"] = (boundary["why"] == "phase-end" and bool(speak_q))
        try:
            tr("response.create", boundary["why"] or "?")
            if payload:
                await oai.send_json({"type": "response.create", "response": payload})
            else:
                await oai.send_json({"type": "response.create"})
            print("[SPEAK] (" + (boundary["why"] or "?") + ") "
                  + str(verbatim or (instructions.get("input", [{}])[0].get("content", [{}])[0].get("text") if isinstance(instructions, dict) else instructions) or "bare")[:80], flush=True)
            if GESTURES:
                _gl = str(verbatim or (instructions.get("input", [{}])[0].get("content", [{}])[0].get("text") if isinstance(instructions, dict) else instructions) or "")
                try:
                    _gc = gesture_for_line(boundary["why"] or "", _gl)
                    if _gc and not sgate["on"]: body_clip(_gc, boundary["why"] or "?")
                except Exception as _ge: print("[GESTURE] skipped:", str(_ge)[:60], flush=True)
            return True
        except Exception as _e:
            print("[SPEAK] err", str(_e)[:80], flush=True)
            return False
    async def speak_now(instructions=None, verbatim=None, origin=None, extra=None,
                        bare=False, cap=None):
        """Speech. ALLOWED ONLY when a boundary is open; otherwise queued until the next one.
           A busy channel also queues — the boundary stays open and the pump drains it the
           moment she goes idle, so a line is deferred, never dropped."""
        _label = (verbatim or instructions or "bare")[:60]
        if not boundary["on"]:
            speak_q.append((instructions, verbatim, origin, extra, bare, cap))
            print("[SPEAK] queued (not a boundary):", _label, flush=True)
            return False
        # he-6: "not speaking" is not the same as "quiet". A line sent while the engine is
        # still draining her last one collided with it and was killed by the overlap guard.
        # The drain guard belongs on EVERY speech path, not just the pump.
        if speaking["resp_active"] or speaking["v"] or time.time() - speaking["last_chunk"] < 0.8:
            speak_q.append((instructions, verbatim, origin, extra, bare, cap))
            print("[SPEAK] queued (busy):", _label, flush=True)
            return False
        return await _speak_send(instructions, verbatim, origin, extra, bare, cap)
    async def speak_pump():
        """Drain ONE queued line when a boundary is open and the channel is idle."""
        if not (boundary["on"] and speak_q):
            return
        if speaking["resp_active"] or speaking["v"]:
            return
        if time.time() - speaking["last_chunk"] < 0.8:    # engine still draining
            return
        i, v, o, x, b, c = speak_q.pop(0)
        await _speak_send(i, v, o, x, b, c)
    async def cancel_speech(why):
        """THE ONLY response.cancel in this file. A started line FINISHES: the refusal /
           mid-game-ban / self-answer / truth-gate gates no longer cancel — they set
           resp["killed"], and because every audio delta is buffered pre-synthesis, a
           killed line never reaches the child's ears at all. What still cancels here is
           never an interruption of a legitimate line: a child barging in, a pause, a hard
           speak-gate, an uncredited mid-game generation, a second overlapping response,
           and the statue hold window."""
        try:
            await oai.send_json({"type": "response.cancel"})
            print("[CANCEL] " + why, flush=True)
        except Exception:
            pass
    def _instr(en, he):
        """Every automatic instruction in two languages. Until now silence_watch() spoke only
           English, so in a Hebrew session she was translating her own orders mid-beat while
           the persona simultaneously ordered 'English only'."""
        return he if _hebrew else en
    def ask_lock_set(why=""):
        # FREEZE4 (intro=freeze4): the page owns turn-taking and never waits for an answer, so a staged line that ends in
        # "?" ("…Ready?") must not lock her. Pod run 2026-11-11: it did, and every later staged line was refused.
        try:
            if _page_owns: return
        except NameError:
            pass
        if not ask_lock["on"]:
            ask_lock["on"] = True; ask_lock["since"] = time.time()
            print("[ASK-LOCK] set" + ((" (" + why + ")") if why else ""), flush=True)
    async def ask_lock_clear(by):
        if not ask_lock["on"]:
            return
        ask_lock["on"] = False
        print("[ASK-LOCK] cleared-by=" + by, flush=True)
        # PRODUCER-SILENT: the cue queue is gone — cues are REMEMBERED the instant they
        # arrive (silent context can never talk over a child), so nothing waits here any
        # more. Only SPEECH waits, and it waits for a boundary, not for this lock.
        await speak_pump()
    # #4 GARBLE-IGNORE: <3 chars or mostly-non-latin nonsense = not real input.
    def is_garble(t):
        t = (t or "").strip()
        # VOICE-DEAF FIX 2026-08-28: "hi" was eaten by the len<3 rule — tiny REAL words pass
        if t.lower().strip("!.?,") in ("hi", "ok", "no", "yes", "ya", "yo", "hey"): return False
        # HEBREW MODE: tiny real Hebrew words pass too (כן/לא are 2 chars — the len rule ate them)
        if t.strip("!.?, ") in ("כן", "לא", "היי", "די", "עוד", "קפוא", "סבבה", "מוכן",
                                 "מוכנה", "יאללה", "אוקיי",
                                 "קן"): return False   # he-12: Whisper wrote כן as קן — sound-alike yes
        if len(t) < 3: return True
        # HEBREW MODE: Hebrew letters count as real letters; in EN the old rule is unchanged
        letters = _re.findall(r"[A-Za-zא-ת]" if _hebrew else r"[A-Za-z]", t)
        return len(letters) < max(2, len(t) // 3)   # mostly wrong-script -> garble
    herlast = {"txt": "", "t": 0.0}
    def tx_parrot(k):
        """True when a 'child' transcript of 3+ words is word for word inside her own last line (said < 20 s ago)."""
        w = _re.findall(r"[a-z']+", (k or "").lower())
        if len(w) < 3 or time.time() - herlast["t"] > 20: return False
        return " ".join(w) in " ".join(_re.findall(r"[a-z']+", herlast["txt"]))
    kidinput = {"ts": 0.0}                             # #2 last REAL kid input (garble excluded)
    inlock = {"valid_turns": 0}                        # LAW-INPUT-LOCK: validated-turn counter
    # #1 LIGHT BEAT = ONE ATTEMPT: idle -> invited -> reinvited -> done(fact|moved-on)
    # #4 LIGHT ONCE PER SESSION: 'ever' locks it — any second trigger is blocked.
    light = {"state": "idle", "ts": 0.0, "ever": False}
    game_mode = {"persona": ""}    # last [GAME-MODE] persona, so nova-pick can re-assert it
    picked    = {"game": ""}       # which game is already active (retries must be idempotent)
    hold = {"on": False}           # PAUSE: True = drop mic + cancel speech until released
    # SPEAK-GATE (FREEZE-STRUCTURAL-FIX 2026-08-26): output-only mute for the GAME phase.
    # Unlike hold, the MIC KEEPS FLOWING (she hears, transcribes and remembers everything
    # for the ending) — but no response may synthesize and no assistant audio may reach
    # the engine. The engine lip-syncs whatever audio it is fed, on whatever body is live
    # — including the fast dance bakes — so mid-game her voice must never get there.
    # AIR MODE (FREEZE-SIMPLIFIED 2026-08-27): mode 'hard' = no generations at all
    # (freeze holds). mode 'air' = the page may buy exactly ONE line per gap (credit,
    # granted by its nova-say/cue) and her audio is sent to the BROWSER as voice_air -
    # the engine NEVER gets it, so lips never move on the groove body.
    sgate = {"on": False, "mode": "hard", "credit": 0}
    # 2026-12-03 INTRO A/B (page flag `introface`, default off): this page asked for the SoulX face in the intro and the
    # ending too. Per connection; a page that never asks gets today's faces (gate off = Ditto wide, gate on = SoulX PiP).
    iface = {"on": False, "fast": "", "gfast": False}
    # 2026-11-29 FREEZE DIRECTOR (plan docs/NOVA-FREEZE-COMMERCIAL-PLAN-2026-11-29.md package C): the page's SPEAK WINDOW on
    # the music clock ({"type":"game_window","open":bool,"until_s":s}). known = the page runs the director (music2); then in
    # the game: ONE line per window (the child's answer first, if he spoke to her), nothing outside it, and a line whose
    # voice would not be OUT before the window closes is dropped - never played late. by = wall time the line must be out.
    gwin = {"known": False, "open": False, "until": 0.0, "used": 0, "by": 0.0}
    LIGHT_WAIT = 10.0
    # #5 STATUE SILENCE: from her freeze call-out until a hold-fact/move-on, her mouth is CLOSED
    # (one optional whisper allowed). #3 FREEZE = REAL HOLD: praise only on a 'freeze_held' fact.
    statue = {"active": False, "ts": 0.0, "whispered": False, "allow": False}
    STATUE_MAX = 12.0
    # TRANSCRIPT-RACE (MACHINE-CERTIFY he-4 2026-09-01): the realtime API's transcription
    # event is flaky-slow (13.0s on he-4's name phrase vs 0.4-1.7s in clean EN runs — the
    # same disease behind en-10/en-13). The model hears the audio natively; the transcript
    # exists only as OUR INPUT-LOCK evidence. So the mic audio is tapped per-utterance and
    # REST-transcribed in parallel (same model), and whichever transcript arrives FIRST
    # runs the ONE validation path. The lock is not weakened: both racers funnel into the
    # same checks and the same one-shot; a per-utterance guard makes the loser a no-op.
    kidbuf = bytearray()          # pcm16@24k mirror of exactly what the mic sent OAI
    tap = {"on": False, "start": 0, "t": 0.0, "turns0": 0}   # 2026-12-13 Tap and talk (shared/kid-input.js)
    UTT_PREROLL = 14400           # 300ms pre-VAD audio included in each slice
    utt = {"n": 0, "start": 0, "handled": set()}
    spec = {"n": None, "t": 0.0}  # NOVA-LIVE2 (a): the utterance whose answer was asked for early, held until validated
    # LIVE2_OWE: the kept answer. cur = {"n": its turn, "ok": turn accepted, "verdict": the page let her answer it, "pend": later
    # pieces not judged yet, "audio": stashed pcm, "done": audio complete, "active": still generating, "her": her words, "t"}
    owe = {"cur": None}
    # NOVA-LEAD: step = the page's intro step; want = a step change waiting for the safe moment; verdict/ev = the page's
    # decision on the child's turn ("line" = a written step line replaces her answer, "answer" = her own answer goes out);
    # po_* = playback truth from the face server; outbox = producer notes waiting for the safe window.
    lead = {"on": False, "step": "NAME", "name": None, "want": None, "verdict": None, "ev": asyncio.Event(), "tx": {}, "ear": False,
            "po_ok": None, "po_seq": 0, "po_voiced": False, "po_pending": False, "po_t": 0.0, "outbox": [],
            "kid_talking": False, "kid_stop_t": 0.0, "win": None, "greeted": False, "variant": "", "greet_n": -1, "purge": set(), "guard": 0, "cuts": 0, "notes": {"sent": 0, "said": 0, "stale": 0}}
    # he-13: bare create_task results get GARBAGE-COLLECTED mid-flight (documented
    # asyncio gotcha) — all 5 racers vanished silently. Pin them until done.
    race_tasks = set()
    FREEZE_CALL_RE = _re.compile(r"(show me a freeze|like a statue|don'?t move|hold (it|still)|freeze!)", _re.I)

    # NOVA_FACE=ditto only: one in-order delay line (defined before the worker that fills it).
    delayed_q = asyncio.Queue()

    async def engine_worker():
        while True:
            pcm = await engine_q.get()
            if pcm is None: break
            try:
                if _NOVA_DITTO is not None:
                    # Ditto gets her voice the moment it exists (it needs the head start: every
                    # frame it returns is DITTO_PRIME frames behind the audio it was drawn from).
                    _NOVA_DITTO.feed(pcm)
                    if _NOVA_DITTO_DELAY_IN_RTLK:
                        # the OLD site, kept for an A/B only: the engine's copy is queued with a
                        # due time. This delays the engine too, so it costs turn latency.
                        await delayed_q.put((asyncio.get_event_loop().time()
                                             + _NOVA_DITTO.av_delay_ms / 1000.0, pcm))
                        continue
                    # the DEFAULT site: feed the engine now and let lk_bridge.py's drain_audio
                    # hold the published audio track back instead — a pure A/V offset, no added
                    # latency on the start of her turn. Falls through to the normal path below.
                _t0 = time.time()
                wav = await asyncio.get_event_loop().run_in_executor(None, pcm24_to_wav16, pcm)
                _t1 = time.time()
                await feed_engine(http, wav)
                if TRACE: tr("hop", "ffmpeg_ms=%d" % ((_t1 - _t0) * 1000), "post_ms=%d" % ((time.time() - _t1) * 1000), "audio_ms=%d" % (len(pcm) / 48), "q=%d" % engine_q.qsize())
            except Exception as e:
                print("worker err", e, flush=True)
    worker = asyncio.create_task(engine_worker())

    # It sleeps until each chunk's due time and then feeds the engine. The delay is a constant
    # OFFSET, not a per-chunk cost — chunk i+1's due time is never earlier than chunk i's, so
    # order holds and throughput is unchanged.
    async def delayed_engine_worker():
        while True:
            item = await delayed_q.get()
            if item is None: break
            due, pcm = item
            left = due - asyncio.get_event_loop().time()
            if left > 0: await asyncio.sleep(left)
            try:
                wav = await asyncio.get_event_loop().run_in_executor(None, pcm24_to_wav16, pcm)
                await feed_engine(http, wav)
            except Exception as e:
                print("delayed worker err", e, flush=True)
    delayed_worker = (asyncio.create_task(delayed_engine_worker())
                      if (_NOVA_DITTO is not None and _NOVA_DITTO_DELAY_IN_RTLK) else None)

    async def fire_freeze_demo():
        # Fire the baked freeze gesture on the avatar engine IF one exists on the
        # volume. Returns True only when the gesture actually fired, so the brain
        # never claims to demo a freeze it cannot show.
        fid = gesture["freeze_id"]
        if not fid:
            print("[FREEZE-DEMO] no baked gesture (FREEZE_GESTURE_ID empty) -> words-only", flush=True)
            return False
        try:
            async with http.get(ENGINE + "/set_avatar", params={"id": fid},
                                 timeout=aiohttp.ClientTimeout(total=6)) as r:
                ok = (r.status == 200)
            print("[FREEZE-DEMO] gesture", fid, "->", "FIRED" if ok else ("http " + str(r.status)), flush=True)
            if ok: gesture["freeze_fired"] = True
            return ok
        except Exception as e:
            print("[FREEZE-DEMO] err", e, flush=True)
            return False

    async def log(m):
        try: await ws_client.send_json({"type": "log", "msg": m})
        except Exception: pass

    try:
        async with http.ws_connect(RT_URL, headers={"Authorization": f"Bearer {KEY}"}, heartbeat=20) as oai:
            _intro = (request.query.get("intro") or "").strip().lower()
            _voice = (request.query.get("voice") or "").strip() or None   # V2: ?voice=coral etc. for instant A/B
            _freeze_mode = (_intro in ("freeze", "freeze4") or _intro.startswith("page"))   # V2.1: page owns the game -> brain self-triggers OFF
            # b0.27 FREEZE4: the page owns EVERY beat, intro and ending included — it stages her welcome itself and starts
            # the game without waiting for a name. So no name-asking greet (its ASK-LOCK then held the ending recap and she
            # said a re-invite instead — pod run 2026-11-11) and no silence invites. She speaks only the lines she is staged.
            _page_owns = (_intro == "freeze4" or _intro.startswith("page"))
            _v2v = V2V_INTRO and _intro == "freeze4"          # NOVA-GO5: the approved live intro on Freeze v4
            v2v = {"greeted": False, "await_name": False}
            if _v2v: print("[V2V-INTRO] on: the intro runs on PROMPT (greet + name, live chat); the page arms the light", flush=True)
            # NOVA-LEAD: Freeze v4, English (the Hebrew step lines are not written yet - docs/NOVA-LEAD-2026-11-26.md section 3)
            _lead = LEAD and _intro in ("freeze4", "page-energy", "page-energy4", "page-energy5", "page-energy6", "page-energy7") and not _hebrew   # page-energy: beta/energy-own.html (2026-12-06)
            lead["on"] = _lead
            lead["variant"] = {"page-energy4": "energy4", "page-energy5": "energy5", "page-energy6": "energy6", "page-energy7": "energy7"}.get(_intro, "")   # 2026-12-13 Energy v7: the Freeze intro + the big fast dance + the gold bar (LEAD_CORE_E7)   # 2026-12-07 Energy Dance v4: the level-drop intro (LEAD_CORE_E4)
            def lead_intro(): return _lead and not sgate["on"] and not sgate.get("ever")
            # START RIGHT (Refael's plays 2026-11-27: a noise before the greeting was answered "Ooh, Lily! I love that name" /
            # "Ooh, Mia"): nothing from the microphone is a turn until the page's GREET line has been sent; a sound that began
            # before it (utterance number <= greet_n) is never answered either.
            def lead_pre(n): return _lead and not sgate.get("ever") and (not lead["greeted"] or n <= lead["greet_n"])
            if LEAD: print("[LEAD]", ("on: v3 natural intro prompt (approved INTRO LEADER text), voice " + (_voice or lead_voice(lead["variant"])) + ", barge off, notes in the safe window") if _lead
                           else "requested but off (not the Freeze v4 page, or Hebrew)", flush=True)
            _tts_eleven = TTS == "eleven" and bool(EL_KEY) and not _hebrew and not _voice and not _lead   # ?voice= keeps the OpenAI A/B; NOVA-LEAD = native voice
            if TTS == "eleven": print("[TTS]", ("ElevenLabs " + EL_MODEL + (" (http per clause)" if EL_HTTP else " (websocket)") + " voice " + EL_VOICE) if _tts_eleven
                                      else "eleven requested but off (no key / Hebrew / ?voice=) - OpenAI voice", flush=True)
            await oai.send_json(session_update(freeze=_freeze_mode, voice=(_voice or (lead_voice(lead["variant"]) if _lead else None)),
                                               lang=("he" if _hebrew else "en"), gender=_gender,
                                               page=_intro.startswith("page"), v2v=_v2v, text_out=_tts_eleven,
                                               lead_step=("NAME" if _lead else None), lead_variant=lead["variant"]))
            if _tts_eleven and (EL_WARM or EL_CACHE or EL_OPENERS):
                async def _el_warm_prefill():
                    """NOVA-LIVE2: warm the TLS connection now; render her written lines into the cache once per process."""
                    t_ = time.time()
                    if EL_WARM:
                        try:
                            async with http.get("https://api.elevenlabs.io/v1/models", headers={"xi-api-key": EL_KEY},
                                                timeout=aiohttp.ClientTimeout(total=8)) as r_: await r_.read()
                            print("[TTS] warm-up %d ms" % ((time.time() - t_) * 1000), flush=True)
                        except Exception as _e: print("[TTS] warm-up failed", str(_e)[:80], flush=True)
                    if EL_OPENERS:
                        for w_ in OPENER_WORDS:
                            if w_.lower() in TOPEN: continue
                            try:
                                async with http.post(f"https://api.elevenlabs.io/v1/text-to-speech/{EL_VOICE}?output_format=pcm_24000",
                                                     headers={"xi-api-key": EL_KEY, "Content-Type": "application/json"},
                                                     json={"text": w_ + "!", "model_id": EL_MODEL, "language_code": "en",
                                                           "voice_settings": {"stability": 0.5, "similarity_boost": 0.8}},
                                                     timeout=aiohttp.ClientTimeout(total=20)) as r_:
                                    if r_.status == 200:
                                        TOPEN[w_.lower()] = _pcm_trim(await r_.read())
                                    else: print("[TTS] opener", w_, "http", r_.status, flush=True)
                            except Exception as _e: print("[TTS] opener failed", w_, str(_e)[:60], flush=True)
                        print("[TTS] openers ready:", {k: round(len(v) / 48000, 2) for k, v in TOPEN.items()}, flush=True)
                    if EL_CACHE:
                        lines = [V2V_GREET_LINE, LIVE2_SAYAGAIN["en"]] + [a for a, _ in REINVITE_LINES]
                        for ln in lines:
                            key = (EL_VOICE, EL_MODEL, ln.strip())
                            if key in TCACHE: continue
                            try:
                                async with http.post(f"https://api.elevenlabs.io/v1/text-to-speech/{EL_VOICE}?output_format=pcm_24000",
                                                     headers={"xi-api-key": EL_KEY, "Content-Type": "application/json"},
                                                     json={"text": ln, "model_id": EL_MODEL, "language_code": "en",
                                                           "voice_settings": {"stability": 0.5, "similarity_boost": 0.8}},
                                                     timeout=aiohttp.ClientTimeout(total=20)) as r_:
                                    if r_.status == 200:
                                        b_ = await r_.read(); TCACHE[key] = b_[:len(b_) // 2 * 2]
                                    else: print("[TTS] prefill http", r_.status, flush=True)
                            except Exception as _e: print("[TTS] prefill failed", str(_e)[:80], flush=True)
                        print("[TTS] written lines cached:", len(TCACHE), flush=True)
                asyncio.create_task(_el_warm_prefill())
            await log("connected to " + MODEL + " (voice " + VOICE + ")")
            # TRANSCRIPTION WARM-UP (he-17): the session's FIRST Hebrew transcription
            # keeps costing 12-14s — a cold path on the provider side that hits the name
            # beat, the one turn the whole intro hangs on. Burn the cold start NOW on a
            # throwaway clip (result discarded), so the kid's real first words are warm.
            if _hebrew:
                async def _warm():
                    try:
                        with open("/workspace/warmup_he.wav", "rb") as _f: _wb = _f.read()
                        f = aiohttp.FormData()
                        f.add_field("file", _wb, filename="w.wav", content_type="audio/wav")
                        f.add_field("model", "gpt-4o-transcribe")
                        f.add_field("language", "he")
                        async with aiohttp.ClientSession() as _ws_:
                            async with _ws_.post("https://api.openai.com/v1/audio/transcriptions",
                                                 headers={"Authorization": "Bearer " + KEY},
                                                 data=f, timeout=aiohttp.ClientTimeout(total=20)) as r:
                                print("[WARMUP] he transcription:", r.status, flush=True)
                    except Exception as _e:
                        print("[WARMUP] err", str(_e)[:60], flush=True)
                _wt = asyncio.create_task(_warm())
                race_tasks.add(_wt); _wt.add_done_callback(race_tasks.discard)
            # GREET FIRST — but only on the FIRST connect, not on a seamless reconnect
            # (browser sends ?rc=1 when re-establishing after an OpenAI session drop / 55min cap).
            if not request.query.get("rc") and not _page_owns:
                # GAME-SPECIFIC INTRO (2026-08-05). The generic opener asks for the child's
                # name and never mentions a game, which is wrong inside a game that has
                # already been chosen: the kid clicked FREEZE, so asking "which game?" or
                # "what's your name?" restarts onboarding they already finished.
                # A page declares its game with ?intro=<game> on the iframe URL.
                _intro = (request.query.get("intro") or "").strip().lower()
                if _intro == "freeze" and _hebrew:
                    # HEBREW MODE greet — same conversation contract as the EN freeze intro
                    _greet = ("Speak HEBREW ONLY. Say EXACTLY these words and NOTHING more: "
                              "היי! אני נובה - זמן לקפוא! איך קוראים לך? "
                              "Then STOP and wait. When they answer, echo the exact name you heard "
                              "warmly and keep a real short conversation in Hebrew - answer anything "
                              "they say. After their name or two exchanges, explain in Hebrew: when "
                              "the music plays you DANCE - when it stops... you FREEZE like a statue "
                              "(קופאים כמו פסל)! Then ask: מוכנים? Do NOT offer any other game. "
                              "Do NOT start counting down - the game begins only when they say yes.")
                elif _intro == "freeze":
                    # READY.md Part 1 (2026-08-27): the intro is a REAL conversation now —
                    # greet + name ask, echo the TRANSCRIPT name, answer anything, then
                    # steer to the freeze rule and the ready question. No example names.
                    _greet = ("Say EXACTLY these words and NOTHING more: "
                              "Hi! I'm Nova - FREEZE time! What's your name? "
                              "Then STOP and wait. When they answer, echo the exact name you heard "
                              "warmly and keep a real short conversation - answer anything they say. "
                              "After their name or two exchanges, explain: when the music plays DANCE - "
                              "when it stops... FREEZE! Then ask: Ready? Do NOT offer any other game. "
                              "Do NOT start counting down - the game begins only when they say yes.")
                elif _intro == "novasays" and _hebrew:
                    # NOVA SAYS Hebrew greet (b0.21-novasays): same conversation contract —
                    # greet + name, echo the transcript name, then the SNEAKY rule + ready.
                    _greet = ("Speak HEBREW ONLY. Say EXACTLY these words and NOTHING more: "
                              "היי! אני נובה, ואני שובבה! איך קוראים לך? "
                              "Then STOP and wait. When they answer, echo the exact name you heard "
                              "warmly, then explain in Hebrew: we play NOVA SAYS (נובה אומרת) - move "
                              "ONLY when I say נובה אומרת! If I don't say it - DON'T move! Then ask: "
                              "מוכנים? Do NOT offer any other game. The game begins only when they say yes.")
                elif _intro == "novasays":
                    # NOVA SAYS greet (b0.21-novasays, NOVA-SAYS.md §6): she is SNEAKY and
                    # delighted; greet + name ask, the one rule, then wait for a real yes.
                    _greet = ("Say EXACTLY these words and NOTHING more: "
                              "Hi! I'm Nova, and I'm SNEAKY! What's your name? "
                              "Then STOP and wait. When they answer, echo the exact name you heard "
                              "warmly and keep it short. Then explain: we play NOVA SAYS - move ONLY "
                              "when I say NOVA SAYS! If I don't say it... DON'T move! Then ask: Ready? "
                              "Do NOT offer any other game. Do NOT start counting down - the game "
                              "begins only when they say yes.")
                elif _hebrew:
                    # HEBREW regular intro (2026-09-07): the generic greet was English-only,
                    # so the commercial Hebrew intro opened in English and mixed languages.
                    # 2026-09-15: this greet asked the name and then said nothing about waiting,
                    # so she rolled straight on. The freeze greets have carried "Then STOP and
                    # wait" since 2026-08-27; the generic one — the greet the whole commercial
                    # intro uses — never got it. That is the founder's "she asks my name and
                    # doesn't wait to listen".
                    _greet = ("Speak HEBREW ONLY, and keep speaking Hebrew for the whole "
                              "conversation — never switch to English. Greet the kid in ONE "
                              "short excited line and say exactly these words and NOTHING more: "
                              "היי! אני נובה, מורת הריקוד הקסומה שלך! איך קוראים לך? "
                              "Then STOP. Say nothing at all until the child answers — no second "
                              "line, no encouragement, no explaining, no light, no game. Their "
                              "answer is the only thing that lets you speak again.")
                else:
                    _greet = ("Greet the kid in ONE short excited line and say exactly these words "
                              "and NOTHING more: "
                              "Hi! I'm Nova, your magical AI dance teacher! What's your name? "
                              "Then STOP. Say nothing at all until the child answers — no second "
                              "line, no encouragement, no explaining, no light, no game. Their "
                              "answer is the only thing that lets you speak again.")
                # PRODUCER-SILENT: the greet is a boundary by definition — the session has
                # just opened, there is no flow to interrupt and nobody to talk over.
                await boundary_open("connect")
                await speak_now(instructions=_greet, origin="greet")

            async def silence_watch():
                # TURN-GATE: after a stretch of kid silence, ONE gentle invite, then
                # stay quiet until real kid input. Never fires while she is speaking or
                # a response is active, so it can never self-chain or nag.
                while True:
                    await asyncio.sleep(1.0)
                    # V2.1 2026-08-07: in freeze mode the PAGE owns every beat — the brain
                    # never self-fires (the V2 greet says "you FREEZE!" which tripped the
                    # statue regex on her OWN words -> whisper + invented praise pre-yes).
                    if _freeze_mode and sgate["on"]:
                        continue     # game phase: the page owns every beat, brain never self-fires
                    if _page_owns and not (_v2v and v2v["await_name"] and not sgate["on"]):
                        continue     # FREEZE4: the page owns intro and ending too (NOVA-GO5 d: except the name wait)
                    if speaking["v"] or speaking["resp_active"]:
                        continue
                    # WAIT LAW (INTRO-V2V): she asked the child something. Nothing fires into
                    # that gap except the one re-invite below, which re-locks after it speaks.
                    if ask_lock["on"] and not (time.time() - turn["kid_ts"] >= SILENCE_RETRY_S
                                               and not turn["retried"]):
                        continue
                    # #5 STATUE: ONE quick whisper fills the hold naturally (~1.5s in), then silence.
                    if statue["active"] and not statue["whispered"] and time.time() - statue["ts"] > 1.5:
                        statue["whispered"] = True
                        # PRODUCER-SILENT: the whisper used to SPEAK into the middle of a hold —
                        # the one moment the silence itself is the game. It becomes memory: she
                        # learns a hold is running and stays quiet; the page owns the hold's
                        # sound. statue["allow"] is deliberately never set now, so the
                        # mouth-closed gate at response.created has no exception left.
                        print("[STATUE] whisper -> remembered (hold is silent)", flush=True)
                        await remember(_instr(
                            "The child is holding a freeze RIGHT NOW. Say nothing at all until the "
                            "hold ends. When you next speak, only mention the hold if a fact told "
                            "you they held it.",
                            "הילד מחזיק עכשיו קיפאון. אל תגידי כלום עד שהקיפאון נגמר. כשתדברי "
                            "בפעם הבאה, הזכירי את הקיפאון רק אם עובדה אמרה לך שהם באמת החזיקו."))
                        continue
                    # #5 STATUE timeout: no hold-fact within the window -> warm move-on (one-attempt law).
                    if statue["active"] and time.time() - statue["ts"] > STATUE_MAX:
                        statue["active"] = False
                        print("[STATUE] timeout -> warm move-on", flush=True)
                        # PRODUCER-SILENT: the END of a hold IS a boundary — the section she
                        # would be interrupting has just finished.
                        await boundary_open("hold-end")
                        await speak_now(origin="hold-end", instructions=_instr(
                            "The freeze hold is over. Warmly and with ZERO fail-feel, cheer them on and keep the "
                            "game moving — do NOT claim how well they froze.",
                            "הקיפאון נגמר. בחום ובלי שום תחושת כישלון, עודדי אותם והמשיכי את המשחק — "
                            "אל תגידי כמה טוב הם קפאו."))
                        continue
                    # INTRO-V2V (2026-09-14): the two light re-invite timers that used to live
                    # here are DELETED. The page owns the light beat now — it arms on the name
                    # event and ends in a real FACT or a RELEASE cue — so the brain firing its
                    # own 10s and 20s re-invites on top meant three producers talking at once,
                    # in English, over a child who was still answering.
                    quiet = time.time() - turn["kid_ts"]
                    if LIVE2:
                        # NOVA-LIVE2: count the child's silence from the end of HER line (+ her face delay), not from his last
                        # words. Pod 87x82: "Hm? I didn't catch that!" fired right after her greeting - his last words were
                        # >13 s old because the greeting itself took that long.
                        quiet = min(quiet, time.time() - speaking["last_chunk"] - LIVE2_FACE_DELAY_S)
                    if quiet >= SILENCE_RETRY_S and not turn["retried"]:
                        turn["retried"] = True
                        # FALSE-PRAISE FIX (2026-09-17). This used to describe a line and let
                        # her improvise it. On the founder's session she improvised
                        # "יופי, תחזיק רגע ככה" — "Great, hold it like that" — praising a
                        # shoulder raise that never happened, and the page had to send a
                        # correction ("nobody raised the shoulder"). [ORIGIN] auto: her own
                        # words. INTRO-V2V hardened success() and the 20s release() so neither
                        # can claim a win, but this third path was still free improvisation and
                        # the persona's TRUTH LAW alone did not hold it.
                        # Now she says a PRODUCER-WORDED line verbatim — there is no room left
                        # to invent a thing she saw — plus the release path's explicit ban.
                        _re_en, _re_he = REINVITE_LINES[turn["reinvite_i"] % len(REINVITE_LINES)]
                        turn["reinvite_i"] += 1
                        print("[TURN-GATE] silence %.0fs -> ONE gentle retry (verbatim): %s"
                              % (quiet, _re_he if _hebrew else _re_en), flush=True)
                        # PRODUCER-SILENT: 13s of silence with no turn IS a boundary — there is
                        # no flow to break — and this is the one path the spec keeps as speech.
                        # It stays VERBATIM (v1.0.7): the producer's words, not her improvisation.
                        await boundary_open("13s-silence")
                        await speak_now(
                            verbatim=(_re_he if _hebrew else _re_en), origin="reinvite",
                            extra=_instr(
                              "Do not add one word. You have NOT seen the child do anything: "
                              "never praise, never say you saw or noticed something, never "
                              "say to hold or keep going, never mention a shoulder, a light "
                              "or a game, and never use a name.",
                              "אל תוסיפי אף מילה. לא ראית את הילד עושה שום דבר: אף פעם אל "
                              "תחמיאי, אל תגידי שראית או שמת לב למשהו, אל תגידי להחזיק או "
                              "להמשיך, אל תזכירי כתף, אור או משחק, ואל תשתמשי בשם."))
                        # this IS her asking again — re-lock so it can fire only once per silence
                        ask_lock_set("re-invite")
            silwatch = asyncio.create_task(silence_watch())

            # QUEUED STAGED LINES (MACHINE-CERTIFY en-4): nova-say lines that arrived while
            # she was speaking wait here and fire the moment she goes idle — the ending
            # trio (score line, fun question) must never vanish behind a late verdict.
            saylater = []
            def say_wrap(line):
                # he-8: the English say-exactly wrapper around a Hebrew line got ignored —
                # the model swapped the score line for its own continuation ("ואנחנו חוזרים
                # לתנועה"). Language-matched + hardened wrapper (mirrors the he-1 cue fix).
                if _hebrew:
                    # 2026-09-07: commercial games stage ENGLISH exact lines ("Shoulder MAGIC!").
                    # If the line already IS Hebrew (freeze staged lines) say it verbatim; if it
                    # carries English, say its Hebrew TRANSLATION — never the English words.
                    if _re.search(r"[A-Za-z]", line):
                        return ("אמרי בעברית בלבד את המשמעות של השורה הבאה, בקול חם ונלהב, משפט קצר אחד. "
                                "אל תאמרי אף מילה באנגלית - תרגמי אותה לעברית: \"" + line + "\"")
                    return ("אמרי בקול רק את השורה הבאה, מילה במילה, בדיוק כפי שהיא כתובה. "
                            "אל תחליפי אותה במשפט אחר, אל תוסיפי מילים לפניה או אחריה, "
                            "ואל תגיבי לשיחה. רק השורה הזאת, פעם אחת, בקול חם ונלהב: "
                            '"' + line + '"')
                return ("Say ONLY this exact line out loud, word for word, exactly as written. "
                        "Do NOT replace it with another sentence, do NOT add words before or "
                        "after it, do NOT respond to the conversation. Just this line, once, "
                        'in your warm excited dance-teacher voice: "' + line + '"')
            def say_resp(line):
                # OUT-OF-BAND EXACT LINE (he-10): with conversation history in view the model
                # paraphrased EVERY staged Hebrew line, even on enforce-retry — momentum beat
                # instructions. conversation:"none" gives it NOTHING to blend with: its whole
                # world is one "repeat after me" message. Same live voice, same output path.
                _ask = ("חזרי אחריי מילה במילה, פעם אחת, בקול חם ונלהב: " if _hebrew
                        else "Repeat after me word for word, once, happy, bright and smiling, at a natural lively pace: " if _lead   # NOVA-LEAD: Refael "more calm"
                        else "Repeat after me word for word, once, warm and excited: ")
                return {"conversation": "none",
                        "instructions": say_wrap(line),
                        "input": [{"type": "message", "role": "user",
                                   "content": [{"type": "input_text", "text": _ask + line}]}]}
            def _air_free():
                """A page-owned game gap (voice 'air') with no answer owed to the child: the gap's line is not held back by
                microphone sounds (breath, steps, music) that were never words to her."""
                return bool(HEAR and _page_owns and sgate["on"] and sgate["mode"] == "air" and not hear["owed"])
            async def say_flush():
                while True:
                    await asyncio.sleep(0.4)
                    # PRODUCER-SILENT pump: a boundary that opened while she was mid-line (or
                    # while the engine was still draining) drains here the moment she idles.
                    # The boundary stays open until exactly one line has gone out, so a line
                    # is deferred, never dropped, and never lands on top of her own voice.
                    await speak_pump()
                    if not saylater: continue
                    if hold["on"]: saylater.clear(); continue          # paused game: staged lines die
                    # GAME HEARING (2026-11-27, Refael's play B: 3 of 6 freezes got her line). "The flamingo got away!" and
                    # "Oops, you kept moving." were queued behind a sound the microphone took for speech ("PITCH queued
                    # (busy)"), and a queued line was never said in the game: it waited here for the ENDING and was dropped
                    # when the gap closed. In a page-owned air gap the gap's ONE credited line goes out at her first free
                    # moment; only her owed ANSWER to the child's real words outranks it.
                    _airq = _air_free() and sgate.get("credit")
                    if sgate["on"] and not _airq: continue   # mid-game hold / no credit: staged lines wait
                    if ask_lock["on"]: continue   # WAIT LAW: she asked — nothing airs until he answers
                    # kid just spoke: HER REPLY airs first. 2.5s (was 5.0, he-7): with the
                    # transcript race her one-shot goes resp_active well inside 2.5s, and the
                    # 5s pause starved the ending trio out of the session's final window.
                    if time.time() - kidinput["ts"] < 2.5 and not _airq: continue
                    if speaking["resp_active"] or speaking["v"]: continue
                    if time.time() - speaking["last_chunk"] < 0.8: continue   # engine still draining
                    line = saylater.pop(0)
                    if line.lower() in spoken: continue
                    # PRODUCER-SILENT: a staged exact line is still speech — it goes out through
                    # speak_now, so it waits for a boundary like everything else.
                    print("PITCH say (flushed):", line[:60], flush=True)
                    if HEAR and _page_owns and not boundary["on"]:
                        if time.time() - speaking.get("sent", 0.0) <= 1.0:            # a response was asked for a moment ago:
                            saylater.insert(0, line); continue                        # wait for it, never two at once
                        boundary["on"] = True; boundary["why"] = "page-line"          # NOVA_HEAR (d): never stranded
                    await speak_now(verbatim=line, origin="say")
            sayflush_task = asyncio.create_task(say_flush())

            hear = {"owed": 0.0, "sent": 0.0, "text": ""}       # NOVA_HEAR: when the child's unanswered game turn was heard
            hv = {"on": 0.0, "iv": []}                          # page her-voice start/end = her voice as the browser played it
            def hv_audible(since):
                now = time.time()
                return sum(max(0.0, b - max(a, since)) for a, b in hv["iv"] + ([(hv["on"], now)] if hv["on"] else []))
            async def hear_game_reply(why):
                if not (sgate["on"] and sgate["mode"] == "air"): return
                if time.time() - hear["owed"] > HEAR_OWED_S: hear["owed"] = 0.0; return
                if gwin["known"] and (not gwin["open"] or gwin["used"] or time.time() > gwin["until"] - 2.5):
                    print("[DIRECTOR] her answer to the child waits for the next speak window (" + ("used" if gwin["used"] else "closed") + ")", flush=True); return
                if gwin["known"]: gwin["used"] = 1; gwin["by"] = gwin["until"]
                sgate["credit"] = 1; hear["sent"] = hear["owed"]; hear["owed"] = 0.0
                await boundary_open("air-credit", pump=False)
                print("[HEAR] game: answering the child (" + why + ") |", hear["text"][:50], flush=True)
                # no token cap: with max_output_tokens 60 the reply came back EMPTY ("incomplete: max_output_tokens", rig run go4b);
                # the 5-word limit is in the instruction and MIDGAME-BAN still cancels a 7th word / a question
                _fresh = (" The game cut you off just as you began to answer: say it in fresh words, not the same sentence."
                          if hear.pop("partial", False) else "")
                await speak_now(instructions=hear_reply_instr("game", _hebrew) + _fresh, origin="kid")

            async def spec_release():
                """NOVA-LIVE2 (a): the early answer's turn was validated - her held audio goes to the face now."""
                resp["spec_hold"] = False
                if spec.get("val") is not None: spec["ans_for"] = spec["val"]   # LIVE2_OWE: released, not heard yet = in flight
                speaking["v"] = True                  # her voice is about to play: the anti-echo gate closes now
                try: await ws_client.send_json({"type": "status", "speaking": True})
                except Exception: pass
                if resp.get("killed") or not audio_buf: return
                if not speaking.get("spoke"):
                    speaking["spoke"] = True
                    await ws_client.send_json({"type": "status", "state": "talking"})
                data = bytes(audio_buf); audio_buf.clear()
                for i in range(0, len(data), FLUSH):
                    speaking["last_chunk"] = time.time(); await engine_q.put(data[i:i+FLUSH])
                if not speaking["resp_active"]:
                    # the line was already complete when released: response.done's reopen has run, so reopen here
                    # (rig l2h: the mic stayed shut and every later line queued "busy")
                    async def _reopen():
                        while time.time() - speaking["last_chunk"] < GATE_COOLDOWN:
                            await asyncio.sleep(0.15)
                        if speaking["resp_active"]: return
                        speaking["v"] = False
                        print(f"GATE OPEN: mic live ({GATE_COOLDOWN}s after last chunk, live2 release)", flush=True)
                        await ws_client.send_json({"type": "status", "speaking": False, "state": "listening"})
                    asyncio.create_task(_reopen())
            async def spec_release_after(n, need=None):
                """NOVA-LIVE2: release once the child has been quiet long enough for a piece of this length."""
                voice_s = utt.get("dur", 9) - 0.9
                if need is None: need = LIVE2_SHORT_GAP_S if voice_s < LIVE2_SHORT_S else LIVE2_GAP_S
                wait = need - (time.time() - utt.get("stop_t", 0))
                if wait > 0:
                    print("[LIVE2] short piece (%.2f s of voice) - waiting %.2f s for more" % (voice_s, wait), flush=True)
                    await asyncio.sleep(wait)
                if resp.get("killed") or not resp.get("spec_hold") or utt["n"] != n: return   # he went on talking
                await spec_release()
            async def spec_start(n):
                """NOVA-LIVE2 (a): the child's turn is committed - ask for her answer NOW, hold its audio until validated."""
                if sgate["on"] or n in utt["handled"] or speaking["resp_active"] or speaking["v"]: return
                if lead_pre(n): return                                       # START RIGHT: no answer is made before the greeting
                if time.time() - speaking["last_chunk"] < 0.8: return
                await boundary_open("kid-turn", pump=False)
                _talk_hear = HEAR and _page_owns and not (_v2v and not sgate.get("ever"))
                ok = await (speak_now(instructions=hear_reply_instr("talk", _hebrew), origin="kid") if _talk_hear
                            else speak_now(bare=True, origin="kid"))
                if not ok: return
                spec["n"] = n; spec["t"] = time.time(); resp["spec_hold"] = True; spec["created"] = False; spec.pop("kill_next", None)
                spec["val"] = None; spec.pop("stash_next", None); spec["ans_for"] = None
                kidinput["ts"] = time.time()          # her reply is TO the child: the 6 s kid-reply windows apply (truth gates)
                tr("live2.spec_asked", "utt", n); print("[LIVE2] early answer asked for utt", n, flush=True)
                async def _timeout():
                    await asyncio.sleep(LIVE2_SPEC_TIMEOUT_S)
                    if spec["n"] == n:
                        if not spec.get("created", True): spec["kill_next"] = True
                        spec["n"] = None; resp["killed"] = True; resp["spec_hold"] = False; audio_buf.clear()
                        print("[LIVE2] early answer cancelled - no transcript in", LIVE2_SPEC_TIMEOUT_S, "s", flush=True)
                        await cancel_speech("live2: no transcript")
                asyncio.create_task(_timeout())

            async def room_fix(why):
                """ROOM: decide once, at her greeting, how loud the room is (the mic before it = the room)."""
                if not ROOM or room["fixed"]: return
                if room["secs"] < 1.0 or not room["rms"]:
                    print("[ROOM] not measured (%s): %.1f s of mic before the greeting" % (why, room["secs"]), flush=True); room["fixed"] = True; return
                v = sorted(room["rms"]); fl = v[int(len(v) * 0.2)]
                room["floor_db"] = 20 * math.log10(max(fl, 1) / 32768.0); room["loud"] = room["floor_db"] > ROOM_LOUD_DBFS; room["fixed"] = True
                tr("room.floor", "%.1f" % room["floor_db"], "loud" if room["loud"] else "quiet")
                print("[ROOM] floor %.1f dBFS over %.1f s of mic (%s) -> %s" % (room["floor_db"], room["secs"], why,
                      ("LOUD: VAD threshold %.2f, a piece under %.1f s of voice needs both ears" % (ROOM_VAD_LOUD, ROOM_SHORT_S)) if room["loud"] else "quiet"), flush=True)
                if room["loud"]:
                    try:
                        if SEMVAD: raise RuntimeError("semantic_vad on: the loud-room VAD threshold does not apply")
                        await oai.send_json({"type": "session.update", "session": {"type": "realtime", "audio": {"input": {"turn_detection": {
                            "type": "server_vad", "threshold": ROOM_VAD_LOUD, "prefix_padding_ms": 300, "silence_duration_ms": turn_silence_ms(lead.get("variant", "")),
                            "create_response": False, "interrupt_response": False}}}}})
                    except Exception as _e: print("[ROOM] VAD update failed:", str(_e)[:80], flush=True)
            # ── LIVE2_OWE (2026-11-30): noise must never cancel a real answer ────────────────────────────────────────────
            def owe_keep(new_n, inflight=False):
                """A new sound (utt new_n) started while her answer to the child's last turn is held: keep that answer aside -
                   its audio is stashed, never played - until the pieces after it are judged (owe_piece). True = kept.
                   inflight = her (not held) answer to an ACCEPTED turn was being made and nothing of it was heard yet."""
                if inflight: k = spec.get("ans_for")
                else: k = spec["n"] if spec["n"] is not None else spec.get("val")
                if k is None or k >= new_n: return False
                R = {"n": k, "ok": inflight or spec["n"] is None, "verdict": inflight or (not lead_intro()) or spec.get("verdict_n") == k, "pend": {new_n},
                     "audio": bytearray(audio_buf), "done": False, "active": False, "her": None, "told": False, "killed": False,
                     "t": time.time(), "step": lead.get("step")}
                audio_buf.clear()
                spec["ans_for"] = None
                if inflight and not speaking["resp_active"]: spec["stash_next"] = R; R["active"] = True  # asked, not born yet
                elif not inflight and not spec.get("created", True): spec["stash_next"] = R; R["active"] = True      # not born yet: stashed at birth
                elif speaking["resp_active"]: resp["stash"] = R; R["active"] = True              # still being made: the rest is stashed
                else:                                                                             # complete, held: its words already went to the page
                    R["done"] = True; R["her"] = resp.get("last_txt"); R["told"] = True; R["killed"] = bool(resp.get("killed"))
                owe["cur"] = R
                async def _ttl():
                    await asyncio.sleep(LIVE2_OWE_TTL_S + 0.1)
                    if owe["cur"] is R: await owe_try("ttl")
                asyncio.create_task(_ttl())
                return True
            def owe_drop(why):
                """The kept answer is not said: a real piece replaced it, the page took the turn, or it is too old."""
                R = owe["cur"]
                if R is None: return
                owe["cur"] = None
                tr("owe.dropped"); print("[OWE] kept answer for utt %s not said (%s)" % (R["n"], why), flush=True)
                if R.get("active") and resp.get("stash") is R and speaking["resp_active"]:
                    asyncio.create_task(cancel_speech("owe: the kept answer is not needed"))
            def owe_piece(n, accepted, why=""):
                """A piece was judged. Its own turn: accepted -> ok, dropped -> nothing is owed. A later piece: real -> the whole
                   speech gets one answer (as before); dropped -> it no longer stands between the child and her kept answer."""
                R = owe["cur"]
                if R is None: return
                if n == R["n"]:
                    if accepted: R["ok"] = True; print("[OWE] utt %s accepted - its kept answer waits for the pieces after it %s" % (n, sorted(R["pend"])), flush=True)
                    else: owe_drop("its own turn was dropped: " + why)
                    return
                if n < R["n"]: return
                if accepted: owe_drop("utt %s is a real piece - the whole speech gets one answer" % n); return
                R["pend"].discard(n); print("[OWE] utt %s was not a turn (%s) - it does not cancel her answer to utt %s" % (n, why[:60], R["n"]), flush=True)
            async def owe_try(why):
                """Say the kept answer the moment nothing stands in its way: its turn accepted, the page let her answer it, every
                   later piece judged and dropped. The same audio if it was complete; else the same words; else a fresh answer."""
                R = owe["cur"]
                if R is None: return
                if time.time() - R["t"] > LIVE2_OWE_TTL_S: owe_drop("older than %.1f s" % LIVE2_OWE_TTL_S); return
                if not (R["ok"] and R["verdict"] and not R["pend"]): return
                owe["cur"] = None
                t_ = time.time()
                while R.get("active") and not R.get("done") and time.time() - t_ < LIVE2_OWE_GEN_S: await asyncio.sleep(0.03)
                tr("owe.release", why)
                if R.get("done") and R["audio"] and not R.get("killed"):
                    data = bytes(R["audio"]); R["audio"] = bytearray()
                    print("[OWE] her kept answer to utt %s goes out now (%s): %.2f s of audio, %d ms after it was kept | %s" % (
                        R["n"], why, len(data) / 48000.0, (time.time() - R["t"]) * 1000, (R.get("her") or "")[:50]), flush=True)
                    speaking["v"] = True                                   # her voice is about to play: the anti-echo gate closes
                    try: await ws_client.send_json({"type": "status", "speaking": True, "state": "talking"})
                    except Exception: pass
                    for i in range(0, len(data), FLUSH):
                        speaking["last_chunk"] = time.time(); await engine_q.put(data[i:i+FLUSH])
                    her = (R.get("her") or "").strip()
                    if her and not R.get("told"):
                        try: await ws_client.send_json({"type": "nova_done", "text": her})
                        except Exception: pass
                        spoken.add(her.lower()); herlast["txt"] = her.lower(); herlast["t"] = time.time()
                    async def _reopen():
                        while time.time() - speaking["last_chunk"] < GATE_COOLDOWN: await asyncio.sleep(0.15)
                        if lead_intro(): await lead_wait_played()
                        if speaking["resp_active"] or time.time() - speaking["last_chunk"] < GATE_COOLDOWN: return   # a newer line owns the gate
                        speaking["v"] = False
                        print(f"GATE OPEN: mic live ({GATE_COOLDOWN}s after last chunk, owed answer)", flush=True)
                        try: await ws_client.send_json({"type": "status", "speaking": False, "state": "listening"})
                        except Exception: pass
                    asyncio.create_task(_reopen())
                    return
                her = (R.get("her") or "").strip() if not R.get("killed") else ""
                print("[OWE] her kept answer to utt %s was not complete - %s (%s)" % (R["n"], ("the same words: " + her[:50]) if her else "a fresh answer", why), flush=True)
                await boundary_open("kid-turn", pump=False)
                if her: await speak_now(verbatim=her, origin="kid")
                else: await speak_now(bare=True, origin="kid")

            # ── NOVA-LEAD (docs/NOVA-LEAD-2026-11-26.md) ──────────────────────────────────────────────────────────────
            async def lead_idle(cap=2.5):
                """LOCAL GUARD: nothing is asked of the model while a response is active (or was just asked for)."""
                t_ = time.time()
                while (speaking["resp_active"] or time.time() - speaking.get("sent", 0.0) < 0.15) and time.time() - t_ < cap:
                    await asyncio.sleep(0.03)
                return not speaking["resp_active"]
            async def lead_apply_step():
                """The per-step prompt is swapped only when no response is active (design 2b)."""
                if not lead["want"]: return
                if speaking["resp_active"]:
                    lead["guard"] += 1; print("[LEAD] guard: session.update held - a response is active", flush=True); return
                st, nm = lead["want"]; lead["want"] = None
                try:
                    await oai.send_json({"type": "session.update", "session": {"type": "realtime", "instructions": lead_instructions(st, nm, lead["ear"], lead["variant"])}})
                    lead["step"] = st; lead["name"] = nm
                    if nm: l2n["name"] = nm
                    tr("lead.step", st); print("[LEAD] step", st, "(name: " + (nm or "-") + ") - prompt swapped", flush=True)
                except Exception as _e: print("[LEAD] step switch failed:", str(_e)[:80], flush=True)
            async def lead_kill_answer(why):
                """Her own answer to the child's turn (held or being made) is replaced by a written step line: never heard."""
                owe_drop("the page took the turn: " + why)
                if lead.get("variant") in ("energy4", "energy5", "energy6", "energy7"):
                    # Energy Dance v4 pod run cnkof0ostihs8w (2026-12-07): the child's full turn ("Yes, I am ready.") was accepted while her
                    # baked "Yesss!" played; its answer waited in speak_q ("queued (busy)") and was said in the 3-2-1 ("Awesome, let's do
                    # this together!"). The page took the turn: a queued answer to the child goes too. (energy4 only - Freeze v4 unchanged)
                    _n = len(speak_q); speak_q[:] = [x for x in speak_q if x[2] != "kid"]
                    if len(speak_q) != _n: print("[LEAD] queued answer to the child dropped (" + why + ")", flush=True)
                if resp.get("spec_hold") or (speaking["resp_active"] and (resp.get("origin") or resp.get("last_origin")) in ("kid", "sayagain")):
                    t_ = time.time()
                    while spec.get("n") is not None and not spec.get("created", True) and time.time() - t_ < 0.3: await asyncio.sleep(0.02)
                    spec["n"] = None; resp["killed"] = True; resp["spec_hold"] = False; audio_buf.clear()
                    print("[LEAD] her own answer dropped (" + why + ")", flush=True)
                    if speaking["resp_active"]: await cancel_speech("lead: " + why)
            lead_lock = asyncio.Lock()
            async def lead_say(line, kill, step, name=None, noname=None):
                # ONE LINE AT A TIME, IN THE PAGE'S ORDER (pod u2sxm5up5hy5kd 2026-11-26: the light line waited 0.46 s for the
                # second transcript and "Yes! You got it!" + the GO line overtook it - she said the light line after GO).
                async with lead_lock:
                    await lead_say_1(line, kill, step, name, noname)
            async def lead_say_1(line, kill, step, name=None, noname=None):
                """A written step line, word for word, through the one speech verb. kill = it REPLACES her answer to the
                   child's turn (name caught -> the light line). Otherwise it queues behind whatever she is saying.
                   name = the page's caught name inside this line (the LIGHT line): NAME SAFETY decides how it is said."""
                lead["verdict"] = "line"; lead["ev"].set(); owe_drop("a step line from the page")
                if kill: await lead_kill_answer("the step line replaces it")
                ear = False; spoken_line = line
                if name:
                    t_ = time.time(); ok = False
                    while True:
                        # agreement = the name (or a 1-edit neighbour) is in the transcripts of BOTH sources for one turn
                        ok = any(len(d_) > 1 and all(lead_name_agrees(name, [tx]) for tx in d_.values())
                                 for d_ in (lead["tx"][n_] for n_ in sorted(lead["tx"])[-3:]))
                        # 2026-12-12 Energy v6 (pod tidf5vstyieyp3: the 2nd ear's "My name is Shooky." came ~1 s after the 0.5 s wait -> the name
                        # was blocked all game): energy6 waits up to LEAD_E6_NAME_EAR_S for the second ear of the turn that holds the name,
                        # and stops as soon as both ears of that turn are in (agree or not)
                        _wait = LEAD_E6_NAME_EAR_S if lead["variant"] == "energy6" else LEAD_NAME_WAIT_S
                        _both = any(len(d_) > 1 and any(name.lower() in (tx or "").lower() for tx in d_.values())
                                    for d_ in (lead["tx"][n_] for n_ in sorted(lead["tx"])[-3:]))
                        if ok or time.time() - t_ >= _wait or (_both and lead["variant"] == "energy6"): break
                        await asyncio.sleep(0.03)
                    ok = ok or any(len(d_) > 1 and all(lead_name_agrees(name, [tx]) for tx in d_.values())
                                   for d_ in (lead["tx"][n_] for n_ in sorted(lead["tx"])[-3:]))   # the ear that just came in counts
                    ear = not ok
                    if ok:                                                       # 2026-12-12 Energy v6: the name as the CLEARER ear spelled it
                        _best, _bc = name, None
                        for n_ in sorted(lead["tx"])[-3:]:
                            for src_, tx_ in lead["tx"][n_].items():
                                w_ = lead_name_match(name, [tx_]); c_ = (lead.get("txc", {}).get(n_, {}).get(src_) or [None])[0]
                                if w_ and c_ is not None and (_bc is None or c_ > _bc): _best, _bc = w_[:1].upper() + w_[1:].lower(), c_
                        lead["name_ok"] = _best                                  # every later line of hers uses this spelling
                        if lead["variant"] == "energy6": lead["want"] = ((lead["want"] or (lead["step"], None))[0], _best)   # her prompt carries it
                        if _best != name:
                            print("[LEAD] name spelled as the clearer ear wrote it: %s -> %s (conf %.2f)" % (name, _best, _bc), flush=True)
                            spoken_line = line.replace(name, _best); name = _best
                    print("[LEAD] name '%s': %s (%s; waited %d ms)" % (name, "both transcripts agree - written line" if ok
                          else "NOT confirmed - the written no-name light line; she may use the name as she heard it later",
                          " | ".join("%s=%s" % kv for n_ in sorted(lead["tx"])[-3:] for kv in lead["tx"][n_].items())[:120],
                          (time.time() - t_) * 1000), flush=True)
                    tr("lead.name", "agree" if ok else "ear")
                    try: await ws_client.send_json({"type": "lead_name", "name": name, "path": "written" if ok else "ear"})
                    except Exception: pass
                    if ear:
                        lead["ear"] = True                                       # from here on the prompt never carries the unconfirmed name
                        lead["want"] = ((lead["want"] or (lead["step"], None))[0], None)
                if not await lead_idle():
                    lead["guard"] += 1; lead["cuts"] += 1
                    print("[LEAD] guard: a response was still active after 2.5 s - cancelled for the step line", flush=True)
                    resp["killed"] = True; audio_buf.clear(); await cancel_speech("lead: step line"); await lead_idle(1.0)
                await lead_apply_step()
                spoken.discard(line.lower()); sayenf["tried"].discard(line)      # a ladder may say a line again by design
                boundary["on"] = True; boundary["why"] = "lead-step"
                said = (noname or (spoken_line if lead["variant"] == "energy7" else LEAD_LIGHT_NONAME)) if ear else spoken_line   # 2026-12-13: energy7 has no shoulder line                        # the page still hears "played" for ITS line text
                tr("lead.say", step or "?", said[:30].replace(" ", "_")); print("[LEAD] step line (" + (step or "?") + "):", said, flush=True)
                spoken.discard(said.lower()); sayenf["tried"].discard(said)
                if step == "GREET" and not lead["greeted"]:
                    await room_fix("her greeting")
                    lead["greeted"] = True; lead["greet_n"] = utt["n"]
                    print("[LEAD] greeting goes out - the microphone counts from the next sound (after utt %s)" % utt["n"], flush=True)
                await _speak_send(None, said, "say", None, False)
                asyncio.create_task(lead_line_played(line, step))
            async def lead_gen(kind, kill, step, gid, name=None, said=None):
                """LEAD v2: a line the page asks for that SHE words herself (LEAD_GEN[kind]) - the light invitation when no
                   child turn carries it, the shoulder result. kill = it replaces her own answer to the child's turn (the
                   over-talk steer). One line at a time, in the page's order; never while a response is active."""
                async with lead_lock:
                    lead["verdict"] = "line"; lead["ev"].set(); owe_drop("a led line from the page")
                    if kill: await lead_kill_answer("a led line replaces it (" + kind + ")")
                    if not await lead_idle():
                        lead["guard"] += 1; lead["cuts"] += 1
                        print("[LEAD] guard: a response was still active after 2.5 s - cancelled for the led line", flush=True)
                        resp["killed"] = True; audio_buf.clear(); await cancel_speech("lead: led line"); await lead_idle(1.0)
                    await lead_apply_step()
                    boundary["on"] = True; boundary["why"] = "lead-gen"
                    tr("lead.gen", step or "?", kind); print("[LEAD] led line (" + (step or "?") + ", " + kind + ") - her own words", flush=True)
                    _gt = lead_gen_text(kind, lead["variant"])
                    if lead["variant"] == "energy6" and kind == "win":   # 2026-12-12 v6 (pods lh2k19moiliaom / wkol8wmn4z51ze: she cheered "Shooky")
                        _gt = lead_e6_win(None if lead.get("ear") else lead.get("name_ok"))
                    if lead["variant"] == "energy7":
                        # 2026-12-13 Energy v7 (pod 347hbacwsjde0j, 2 of 4 runs: the stage note was ignored and she answered the name turn
                        # again - "Hi Shuki, I'm happy you're here." / "Nice to meet you, Shuki." for the gold bar and the win): her led line is
                        # made OUT OF BAND (conversation "none", as say_resp) from her energy7 persona + the stage note + the facts the page
                        # gives (the name it caught, the child's last words) - still her own words, nothing in the conversation to blend with.
                        _gt = lead_e7_gen_payload(_gt, name, said)
                    await _speak_send(_gt, None, "leadgen", None, False)
                    asyncio.create_task(lead_line_played("gen:" + str(gid), step))
            async def lead_baked(key, kill, step):
                """2026-12-07 Energy Dance v4 (beta/energy4.html): a FIXED line - audio/energy4/<key>.pcm (24 kHz mono s16le, OpenAI TTS
                   shimmer, tools/energy4_voice.py) - goes the way her own voice goes (engine_q -> the face server -> Ditto lips on her
                   body + her voice track), so her lips move on it. One line at a time in the page's order (lead_lock), never over an
                   active response; the page hears lead_played with text = key. A missing file is said in the log and to the page
                   (lead_warn) - never silent."""
                async with lead_lock:
                    lead["verdict"] = "line"; lead["ev"].set(); owe_drop("a baked line from the page")
                    if kill: await lead_kill_answer("a baked line replaces it (" + key + ")")
                    if not await lead_idle():
                        lead["guard"] += 1; lead["cuts"] += 1
                        print("[LEAD] guard: a response was still active after 2.5 s - cancelled for the baked line", flush=True)
                        resp["killed"] = True; audio_buf.clear(); await cancel_speech("lead: baked line"); await lead_idle(1.0)
                    await lead_apply_step()
                    try:
                        _bp = os.path.join(BAKED_DIR, key + ".pcm")
                        if key.startswith(("e6_", "h6_")): _bp = os.path.join("/workspace/audio/energy6", key + ".pcm")   # 2026-12-12 Energy v6 (tools/energy6_voice.py)
                        with open(_bp, "rb") as _f: data = _f.read()
                    except Exception as _e:
                        print("[LEAD] baked line MISSING:", key, str(_e)[:80], flush=True)
                        try: await ws_client.send_json({"type": "lead_warn", "what": "baked line missing: " + key})
                        except Exception: pass
                        return
                    tr("lead.baked", step or "?", key); print("[LEAD] baked line (" + (step or "?") + "):", key, "%.2f s" % (len(data) / 48000.0), flush=True)
                    speaking["v"] = True                                   # her voice is about to play: the anti-echo gate closes
                    try: await ws_client.send_json({"type": "status", "speaking": True, "state": "talking"})
                    except Exception: pass
                    for i in range(0, len(data) // 2 * 2, FLUSH):
                        speaking["last_chunk"] = time.time(); await engine_q.put(data[i:i+FLUSH])
                    async def _reopen():
                        while time.time() - speaking["last_chunk"] < GATE_COOLDOWN: await asyncio.sleep(0.15)
                        if lead_intro(): await lead_wait_played()
                        if speaking["resp_active"] or time.time() - speaking["last_chunk"] < GATE_COOLDOWN: return   # a newer line owns the gate
                        speaking["v"] = False
                        print(f"GATE OPEN: mic live ({GATE_COOLDOWN}s after last chunk, baked line)", flush=True)
                        try: await ws_client.send_json({"type": "status", "speaking": False, "state": "listening"})
                        except Exception: pass
                    asyncio.create_task(_reopen())
                    asyncio.create_task(lead_line_played(key, step))
            async def lead_line_played(line, step):
                """Tell the page when THIS written line has played out (face-server truth; timer if it has none)."""
                t_ = time.time()
                while not speaking["resp_active"] and time.time() - t_ < 2.0: await asyncio.sleep(0.03)
                while speaking["resp_active"] and time.time() - t_ < 12.0: await asyncio.sleep(0.03)
                await asyncio.sleep(0.15)                                        # the last piece reaches the engine queue
                while not engine_q.empty() and time.time() - t_ < 14.0: await asyncio.sleep(0.03)
                if lead["po_ok"]:
                    await asyncio.sleep(0.25); await lead_wait_played(8.0); src = "face"
                else:
                    await asyncio.sleep(max(0.0, speaking["last_chunk"] + LIVE2_FACE_DELAY_S - time.time())); src = "timer"
                tr("lead.line_played", step or "?", src, int((time.time() - t_) * 1000))
                try: await ws_client.send_json({"type": "lead_played", "text": line, "step": step, "src": src})
                except Exception: pass
            async def kid_typed(text, src="typed"):
                """2026-12-13: a typed (or tap-and-talk) child turn = the child's turn, exactly as a validated transcript."""
                text = " ".join((text or "").split())[:200]
                if not text: return
                async def _drop(why):
                    print("[%s] dropped (%s): %s" % (src.upper(), why, text[:40]), flush=True)
                    try: await ws_client.send_json({"type": "you_drop", "why": why + " (" + src + ")", "text": text[:80]})
                    except Exception: pass
                if is_garble(text): return await _drop("garble")
                if _lead and not lead["greeted"] and not sgate.get("ever"): return await _drop("before her greeting")
                inlock["valid_turns"] += 1; turn["kid_ts"] = time.time(); turn["retried"] = False; kidinput["ts"] = time.time()
                await ask_lock_clear(src)
                if YES_RE.search(text): consent["yes_ts"] = time.time(); print("[CONSENT] real yes (%s)" % src, flush=True)
                try: open("/workspace/convo.log", "a", encoding="utf-8").write(time.strftime("%H:%M:%S ") + "KID:  " + text + "   [" + src + "]\n")
                except Exception: pass
                print("[%s] kid turn: %s" % (src.upper(), text[:60]), flush=True); tr("kid." + src)
                await ws_client.send_json({"type": "you_text", "text": text, "src": src})
                await remember(text, role="user")
                if lead_intro():
                    lead["verdict"] = None; lead["ev"].clear()
                    await boundary_open("tap", pump=False)
                    asyncio.create_task(lead_after_turn(utt["n"], text, False))
                elif sgate["on"]:
                    print("[%s] game phase: context only" % src.upper(), flush=True)
                else:
                    await boundary_open("tap", pump=False); await speak_now(bare=True, origin="kid")
            async def tap_finish(seg, turns0):
                """Tap and talk released: the voice detector's own turn wins; else the slice is transcribed (boosted) here."""
                await asyncio.sleep(TAP_WAIT_S)
                if inlock["valid_turns"] > turns0:
                    print("[TAP] the voice detector already made a turn of it - nothing more", flush=True); return
                if len(seg) < 24000 * 2 * 0.3:
                    try: await ws_client.send_json({"type": "you_drop", "why": "tap: under 0.3 s of sound", "text": ""})
                    except Exception: pass
                    return
                try:
                    import array as _array, io as _io
                    _pcm = _array.array("h"); _pcm.frombytes(seg[:len(seg) // 2 * 2]); _peak = max((abs(v) for v in _pcm), default=0)
                    if 0 < _peak < 22000:
                        _g = min(8.0, 22000.0 / _peak)
                        for _i in range(len(_pcm)): _pcm[_i] = max(-32768, min(32767, int(_pcm[_i] * _g)))
                    bio = _io.BytesIO()
                    with wave.open(bio, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(_pcm.tobytes())
                    f = aiohttp.FormData(); f.add_field("file", bio.getvalue(), filename="tap.wav", content_type="audio/wav")
                    f.add_field("model", "gpt-4o-transcribe"); f.add_field("language", "he" if _hebrew else "en")
                    async with aiohttp.ClientSession() as _s:
                        async with _s.post("https://api.openai.com/v1/audio/transcriptions", headers={"Authorization": "Bearer " + KEY},
                                           data=f, timeout=aiohttp.ClientTimeout(total=8)) as r:
                            txt = ((await r.json()).get("text") or "").strip() if r.status == 200 else ""
                    print("[TAP] transcribed (peak %d): %s" % (_peak, txt[:60]), flush=True)
                except Exception as _e:
                    txt = ""; print("[TAP] transcription failed:", str(_e)[:80], flush=True)
                if inlock["valid_turns"] > turns0: return
                if txt: await kid_typed(txt, "tap")
                else:
                    try: await ws_client.send_json({"type": "you_drop", "why": "tap: no words heard", "text": ""})
                    except Exception: pass
            async def lead_after_turn(n, ktxt, held):
                """The child's validated turn in an intro step: the PAGE decides (it owns the name catch and the steps)."""
                try: await asyncio.wait_for(lead["ev"].wait(), LEAD_VERDICT_S)
                except asyncio.TimeoutError:
                    if lead_e6_hold(lead["variant"], lead["step"], lead.get("want")):
                        # 2026-12-12 Energy v6 (pod wkol8wmn4z51ze: "Hi Shooky, I love that name!" went out before the page's confirmed name
                        # line): in GREET / NAME the page owns the child's turn - no verdict = no answer of her own; the page decides
                        # (its written name line, or leadAnswer for a turn without a name). Waits for the page as long as the turn is fresh.
                        try: await asyncio.wait_for(lead["ev"].wait(), LEAD_E6_NAME_WAIT_S)
                        except asyncio.TimeoutError: pass
                        if lead["verdict"] != "answer":
                            print("[LEAD] energy6: name turn - no answer of her own (the page owns it):", (ktxt or "")[:40], flush=True)
                            tr("lead.e6_name_turn_dropped"); await lead_kill_answer("energy6: the page answers the name turn"); return
                    else:
                        lead["guard"] += 1; print("[LEAD] guard: no verdict from the page in %.1f s - her own answer goes out" % LEAD_VERDICT_S, flush=True)
                if lead["verdict"] == "line": return
                if (lead["want"][0] if lead["want"] else lead["step"]) in ("GO", "GAME"):   # the step the page asked for, even if its prompt swap is still waiting
                    # LEAD v3: exactly ONE go line. Play B 2026-11-27: two more "let's dance" lines were her own answers to
                    # turns during GO ("Ha, that shoulder lift was lovely; let's dance!", "Yes, that spark is back...").
                    print("[LEAD] turn during GO gets no answer of its own (one go line only):", (ktxt or "")[:40], flush=True)
                    tr("lead.go_turn_dropped"); await lead_kill_answer("one go line only"); return
                if owe["cur"] is not None and owe["cur"]["n"] == n:            # LIVE2_OWE: her answer was kept aside
                    owe["cur"]["verdict"] = True; await owe_try("the page let her answer utt %s" % n); return
                spec["verdict_n"] = n
                if held: await spec_release_after(n, LIVE2_FILLER_WAIT_S if LIVE2_FILLER_RE.match(ktxt) else None)
                else: spec["ans_for"] = n; await speak_now(bare=True, origin="kid")   # LIVE2_OWE: this answer belongs to turn n
            async def lead_wait_played(cap=8.0):
                """MIC GATE on playback truth: wait until the face server has put her last voiced frame on air."""
                if not lead["po_ok"]: return
                t_ = time.time()
                while (lead["po_voiced"] or lead["po_pending"] or not engine_q.empty()) and time.time() - t_ < cap: await asyncio.sleep(0.05)
            def lead_safe():
                """THE SAFE WINDOW (design 2d): her last line finished playing, the child silent, nothing being made."""
                return (not speaking["resp_active"] and not speaking["v"] and engine_q.empty() and not resp.get("spec_hold")
                        and not lead["po_voiced"] and not lead["po_pending"]
                        and time.time() - speaking.get("sent", 0.0) > 0.5 and time.time() - speaking["last_chunk"] > 0.4
                        and not lead["kid_talking"] and time.time() - lead["kid_stop_t"] >= LEAD_SILENT_S
                        and time.time() - kidinput["ts"] > 1.0)
            async def lead_loop():
                """playback truth (poll the face server) + the producer outbox."""
                last_win = None
                while True:
                    await asyncio.sleep(0.1)
                    try:
                        async with http.get(ENGINE + "/played_out", timeout=aiohttp.ClientTimeout(total=1)) as r_:
                            d_ = await r_.json(content_type=None) if r_.status == 200 else None
                    except Exception: d_ = None
                    if d_ is None or "seq" not in d_:
                        if lead["po_ok"] is not False:
                            lead["po_ok"] = False; print("[LEAD] played_out NOT available from the face server - timer fallback for the mic gate and notes", flush=True)
                            try: await ws_client.send_json({"type": "lead_warn", "what": "played_out unavailable (timer fallback)"})
                            except Exception: pass
                        lead["po_voiced"] = time.time() - speaking["last_chunk"] < LIVE2_FACE_DELAY_S; lead["po_pending"] = False
                    else:
                        if lead["po_ok"] is not True: lead["po_ok"] = True; print("[LEAD] played_out live from the face server", flush=True)
                        lead["po_voiced"] = bool(d_.get("voiced")); lead["po_pending"] = bool(d_.get("pending"))
                        if d_["seq"] != lead["po_seq"]:
                            lead["po_seq"] = d_["seq"]; lead["po_t"] = time.time()
                            tr("lead.played_out", d_["seq"], d_.get("ms"))
                            try: await ws_client.send_json({"type": "played_out", "line_id": d_["seq"], "ms": d_.get("ms")})
                            except Exception: pass
                    if lead["want"] and not speaking["resp_active"]: await lead_apply_step()   # a held step change lands at the first free moment
                    # the outbox: stale notes are dropped, ONE note per safe window
                    now_ms = time.time() * 1000
                    for nt in [x for x in lead["outbox"] if now_ms > x["t"] + x["ttl_ms"]]:
                        lead["outbox"].remove(nt); lead["notes"]["stale"] += 1
                        print("[LEAD] note dropped: stale |", nt["fact"][:60], flush=True)
                        try: await ws_client.send_json({"type": "lead_note", "dropped": "stale", "fact": nt["fact"][:80]})
                        except Exception: pass
                    if not lead["outbox"] or not lead_safe(): continue
                    win = (lead["po_seq"], utt["n"], int(speaking.get("sent", 0.0)))
                    if win == last_win: continue                      # this window already carried its one note
                    last_win = win; nt = lead["outbox"].pop(0); lead["notes"]["sent"] += 1
                    if nt.get("say") and not sgate["on"]:
                        lead["notes"]["said"] += 1; print("[LEAD] note (spoken, safe window):", nt["fact"][:70], flush=True)
                        boundary["on"] = True; boundary["why"] = "lead-note"
                        await speak_now(instructions="[stage note - a fact from the game, not the child's words] " + nt["fact"]
                                        + " Say ONE short line (10 words at most) that uses this fact, then the next action.", origin="note")
                    else:
                        print("[LEAD] note (context, safe window):", nt["fact"][:70], flush=True)
                        await remember("[stage note - a fact from the game, not the child's words; never answer it] " + nt["fact"])
            if _lead: asyncio.create_task(lead_loop())

            async def kid_transcript(ktxt, src, n, item_id=None, conf=None, _second=False):
                # TRANSCRIPT-RACE: first transcript per utterance wins; the loser is a no-op.
                utt.setdefault("txs", {}).setdefault(n, {})[src] = ktxt or ""
                if lead["on"] and ktxt and not sgate.get("ever"):                # NOVA-LEAD NAME SAFETY: both sources are kept
                    lead["tx"].setdefault(n, {})[src] = ktxt
                    if conf is not None: lead.setdefault("txc", {}).setdefault(n, {})[src] = conf   # 2026-12-12: the clearer ear spells the name
                if n in utt["handled"]:
                    if item_id and n in lead["purge"]:                           # START RIGHT: the sound before the greeting leaves her context too
                        lead["purge"].discard(n)
                        try: await oai.send_json({"type": "conversation.item.delete", "item_id": item_id})
                        except Exception: pass
                    return
                if lead_pre(n):
                    utt["handled"].add(n)
                    print("[LEAD] turn before the greeting ignored (utt %s, %s): %s" % (n, src, (ktxt or "")[:40]), flush=True); tr("lead.pre_greeting_drop")
                    if spec["n"] == n:
                        spec["n"] = None; resp["killed"] = True; resp["spec_hold"] = False; audio_buf.clear()
                        if speaking["resp_active"]: await cancel_speech("lead: a sound before the greeting")
                    if item_id:
                        try: await oai.send_json({"type": "conversation.item.delete", "item_id": item_id})
                        except Exception: pass
                    else: lead["purge"].add(n)
                    return
                # TWO EARS: an unsure piece waits (at most 1 s, off the receive loop) for the second transcriber before it is judged
                _intro_ear = bool(NAME_EAR and LIVE2 and lead["on"] and lead["step"] != "GAME" and not _hebrew)
                # in the intro a realtime reading that is no words at all ("." / other scripts) is treated like an unsure one:
                # the second ear decides whether it was him (rescue) or the room (noise)
                _unsure = LIVE2 and ((conf is not None and conf[0] < LIVE2_UNSURE) or (_intro_ear and src == "rt" and (not ktxt or is_garble(ktxt))))
                # ROOM: in a loud room a short piece is judged by both ears (noise unless they hear the same word)
                _loudshort = bool(LIVE2 and ROOM and room["loud"] and not sgate["on"] and n in utt.get("durs", {})
                                  and utt["durs"][n] - 0.3 - 0.45 < ROOM_SHORT_S)
                # a WEAK piece (<= 2 words the realtime ear is not sure of, under the name ear's bar) is judged by both ears too
                # when it comes right behind an accepted turn whose answer is kept (LIVE2_OWE), or in a loud room: rig 2026-11-30
                # (old code) - cafe babble 1 s after "I'm Shuki" became the turns 'and' -0.97 and 'No.' -0.64, whisper heard
                # nothing, and her answer to his name was lost (6.8 / 7.3 s to her first sound)
                _weak = bool(LIVE2 and not sgate["on"] and conf is not None and conf[0] < NAME_EAR_CONF and len((ktxt or "").split()) <= 2
                             and ((owe["cur"] is not None and n > owe["cur"]["n"]) or (ROOM and room["loud"])))
                # in a loud room EVERY unsure piece needs both ears (rig cafe 2026-11-30: babble came back as whole sentences at
                # -2.08 / -2.27 with whisper silent, and the old rule kept a piece when whisper gave no text at all)
                _needboth = _loudshort or _weak or bool(LIVE2 and ROOM and room["loud"] and not sgate["on"] and conf is not None and conf[0] < LIVE2_UNSURE)
                if _needboth: _unsure = True
                if _unsure and src == "rest":
                    print("[EARS] rest is unsure (%.2f) - left to the realtime ear: %s" % (conf[0], (ktxt or "")[:30]), flush=True)
                    return
                if _intro_ear and src == "rest" and (not ktxt or conf is None or conf[0] < NAME_EAR_CONF):
                    # whisper heard no speech, or is not sure (it invents "Peace." / "Thank you." on noise): the realtime ear decides
                    print("[NAME-EAR] utt %s: whisper not sure (%s) - left to the realtime ear" % (n, ("%.2f" % conf[0]) if conf else "no speech"), flush=True); return
                # while she waits for the NAME, a realtime reading less sure than whisper's bar also waits for whisper
                _soft = bool(_intro_ear and src == "rt" and lead["step"] in ("NAME", "GREET") and conf is not None and conf[0] < NAME_EAR_CONF)
                # (2026-11-30: judging a weak piece behind a kept answer on the realtime ear alone was tried and REVERTED - rig
                # f3-final/normal: "I'm Shiiki." -1.72 was dropped while whisper's "I'm Shukie." was 0.3 s away; the wait stays)
                if (_unsure or _soft) and src == "rt" and not _second and "rest" not in utt["txs"].get(n, {}):
                    async def _ears_wait():
                        for _ in range(int(NAME_EAR_WAIT_S * 10) if _intro_ear else 10):
                            await asyncio.sleep(0.1)
                            if "rest" in utt["txs"].get(n, {}): break
                        await kid_transcript(ktxt, src, n, item_id=item_id, conf=conf, _second=True)
                    asyncio.create_task(_ears_wait()); return
                _ne = utt.get("nameear", {}).get(n); _nt = (utt["txs"].get(n, {}).get("rest") or "").strip()
                _noise = None
                if (_unsure or _soft) and src == "rt":
                    if _ne is not None and _ne >= NAME_EAR_CONF and _nt and not is_garble(_nt) and (_unsure or conf is None or _ne > conf[0]):
                        # RESCUE: the realtime ear wrote nothing usable, whisper is sure of real words - they are his words
                        print("[EARS] utt %s: whisper is the surer ear (%.2f): '%s' (realtime wrote '%s' %s)" % (n, _ne, _nt[:30], (ktxt or "")[:20], ("%.2f" % conf[0]) if conf else ""), flush=True); tr("hear.rescue")
                        ktxt = _nt; _unsure = False
                    elif _unsure:
                        _o = utt["txs"].get(n, {}).get("rest")
                        if _o is not None and not (_wset(ktxt) & _wset(_o)): _noise = "noise: the realtime ear was unsure ('%s') and the second ear heard '%s'" % ((ktxt or "")[:14], _o[:20])
                        elif _needboth and not (_o and (_wset(ktxt) & _wset(_o))):
                            _noise = "noise: %s and the two ears do not agree ('%s' %s / %s)" % (
                                ("a short piece (%.2f s) in a loud room" % (utt["durs"][n] - 0.75)) if _loudshort else "a weak piece",
                                (ktxt or "")[:14], ("%.2f" % conf[0]) if conf else "", repr(_o)[:20])
                        # 2026-12-15 FAR-PLAYER HEARING (Refael's own play, pod tnptggyoeh3kal): ALL 4 of his turns were dropped as
                        # noise - 'Hello' -0.55, 'Okay' -3.58 ... at 22-33 % of full scale, in a room the floor called LOUD (-42 dBFS).
                        # The second ear (whisper) returned EMPTY every time: 0.3-0.6 s of voice is too short for it. Silence from
                        # whisper is not disagreement. KEEP when: she is waiting in the intro (NAME/GREET/CHAT), no answer of hers is
                        # still owed (that is where cafe babble struck: 'No.' -0.64 behind "I'm Shuki"), the realtime ear is fairly sure
                        # (>= EARS_CLEAR_CONF), 1-3 real words, whisper heard NOTHING (not other words), and the voice was LOUD
                        # (>= EARS_CLEAR_PEAK of full scale; the faint-scrap failure was 7 %). 'shoot me' -4.82 stays noise.
                        if (_noise and EARS_CLEAR and _intro_ear and lead.get("step") in ("NAME", "GREET", "CHAT") and owe["cur"] is None
                                and conf is not None and conf[0] >= EARS_CLEAR_CONF and _o is not None and not _o.strip()
                                and 1 <= len(_re.findall(r"[A-Za-z][A-Za-z'\-]*", ktxt or "")) <= 3 and not is_garble(ktxt)
                                and utt.get("peaks", {}).get(n, 0) >= EARS_CLEAR_PEAK * 32767):
                            print("[EARS] utt %s: kept '%s' (%.2f, peak %d%%) - whisper heard nothing, a clear word while she waits" % (
                                n, (ktxt or "")[:24], conf[0], round(100 * utt["peaks"][n] / 32767)), flush=True); tr("hear.clear")
                            _noise = None; _unsure = False
                        print("[EARS] utt %s rt '%s' | rest %s -> %s" % (n, (ktxt or "")[:24], repr(_o)[:28], "NOISE" if _noise else "kept"), flush=True)
                # 2026-11-29 plan D: BOTH EARS on one line per intro turn (the live check of the hearing fix reads this)
                if _intro_ear and src == "rt":
                    print("[EARS-TURN] utt %s step %s | realtime '%s' %s | whisper '%s' %s | used '%s'" % (
                        n, lead.get("step"), (utt["txs"].get(n, {}).get("rt") or "")[:40], ("%.2f" % conf[0]) if conf else "-",
                        _nt[:40], ("%.2f" % _ne) if _ne is not None else "-", (ktxt or "")[:40]), flush=True)
                # LAW-INPUT-LOCK VALIDATION: a kid-turn is real ONLY if the
                # transcript has >=2 real English words, OR it is the session's
                # FIRST valid turn and is one clean name-shaped token (the name
                # answer). Everything else is consumed silently — no generation.
                # HEBREW MODE (MACHINE-CERTIFY he-1): the Latin-only word regex saw
                # ZERO words in perfect Hebrew transcripts ("קוראים לי שוקי") and the
                # lock silently ate every kid turn — in HE mode Hebrew letters are words.
                _words = _re.findall(r"[A-Za-zא-ת][A-Za-zא-ת'\-]*" if _hebrew else r"[A-Za-z][A-Za-z'\-]*", ktxt)
                _drop = None
                if not ktxt or is_garble(ktxt):
                    _drop = "garble/empty"
                elif len(_words) >= 2:
                    _drop = None
                elif len(_words) == 1 and (_words[0].lower() in (
                      "yes", "yeah", "yep", "no", "ok", "okay", "ready", "sure",
                      "freeze", "wave", "groove", "stop", "again", "go", "hi", "hey", "done",
                      "כן", "לא", "אוקיי", "סבבה", "מוכן", "מוכנה", "עוד", "די", "היי",
                      "יאללה", "קפוא", "ביי", "קן")
                      # he-2: Whisper heard the Hebrew כן as English "can" — in HE mode
                      # the sound-alikes of כן are the kid saying yes
                      or (_hebrew and _words[0].lower() in ("can", "ken", "cane", "kein"))
                      # NOVA_HEAR (e): the words a person says to find out whether she is listening
                      or (HEAR and _page_owns and _words[0].lower() in (
                          "hello", "nova", "thanks", "bye", "שלום", "נובה", "תודה", "להתראות"))):
                    _drop = None                     # real single-word answers are turns
                elif (inlock["valid_turns"] == 0 and len(_words) == 1
                      and (ktxt[:1].isupper() or _hebrew) and len(_words[0]) >= 2 and _words[0].lower() not in
                      ("wow", "what", "cool", "nice", "hello",
                       # Nephew test 2026-09-13: a mis-heard name became "דוב" and she
                       # anchored on it ("bear! when a bear dances..."). Game/app words are
                       # far likelier mishears than names — never accept one AS the name.
                       "דוב", "כוכב", "פלמינגו", "צפרדע", "פסל", "קפוא", "נובה", "גל",
                       "פריז", "מוזיקה", "ריקוד", "משחק")):
                    _drop = None                     # name beat: name-shaped token (Hebrew has no case)
                elif lead_intro() and len(_words) == 1 and len(_words[0]) >= 2:
                    _drop = None                     # NOVA-LEAD: "what?" / "Lolo" / "hmm" are real turns in a step (Refael's play: 3 short lines dropped)
                else:
                    _drop = "sub-2-word"
                # F1-ADAPT (nephew hotfix 2026-09-13): HEBREW SCRIPT GATE. The language pin
                # was already on BOTH transcribers, yet the live kid test still produced
                # Chinese/Russian/Arabic/English hallucinations on room noise + game music,
                # and each one validated a fake turn ("Thank you." = 2 words = a turn).
                # In Hebrew mode a transcript with ZERO Hebrew letters is mis-heard noise,
                # not speech (STICKY-HEBREW's own reasoning) — drop it. Single-word
                # sound-alike yes-words (can/ken/ok...) stay valid: that's a real kid's כן.
                # NOVA-LIVE2 (rig c2 2026-11-26): a faint scrap - 0.33 s of voice at 7 % of full scale, the tail of a sentence the
                # half-duplex mic gate had cut - was heard as "Hi!" and she answered "Aww, bye Shuki - come dance again soon!".
                # A piece that is BOTH under LIVE2_FAINT_S of voice AND under LIVE2_FAINT_PEAK is not a turn. (Refael's own
                # words on his laptop: page mic peaks 0.13-0.63 of full scale.) [CLI-FILL] both numbers.
                # NOVA-LIVE2 (rig c4): 2.5 s of garble came back from the REST transcriber as "Hi!" and she answered it. A long
                # sound (>= LIVE2_LONG_S of voice) that yields one word is unclear, not a turn -> "Hm? Say that again?". [CLI-FILL]
                if LIVE2 and _drop is None and len(_words) <= 1 and n in utt.get("durs", {}) and utt["durs"][n] - 0.9 >= LIVE2_LONG_S:
                    _drop = "long sound, one word (%.1f s)" % (utt["durs"][n] - 0.9)
                if LIVE2 and not _hebrew and _drop is None and live2_prompt_echo(ktxt, conf):
                    _drop = "prompt echo (%s)" % ("%.2f" % conf[0] if conf else "no conf")
                if LIVE2 and _drop is None and n in utt.get("peaks", {}):
                    if utt["durs"][n] - 0.9 < LIVE2_FAINT_S and utt["peaks"][n] < LIVE2_FAINT_PEAK * 32767:
                        _drop = "faint scrap (%.2f s, peak %.0f%%)" % (utt["durs"][n] - 0.9, utt["peaks"][n] / 327.67)
                if _noise: _drop = _noise
                elif _unsure and src == "rt" and _drop: _drop = "noise: " + _drop
                if TX_CONF and _drop is None and conf is not None and conf[0] < TX_CONF_MIN:
                    _drop = "low-confidence %.2f" % conf[0]          # NOVA-GO5: noise heard as words (handoff §5.3)
                if _hebrew and _drop is None:
                    if not _re.search(r"[א-ת]", ktxt) and not (len(_words) == 1 and _words[0].lower() in (
                            "yes", "yeah", "yep", "no", "ok", "okay", "ready", "sure", "hi", "hey",
                            "done", "bye", "can", "ken", "cane", "kein")):
                        _drop = "he-script"
                # RACE POLICY: the REST racer may only ACCEPT a turn, never reject one.
                # Its transcript of a VAD slice can be junk (probe: "아." for a half
                # phrase) — a junk win must NOT consume the utterance; the realtime
                # transcript stays the sole authority for drops. INPUT-LOCK unchanged.
                if src == "rest" and _drop:
                    print("[RACE] rest junk (", _drop, ") — deferring utt", n, "to rt", flush=True)
                    return
                utt["handled"].add(n)
                if src == "rest":
                    print("[RACE] rest transcript won utt", n, ":", ktxt[:40], flush=True)
                _spec = LIVE2 and spec["n"] == n                      # NOVA-LIVE2 (a): her answer is already being made
                # NOVA-LIVE2: a newer utterance has already started - this piece is context; she answers the newest piece
                _stale = LIVE2 and not _spec and n < utt["n"] and not sgate["on"]
                if _stale and not _drop and LIVE2_OWE and (owe["cur"] is None or owe["cur"]["n"] <= n):
                    # LIVE2_OWE: an accepted turn with a newer piece still being judged is OWED an answer (it used to be "context
                    # only" - rig 2026-11-30: "I'm Shuki" got no answer because a babble scrap had started; the scrap became
                    # the turn 'No.'). If the newer pieces are all dropped, she answers this turn; a real one answers both.
                    _stale = "owed"
                    if owe["cur"] is not None and owe["cur"]["n"] == n: owe_piece(n, True)
                    else:
                        if owe["cur"] is not None: owe_drop("utt %s is a real piece - the whole speech gets one answer" % n)
                        _pend = {m for m in range(n + 1, utt["n"] + 1) if m not in utt["handled"]}
                        owe["cur"] = {"n": n, "ok": True, "verdict": False, "pend": _pend, "audio": bytearray(), "done": False, "active": False,
                                      "her": None, "told": False, "killed": False, "t": time.time(), "step": lead.get("step")}
                        print("[OWE] utt %s accepted while %s is still being judged - her answer to it is owed" % (n, sorted(_pend)), flush=True)
                        async def _ttl(R=owe["cur"]):
                            await asyncio.sleep(LIVE2_OWE_TTL_S + 0.1)
                            if owe["cur"] is R: await owe_try("ttl")
                        asyncio.create_task(_ttl())
                    if lead_intro(): lead["verdict"] = None; lead["ev"].clear(); asyncio.create_task(lead_after_turn(n, ktxt, True))
                    else: owe["cur"]["verdict"] = True; asyncio.create_task(owe_try("utt %s accepted" % n))
                elif _stale: print("[LIVE2] utt", n, "is context only - the child went on talking (utt", utt["n"], ")", flush=True)
                if _spec:
                    spec["n"] = None
                    if _drop:
                        if not spec.get("created", True): spec["kill_next"] = True
                        resp["killed"] = True; resp["spec_hold"] = False; audio_buf.clear()
                        tr("live2.spec_dropped"); print("[LIVE2] early answer cancelled - the turn was dropped (", _drop, ")", flush=True)
                        await cancel_speech("live2: the child's turn was dropped")
                    else:
                        spec["val"] = n                                  # LIVE2_OWE: the held answer now belongs to an accepted turn
                        tr("live2.spec_released", "%.0f ms after the early ask" % ((time.time() - spec["t"]) * 1000))
                        print("[LIVE2] early answer released - turn validated:", ktxt[:40], flush=True)
                        if lead_intro():                               # NOVA-LEAD: the page decides - step line or her own answer
                            lead["verdict"] = None; lead["ev"].clear(); asyncio.create_task(lead_after_turn(n, ktxt, True))
                        else:
                            asyncio.create_task(spec_release_after(n, LIVE2_FILLER_WAIT_S if LIVE2_FILLER_RE.match(ktxt) else None))
                if _drop:
                    print("[INPUT-LOCK] dropped:", _drop, "|", ktxt[:30], flush=True)
                    # NOVA-LIVE2: real voice that came out unclear -> a short warm "say again?" (never a guess, never silence)
                    _vs = utt.get("dur", 0) - 0.9 if n == utt["n"] else 0
                    _owed = owe["cur"] is not None and n > owe["cur"]["n"]      # LIVE2_OWE: her kept answer goes out instead
                    if (LIVE2 and not sgate["on"] and not _owed and _vs >= LIVE2_SAYAGAIN_MIN_S and not _drop.startswith("noise")   # noise is nobody: she does not ask it to repeat
                            and time.time() - spec.get("sayagain_t", 0) > LIVE2_SAYAGAIN_EVERY_S
                            # never within 4 s after HER line reached the child (her own voice / the room, not the child)
                            and time.time() - speaking["last_chunk"] - LIVE2_FACE_DELAY_S > 4.0):
                        spec["sayagain_t"] = time.time(); turn["kid_ts"] = time.time()   # no re-invite on top of it
                        print("[LIVE2] unclear turn (%.1f s of voice) - asking to say it again" % _vs, flush=True)
                        async def _sayagain():
                            await asyncio.sleep(0.3)               # let the cancelled early answer clear
                            await boundary_open("kid-turn", pump=False)
                            await speak_now(verbatim=LIVE2_SAYAGAIN["he" if _hebrew else "en"], origin="sayagain")
                        asyncio.create_task(_sayagain())
                    # Nephew test 2026-09-13: a DROPPED turn still sat in the conversation
                    # history (the API commits the audio item regardless), so a later auto
                    # line answered it — in Russian. Purge the item so dropped noise can
                    # never steer her.
                    if item_id:
                        try:
                            await oai.send_json({"type": "conversation.item.delete", "item_id": item_id})
                            print("[INPUT-LOCK] context purged:", item_id, flush=True)
                        except Exception: pass
                    try: open("/workspace/convo.log","a",encoding="utf-8").write(time.strftime("%H:%M:%S ")+"[INPUT-LOCK] dropped ("+_drop+"): "+ktxt[:60]+"\n")
                    except Exception: pass
                    if KID_EVENTS:
                        try: await ws_client.send_json({"type": "you_drop", "why": _drop, "text": ktxt[:80]})
                        except Exception: pass
                    if owe["cur"] is not None:                       # LIVE2_OWE: after the purge, so a fresh answer never sees this piece
                        owe_piece(n, False, _drop); asyncio.create_task(owe_try("utt %s dropped" % n))
                else:
                    if owe["cur"] is not None and n != owe["cur"]["n"]: owe_piece(n, True)
                    # real kid input: NOW reset the turn counter, record input, log.
                    inlock["valid_turns"] += 1
                    turn["kid_ts"] = time.time(); turn["retried"] = False
                    kidinput["ts"] = time.time()
                    await ask_lock_clear("turn")      # he answered — the producer may speak again
                    # KID OUTRANKS THE QUEUE (en-10, refined he-3): clearing the
                    # queue killed the trio's score line when the kid answered fast.
                    # Now the flush just PAUSES around a kid turn (say_flush skips
                    # for 5s after kidinput) — her reply generates first, staged
                    # lines follow after. Nothing is lost, nothing steals her turn.
                    _shown = ktxt
                    if _lead and tx_parrot(ktxt):
                        # ECHO FINDING (play B 2026-11-27, headphones on): the transcriber wrote HER last line ("Do you like
                        # to dance?") for his short answer; the second transcriber heard "Perhaps". Her voice was not in the
                        # microphone (mic chunks held while she spoke: sent 135 -> 135, heldEcho 0). She heard his real
                        # audio herself, so the turn stays; only the wrong words are not shown or used as his.
                        _alt = (lead["tx"].get(n) or {}).get("rest" if src == "rt" else "rt") or ""
                        _shown = _alt if (_alt and not is_garble(_alt) and not tx_parrot(_alt)) else "\u2026"
                        print("[HEAR] transcript repeats her own last line - not his words:", ktxt[:40], "| shown:", _shown[:30], flush=True); tr("hear.parrot")
                    if _lead and src == "rt" and _ne is not None and _ne >= NAME_EAR_CONF and _nt and not is_garble(_nt):
                        if _nt.lower().strip(" .!?") != (ktxt or "").lower().strip(" .!?"):
                            print("[NAME-EAR] his words for the page: '%s' (whisper %.2f) instead of '%s'" % (_nt[:30], _ne, (ktxt or "")[:30]), flush=True); tr("hear.name_ear")
                        _shown = _nt
                    await ws_client.send_json({"type": "you_text", "text": _shown})
                    try: open("/workspace/convo.log","a",encoding="utf-8").write(time.strftime("%H:%M:%S ")+"KID:  "+ktxt+"\n")
                    except Exception: pass
                    # #5 CONSENT=REAL YES: a clear spoken yes/ready/ok is a real consent.
                    if YES_RE.search(ktxt):
                        consent["yes_ts"] = time.time(); print("[CONSENT] real yes:", ktxt[:40], flush=True)
                    # ONE-SHOT GENERATION: this validated turn buys exactly one response.
                    # SPEAK-GATE: mid-game the kid's words are context only - no reply
                    # (and no stealing the gap's air credit).
                    # ENERGY v8 (2026-12-13, docs/BRIEF-energy7-v8-fix-2026-12-13.md error 7: a cafe phrase became a child turn in the dance):
                    # in the energy7 DANCE the open mic makes no reply at all - the "holds mute" law for the whole dance. NOVA_E7_DANCE_MUTE=0 = v7.
                    _e7mute = bool(sgate["on"] and lead.get("variant") == "energy7" and E7_DANCE_MUTE)
                    if _e7mute:
                        print("[SPEAK-GATE] energy7 dance: voice turn is context only (NOVA_E7_DANCE_MUTE) |", (ktxt or "")[:50], flush=True)
                    elif sgate["on"] and HEAR and _page_owns and HEAR_GAME != "off" and (
                            HEAR_GAME == "all" or HEAR_ADDR_RE.search(ktxt.strip())):
                        # NOVA_HEAR (b): the child spoke TO her in the game. One tiny line in the air (the PiP face says
                        # it); in a hold nothing is said now - it is owed to the next air gap.
                        hear["owed"] = time.time(); hear["text"] = ktxt
                        if sgate["mode"] == "air":
                            await hear_game_reply("kid-turn")
                        else:
                            print("[HEAR] game: the child spoke in a hold - her answer waits for the next gap |", ktxt[:50], flush=True)
                    elif sgate["on"]:
                        print("[SPEAK-GATE] kid turn stored, no reply (game phase)", flush=True)
                    elif HEAR and _page_owns and not (_v2v and not sgate.get("ever")):
                        # NOVA_HEAR (a): her answer to THIS child, said with an instruction (bare = the greeting again)
                        await boundary_open("kid-turn", pump=False)
                        print("[INPUT-LOCK] one-shot fired for turn", inlock["valid_turns"], "(hear)", flush=True); tr("kid.turn_accepted")
                        if not (_spec or _stale): await speak_now(instructions=hear_reply_instr("talk", _hebrew), origin="kid")
                    else:
                        # PRODUCER-SILENT: the kid's finished turn IS the boundary — this is the
                        # natural moment speech belongs to, and everything the producer remembered
                        # while he was talking (cues, facts) is already in her context, so this
                        # one bare generation carries it.
                        # pump=False: this boundary belongs to HER ANSWER TO THIS CHILD. A
                        # producer line that queued earlier must not jump in front of it.
                        await boundary_open("kid-turn", pump=False)
                        print("[INPUT-LOCK] one-shot fired for turn", inlock["valid_turns"], flush=True); tr("kid.turn_accepted")
                        if not (_spec or _stale):
                            if lead_intro(): lead["verdict"] = None; lead["ev"].clear(); asyncio.create_task(lead_after_turn(n, ktxt, False))
                            else: await speak_now(bare=True, origin="kid")

            async def rest_transcribe(audio, n):
                # TRANSCRIPT-RACE: our own transcription of the tapped utterance (same model).
                print("[RACE] rest start utt", n, flush=True)
                try:
                    import io as _io
                    # MIC LEVEL + BOOST (nephew test round 3, 2026-09-13). The transcriber
                    # returned EMPTY for 8 of 9 real utterances (0.9-3.7s of audio each) and
                    # answered the rest with stock hallucinations — "Oh, I'm really quiet.",
                    # "Hi, this is the", はい。, พอแอมเมลทา. That is the signature of audio that
                    # is too QUIET, not of a language problem: Whisper-family models return
                    # nothing or invent filler when the speech sits near the noise floor. A kid
                    # dancing two metres from a laptop mic, over music, lands exactly there.
                    # Normalize quiet utterances up before transcribing, and always log the peak
                    # so the room itself can be judged from the evidence.
                    import array as _array
                    _pcm = _array.array("h"); _pcm.frombytes(audio[:len(audio) // 2 * 2])
                    _peak = max((abs(v) for v in _pcm), default=0)
                    _gain = 1.0
                    if 0 < _peak < 22000:
                        _gain = min(8.0, 22000.0 / _peak)
                        for _i in range(len(_pcm)):
                            _v = int(_pcm[_i] * _gain)
                            _pcm[_i] = 32767 if _v > 32767 else (-32768 if _v < -32768 else _v)
                        audio = _pcm.tobytes()
                    utt.setdefault("peaks", {})[n] = _peak; utt.setdefault("durs", {})[n] = len(audio) / 48000.0
                    print("[MIC-LEVEL] utt %d peak %d (%.0f%% full scale) boost x%.1f" %
                          (n, _peak, _peak / 327.67, _gain), flush=True)
                    bio = _io.BytesIO()
                    with wave.open(bio, "wb") as w:
                        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
                        w.writeframes(audio)
                    _name_ear = bool(NAME_EAR and LIVE2 and not _hebrew and lead["on"] and lead["step"] != "GAME")   # the whole intro; the game keeps its own ear
                    def _form():
                        f = aiohttp.FormData()
                        f.add_field("file", bio.getvalue(), filename="utt.wav", content_type="audio/wav")
                        # NO transcription `prompt` hint here, ever. A vocabulary hint was added
                        # 2026-09-14 to help with Hebrew kid speech; on near-silent audio the
                        # model does not transcribe, it PARROTS THE PROMPT BACK — the founder's
                        # log shows two of his turns returning the word list verbatim, which then
                        # validated as real kid turns. A quiet mic must produce silence, not a
                        # sentence. (The model upgrade mini -> full stays; only the hint is gone.)
                        f.add_field("language", "he" if _hebrew else "en")
                        if _name_ear:                                            # NAME EAR: whisper-1 while she waits for the name
                            f.add_field("model", "whisper-1"); f.add_field("response_format", "verbose_json"); return f
                        f.add_field("model", "gpt-4o-transcribe")
                        if LIVE2_TX_PROMPT and not _hebrew: f.add_field("prompt", LIVE2_TX_PROMPT_EN)   # NOVA-LIVE2 hearing
                        if TX_CONF: f.add_field("include[]", "logprobs"); f.add_field("response_format", "json")
                        return f
                    async with aiohttp.ClientSession() as _s:
                        for _attempt in (1, 2):   # he-12: one retry on 429 — the bye died when
                            # BOTH racers failed at once (rt 'transcription failed' + rest 429)
                            async with _s.post("https://api.openai.com/v1/audio/transcriptions",
                                               headers={"Authorization": "Bearer " + KEY},
                                               data=_form(), timeout=aiohttp.ClientTimeout(total=8)) as r:
                                if r.status == 200:
                                    j = await r.json()
                                    if _name_ear:                                # whisper-1: per-segment confidence + no-speech
                                        _sg = j.get("segments") or []
                                        _ns = max((float(x.get("no_speech_prob") or 0) for x in _sg), default=1.0)
                                        _lp = [float(x.get("avg_logprob") or -9) for x in _sg] or [-9.0]
                                        j["logprobs"] = [{"logprob": v} for v in _lp]
                                        print("[NAME-EAR] utt %s whisper '%s' conf %.2f no-speech %.2f" % (n, (j.get("text") or "")[:30], sum(_lp) / len(_lp), _ns), flush=True)
                                        if _ns > 0.5: j["text"] = ""             # it heard no speech: its words are a guess
                                        utt.setdefault("nameear", {})[n] = (sum(_lp) / len(_lp)) if j["text"] else None
                                    print("[RACE] rest got utt", n, ":", (j.get("text") or "")[:40], flush=True)
                                    if TX_CONF:
                                        _c = tx_conf(j.get("logprobs"))
                                        print("[CONF] rest utt", n, ("mean %.2f min %.2f" % _c) if _c else "none", "| peak", _peak, "|", (j.get("text") or "")[:40], flush=True)
                                    await kid_transcript((j.get("text") or "").strip(), "rest", n,
                                                         conf=tx_conf(j.get("logprobs")) if TX_CONF else None)
                                    break
                                print("[RACE] rest http", r.status, "attempt", _attempt, flush=True)
                                if r.status != 429: break
                            await asyncio.sleep(1.2)
                except Exception as _e:
                    print("[RACE] rest err", str(_e)[:60], flush=True)

            async def from_browser():
                async for msg in ws_client:
                    if msg.type != aiohttp.WSMsgType.TEXT: continue
                    m = json.loads(msg.data); t = m.get("type")
                    # PAUSE GATE (2026-08-04, ERROR 3 round 2). Gating only the mic was not enough:
                    # every one of these paths calls response.create, so a typed message, a queued
                    # cue or a late freeze-fact still made her talk through a paused game. A pause
                    # must silence ALL speech-producing input, not just the microphone.
                    # PRODUCER-SILENT: a pause silences her MOUTH, not her MEMORY. Cues and facts
                    # can no longer speak, so there is nothing left to gag — and a fact dropped
                    # here is a fact she will later be missing. Only speech-buying messages
                    # (typed input, exact staged lines) are still dropped while paused.
                    if hold["on"] and t in ("text", "nova-say"):
                        print("[HOLD] dropped while paused:", t, flush=True)
                        continue
                    # SPEAK-GATE: exact staged lines are the page BUYING one line per gap in air
                    # mode, and are refused outright in a hard hold. Cues and facts are notes now
                    # — they always land (a credited cue may ride the gap; see the nova-cue arm).
                    if sgate["on"] and t == "nova-say" and gwin["known"]:
                        _by = float(m.get("by_s") or 0.0)
                        if not gwin["open"] or gwin["used"]:
                            print("[DIRECTOR] dropped game line (" + ("window already used - the child's words first" if gwin["used"] else "outside the speak window") + "):", str(m.get("text", ""))[:50], flush=True)
                            continue
                        gwin["used"] = 1; gwin["by"] = time.time() + _by if _by > 0 else gwin["until"]
                    if sgate["on"] and t == "nova-say":
                        if sgate["mode"] == "air":
                            sgate["credit"] = 1     # this gap's ONE allowed line
                            print("[SPEAK-GATE] air line credited:", t, flush=True)
                            # The page buying a line for THIS GAP is the page reporting a
                            # section boundary — that is what a gap is.
                            await boundary_open("air-credit")
                        else:
                            print("[SPEAK-GATE] dropped speech request:", t, flush=True)
                            continue
                    if sgate["on"] and t == "nova-cue" and sgate["mode"] == "air":
                        sgate["credit"] = 1         # this gap's ONE allowed line
                        print("[SPEAK-GATE] air line credited:", t, flush=True)
                    if t == "audio":
                        mic_stats["n"] += 1; mic_stats["bytes"] += len(m.get("data", ""))
                        if mic_stats["n"] % 50 == 0:
                            print(f"MIC recv: {mic_stats['n']} chunks, ~{mic_stats['bytes']} b64 bytes", flush=True)
                        # ANTI-ECHO GATE: discard mic while Nova is speaking (server layer;
                        # client also mutes send). Reopens 2.0s after her last audio chunk.
                        if speaking["v"]:
                            continue
                        if hold["on"]:      # PAUSE (2026-08-04): game is paused — she must not hear
                            continue
                        # LIVE MIC GAIN (2026-09-15). The 2026-09-14 boost only lifted the REST
                        # racer's private copy; the stream that reaches OpenAI — the one its VAD
                        # listens to, and the one that decides whether the child is speaking at
                        # all — was still raw. The founder's room measures 8-16% of full scale,
                        # so speech_started fired ONCE in a whole session: she genuinely could
                        # not tell he was talking. Lift the live stream by the same envelope,
                        # then the VAD threshold (0.35) means what it was tuned to mean.
                        _b64 = m["data"]
                        try:
                            _raw = base64.b64decode(_b64)
                            if ROOM and not room["fixed"] and _raw:                             # ROOM: the raw level, before the gain
                                if _audioop: _r = _audioop.rms(_raw, 2)
                                else:                                                               # Python 3.13 has no audioop (the rig)
                                    _a = __import__("array").array("h"); _a.frombytes(_raw[:len(_raw) // 2 * 2])
                                    _r = int(math.sqrt(sum(v * v for v in _a[::4]) / max(1, len(_a[::4]))))
                                room["rms"].append(_r); room["secs"] += len(_raw) / 48000.0
                                if len(room["rms"]) > 600: del room["rms"][:300]
                            # ROOM GATE (on the raw mic, before the gain): the intro and the ending of a loud room. It starts
                            # before her greeting, as soon as 1 s of microphone says the room is loud (rig 2026-12-03: with the
                            # gate starting at her greeting the detector had already opened on the room and held one 15.8 s
                            # "turn" - the page counted 12 s of talk and steered away from the chat).
                            _rl, _rf = room["loud"], room["floor_db"]
                            if ROOM and ROOM_GATE and not room["fixed"] and room["secs"] >= 1.0 and len(room["rms"]) >= 8:
                                _rf = 20 * math.log10(max(sorted(room["rms"])[len(room["rms"]) // 5], 1) / 32768.0); _rl = _rf > ROOM_LOUD_DBFS
                            if ROOM and ROOM_GATE and _rl and not sgate["on"]:
                                _raw, _gp = room_gate_step(rgate, _raw, _rf, time.time())
                                _b64 = base64.b64encode(_raw).decode()
                                if rgate.get("n", 0) % 120 == 1: print("[ROOM] gate: %d of %d pieces passed" % (rgate.get("passed", 0), rgate.get("n", 0)), flush=True)
                                if not _raw: continue
                            _p = _audioop.max(_raw, 2) if _audioop else 0
                            if _p:
                                # slow-decaying peak envelope: tracks the room, ignores one loud thump
                                micgain["env"] = max(micgain["env"] * MIC_ENV_DECAY, _p)
                                _g = min(MIC_GAIN_MAX, MIC_TARGET / max(micgain["env"], 400))
                                if _g > 1.15:
                                    _raw = _audioop.mul(_raw, 2, _g)
                                    _b64 = base64.b64encode(_raw).decode()
                                micgain["g"] = _g
                            micgain["n"] += 1
                            if micgain["n"] % 100 == 0:
                                print("[MIC-GAIN] envelope %d (%.0f%% full scale) live boost x%.1f"
                                      % (micgain["env"], micgain["env"] / 327.67, micgain["g"]), flush=True)
                        except Exception as _e:
                            _raw = None
                            if micgain["n"] < 3: print("[MIC-GAIN] err", str(_e)[:60], flush=True)
                        try: kidbuf.extend(_raw if _raw is not None else base64.b64decode(_b64))
                        except Exception: pass
                        await oai.send_json({"type": "input_audio_buffer.append", "audio": _b64})
                    elif t == "text":
                        if is_garble(m.get("text", "")):                        # #4 GARBLE: ignore typed nonsense too
                            print("[GARBLE] ignored (typed):", (m.get("text","")[:20]), flush=True); continue
                        turn["kid_ts"] = time.time(); turn["retried"] = False   # TURN-GATE: real input
                        kidinput["ts"] = time.time()
                        await ask_lock_clear("tap")             # typing IS answering — WAIT LAW satisfied
                        if YES_RE.search(m.get("text", "")):                     # #5 CONSENT: typed yes counts
                            consent["yes_ts"] = time.time(); print("[CONSENT] real yes (typed)", flush=True)
                        # PRODUCER-SILENT: the typed words are the CHILD's, so they enter memory
                        # as a user message; the tap itself is the boundary that lets her answer.
                        await remember(m["text"], role="user")
                        await boundary_open("tap", pump=False)     # her answer to HIM owns this one
                        await speak_now(bare=True, origin="kid")
                        await ws_client.send_json({"type": "you_text", "text": m["text"]})
                        # TYPED-INPUT EVIDENCE (2026-09-17). The voice path has logged its
                        # transcript to convo.log since forever; the TYPED path logged nothing.
                        # So when the founder typed his name and she answered "רפחי" instead of
                        # "רפי", there was no way to tell whether the text arrived mangled or she
                        # mis-rendered it — the text is forwarded verbatim above, so nothing in
                        # this file can corrupt it, and the log was the only missing witness.
                        # Now a typed turn leaves the same trail a spoken one does.
                        try: open("/workspace/convo.log","a",encoding="utf-8").write(
                            time.strftime("%H:%M:%S ")+"KID:  "+m["text"]+"   [typed]\n")
                        except Exception: pass
                        print("[TYPED] kid text:", m["text"][:60], flush=True)
                    elif t == "kid-type":
                        # 2026-12-13 TEXT INPUT (Refael: "add text input to all games"; shared/kid-input.js): what the child TYPES is the
                        # child's turn, exactly as if spoken - the same you_text to the page, and under the lead intro the same verdict path
                        # (the page decides: her own answer / a step line / nothing). Never a turn before her greeting (START RIGHT).
                        asyncio.create_task(kid_typed(str(m.get("text") or ""), "typed"))
                    elif t == "tap-talk":
                        # 2026-12-13 "Tap and talk" (shared/kid-input.js): the child holds the big button while talking. The microphone is
                        # forced open on the page; here the audio between press and release is kept. If the voice detector made no
                        # turn of it (a small voice in a loud room), the slice is transcribed and becomes the child's turn (kid_typed).
                        if m.get("on"):
                            tap.update(on=True, start=len(kidbuf), t=time.time(), turns0=inlock["valid_turns"])
                            print("[TAP] the child is holding Tap and talk", flush=True)
                        elif tap.get("on"):
                            tap["on"] = False; _seg = bytes(kidbuf[tap["start"]:])
                            print("[TAP] released after %.1f s (%.1f s of mic)" % (time.time() - tap["t"], len(_seg) / 48000.0), flush=True)
                            asyncio.create_task(tap_finish(_seg, tap["turns0"]))
                    elif t == "v2v-greet":
                        # NOVA-GO5 (b): the page reveals her and asks for the approved greeting; said IN the conversation
                        if _v2v and not v2v["greeted"]:
                            v2v["greeted"] = True; v2v["await_name"] = True
                            turn["kid_ts"] = time.time(); turn["retried"] = False
                            print("[V2V-INTRO] greet + name question", flush=True)
                            await boundary_open("connect")
                            await speak_now(instructions=V2V_GREET["he" if _hebrew else "en"], origin="greet")
                        try: await ws_client.send_json({"type": "ack", "of": "v2v-greet", "on": bool(_v2v)})
                        except Exception: pass
                    elif t == "lead-hello":
                        # NOVA-LEAD: the page asks whether this brain runs the lead intro (else it stages the old one)
                        try: await ws_client.send_json({"type": "ack", "of": "lead", "on": bool(_lead)})
                        except Exception: pass
                    elif t == "lead-step" and _lead and str(m.get("step") or "").upper() == "END":
                        # 2026-11-30: the ending prompt (LEAD_END) - her one answer to "did you have fun?" never says a banned phrase
                        lead["step"] = "END"; lead["want"] = None
                        try:
                            await oai.send_json({"type": "session.update", "session": {"type": "realtime", "instructions": PROMPT + FREEZE_RULES + LEAD_GAME + LEAD_END}})
                            tr("lead.step", "END"); print("[LEAD] step END - ending prompt in", flush=True)
                        except Exception as _e: print("[LEAD] end prompt switch failed:", str(_e)[:80], flush=True)
                    elif t == "lead-step" and _lead and str(m.get("step") or "").upper() == "GAME":
                        # LEAD v3: the go line has played out - the game prompt goes in NOW, not at the first game section
                        # (play B: "Yes, that spark is back; let's dance!" was the intro prompt answering after GO).
                        lead["step"] = "GAME"; lead["want"] = None
                        try:
                            await oai.send_json({"type": "session.update", "session": {"type": "realtime", "instructions": PROMPT + FREEZE_RULES + LEAD_GAME}})
                            tr("lead.step", "GAME"); print("[LEAD] step GAME - intro prompt out, game prompt (FREEZE_RULES) in", flush=True)
                        except Exception as _e: print("[LEAD] game prompt switch failed:", str(_e)[:80], flush=True)
                    elif t == "lead-step" and _lead:
                        if m.get("greeted") and not lead["greeted"]:
                            # 2026-12-08 Energy v5 option A: her greeting is a RECORDED clip played by the page (nova_bk_hello); it just ended, the mic counts from here
                            lead["greeted"] = True; lead["greet_n"] = utt["n"]
                            print("[LEAD] greeting played by the page (recorded clip): the microphone counts from the next sound (after utt %s)" % utt["n"], flush=True)
                        if str(m.get("step") or "").upper() == "READY" and not lead["greeted"]:
                            # ENERGY OWN: no greeting of hers in this game - her baked question just ended, the mic counts from here
                            lead["greeted"] = True; lead["greet_n"] = utt["n"]
                            print("[LEAD] READY (energy own): the microphone counts from the next sound (after utt %s)" % utt["n"], flush=True)
                        lead["want"] = (str(m.get("step") or "NAME").upper(),
                                        (str(m.get("name"))[:20] if m.get("name") and not lead["ear"] else None))
                        await lead_apply_step()
                    elif t == "lead-say" and _lead:
                        _ln = (m.get("text") or "").strip()
                        if _ln: asyncio.create_task(lead_say(_ln, bool(m.get("kill")), str(m.get("step") or ""),
                                                             (str(m.get("name"))[:20] if m.get("name") else None),
                                                             (str(m.get("noname"))[:80] if m.get("noname") else None)))
                    elif t == "lead-gen" and _lead:
                        _k = str(m.get("kind") or "")
                        if lead_gen_text(_k, lead["variant"]): asyncio.create_task(lead_gen(_k, bool(m.get("kill")), str(m.get("step") or ""), m.get("id"),
                                                                                          (str(m.get("name"))[:20] if m.get("name") else None), (str(m.get("said"))[:120] if m.get("said") else None)))
                        else: print("[LEAD] unknown led line kind:", _k[:20], flush=True)
                    elif t == "lead-baked" and _lead:
                        _bk = str(m.get("key") or "")
                        if __import__("re").fullmatch(r"(e4|e6|h6)_[a-z0-9_]{1,24}", _bk):   # 2026-12-12 + Energy v6 keys (pod lh2k19moiliaom: "bad baked line key: e6_go")
                            asyncio.create_task(lead_baked(_bk, bool(m.get("kill")), str(m.get("step") or "")))
                        else: print("[LEAD] bad baked line key:", _bk[:30], flush=True)
                    elif t == "lead-drop" and _lead:
                        # LEAD v2: this turn gets no answer of its own - a led line the page already asked for answers it
                        lead["verdict"] = "line"; lead["ev"].set(); asyncio.create_task(lead_kill_answer("a led line is already on its way"))
                    elif t == "lead-answer" and _lead:
                        lead["verdict"] = "answer"; lead["ev"].set()
                    elif t == "lead-note":
                        _f = (m.get("fact") or "").strip()
                        if not _f: pass
                        elif not _lead: await remember(_f)             # a page with the flag on a brain without it: today's path
                        elif (m.get("cls") or "background") == "cue":
                            await remember("[stage note - a fact from the game, not the child's words; never answer it] " + _f)   # cue class: today's path, at once
                        else:
                            lead["outbox"].append({"fact": _f[:400], "t": float(m.get("t") or time.time() * 1000),
                                                   "ttl_ms": float(m.get("ttl_ms") or 5000), "say": bool(m.get("say"))})
                            del lead["outbox"][:-8]
                    elif t == "v2v-armed":
                        # the page has its name (or its safety ran out) and takes the light beat: no re-invite from here
                        v2v["await_name"] = False
                        print("[V2V-INTRO] name wait over:", str(m.get("why", ""))[:40], flush=True)
                    elif t == "barge" and _lead and os.environ.get("NOVA_LEAD_BARGE", "0") != "1":
                        # LEAD v3: talk-over cutting is OFF under the lead intro until the detector is right. Play 2026-11-27:
                        # 4 barge events, all false (a quick answer at the end of her question was taken as talking over her).
                        tr("barge", "ignored_under_lead lvl=%s floor=%s" % (m.get("level"), m.get("floor")))
                        print("[BARGE] ignored - off under the lead intro (NOVA_LEAD_BARGE=1 turns it on)", flush=True)
                    elif t == "barge" and LIVE2 and BARGE:
                        # NOVA_BARGE: the page heard the child talk OVER her (echo-cancelled mic, well above her echo, >= 0.4 s)
                        # the PAGE knows she is audible (the brain's line is long done by then: face delay + play-out, rig r5d)
                        _busy = speaking["resp_active"] or speaking["v"] or not engine_q.empty()
                        _org = resp.get("origin") or resp.get("last_origin")
                        # LEAD v2: in the intro steps every line of hers can be talked over (step lines, led lines, say-again)
                        _ok = not sgate["on"] and (_org in ("kid", "greet", "reinvite")
                                                   or (_lead and lead_intro() and _org in ("say", "leadgen", "sayagain", "note")))
                        tr("barge", "ok=%s busy=%s origin=%s lvl=%s floor=%s" % (_ok, _busy, _org, m.get("level"), m.get("floor")))
                        if not _ok:
                            print("[BARGE] ignored (busy=%s gate=%s origin=%s)" % (_busy, sgate["on"], _org), flush=True)
                        else:
                            print("[BARGE] the child talked over her - she stops and listens", flush=True)
                            resp["killed"] = True; resp["spec_hold"] = False; audio_buf.clear()
                            if speaking["resp_active"]: await cancel_speech("barge-in (the child talked over her)")
                            try: tts["gen"] += 1; await tts_close("barge-in")
                            except Exception: pass
                            while not engine_q.empty():
                                try: engine_q.get_nowait()
                                except Exception: break
                            try:
                                async with http.post(ENGINE + "/interrupt_talk", json={"cut": True},
                                                     timeout=aiohttp.ClientTimeout(total=2)) as _r: await _r.read()
                            except Exception as _e: print("[BARGE] face cut failed", str(_e)[:60], flush=True)
                            speaking["v"] = False; speaking["last_chunk"] = 0.0
                            await ws_client.send_json({"type": "status", "speaking": False, "state": "listening", "barged": True})
                    elif t == "intro-face":
                        # INTRO A/B: the page's flag `introface` - her intro/ending talk on the SoulX face. Asked again every
                        # 1.5 s until its picture flows, so this is idempotent. Outside the game the face is switched now.
                        _first = not iface["on"]; iface["on"] = bool(m.get("on")); iface["fast"] = "&fast=1" if m.get("fast") else ""; iface["gfast"] = bool(m.get("game_fast"))
                        if FACE_DUAL and iface["on"] and not sgate["on"]:
                            try:
                                async with http.get(ENGINE + "/face_mode?m=pip&intro=1" + iface["fast"], timeout=aiohttp.ClientTimeout(total=3)) as _r:
                                    if _first: print("[FACE-DUAL] intro-face: SoulX talks in the intro and the ending ->", _r.status, flush=True)
                            except Exception as _e:
                                print("[FACE-DUAL] intro-face err", _e, flush=True)
                        elif _first: print("[FACE-DUAL] intro-face asked, FACE_DUAL=%s gate=%s" % (FACE_DUAL, sgate["on"]), flush=True)
                    elif t == "page_log":
                        if LIVE2 and str(m.get("kind", "")) in ("v2v-kid", "v2v-chat"):
                            try:
                                _nm = (json.loads(m.get("detail") or "{}") if isinstance(m.get("detail"), str) else (m.get("detail") or {})).get("name")
                                if _nm and isinstance(_nm, str) and 2 <= len(_nm) <= 20: l2n["name"] = _nm
                            except Exception: pass
                        if str(m.get("kind", "")) == "her-voice":       # what the BROWSER really played (round 6, repeat rule)
                            _d = str(m.get("detail", ""))
                            if _d.startswith("start"): hv["on"] = time.time()
                            elif _d.startswith("end") and hv["on"]: hv["iv"].append((hv["on"], time.time())); hv["on"] = 0.0; del hv["iv"][:-40]
                        if HEAR: print("[PAGE]", str(m.get("t", ""))[:8], str(m.get("kind", ""))[:24], str(m.get("detail", ""))[:300], flush=True)
                        if TRACE: tr("page." + str(m.get("kind", ""))[:24], "page_t=" + str(m.get("t", ""))[:8], str(m.get("detail", ""))[:80].replace(" ", "_"))
                    elif t == "nova-say":
                        line = (m.get("text") or "").strip()
                        if (HEAR and _page_owns and not sgate["on"] and not boundary["on"]
                                and time.time() - speaking.get("sent", 0.0) > 1.0):     # never next to a response just asked for
                            boundary["on"] = True; boundary["why"] = "page-line"      # NOVA_HEAR (d)
                            print("[BOUNDARY] page-line (page-owned intro/ending)", flush=True)
                        if ask_lock["on"] and line and not sgate["on"]:
                            saylater.append(line)                # WAIT LAW: stage it, say_flush airs it after his turn
                            print("[ASK-LOCK] queued nova-say:", line[:50], flush=True)
                            continue
                        if line and line.lower() in spoken:      # #6 DE-CAN: never the same line twice
                            print("[DE-CAN] dropped duplicate staged line:", line[:50], flush=True)
                        elif (line and boundary["on"] and not speaking["resp_active"] and not speaking["v"]
                              and (time.time() - kidinput["ts"] > 2.5 or _air_free())
                              and time.time() - speaking["last_chunk"] > 0.8):
                            # he-6 guards on the direct path: a staged line sent while the
                            # kid's turn was still in flight (transcript pending / her reply
                            # forming) collided with the one-shot, got killed by the overlap
                            # guard, and DE-CAN blocked the retry. Direct send now requires
                            # a settled channel — recent kid input or a draining engine
                            # queues the line instead. (he-7 proved full queueing starves
                            # the trio and floats air credits — direct stays the fast path.)
                            # PRODUCER-SILENT: an exact staged line is the page BUYING speech at
                            # a boundary it owns (a gap, a section end, the ending trio). It goes
                            # out through the one speech verb; if the boundary closed under it,
                            # speak_now queues it instead of talking over her.
                            print("PITCH say:", line, flush=True)
                            await speak_now(verbatim=line, origin="say")
                        elif line:
                            # QUEUE, don't drop (MACHINE-CERTIFY en-4): the ending trio's
                            # score line + fun question arrived while the final verdict was
                            # still speaking and vanished — the say_flush watcher fires
                            # queued lines the moment she goes idle. Cap 4: the trio must
                            # never drop its tail.
                            if len(saylater) < 4:
                                saylater.append(line)
                                print("PITCH queued (busy):", line[:50], flush=True)
                            else:
                                print("PITCH queue full, dropped:", line[:40], flush=True)
                    elif t == "nova-cue":
                        intent = (m.get("intent") or "").strip()
                        ctx = (m.get("ctx") or "").strip()
                        if not intent:
                            continue
                        # ═══ PRODUCER-SILENT: A CUE IS A NOTE, NOT AN ORDER TO SPEAK ═══
                        # This was the loudest of the 14 speak-sites: a page cue fired a
                        # response.create into whatever she was doing — mid-sentence, mid-wait,
                        # over a child who was still answering — which is why the intro needed an
                        # ASK-LOCK, a cue rate-limit and a queue just to survive itself. The cue
                        # text now goes into CONTEXT and she uses it when she next speaks. The
                        # lock, the limit and the queue all become unnecessary: silent context
                        # can never talk over anyone.
                        _note = "[director] " + intent + ((" Facts you may use: " + ctx) if ctx else "")
                        _note += (" Use this when you NEXT speak — never read it aloud, never "
                                  "repeat it word for word, and never treat it as something the "
                                  "child said or did.")
                        if _hebrew:
                            # 2026-09-07: cues arrive in ENGLISH even in a Hebrew session — what
                            # is written is only the MEANING; her spoken words stay Hebrew.
                            _note += (" מה שכתוב כאן הוא רק המשמעות — כשתדברי, דברי עברית בלבד, "
                                      "בלי אף מילה באנגלית.")
                        await remember(_note)
                        # #5 CONSENT=REAL YES: an ADVANCE cue (countdown/start/next round) still
                        # may not ADVANCE the game without a real yes or a detected move — but it
                        # is now a note either way, so the hold costs her nothing.
                        _is_adv = bool(_re.search(r"countdown|3.?2.?1|\bstart\b|\bbegin\b|next round|let'?s play|here we go|freeze dance|go time|are you ready", (intent + " " + ctx), _re.I))
                        _recent_yes = (time.time() - consent["yes_ts"] <= 8.0) or (time.time() - facts["last_ts"] <= 8.0)
                        if _is_adv and not _recent_yes:
                            print("[CONSENT] waiting — advance cue held (no yes/move):", intent[:50], flush=True)
                            continue
                        # MID-GAME EXCEPTION (the one place a cue may still buy a line, flagged in
                        # the session report): in AIR mode the page has already PAID for exactly one
                        # line in this gap — that purchase IS the section boundary, and the gap
                        # lines of the shipped Freeze game are cue-driven. Everywhere else a cue is
                        # silent. Delete this branch and mid-game cue speech stops entirely.
                        if sgate["on"] and sgate["mode"] == "air" and sgate["credit"] > 0:
                            inlock["last_cue_resp"] = time.time()
                            _cue_resp = {
                                "instructions": (
                                    # 2026-09-07: game cues arrive in ENGLISH (e.g. "say exactly:
                                    # FREEZE like me!"). In Hebrew mode the director note is only a
                                    # MEANING to convey — she must TRANSLATE it and speak Hebrew,
                                    # never echo an English word from it.
                                    ("[במאי המשחק - במה שכתוב כאן זו רק המשמעות, תמיד תאמרי אותה בעברית "
                                     "ולעולם לא באנגלית, גם אם כתוב 'say exactly'] " if _hebrew
                                     else "[GAME DIRECTOR - improvise, never read this aloud] ") + intent
                                    + (" Facts you may use: " + ctx if ctx else "")
                                    + " Respond with ONE tiny spoken line in your OWN fresh words, never reuse "
                                      "a line you already said, in character, warm and excited, "
                                    + ("HEBREW ONLY (עברית) - כל מילה בעברית, בלי אף מילה באנגלית, בלי קללות, "
                                       if _hebrew else "English only, ")
                                    + "kid-safe words only, very short.")}
                            # MID-GAME TOKEN CAP (MACHINE-CERTIFY en-5): air-mode cue lines are
                            # physically capped — a model that ignores "very short" simply runs out.
                            print("PITCH cue (air-credit):", intent[:70], "| ctx:", ctx[:70], flush=True)
                            await boundary_open("air-credit")
                            await speak_now(instructions=_cue_resp["instructions"], cap=40,
                                            origin="cue:" + intent.split(":")[0])
                    elif t == "persona":
                        ptext = (m.get("text") or "").strip()
                        if ptext:
                            # GAME-MODE (2026-08-04): a marked persona REPLACES the intro script
                            # instead of being appended under it. Appending never worked — PROMPT is
                            # ~6.8KB of ordered intro (incl. the magic shoulder light) and outranked
                            # any short game persona, so she kept running the intro inside the game.
                            # CORE_LAWS keeps every child-safety rule; only the intro flow is dropped.
                            if ptext.startswith(GAME_MODE_MARK):
                                game_mode["persona"] = ptext
                                instr = CORE_LAWS + "\n\n" + ptext
                                print("PERSONA REPLACE (game-mode):", ptext[:70], flush=True)
                            else:
                                instr = PROMPT + "\n\n[FREEZE GAME - TENSION MASTER]\n" + ptext
                                print("PERSONA append (legacy):", ptext[:60], flush=True)
                            # HEBREW MODE survives every persona swap — without this, the
                            # game-mode replace silently flipped her back to English mid-game.
                            if _hebrew: instr += HEBREW_RULES + gender_line(_gender)
                            # "type": "realtime" is REQUIRED on session.update in this API version.
                            # Omitting it made the update fail silently (logged only as "OAI: error"),
                            # so the persona never applied and she kept answering out of context.
                            await oai.send_json({"type": "session.update", "session": {
                                "type": "realtime", "instructions": instr}})
                            try:
                                import hashlib as _hl
                                print("[PERSONA-HASH]", _hl.sha1(instr.encode()).hexdigest()[:12],
                                      "len", len(instr), flush=True)
                            except Exception: pass
                            # ACK 2026-08-05 — the page retries until it hears this.
                            try: await ws_client.send_json({"type": "ack", "of": "persona"})
                            except Exception: pass
                            # IDEMPOTENT: an identical persona arriving again (retry) is acked
                            # above and then ignored, so it cannot churn session.update.
                            if game_mode.get("applied") == ptext:
                                print("PERSONA duplicate ignored", flush=True)
                                continue
                            game_mode["applied"] = ptext
                    elif t == "nova-fact":
                        # TRUTH-GATE: a REAL detected move arrived. Record it (opens the window
                        # in which move-praise is legitimate) and REMEMBER it — always, in every
                        # phase. PRODUCER-SILENT: this used to fire a praise line straight into
                        # whatever she was doing, and mid-game (speak-gate on) it did the opposite
                        # — the fact was dropped on the floor and never reached her at all, so she
                        # did not merely stay quiet about the move, she never learned it happened.
                        # That is the gap she filled by inventing one. The page owns the INSTANT
                        # reaction (the light, the sting); her words come at the next boundary,
                        # carrying a fact she was actually told.
                        move = (m.get("move") or "").strip().lower()
                        if move:
                            facts["last_ts"] = time.time(); facts["moves"].append(move)
                            turn["kid_ts"] = time.time(); turn["retried"] = False
                            kidinput["ts"] = time.time()                       # a detected move IS real input
                            if light["state"] in ("invited", "reinvited"):     # #1 LIGHT: shrug arrived
                                light["state"] = "done"; light["ever"] = True; print("[LIGHT] invited -> fact", flush=True)
                            if "freeze" in move or "held" in move or "still" in move:  # #3/#5 real hold arrived
                                if statue["active"]: statue["active"] = False; print("[STATUE] hold-fact -> celebrate", flush=True)
                            print("[FACT] detected move:", move, flush=True)
                            if _lead and lead_intro():
                                print("[LEAD] fact kept for the truth gate only - the win stage note carries it (no 'shoulder lift' wording)", flush=True)
                            else: await remember(
                                "[FACT — this really happened, you were told, you did not guess] "
                                "The child just did a real move: " + move + " at "
                                + time.strftime("%H:%M:%S") + ". Mention THAT exact move by name "
                                "when you next speak, once, warmly — then lead straight on. Never "
                                "mention any other move, and never say you saw anything else.")
                    elif t == "hold":
                        # PAUSE (2026-08-04, ERROR 3). Pausing used to dim the screen and stop the
                        # music while Nova kept listening and talking — the page comment even said
                        # so ("iframe untouched -> Nova keeps living"). A paused game must actually
                        # go quiet. on=True: drop mic frames (above) AND cancel anything in flight.
                        on = bool(m.get("on"))
                        hold["on"] = on
                        if on:
                            # only cancel if something is actually speaking, else the API logs
                            # response_cancel_not_active noise on every pause
                            if speaking["resp_active"] or speaking["v"]:
                                await cancel_speech("pause (a paused game must go quiet)")
                            try:    # drop whatever the mic already buffered so it can't fire on resume
                                await oai.send_json({"type": "input_audio_buffer.clear"})
                            except Exception:
                                pass
                            print("[HOLD] ON — mic dropped, speech cancelled", flush=True)
                        else:
                            turn["kid_ts"] = time.time(); turn["retried"] = False
                            print("[HOLD] OFF — listening again", flush=True)
                        await ws_client.send_json({"type": "status", "state": "paused" if on else "listening"})
                    elif t == "game_window":
                        gwin["known"] = True; gwin["open"] = bool(m.get("open"))
                        if gwin["open"]: gwin["until"] = time.time() + float(m.get("until_s") or 0.0); gwin["used"] = 0; gwin["by"] = 0.0
                        print("[DIRECTOR] speak window", ("OPEN for %.2f s" % float(m.get("until_s") or 0.0)) if gwin["open"] else "CLOSED", flush=True)
                    elif t == "speak_gate":
                        # SPEAK-GATE (2026-08-26): the game phase's structural mute. on=True from
                        # music-start, off at the final verdict. Mic stays open the whole time.
                        _was = (sgate["on"], sgate["mode"])
                        sgate["on"] = bool(m.get("on"))
                        if _v2v and sgate["on"] and not sgate.get("ever"):
                            # NOVA-GO5 (a): the intro is over - from the first game section on she is the freeze-game voice
                            v2v["await_name"] = False
                            try:
                                await oai.send_json({"type": "session.update", "session": {
                                    "type": "realtime",
                                    "instructions": PROMPT + FREEZE_RULES + (LEAD_GAME if _lead else "")
                                                    + ((HEBREW_RULES + gender_line(_gender)) if _hebrew else "")}})
                                print("[V2V-INTRO] intro over - session moved to FREEZE_RULES", flush=True)
                            except Exception as _e:
                                print("[V2V-INTRO] session switch failed:", _e, flush=True)
                        if sgate["on"]: sgate["ever"] = True          # a game section has really run
                        # NOVA_HEAR (h): a game line that missed its gap is never said later. Rig run go4final2: "Show me
                        # your moves!" and "You are a freeze champion." waited in the queue through the game and came out
                        # in the ENDING, after her recap. When a gap closes (air -> hold, game -> ending) what the page
                        # staged for that gap and was not said yet is dropped.
                        if HEAR and _page_owns and _was[0] and _was[1] == "air" and not (sgate["on"] and (m.get("mode") or "hard") == "air"):
                            _stale = [q[1] for q in speak_q if q[2] in ("say", "truth-gate")] + list(saylater)
                            if _stale:
                                speak_q[:] = [q for q in speak_q if q[2] not in ("say", "truth-gate")]; saylater.clear()
                                print("[HEAR] gap closed - dropped unsaid game line(s):", " | ".join(str(x)[:40] for x in _stale), flush=True)
                        sgate["mode"] = (m.get("mode") or "hard") if sgate["on"] else "hard"
                        sgate["credit"] = 0
                        # NOVA_HEAR: her answer was already on its way to the face (the PiP speaks ~HEAR_PIP_LAT_S after the
                        # brain releases a line) and the hold - a hard mute on the page - swallows more than half of it: owed.
                        if (HEAR and sgate["on"] and sgate["mode"] == "hard" and hear.get("released")
                                and time.time() < hear["released"] + HEAR_PIP_LAT_S + 0.5 * hear.get("dur", 0.0)):
                            # round 6 (Refael: "Yes, I hear you, Shuki" twice): decide by what the BROWSER played, not by a
                            # timer. Heard most of it -> not owed (never said twice). Heard a scrap -> owed, in fresh words.
                            _aud = hv_audible(hear["released"]) if LIVE2 else 0.0
                            _need = max(0.6, 0.4 * hear.get("dur", 0.0))
                            if LIVE2 and _aud >= _need:
                                print("[HEAR] game: the hold came after the child heard her answer (%.2f s of %.2f s) - not owed" % (_aud, hear.get("dur", 0.0)), flush=True)
                            else:
                                hear["owed"] = hear["sent"]; hear["partial"] = _aud >= 0.15
                                print("[HEAR] game: the hold muted her answer (browser played %.2f s of %.2f s) - owed to the next gap%s" % (
                                    _aud, hear.get("dur", 0.0), ", in fresh words" if hear["partial"] else ""), flush=True)
                            hear["released"] = 0.0
                        if sgate["on"] and sgate["mode"] == "hard" and (speaking["resp_active"] or speaking["v"]):
                            if HEAR and resp["origin"] == "kid" and speaking["resp_active"]:
                                hear["owed"] = hear["sent"]                           # the hold cut her answer: owed
                                print("[HEAR] game: a hold cut her answer - owed to the next gap", flush=True)
                            await cancel_speech("hard speak-gate (freeze hold opened)")
                        print("[SPEAK-GATE]", ("ON (" + sgate["mode"] + ") - engine audio blocked") if sgate["on"]
                              else "OFF - voice open (intro/ending)", flush=True)
                        # PRODUCER-SILENT: the speak-gate going OFF is the page reporting a SECTION
                        # END (the game is over, the ending has the floor). That is a boundary —
                        # and the one boundary allowed to drain a whole staged group, so the
                        # ending trio cannot starve behind the one-line rule.
                        if not sgate["on"] and _v2v and not sgate.get("ever"):
                            await boundary_open("phase-end")       # NOVA-GO5: the live intro - no "speak only the lines" note
                        elif not sgate["on"] and INTRO_ANSWER and not sgate.get("ever"):
                            await remember(INTRO_NOTE)             # the intro: nothing has ended, she may answer the child
                            await boundary_open("phase-end")
                        elif not sgate["on"]:
                            await remember(END_NOTE_HEAR if (HEAR and _page_owns) else
                                           "[phase] The game section just ended. The ending has the "
                                           "floor now — speak only the lines you are given.")
                            await boundary_open("phase-end")
                        if HEAR and sgate["on"] and sgate["mode"] == "air" and hear["owed"]:
                            await hear_game_reply("after the hold")
                        if FACE_DUAL:
                            _fm = "pip" if sgate["on"] else "wide"
                            if iface["on"]: _fm = "pip&intro=" + (("0" + ("&fast=1" if iface["gfast"] else "")) if sgate["on"] else "1" + iface["fast"])   # job 2: fast start for game lines when the page asked     # INTRO A/B: SoulX talks outside the game too
                            try:
                                async with http.get(ENGINE + "/face_mode?m=" + _fm, timeout=aiohttp.ClientTimeout(total=3)) as _r:
                                    print("[FACE-DUAL] face_mode", _fm, "->", _r.status, flush=True)
                            except Exception as _e:
                                print("[FACE-DUAL] face_mode err", _e, flush=True)
                        try: await ws_client.send_json({"type": "ack", "of": "speak_gate"})
                        except Exception: pass
                    elif t == "nova-pick":
                        # Readiness beat for the chosen game (a real tap = real kid input).
                        game = (m.get("game") or "").strip().lower().replace("-", " ")
                        turn["kid_ts"] = time.time(); turn["retried"] = False; kidinput["ts"] = time.time()
                        await ask_lock_clear("tap")             # picking a game IS answering
                        print("[PICK]", game, flush=True)
                        # ACK 2026-08-05: the page retries until it hears this. Without an ack a
                        # dropped message is indistinguishable from a delivered one.
                        try: await ws_client.send_json({"type": "ack", "of": "nova-pick", "game": game})
                        except Exception: pass
                        # IDEMPOTENT 2026-08-05: the retry loop legitimately re-sends until it is
                        # acked, so the SAME pick arrives several times. Firing a fresh
                        # response.create each time collides -- "conversation_already_has_active
                        # _response" -- and the collided responses cancel each other, which is
                        # heard as her not speaking. A repeat pick re-acks and stops there.
                        if picked.get("game") == game:
                            print("[PICK] duplicate ignored (already picked)", flush=True)
                            continue
                        picked["game"] = game
                        # GAME-MODE (2026-08-04): a pick means the intro is OVER. If a game persona
                        # was registered, re-assert it as the session instructions so the intro flow
                        # cannot reassert itself later in the session. Belt and braces with the
                        # `persona` handler: whichever arrives first, the intro stops being law.
                        if game_mode["persona"]:
                            try:
                                await oai.send_json({"type": "session.update", "session": {
                                    "type": "realtime",
                                    "instructions": CORE_LAWS + "\n\n" + game_mode["persona"]
                                                    + ((HEBREW_RULES + gender_line(_gender)) if _hebrew else "")}})
                                print("[PICK] session switched to game-mode persona", flush=True)
                            except Exception as _e:
                                print("[PICK] session switch failed:", _e, flush=True)
                        # PRODUCER-SILENT: the pick is first a PHASE FACT she must know. The tap
                        # is also a boundary (the child just acted), so one line may follow it.
                        await remember("[phase] The child just picked the game: " + game
                                       + ". That is the game you are in now — never offer another one.")
                        if game == "freeze":
                            # V2 2026-08-07: mode switch ONLY - no spoken line. The greet already asked
                            # "Ready?"; a second "show me a FREEZE" made the intro long and off-game.
                            # Demo gestures and every round-call belong to the PAGE now.
                            print("[PICK] freeze: silent mode-switch", flush=True)
                        elif game in ("wave", "up groove", "upgroove", "groove"):
                            await boundary_open("tap")
                            await speak_now(origin="pick", instructions=(
                                "The kid picked " + game + ". In ONE short line ask them: "
                                "can you lift a hand UP? Then wait for them to do it."))
                        else:
                            print("[PICK] unknown game, ignored:", game, flush=True)
                    elif t == "game-start":
                        # V2 2026-08-07: the page reports the EXACT music-start moment. One 3-word
                        # burst, then in-game silence until cued. Skip the line if she's mid-speech.
                        print("[GAME-START] music running - in-game mode", flush=True)
                        # PRODUCER-SILENT: the phase fact is remembered; the page reporting the
                        # music start IS the section boundary, so ONE burst may ride on it.
                        await remember("[phase] The music just started — the game is running. "
                                       "From now on stay silent unless you are told something.")
                        await boundary_open("game-start")
                        await speak_now(origin="game-start", instructions=(
                            "The music just started! Shout ONE excited burst, three words max, "
                            "like: Dance dance dance! Then stay silent until told what happens."))
                    elif t == "bye": break
                try: await oai.close()
                except Exception: pass

            # NOVA_TTS=eleven: one ordered event queue. OpenAI events pass through; her TEXT is streamed to ElevenLabs and
            # its audio comes back as the same "response.output_audio.delta" events, so every gate below is unchanged.
            evq = asyncio.Queue()
            tts = {"ws": None, "done": None, "text": "", "flushed": False, "pend": "", "gen": 0}
            tts_sem = asyncio.Semaphore(int(os.environ.get("NOVA_EL_PAR", "2")))   # parallel clauses (plan limit) [CLI-FILL]
            async def tts_open():
                if EL_HTTP:
                    # NOVA_EL_HTTP: clauses go out one by one, in order, on the HTTP streaming endpoint (eleven_v4)
                    q = asyncio.Queue(); done = asyncio.Event(); tts["gen"] += 1; mygen = tts["gen"]
                    tts.update(ws=q, done=done, text="", flushed=False, pend="", cache_key=None, from_cache=False, opener=None, opener_tried=False, req_t=None, fin=False)
                    tr("tts.open")
                    first_byte = asyncio.Event()                    # NOVA_EL_ORDER: clause 1 has its first byte
                    tts["nclause"] = 0; tts["sent_text"] = ""
                    def fetch(seg):
                        """NOVA-LIVE2 (pod dbqdq 2026-11-25: 12 mid-line voice holes): every clause is fetched the moment
                        it exists, in parallel; the worker plays them in order. Clause 2 is ready while clause 1 plays."""
                        cq = asyncio.Queue(); idx = tts["nclause"]; tts["nclause"] += 1
                        prev = tts["sent_text"].strip()[-300:]; tts["sent_text"] += " " + seg
                        async def go():
                          if EL_ORDER and idx > 0 and not EL_JOIN:   # JOIN: at most 2 requests a line = the plan's limit
                              try: await asyncio.wait_for(first_byte.wait(), 3.0)
                              except asyncio.TimeoutError: pass
                          use_prev = EL_PREV and bool(prev) and (idx > 0 or bool(tts.get("opener")))
                          for _try in range(3):     # ElevenLabs starter plan: concurrency limit -> 429; never lose a clause
                            try:
                              async with tts_sem:
                                body = {"text": seg, "model_id": EL_MODEL, "language_code": "en",
                                        "voice_settings": {"stability": 0.5, "similarity_boost": 0.8}}
                                if use_prev: body["previous_text"] = prev
                                if idx == 0: tr("tts.req", "clause1_words=%d" % len(seg.split())); tts["req_t"] = time.time()
                                _tp = time.time()
                                async with http.post(
                                        f"https://api.elevenlabs.io/v1/text-to-speech/{EL_VOICE}/stream?output_format=pcm_24000",
                                        headers={"xi-api-key": EL_KEY, "Content-Type": "application/json"},
                                        json=body, timeout=aiohttp.ClientTimeout(total=20)) as r:
                                    if r.status == 429:
                                        print("[TTS] 429 busy - retry", _try + 1, flush=True); await asyncio.sleep(0.25); continue
                                    if r.status in (400, 422) and use_prev:
                                        print("[TTS] previous_text refused (", r.status, ") - retry without", flush=True)
                                        use_prev = False; continue
                                    if r.status != 200:
                                        print("[TTS] http", r.status, (await r.text())[:120], flush=True); break
                                    carry = b""
                                    async for chunk in r.content.iter_chunked(4800):
                                        chunk = carry + chunk; cut = len(chunk) // 2 * 2; carry = chunk[cut:]
                                        if cut:
                                            if idx == 0 and not first_byte.is_set():
                                                EL_FB_EST[0] = 0.7 * EL_FB_EST[0] + 0.3 * min(1.5, time.time() - _tp)
                                                first_byte.set()
                                            await cq.put(chunk[:cut])
                                    break
                            except Exception as _e:
                                print("[TTS] http err", str(_e)[:100], flush=True); break
                          if idx == 0: first_byte.set()
                          await cq.put(None)
                        asyncio.create_task(go())
                        return cq
                    def cached(pcm, hold=False):
                        """NOVA_EL_CACHE: a whole written line from the PCM cache, as one 'clause'.
                        hold (NOVA_EL_JOIN, an opener clip): the worker releases it timed to clause 1's first byte."""
                        cq = asyncio.Queue()
                        for i in range(0, len(pcm), 4800): cq.put_nowait(pcm[i:i + 4800])
                        cq.put_nowait(None)
                        if hold: cq.hold = len(pcm) / 48000.0
                        else: first_byte.set()
                        return cq
                    tts["fetch"] = fetch; tts["cached"] = cached
                    async def worker():
                        first = True; got = bytearray()
                        try:
                            while True:
                                cq = await q.get()
                                if cq is None: break
                                _hd = getattr(cq, "hold", 0)
                                if _hd:                                 # NOVA_EL_JOIN: the opener ends where clause 1 starts
                                    _t_d = time.time() + 1.5
                                    while tts.get("req_t") is None and not (tts.get("fin") and tts.get("nclause", 0) == 0) and time.time() < _t_d and tts["gen"] == mygen:
                                        await asyncio.sleep(0.01)
                                    if tts.get("req_t") is not None:
                                        # + EL_FB_MARGIN: aim at a slow first byte, so the clip almost never ends before clause 1 is there
                                        # (rig r6j1: est 0.60 s, one first byte took 1.1 s = a 0.38 s hole after "Ooh")
                                        _tg = tts["req_t"] + max(0.0, EL_FB_EST[0] + EL_FB_MARGIN - _hd)
                                        while time.time() < _tg and not first_byte.is_set() and tts["gen"] == mygen:
                                            await asyncio.sleep(0.01)
                                    tr("tts.opener_out", "held_ms=%d" % ((time.time() - getattr(cq, "t_in", time.time())) * 1000), "fb_est_ms=%d" % (EL_FB_EST[0] * 1000))
                                while True:
                                    c = await cq.get()
                                    if c is None: break
                                    if tts["gen"] != mygen: continue           # a newer line took over: never mix two
                                    if first: tts["t_first"] = time.time(); tts["emit_s"] = 0.0
                                    elif time.time() - tts["t_first"] > tts["emit_s"] + 0.06:
                                        # her voice ran dry mid-line (played audio caught up with what was fetched) = a hole
                                        tr("tts.hole", "ms=%d" % ((time.time() - tts["t_first"] - tts["emit_s"]) * 1000), "at_s=%.2f" % tts["emit_s"])
                                        tts["t_first"] = time.time() - tts["emit_s"]
                                    tts["emit_s"] += len(c) / 48000.0
                                    if first: first = False; tr("tts.first_audio", "cached" if tts.get("from_cache") else "opener" if tts.get("opener") else "")
                                    if EL_CACHE and tts.get("cache_key"): got += c
                                    await evq.put({"type": "response.output_audio.delta", "delta": base64.b64encode(c).decode()})
                            if EL_CACHE and tts.get("cache_key") and not tts.get("from_cache") and len(got) > 4800 \
                                    and tts["gen"] == mygen and _re.sub(r"\W+", "", tts["text"].lower()) == _re.sub(r"\W+", "", tts["cache_key"][2].lower()):
                                TCACHE[tts["cache_key"]] = bytes(got)               # a written line, heard once: cached now
                                print("[TTS] cached written line:", tts["cache_key"][2][:50], flush=True)
                        except Exception as _e:
                            print("[TTS] worker err", str(_e)[:100], flush=True)
                        finally:
                            done.set()
                    asyncio.create_task(worker())
                    return
                url = (f"wss://api.elevenlabs.io/v1/text-to-speech/{EL_VOICE}/stream-input"
                       f"?model_id={EL_MODEL}&output_format=pcm_24000")
                ws = await http.ws_connect(url, heartbeat=20)
                await ws.send_json({"text": " ", "xi_api_key": EL_KEY,
                                    "voice_settings": {"stability": 0.5, "similarity_boost": 0.8, "speed": 1.0},
                                    "generation_config": {"chunk_length_schedule": [50, 90, 160, 250]}})
                done = asyncio.Event()
                tts.update(ws=ws, done=done, text="", flushed=False)
                tr("tts.open")
                async def rx():
                    first = True
                    try:
                        async for m in ws:
                            if m.type != aiohttp.WSMsgType.TEXT: break
                            d = json.loads(m.data)
                            if d.get("audio"):
                                if first: first = False; tr("tts.first_audio")
                                await evq.put({"type": "response.output_audio.delta", "delta": d["audio"]})
                            if d.get("isFinal"): break
                    except Exception as _e:
                        print("[TTS] rx err", str(_e)[:80], flush=True)
                    finally:
                        done.set()
                asyncio.create_task(rx())
            # NOVA-LIVE2 NAME RULE (2026-11-26; skills: "use the name sparingly"). Rig c4: "Shuki" closed every one of her five
            # answers, twice in the first ("Ooh, Shuki! Nice to meet you, Shuki.") - the prompt rule alone did not hold. The
            # page reports the caught name (page_log v2v-kid / v2v-chat); in her spoken answer to the child the name is kept
            # once when it has not been said in her last 2 answers, and cut as a call-out everywhere else. Her words on
            # screen and in the gates are untouched; only the voice text is filtered.
            l2n = {"name": None, "since": 9, "said": False}
            def l2_name_cut(seg):
                nm = l2n["name"]
                if not (LIVE2 and nm and resp.get("origin") == "kid"): return seg
                # her own spelling of the name drifts from what she heard ("Shukhi" for Shuki, rig c7) and the voice then says
                # it wrong: a capitalised word that is nearly the caught name IS the name.
                import difflib as _dl
                def _fix(mm):
                    w = mm.group(0)
                    return nm if (w.lower() != nm.lower() and w[:2].lower() == nm[:2].lower()
                                  and _dl.SequenceMatcher(None, w.lower(), nm.lower()).ratio() >= 0.75) else w
                seg = _re.sub(r"\b[A-Z][a-z]{2,}\b", _fix, seg)
                pat = _re.compile(r"\b" + _re.escape(nm) + r"\b", _re.I)
                if not pat.search(seg): return seg
                keep_one = l2n["since"] >= 2 and not l2n["said"]
                def _cut(txt, keep):
                    out, pos = "", 0
                    for mm in pat.finditer(txt):
                        if keep: keep = False; l2n["said"] = True; continue
                        a, b = mm.start(), mm.end()
                        lead = _re.search(r"[\s,\u2014-]*$", txt[pos:a]); a2 = a - len(lead.group(0)) if lead else a
                        tail = _re.match(r"\s*[,]?\s*", txt[b:]) if a2 == 0 or txt[a2-1:a2] in ".!?" else None
                        out += txt[pos:a2]; pos = b + (len(tail.group(0)) if tail else 0)
                        if tail and txt[b:b+1] in "!?." and not tail.group(0): pos = b + 1     # "Shuki! Nice" -> "Nice"
                    return out + txt[pos:]
                new = _re.sub(r"\s{2,}", " ", _cut(seg, keep_one)).strip()
                new = _re.sub(r"^[\s,.!?\u2014-]+", "", new)
                if new != seg: l2n["cut"] = True
                if new != seg: print("[LIVE2] name rule:", seg[:50], "->", new[:50], flush=True)
                return new if _re.search(r"[A-Za-z\u05d0-\u05ea]", new) else ""
            async def tts_send(delta):
                if not delta: return
                if tts["ws"] is None: await tts_open()
                tts["text"] += delta
                if EL_HTTP:
                    if EL_CACHE and not tts["flushed"] and not tts.get("cache_key"):
                        _want = TCACHE_EXPECT["line"]; TCACHE_EXPECT["line"] = None
                        _d0 = _re.sub(r"\W+", "", delta.lower())[:4]
                        if _want and _re.sub(r"\W+", "", _want.lower()).startswith(_d0):   # the model IS saying that line
                            tts["cache_key"] = (EL_VOICE, EL_MODEL, _want.strip())
                            _pcm = TCACHE.get(tts["cache_key"])
                            if _pcm:                        # her written line: the whole audio from the cache, no TTS call
                                tts["from_cache"] = True; tts["flushed"] = True
                                await tts["ws"].put(tts["cached"](_pcm))
                    if tts.get("from_cache"): return        # the model's words are kept for the gates; the audio is cached
                    # a clause goes out at its end mark; the FIRST one already at a comma once it has 2+ words
                    tts["pend"] += delta
                    if EL_OPENERS and not tts["flushed"] and not tts["opener_tried"] and not tts.get("cache_key"):
                        _m = OPENER_RE.match(tts["pend"])
                        if _m and TOPEN.get(_m.group(1).lower()):
                            # NOVA-LIVE2: her reaction word plays from memory NOW; the rest of the line follows as clause 1
                            tts["opener_tried"] = True; tts["opener"] = _m.group(0).strip()
                            tts["sent_text"] += " " + tts["opener"]; tts["pend"] = tts["pend"][_m.end():]
                            tr("tts.opener", _m.group(1).lower())
                            _cq = tts["cached"](TOPEN[_m.group(1).lower()], hold=EL_JOIN); _cq.t_in = time.time()
                            await tts["ws"].put(_cq)
                        elif len(tts["pend"].split()) >= 3 or _re.search(r"[.!?]\s*\S", tts["pend"]) or (
                                len(tts["pend"]) > 8 and not _re.match(r"^\s*(ooh|aww|ha|no way|whoa|mmm|wow|oh|yay|hm)\b", tts["pend"], _re.I)):
                            tts["opener_tried"] = True
                        elif not _re.search(r"[.!?]\s*$", tts["pend"]) or _re.match(
                                r"^\s*(ooh|aww|ha|no way|whoa|mmm|wow|oh|yay|hm)\s*[,!.?\u2014-]+\s*$", tts["pend"], _re.I):
                            return                      # could still become an opener: wait for the next delta (a few ms)
                    if EL_JOIN and tts.get("nclause", 0) >= 1 and not (
                            len(tts["pend"].split()) >= 12 and _re.search(r"[.!?]\s*$", tts["pend"])):
                        return                          # NOVA_EL_JOIN: the rest of the line goes out as ONE request (tts_finish)
                    _end = bool(_re.search(r"[.!?;:\u2014]\s*$", tts["pend"])) or (
                        not tts["flushed"] and _re.search(r",\s*$", tts["pend"]) and len(tts["pend"].split()) >= 2)
                    if EL_FIRST_WORDS and not tts["flushed"]:
                        # NOVA-LIVE2: the first clause goes at N whole words or any punctuation (never half a word: the
                        # delta that completes word N must end on a space/punct, else wait one more delta)
                        _w = tts["pend"].split()
                        _end = _end or bool(_re.search(r"[,.!?;:\u2014]\s*$", tts["pend"])) or (
                            len(_w) > EL_FIRST_WORDS or (len(_w) == EL_FIRST_WORDS and tts["pend"][-1:] in " ,.!?"))
                    if _end and EL_FIRST_MIN and not tts["flushed"] and len(tts["pend"].split()) < EL_FIRST_MIN \
                            and not _re.search(r"[.!?]\s*$", tts["pend"]):
                        _end = False        # NOVA-LIVE2: a lone "Yes," / "Ooh," is not a clause - wait for the next words
                    if _end and EL_JOIN and tts.get("nclause", 0) == 0 and len(tts["pend"].split()) < 3:
                        # NOVA_EL_JOIN: a 1-2 word first piece ("Hi!") is over before the rest's first byte is there
                        # (rig r6k: a 0.41 s hole after "Hi!"). Wait: 3+ words, or the whole line (tts_finish).
                        _end = False
                    if _end and tts["pend"].strip():
                        tts["flushed"] = True; _seg = l2_name_cut(tts["pend"].strip()); tts["pend"] = ""
                        if _seg: await tts["ws"].put(tts["fetch"](_seg))
                    return
                # first audio as soon as there are 3 words or a pause mark; then at every pause mark
                _p = bool(_re.search(r"[,.!?;:\u2014]\s*$", delta))
                _flush = _p or (not tts["flushed"] and len(tts["text"].split()) >= 3)
                if _flush: tts["flushed"] = True
                await tts["ws"].send_json({"text": delta, **({"flush": True} if _flush else {})})
            async def tts_close(why=""):
                ws = tts["ws"]; tts["ws"] = None
                if ws is None: return
                try:
                    if EL_HTTP: tts["gen"] += 1; ws.put_nowait(None)
                    else: await ws.close()
                except Exception: pass
                if why: print("[TTS] closed:", why, flush=True)
            async def tts_finish(txt):
                if tts["ws"] is not None:
                    try:
                        if EL_HTTP:
                            _seg = l2_name_cut(tts.get("pend", "").strip()) if tts.get("pend", "").strip() else ""
                            if _seg: await tts["ws"].put(tts["fetch"](_seg))
                            tts["fin"] = True
                            tts["pend"] = ""; await tts["ws"].put(None)
                            if LIVE2 and resp.get("origin") == "kid" and l2n["name"]:
                                # said = kept by the rule, or spoken before the page reported the name (her first answer)
                                _sd = l2n["said"] or (not l2n.get("cut") and l2n["name"].lower() in (tts.get("text") or "").lower())
                                l2n["since"] = 0 if _sd else l2n["since"] + 1; l2n["said"] = False; l2n["cut"] = False
                        else:
                            await tts["ws"].send_json({"text": ""})
                        await asyncio.wait_for(tts["done"].wait(), 20)
                    except Exception as _e:
                        print("[TTS] finish err", str(_e)[:80], flush=True)
                    tts["ws"] = None
                    if not EL_HTTP: pass
                await evq.put({"type": "response.output_audio.done"})
                await evq.put({"type": "response.output_audio_transcript.done", "transcript": txt})
            async def oai_pump():
                try:
                    async for msg in oai:
                        if msg.type != aiohttp.WSMsgType.TEXT: continue
                        e = json.loads(msg.data); et = e.get("type", "")
                        if _tts_eleven:
                            if et == "response.output_text.delta" and tts["ws"] is None:
                                tr("oai.first_text")
                            if et == "response.output_text.delta":
                                await evq.put({"type": "response.output_audio_transcript.delta", "delta": e.get("delta", "")})
                                try: await tts_send(e.get("delta", ""))
                                except Exception as _e: print("[TTS] send err", str(_e)[:80], flush=True)
                                continue
                            if et == "response.output_text.done":
                                await tts_finish(e.get("text", "") or tts["text"]); continue
                            if et == "response.created" and tts["ws"] is not None:
                                await tts_close("a new response started")
                            if et == "response.done" and tts["ws"] is not None:      # cancelled before its text finished
                                await tts_finish(tts["text"])
                        await evq.put(e)
                finally:
                    await evq.put(None)
            asyncio.create_task(oai_pump())

            async def from_openai():
                while True:
                    e = await evq.get()
                    if e is None: break
                    et = e.get("type", "")
                    if "delta" not in et:
                        # 2026-08-04: log the DETAIL on errors. A bare "OAI: error" hid a rejected
                        # session.update for a whole debugging cycle — the persona silently never
                        # applied and the only symptom was Nova sounding vague.
                        if et == "error":
                            try:
                                _e = e.get("error") or {}
                                print("OAI: error ->", _e.get("type"), "|", _e.get("code"), "|",
                                      str(_e.get("message"))[:200], "| param:", _e.get("param"), flush=True)
                            except Exception:
                                print("OAI: error (undecodable)", flush=True)
                        else:
                            print("OAI:", et, flush=True)
                            if et == "response.output_item.added" and (e.get("item") or {}).get("phase"):
                                print("[PHASE]", (e.get("item") or {}).get("phase"), flush=True)   # NOVA-GO5
                            if et == "response.output_item.added":            # NOVA-HUMAN: where this item's words start
                                _it = e.get("item") or {}
                                resp["c_item"] = _it.get("id") if _it.get("phase") == "commentary" else None
                                resp["c_at"] = len(resp.get("buf", ""))
                                # NOVA-HUMAN 2026-12-04 KID SPLIT: her answer to the child (effort none) sometimes comes as a lead-in
                                # piece + the answer (rig: "Ooh! Since you love dance, I'll keep it snappy and fun." + "Dance! Ha!
                                # Lift that shoulder high."; "Now? Okay, let's do a tiny magic move together." + the light ask). The
                                # lead-in is HELD (nothing reaches the face or the page); when the answer piece starts it is dropped.
                                # No answer piece = the held lead-in goes out at response.done, as it would have.
                                if _it.get("phase") == "commentary" and resp.get("origin") == "kid" and RT_EFFORT_KID:
                                    resp["c_hold"] = {"id": _it.get("id"), "audio": bytearray(), "txt": ""}; resp["c_item"] = None
                                elif _it.get("phase") == "final_answer" and resp.get("c_hold"):
                                    print("[KID-SPLIT] lead-in dropped, the answer follows: %s (%.2f s)" % (resp["c_hold"]["txt"][:60], len(resp["c_hold"]["audio"]) / 48000.0), flush=True)
                                    tr("kid.split_dropped"); resp["c_hold"] = None
                    if et in ("response.output_audio.delta", "response.audio.delta"):
                        if _tr_first["resp"]: _tr_first["resp"] = False; tr("oai.first_audio")
                        if resp.get("c_dead") and e.get("item_id") == resp["c_dead"]: continue   # NOVA-HUMAN: a meta preamble is never heard
                        if resp.get("c_hold") and e.get("item_id") == resp["c_hold"]["id"]:     # NOVA-HUMAN KID SPLIT: held
                            resp["c_hold"]["audio"].extend(base64.b64decode(e["delta"])); continue
                        if resp.get("stash") is not None:              # LIVE2_OWE: the kept answer's audio, never played here
                            resp["stash"]["audio"].extend(base64.b64decode(e["delta"])); continue
                        # #1 PRE-SYNTHESIS GATE: buffer ALL audio here — nothing reaches the
                        # voice engine until this line's transcript clears the gate at done.
                        audio_buf.extend(base64.b64decode(e["delta"]))
                        if (resp.get("stream_ok") and not resp["killed"] and not sgate["on"]
                                and not resp.get("spec_hold") and len(audio_buf) >= FLUSH):
                            if not speaking.get("spoke"):
                                speaking["spoke"] = True
                                await ws_client.send_json({"type": "status", "state": "talking"})
                            data = bytes(audio_buf); audio_buf.clear()
                            for i in range(0, len(data), FLUSH):
                                speaking["last_chunk"] = time.time(); await engine_q.put(data[i:i+FLUSH])
                    elif et in ("response.output_audio.done", "response.audio.done") and resp.get("c_hold") and e.get("item_id") == resp["c_hold"]["id"]:
                        pass                                            # NOVA-HUMAN KID SPLIT: the held lead-in waits for response.done
                    elif et in ("response.output_audio.done", "response.audio.done"):
                        # release the whole buffered line to the engine ONLY if the gate cleared it.
                        if resp.get("stash") is not None:              # LIVE2_OWE: the kept answer is complete (owe_try plays it)
                            resp["stash"]["done"] = True; print("[OWE] kept answer complete: %.2f s of audio" % (len(resp["stash"]["audio"]) / 48000.0), flush=True)
                        elif resp["killed"]:
                            print("[TRUTH-GATE] pre-synth blocked (never synthesized):", resp["buf"][:60], flush=True)
                            audio_buf.clear()
                        elif sgate["on"]:
                            # AIR MODE: her line goes to the PAGE, never the engine (no lips)
                            # GAME LINES (2026-12-03 job 2): with the fast start the tile puts a line on air 0.39-0.59 s after it gets
                            # it (24 lines, pods ben1sbfdorv0ov / p46bxkedctf8u9; today's start: 0.44-1.34 s) -> 0.8 s to the child's
                            # ear instead of 1.2 [CLI-FILL: 0.59 + the browser's 0.2]. Only for a page that asked (flag `lines`).
                            _lat = GAME_FAST_LAT_S if iface["gfast"] else HEAR_PIP_LAT_S
                            _late = (gwin["known"] and sgate["mode"] == "air" and audio_buf and gwin["by"] > 0
                                     and time.time() + _lat + len(audio_buf) / 48000.0 > gwin["by"])
                            if gwin["known"] and sgate["mode"] == "air" and audio_buf and gwin["by"] > 0:
                                print("[DIRECTOR] line ready: %.2f s of voice, %.2f s before its window closes, face %.1f s -> %s | %s" % (
                                    len(audio_buf) / 48000.0, gwin["by"] - time.time(), _lat, "LATE" if _late else "in time", resp.get("buf", "")[:50]), flush=True)
                            if _late:
                                print("[DIRECTOR] late line dropped (would end %.2f s after its window): %s" % (
                                    time.time() + _lat + len(audio_buf) / 48000.0 - gwin["by"], resp.get("buf", "")[:50]), flush=True)
                                audio_buf.clear()
                            elif sgate["mode"] == "air" and audio_buf and FACE_SOULX:
                                # FREEZE4: the air line rides the face engine (voice + side face together)
                                data = bytes(audio_buf); audio_buf.clear()
                                for i in range(0, len(data), FLUSH):
                                    speaking["last_chunk"] = time.time(); await engine_q.put(data[i:i+FLUSH])
                                print("[SPEAK-GATE] air voice -> face engine:", len(data), "bytes", flush=True)
                                if HEAR and resp["origin"] == "kid":           # when her answer will be heard, and for how long
                                    hear["released"] = time.time(); hear["dur"] = len(data) / 48000.0
                            elif sgate["mode"] == "air" and audio_buf:
                                data = bytes(audio_buf); audio_buf.clear()
                                try:
                                    await ws_client.send_json({"type": "voice_air",
                                        "data": base64.b64encode(data).decode()})
                                    print("[SPEAK-GATE] air voice -> page:", len(data), "bytes", flush=True)
                                except Exception as _e:
                                    print("[SPEAK-GATE] air send err", _e, flush=True)
                            else:
                                audio_buf.clear()
                                print("[SPEAK-GATE] engine feed blocked (audio.done)", flush=True)
                        elif resp.get("spec_hold"):
                            print("[LIVE2] line finished before its turn was validated - held", flush=True)   # spec_release() sends it
                        elif audio_buf:
                            if not speaking.get("spoke"):
                                speaking["spoke"] = True
                                await ws_client.send_json({"type": "status", "state": "talking"})
                            data = bytes(audio_buf); audio_buf.clear()
                            for i in range(0, len(data), FLUSH):
                                speaking["last_chunk"] = time.time(); await engine_q.put(data[i:i+FLUSH])
                    elif et in ("response.output_audio_transcript.delta", "response.audio_transcript.delta") and resp.get("c_hold") and e.get("item_id") == resp["c_hold"]["id"]:
                        resp["c_hold"]["txt"] += e.get("delta", "")      # NOVA-HUMAN KID SPLIT: the held lead-in's words
                    elif et in ("response.output_audio_transcript.delta", "response.audio_transcript.delta"):
                        d = e.get("delta", "")
                        # NOVA-HUMAN 2026-12-04 (reasoning effort none): a reply can come as a "commentary" item (a spoken
                        # preamble) then the answer. Rig: 4 of 4 were real words ("You did it." / "Whoa, ... party."), but GO5
                        # heard "Cool, let me lean into your vibe for a fun quick response." at the default effort. A commentary
                        # item that opens like talk ABOUT answering is dropped by itself (its audio never leaves); the answer
                        # item after it is untouched.
                        if resp.get("c_item") and not resp.get("c_dead") and COMMENTARY_META_RE.search((resp.get("buf", "") + d)[resp.get("c_at", 0):]):
                            resp["c_dead"] = resp["c_item"]; audio_buf.clear()
                            print("[META-KILL] commentary preamble dropped:", (resp.get("buf", "") + d)[resp.get("c_at", 0):][:60], flush=True)
                            d = ""
                        if resp.get("c_dead") and resp.get("c_item") == resp["c_dead"]: continue
                        await ws_client.send_json({"type": "nova_text", "delta": d})
                        # #1 TRUTH-GATE SUPPRESS: the instant a move-claim forms with NO fact in the
                        # last FACT_WINDOW s, cancel the response and replace it with neutral hype.
                        resp["buf"] += d
                        # REFUSAL-KILL (en-17): the out-of-band repeat-after-me sometimes makes
                        # the model REFUSE ("I'm sorry, but I can't fulfill that request") and the
                        # refusal AIRED as a spoken intro line. Any assistant-refusal shape dies
                        # the moment it forms, any phase — SAY-ENFORCE then requeues the real line.
                        if (not resp["killed"]) and (_re.match(
                                r"\s*(i'?m sorry|i can'?t|i cannot|sorry,|מצטערת|אני לא יכולה)", resp["buf"], _re.I)
                                # NOVA-GO5 (V2V_INTRO): META talk about the line instead of the line. Hear rig he1
                                # 2026-11-24, a game line: "בסדר, אני אגיד את זה בדיוק כמו שביקשת" ("OK, I'll say it exactly
                                # as you asked") aired, then the line. Same kill, same SAY-ENFORCE requeue.
                                or (V2V_INTRO and resp["origin"] == "say" and _re.match(
                                r"\s*[\"'“]?(sure|ok(ay)?|alright|got it)?[,.!]?\s*(i'?ll|i will|here'?s|here is) (say|repeat|the line|it)"
                                r"|\s*[\"'“]?(בסדר|אוקיי|טוב)?[,.!]?\s*(אני )?(אגיד|אחזור על)", resp["buf"], _re.I))):
                            # PRODUCER-SILENT: no cancel here any more — a started line finishes.
                            # killed=True is what protects the child: every audio delta is buffered
                            # pre-synthesis, so a killed line never reaches the engine or the page.
                            resp["killed"] = True
                            print("[REFUSAL-KILL] killed (never aired):", resp["buf"][:50], flush=True)
                            audio_buf.clear()
                        # MIDGAME-BAN WATCHDOG (MACHINE-CERTIFY en-5): instructions alone flake —
                        # one session obeys "6 words, no questions", the next asks "Ready for the
                        # next freeze?". While the speak-gate is on (air mode = mid-game), any
                        # banned shape or a 9th word cancels the response THE MOMENT the transcript
                        # shows it. Silence beats chatter mid-game; no replacement line.
                        # 2026-11-30 ENDING BAN (belt to LEAD_END): her own answer in the ending dies the moment a banned
                        # praise forms ("Awesome, Rafi - great job!" in Refael's play); the page's goodbye follows anyway.
                        if (not resp["killed"]) and _lead and lead.get("step") == "END" and resp.get("origin") == "kid" \
                           and LEAD_END_BAN_RE.search(resp["buf"]):
                            resp["killed"] = True; audio_buf.clear()
                            try: await cancel_speech("ending: banned praise")
                            except Exception: pass
                            print("[END-BAN] killed:", resp["buf"][:70], flush=True)
                        # 2026-12-14 LEAD TRUTH KILL (Refael's live play, LIGHT: he said "I did it" without going under the bar -> she
                        # said "That was quick! You nailed it, Rafi!"): the pre-synth gate lets praise through within 6 s of a child's
                        # turn, and a child's own claim is not a detection. In the lead intro a claim about what the child DID dies
                        # unless a real detection fact is fresh - whatever the child said. The page's ladder carries on.
                        if (not resp["killed"]) and _lead and resp.get("origin") == "kid" \
                           and (time.time() - facts["last_ts"] > FACT_WINDOW) and LEAD_CLAIM_RE.search(resp["buf"]):
                            resp["killed"] = True; audio_buf.clear()
                            try: await cancel_speech("lead: a claim with no detection")
                            except Exception: pass
                            print("[LEAD-TRUTH] killed (no detection):", resp["buf"][:70], flush=True)
                        # 2026-12-14 NAME ANSWER GUARD (pod dtoqiy003z4m63 + Refael's play: "Hi Shooky! I'm glad you're here." /
                        # "Nice to meet you, Rafi!" with the ban in her core AND turn note): a second hello in her own answer dies before
                        # it airs, and a controlled name line (out of band, no conversation in view - it never greets) takes its place.
                        if (not resp["killed"]) and _lead and resp.get("origin") == "kid" and lead.get("step") in ("NAME", "GREET", "CHAT") \
                           and GREET_AGAIN_RE.search(resp["buf"][:60]) \
                           and next((w for w in _re.findall(r"[A-Z][a-z]{1,15}", resp["buf"]) if w not in GREET_WORDS), None):   # only once a NAME is in it ('Hi hi! What's your name?' stays)
                            resp["killed"] = True; audio_buf.clear()
                            try: await cancel_speech("lead: a second hello")
                            except Exception: pass
                            _nm = next((w for w in _re.findall(r"[A-Z][a-z]{1,15}", resp["buf"]) if w not in GREET_WORDS), None)
                            print("[NAME-GUARD] killed a second hello:", resp["buf"][:60], "-> controlled name line, name", _nm, flush=True)
                            if lead_gen_text("nameok", lead["variant"]):
                                try: asyncio.create_task(lead_gen("nameok", False, "CHAT", None, _nm, None))
                                except Exception as _ge: print("[NAME-GUARD] no controlled line:", str(_ge)[:60], flush=True)
                        if (not resp["killed"]) and sgate["on"] and sgate["mode"] == "air":
                            _buf = resp["buf"]
                            _banned = MIDGAME_BAN_RE.search(_buf)
                            # cancel at word 7 — transcript deltas run ahead of aired audio,
                            # so the KID hears <=6 words (the G2 law), not the transcript tail
                            _toolong = len(_buf.split()) > 6
                            if _banned or _toolong:
                                resp["killed"] = True
                                print("[MIDGAME-BAN] killed (%s): %s" %
                                      ("pattern:" + _banned.group(0) if _banned else ">8 words", _buf[:70]), flush=True)
                        # #6 NO-SELF-ANSWER: she is picking/confirming a game FOR the kid with no recent real input.
                        if (not resp["killed"]) and (time.time() - kidinput["ts"] > 6.0) and SELFANSWER_RE.search(resp["buf"]):
                            resp["killed"] = True
                            print("[CONSENT] blocked self-answer:", resp["buf"][:60], flush=True)
                            try: open("/workspace/convo.log","a",encoding="utf-8").write(time.strftime("%H:%M:%S ")+"[CONSENT] blocked self-answer: "+resp["buf"]+"\n")
                            except Exception: pass
                            # PRODUCER-SILENT: the line is killed (never aired) and the correction
                            # becomes a NOTE. She does not get re-ordered to speak on the spot —
                            # she answers on her own next turn, knowing the rule.
                            await remember(
                                "[correction] You must never pick or confirm a game for the child. "
                                "The child has NOT chosen or agreed to anything yet. When you next "
                                "speak, ask once — do you want to play Freeze? — and then wait.")
                        # #1 TRUTH-GATE PRE-SYNTH (tightened 2026-08-11): praise-OPENING with no
                        # fact dies immediately — waiting for the move word lost the audio race
                        # (founder log: "You nailed that freeze" fully audible despite the block).
                        elif (not resp["killed"]) and (time.time() - facts["last_ts"] > FACT_WINDOW) \
                           and (time.time() - kidinput["ts"] > 6.0) \
                           and not (HEAR and _page_owns and resp["origin"] == "say") \
                           and PRAISE_RE.search(resp["buf"][:40]) and not INVITE_RE.search(resp["buf"]):
                            # NOVA_HEAR (g): in page-owned mode an exact staged line IS the judge's verdict (beta/lib/
                            # brain-local.js says only what the judge saw; the page sends no 'fact' notes in v4). Pods
                            # k52iq5z760fvfj and the rig: "Perfect bear!" was blocked here every time and replaced by
                            # "Let's GO!", which then landed on top of her ending recap.
                            # (praise within 6s of a REAL kid turn is a legit reaction —
                            #  the disease was praise into silence; torture-1 killed her
                            #  honest name-echo and glued "Let's GO!" on top)
                            resp["killed"] = True
                            print("[TRUTH-GATE] pre-synth blocked (no fact):", resp["buf"][:70], flush=True)
                            try: open("/workspace/convo.log","a",encoding="utf-8").write(time.strftime("%H:%M:%S ")+"[TRUTH-GATE] pre-synth blocked: "+resp["buf"]+"\n")
                            except Exception: pass
                            # PRODUCER-SILENT: the invented claim is killed before synthesis (the
                            # child never hears it) and the neutral replacement is a CORRECTION —
                            # so it goes out verbatim, and only at a boundary. Never mid-line.
                            hy = NEUTRAL_HYPE[hidx["i"] % len(NEUTRAL_HYPE)]; hidx["i"] += 1
                            await speak_now(verbatim=hy, origin="truth-gate", extra=(
                                "Say nothing about any move, and never say you saw anything."))
                        elif (not resp["killed"]) and (not sgate["on"]) and (TTS == "eleven" or audio_buf) and (
                              resp["buf"].rstrip()[-1:] in ".!?"
                              # FIRST-CLAUSE RELEASE (MACHINE-CERTIFY en-13): a fresh direct
                              # kid-reply ("Hey, Shuki! ...") waited for the full sentence and
                              # aired at 3.6s — 0.1s over the law. Within 6s of a real kid turn
                              # the truth-gates can't fire anyway (praise-within-6s is legit),
                              # so the first comma is a safe earlier release point.
                              or (time.time() - kidinput["ts"] <= 6.0 and resp["buf"].rstrip()[-1:] == ",")
                              # NOVA-GO5 FAST_KID: from her 3rd word on, a reply to a real kid turn streams
                              or (FAST_KID and resp["origin"] == "kid" and time.time() - kidinput["ts"] <= 6.0
                                  and len(resp["buf"].split()) >= 3)
                              # LEAD v2: a led line (her own words for a step) streams from its 3rd word too
                              or (LEAD and resp["origin"] == "leadgen" and len(resp["buf"].split()) >= 3)):
                            # SENTENCE-LEVEL PRE-SYNTH RELEASE (low latency): this full sentence just
                            # passed the gate clean -> release ITS buffered audio now (don't wait for the
                            # whole line). A later fabricated sentence is still caught + dropped before synth.
                            # NOVA-LIVE2 (pod np692 2026-11-25): with ElevenLabs her TEXT arrives before any audio, so this
                            # check ran on an empty buffer and the whole line waited for its end: +1.95 s measured
                            # (tts.first_audio -> first hop). Now the line is marked "cleared to stream" and each audio
                            # piece goes to the face as it arrives (response.output_audio.delta below).
                            resp["stream_ok"] = True
                            if audio_buf and not resp.get("spec_hold"):
                                if not speaking.get("spoke"):
                                    speaking["spoke"] = True
                                    await ws_client.send_json({"type": "status", "state": "talking"})
                                data = bytes(audio_buf); audio_buf.clear()
                                for i in range(0, len(data), FLUSH):
                                    speaking["last_chunk"] = time.time(); await engine_q.put(data[i:i+FLUSH])
                    elif et in ("response.output_audio_transcript.done", "response.audio_transcript.done") and resp.get("c_hold") and e.get("item_id") == resp["c_hold"]["id"]:
                        resp["c_hold"]["txt"] = e.get("transcript", "") or resp["c_hold"]["txt"]   # origin stays "kid" for the answer piece
                    elif et in ("response.output_audio_transcript.done", "response.audio_transcript.done"):
                        txt = e.get("transcript", "") or ""
                        # ORIGIN TAG (he-9 forensics): who asked for this line?
                        _org = resp["origin"] or "auto"
                        resp["origin"] = None
                        print("[ORIGIN]", _org, "|", txt[:60], flush=True)
                        resp["last_txt"] = txt
                        if resp.get("stash") is not None:              # LIVE2_OWE: her kept words reach the page only if she says them
                            resp["stash"]["her"] = txt; resp["stash"]["killed"] = bool(resp["killed"])
                            print("[OWE] kept answer words (not sent to the page yet):", txt[:60], flush=True); continue
                        if _v2v and _org == "say" and not sgate["on"] and not sgate.get("ever") and txt.strip():
                            await remember("[you just said this to the child, out loud] " + txt.strip()[:220])   # NOVA-GO5 (e)
                        # WAIT LAW: she just asked something -> nobody may speak into the gap
                        # until the child answers. (Game phase runs on the director's clock,
                        # where her cue lines are statements, so the lock is intro-only.)
                        if not sgate["on"] and ASK_RE.search(txt.strip()):
                            ask_lock_set("she asked")
                        # SAY-ENFORCE (he-9): staged exact line paraphrased -> requeue ONCE
                        # (intro/ending only: an extra ending line is legal, a gap line is not).
                        if _org == "say" and sayenf["line"]:
                            _want, _got = sayenf["line"], txt
                            sayenf["line"] = None
                            _norm = lambda s: _re.sub(r"[^A-Za-zא-ת0-9]", "", s or "").lower()
                            import difflib as _dl
                            _ok = _norm(_want) in _norm(_got) or _dl.SequenceMatcher(
                                None, _norm(_want), _norm(_got)).ratio() >= 0.6
                            if (not _ok) and (not sgate["on"]) and _want not in sayenf["tried"]:
                                sayenf["tried"].add(_want)
                                spoken.discard(_want.lower())
                                saylater.insert(0, _want)
                                print("[SAY-ENFORCE] paraphrase detected, requeued:", _want[:50], flush=True)
                        # MIDGAME-BAN (en-7): a watchdog-cancelled response airs at most a sub-second
                        # stub — its partial transcript must not surface as a full spoken line
                        # (the kill itself is already logged pod-side for the graders).
                        if resp["killed"]:
                            # a cancelled response airs at most a sub-second stub in ANY phase
                            # (en-7 mid-game; en-17 intro refusal) — never surface it as a line
                            print("[KILL] stub suppressed:", txt[:60], flush=True)
                        elif sgate["on"] and sgate["mode"] == "hard":
                            # GHOST LINE (he-10): a response finishing inside a hard hold is
                            # never HEARD (AirVoice.cut + engine block — the energy graders
                            # prove silence), but its transcript reached the page log and
                            # counted as a 3rd gap line. A line nobody heard is not a line.
                            print("[HOLD-MUTE] ghost transcript suppressed:", txt[:60], flush=True)
                        else:
                            await ws_client.send_json({"type": "nova_done", "text": txt})
                        # [PERSONA-LEAK] watch (READY.md Part 6) - expected count: 0
                        if _re.search(r"happy to help|assist you|how can i assist|as an ai", txt, _re.I):
                            print("[PERSONA-LEAK]", txt[:80], flush=True)
                        try: open("/workspace/convo.log","a",encoding="utf-8").write(time.strftime("%H:%M:%S ")+"NOVA: "+txt+"\n")
                        except Exception: pass
                        # #6 DE-CAN: remember every line she said; flag exact repeats.
                        low = txt.lower()
                        if low and low in spoken:
                            print("[DE-CAN] she repeated a line verbatim:", txt[:50], flush=True)
                        if low: spoken.add(low); herlast["txt"] = low; herlast["t"] = time.time()
                        # INTRO-V2V (2026-09-14): she used to ARM HER OWN TIMERS by speaking —
                        # LIGHT_INVITE_RE matched her transcript and started the 10s/20s
                        # re-invite clocks. The regex was English-only, so in a Hebrew session
                        # it could never match and the beat could only ever come from a blind
                        # 35s fallback in the page. The page owns the light beat entirely now
                        # (ARM on the name, then a real FACT or a RELEASE), so the trigger and
                        # its regex are gone.
                        # #5 STATUE: her freeze call-out closes her mouth until a hold-fact / move-on.
                        if FREEZE_CALL_RE.search(txt) and not statue["active"] and not _freeze_mode:
                            statue["active"] = True; statue["ts"] = time.time(); statue["whispered"] = False
                            print("[STATUE] mouth closed (hold window open)", flush=True)
                        # #2 NO-SELF-ANSWER: she confirmed/picked with NO real kid input -> log (never grants consent).
                        if (time.time() - kidinput["ts"] > 6.0) and _re.search(r"(you picked|you chose|you said yes|you'?re ready|let'?s do (freeze|wave|up ?groove))", low):
                            print("[CONSENT] blocked self-answer:", txt[:50], flush=True)
                        # TRUTH-GATE auditor (backstop log; the delta-suppressor is the real gate):
                        had_fact = (time.time() - facts["last_ts"]) <= FACT_WINDOW
                        if (not had_fact) and any(w in low for w in CLAIM_WORDS):
                            print("[TRUTH-GATE] INVENTED move-claim with no detection fact:", txt[:90], flush=True)
                            try: open("/workspace/convo.log","a",encoding="utf-8").write(
                                time.strftime("%H:%M:%S ")+"[TRUTH-GATE] INVENTED: "+txt+"\n")
                            except Exception: pass
                    elif et == "input_audio_buffer.speech_started":
                        tr("kid.speech_started")
                        lead["kid_talking"] = True
                        try:
                            if GESTURES and not sgate["on"]: body_clip("listen", "kid started talking")
                        except Exception: pass
                        turn["kid_ts"] = time.time(); turn["retried"] = False   # TURN-GATE: real voice
                        utt["n"] += 1; utt["start"] = max(0, len(kidbuf) - UTT_PREROLL)   # TRANSCRIPT-RACE
                        if UTT_MAP and e.get("item_id"): utt.setdefault("item", {})[e["item_id"]] = utt["n"]   # NOVA-GO5
                        # PRODUCER-SILENT: BARGE-IN is the one interruption a child is allowed to
                        # make. NOTE (flagged for the founder, not a bug in this file): today the
                        # ANTI-ECHO GATE discards every mic frame while she speaks, so OpenAI's VAD
                        # cannot see a child talking over her and this branch cannot fire yet. It
                        # goes live the moment the page sends echo-cancelled mic during her speech.
                        _kept_k = spec["n"] if spec["n"] is not None else spec.get("val")
                        if LIVE2 and LIVE2_OWE and resp.get("spec_hold") and owe["cur"] is None and owe_keep(utt["n"]):
                            # LIVE2_OWE: a new sound started - her held answer is KEPT aside (stashed, never played) until this
                            # piece is judged: a real piece replaces it, a dropped one (noise) lets it go out at once
                            spec["n"] = None; resp["spec_hold"] = False
                            tr("live2.spec_kept"); print("[OWE] a new sound (utt %s) - her held answer to utt %s is kept aside until it is judged" % (utt["n"], _kept_k), flush=True)
                        elif LIVE2 and resp.get("spec_hold"):
                            # NOVA-LIVE2: he is still talking - the early answer (never heard) is dropped; his whole turn is answered
                            if not spec.get("created", True): spec["kill_next"] = True
                            spec["n"] = None; resp["spec_hold"] = False; resp["killed"] = True; audio_buf.clear()
                            tr("live2.spec_superseded"); print("[LIVE2] the child kept talking - early answer dropped", flush=True)
                            if speaking["resp_active"]: await cancel_speech("live2: the child kept talking")
                        elif (LIVE2 and LIVE2_OWE and owe["cur"] is None and spec.get("ans_for") is not None and not speaking.get("spoke")
                              and (resp.get("origin") or resp.get("last_origin")) == "kid" and time.time() - speaking.get("sent", 0.0) < 8.0
                              and (speaking["resp_active"] or time.time() - speaking.get("sent", 0.0) < 1.0)
                              and owe_keep(utt["n"], inflight=True)):
                            # LIVE2_OWE (rig 2026-11-30): her answer to an ACCEPTED turn was being made, nothing of it heard yet, and
                            # a sound started - it is kept aside, not cancelled; the sound is judged first. The mic stays open for it.
                            speaking["v"] = False
                            try: await ws_client.send_json({"type": "status", "speaking": False, "state": "listening"})   # the page's mic gate too
                            except Exception: pass
                            tr("live2.answer_kept"); print("[OWE] a new sound (utt %s) while her answer to utt %s was being made - kept aside, not cancelled" % (utt["n"], owe["cur"]["n"]), flush=True)
                        elif speaking["resp_active"] or speaking["v"]:
                            await cancel_speech("barge-in (the child started speaking)")
                        if owe["cur"] is not None and utt["n"] > owe["cur"]["n"]: owe["cur"]["pend"].add(utt["n"])
                        if not speaking["v"]:
                            await ws_client.send_json({"type": "status", "hearing": True})
                    elif et == "input_audio_buffer.speech_stopped":
                        tr("kid.speech_stopped", "(includes the VAD silence wait)")
                        lead["kid_talking"] = False; lead["kid_stop_t"] = time.time()
                        # TRANSCRIPT-RACE: snapshot the utterance, start our racer
                        _ua = bytes(kidbuf[utt["start"]:])
                        print("[RACE] armed utt", utt["n"], "bytes", len(_ua), flush=True)
                        utt["stop_t"] = time.time(); utt["dur"] = len(_ua) / 48000.0
                        if LIVE2:                                        # NOVA-LIVE2 (b): smart listening sounds on the page
                            try: _pk = __import__("audioop").max(_ua, 2) if len(_ua) > 1 else 0   # 2026-12-13: the turn's raw mic peak (small voices), logged on the page
                            except Exception: _pk = 0
                            try: await ws_client.send_json({"type": "status", "kid_stopped": round(max(0.0,   # VOICE seconds: minus pre-roll + VAD tail
                                    len(_ua) / 48000.0 - UTT_PREROLL / 48000.0 - turn_silence_ms(lead.get("variant", "")) / 1000.0), 2),   # (skill nova-smart-reactions; 2026-12-13: the real VAD tail, was a fixed 0.45)
                                    "kid_peak_db": round(20 * math.log10(max(_pk, 1) / 32768.0), 1)})
                            except Exception: pass
                        if len(_ua) > 4800:      # >100ms of real audio
                            _t = asyncio.create_task(rest_transcribe(_ua, utt["n"]))
                            race_tasks.add(_t); _t.add_done_callback(race_tasks.discard)
                    elif et == "input_audio_buffer.committed" and LIVE2:
                        _ua_n = len(kidbuf) - utt["start"]
                        _min_s = 0.3 + (ROOM_SHORT_S if (ROOM and room["loud"]) else 0.0)   # ROOM: no answer is made for a loud-room scrap
                        if _ua_n > 24000 * 2 * _min_s: await spec_start(utt["n"])   # >0.3 s of voice  [CLI-FILL]
                    elif et == "conversation.item.input_audio_transcription.delta":
                        await ws_client.send_json({"type": "you_delta", "delta": e.get("delta", "")})
                    elif et == "response.created":
                        resp["c_hold"] = None; resp["c_item"] = None   # NOVA-HUMAN: a new response starts with no held lead-in
                        tr("oai.response.created"); _tr_first["resp"] = True
                        _air_ok = sgate["on"] and sgate["mode"] == "air" and sgate["credit"] > 0
                        if sgate["on"] and not _air_ok:
                            # SPEAK-GATE: uncredited generations die at birth (VAD auto-replies,
                            # late cues, fact praise). Air credit = the page's one line per gap.
                            print("[SPEAK-GATE] cancelled response (game phase)", flush=True)
                            if HEAR and resp["origin"] == "kid" and hear["sent"]:
                                hear["owed"] = hear["sent"]                           # her answer met a hold: owed to the next gap
                                print("[HEAR] game: her answer met a hold - owed to the next gap", flush=True)
                            resp["killed"] = True      # belt: no audio may reach page or engine
                            await cancel_speech("uncredited mid-game generation")
                        elif speaking["resp_active"]:
                            # single-active-response guard: a second response overlapping
                            # the first would give two voices — cancel the newcomer.
                            print("GATE: suppressed overlapping response", flush=True)
                            await cancel_speech("second overlapping response (one mouth)")
                        elif statue["active"] and not statue["allow"]:
                            # #5 STATUE SILENCE: mouth CLOSED during the hold window — the silence IS
                            # the game. Cancel every line EXCEPT the one allowed whisper.
                            print("[STATUE] mouth-closed: cancelled a line during the hold window", flush=True)
                            await cancel_speech("statue hold window (the silence IS the game)")
                        else:
                            if sgate["on"] and sgate["credit"] > 0:
                                sgate["credit"] -= 1
                                print("[SPEAK-GATE] air line generating (credit spent)", flush=True)
                            if statue["allow"]: statue["allow"] = False; print("[STATUE] whisper (allowed)", flush=True)
                            speaking["resp_active"] = True
                            _stash_R = spec.pop("stash_next", None) if LIVE2 else None   # LIVE2_OWE: kept before it was born
                            # NOVA-LIVE2: an early answer keeps the mic OPEN until it is released - the child may still be
                            # mid-sentence ("Hi ... I'm Shuki", rig l2b 2026-11-25: the name was cut off and lost).
                            speaking["v"] = not (resp.get("spec_hold") or _stash_R is not None)   # gate CLOSED (mic discarded)
                            speaking["spoke"] = False
                            speaking["last_chunk"] = time.time()
                            resp["buf"] = ""; resp["killed"] = False; resp["stream_ok"] = False   # fresh transcript for TRUTH-GATE
                            resp["stash"] = _stash_R                   # LIVE2_OWE: this response's audio goes to the kept answer
                            if LIVE2:
                                spec["created"] = True
                                if spec.pop("kill_next", False):
                                    # NOVA-LIVE2 bug (Refael's play 2026-11-25, "Emma"): the turn was dropped BEFORE OpenAI
                                    # reported the answer started, and this reset un-killed it - a thrown-away answer aired.
                                    resp["killed"] = True; resp["spec_hold"] = False
                                    print("[LIVE2] dropped early answer killed at birth", flush=True)
                                    await cancel_speech("live2: dropped before it started")
                            audio_buf.clear()                          # #1 fresh pre-synth audio buffer
                            if resp.get("spec_hold") or resp.get("stash") is not None:
                                # NOVA-LIVE2: the page must keep sending the mic too (nova-bridge gates it on speaking:true);
                                # rig l2e: "I'm Shuki" was cut by the page's own mic gate while the early answer was held.
                                print("GATE OPEN (live2 early answer held - mic stays live)", flush=True)
                                await ws_client.send_json({"type": "status", "state": "thinking"})
                            else:
                                print("GATE CLOSED: mic discarded (Nova speaking)", flush=True)
                                await ws_client.send_json({"type": "status", "speaking": True, "state": "thinking"})
                    elif et == "response.done":
                        if resp.get("c_hold"):
                            # NOVA-HUMAN KID SPLIT: no answer piece came - the held lead-in WAS her answer: out it goes, as it would have
                            _h = resp.pop("c_hold"); _txt = _h["txt"]; resp["origin"] = None
                            _st = (e.get("response") or {}).get("status")
                            print("[KID-SPLIT] no answer piece (%s) - the held words %s: %s (%.2f s)" % (_st, "go out" if _st == "completed" else "are dropped", _txt[:60], len(_h["audio"]) / 48000.0), flush=True)
                            if _st != "completed": pass
                            elif resp.get("stash") is not None:
                                resp["stash"]["audio"].extend(_h["audio"]); resp["stash"]["her"] = _txt; resp["stash"]["done"] = True
                            elif not resp["killed"] and not sgate["on"]:
                                audio_buf.extend(_h["audio"])
                                if not resp.get("spec_hold") and audio_buf:
                                    if not speaking.get("spoke"):
                                        speaking["spoke"] = True
                                        await ws_client.send_json({"type": "status", "state": "talking"})
                                    data = bytes(audio_buf); audio_buf.clear()
                                    for i in range(0, len(data), FLUSH):
                                        speaking["last_chunk"] = time.time(); await engine_q.put(data[i:i+FLUSH])
                                await ws_client.send_json({"type": "nova_done", "text": _txt})
                        speaking["resp_active"] = False
                        if resp.get("stash") is not None:              # LIVE2_OWE: the kept answer's response is over
                            resp["stash"]["active"] = False; resp["stash"] = None
                        if HEAR:                                       # an answer that came back empty / cut is said so in the log
                            _r = e.get("response") or {}
                            if _r.get("status") != "completed" or not _r.get("output"):
                                print("[HEAR] response", _r.get("status"), json.dumps(_r.get("status_details"))[:200],
                                      "| output items:", len(_r.get("output") or []), flush=True)
                        if _lead and lead["want"]: await lead_apply_step()    # NOVA-LEAD: a step change that waited for this
                        async def reopen():
                            # reopen only once the engine has had NO new audio for 2.0s
                            while time.time() - speaking["last_chunk"] < GATE_COOLDOWN:
                                await asyncio.sleep(0.15)
                            if _lead and lead_intro():                        # NOVA-LEAD: ... and her last voiced frame is on air
                                await lead_wait_played()
                                if speaking["resp_active"] or time.time() - speaking["last_chunk"] < GATE_COOLDOWN: return   # a newer line owns the gate
                            speaking["v"] = False
                            print(f"GATE OPEN: mic live ({GATE_COOLDOWN}s after last chunk)", flush=True)
                            try: await ws_client.send_json({"type": "status", "speaking": False, "state": "listening"})
                            except Exception: pass                             # the page left (his play 2026-11-27: two tracebacks at teardown)
                        asyncio.create_task(reopen())
                    elif et == "conversation.item.input_audio_transcription.completed":
                        # TRANSCRIPT-RACE: the realtime transcript is now just one racer —
                        # validation lives in kid_transcript (shared with the REST path).
                        # TRANSCRIPT-RACE (he-17 fix): BOTH racers key on utt["n"], the armed
                        # counter — a separate rt counter drifted from the rest one, so the fast
                        # rest result and the slow rt result got different dedup keys and the
                        # slow one still ran. completed refers to the most-recently-armed utt.
                        _n = utt.get("item", {}).get(e.get("item_id"), utt["n"]) if UTT_MAP else utt["n"]   # NOVA-GO5 UTT_MAP
                        if TX_CONF:
                            _c = tx_conf(e.get("logprobs"))
                            print("[CONF] rt utt", _n, ("mean %.2f min %.2f" % _c) if _c else "none", "|", (e.get("transcript") or "")[:40], flush=True)
                        if UTT_MAP and _n != utt["n"]: print("[RACE] rt transcript belongs to utt", _n, "(now", utt["n"], ")", flush=True)
                        await kid_transcript((e.get("transcript", "") or "").strip(), "rt", _n,
                                             item_id=e.get("item_id"), conf=tx_conf(e.get("logprobs")) if TX_CONF else None)
                    elif et == "conversation.item.input_audio_transcription.failed":
                        utt["handled"].add(utt["n"])   # dead utterance is not "pending" — unblocks the retry gate
                        if owe["cur"] is not None: owe_piece(utt["n"], False, "transcription failed"); asyncio.create_task(owe_try("utt %s failed" % utt["n"]))
                        print("[RACE] rt transcription failed for utt", utt["n"], flush=True)
                        if KID_EVENTS:
                            try: await ws_client.send_json({"type": "you_drop", "why": "transcription-failed", "text": ""})
                            except Exception: pass
                    elif et == "error":
                        await log("ERROR: " + str(e.get("error", {}).get("message", ""))[:120])

            try:
                await asyncio.gather(from_browser(), from_openai())
            finally:
                silwatch.cancel()
    except Exception as e:
        print("relay err", e, flush=True)
    finally:
        await engine_q.put(None)
        try: await worker
        except Exception: pass
        if delayed_worker is not None:          # NOVA_FACE=ditto: drain the delay line too
            await delayed_q.put(None)
            try: await delayed_worker
            except Exception: pass
        if FACE_DUAL and iface["on"]:           # INTRO A/B: the next page finds the pod as a dual pod starts (the Ditto body)
            try:
                async with http.get(ENGINE + "/face_mode?m=wide", timeout=aiohttp.ClientTimeout(total=3)) as _r:
                    print("[FACE-DUAL] intro-face page left: face_mode wide ->", _r.status, flush=True)
            except Exception as _e: print("[FACE-DUAL] intro-face restore err", _e, flush=True)
        await http.close()
        try: await ws_client.close()
        except Exception: pass
    return ws_client

async def index(request):
    return web.Response(text=PAGE, content_type="text/html",
                        headers={"Cache-Control": "no-store"})

async def token(request):
    return web.json_response({"url": LK_URL, "token": viewer_token(), "room": LK_ROOM})

async def health(request):
    return web.json_response({"ok": True, "voice": VOICE, "room": LK_ROOM})

# ── NOVA-MULTI (2026-12-03, docs/NOVA-MULTI-2026-12-03.md) · several children on ONE pod. Default OFF (NOVA_MULTI_N unset):
# no new route, port 8765, this file as it was. ON: this process is ONE child's brain (one OpenAI voice session, one LiveKit
# room LK_ROOM, one face server ENGINE_URL) and there are NOVA_MULTI_N of them, child k on port NOVA_MULTI_PORT0 + k - 1.
#   GET /session   this child's seat: {"s", "port", "busy" (a page's /rt socket is open), "face" (its face server answers)}
#   GET /sessions  every seat of the pod, asked of the sibling brains on 127.0.0.1: {"n", "me", "sessions": [{... "state":
#                  "free" | "busy" | "down"}]} - the page (shared/nova-session.js, `?s=1..N` or `?s=auto`) reads it. No
#                  accounts, no queue: a full pod or a seat that is down is SAID (the page's red banner), never guessed.
MULTI_N = int(os.environ.get("NOVA_MULTI_N", "0") or 0)
MULTI_S = int(os.environ.get("NOVA_SESSION", "1") or 1)
MULTI_PORT0 = int(os.environ.get("NOVA_MULTI_PORT0", "8765") or 8765)
PORT = int(os.environ.get("NOVA_PORT", "8765") or 8765)
RT_OPEN = {"n": 0, "served": 0}

async def relay_counted(request):
    RT_OPEN["n"] += 1; RT_OPEN["served"] += 1
    print("[MULTI] seat %d taken (open sockets %d)" % (MULTI_S, RT_OPEN["n"]), flush=True)
    try: return await relay(request)
    finally:
        RT_OPEN["n"] -= 1
        print("[MULTI] seat %d left (open sockets %d)" % (MULTI_S, RT_OPEN["n"]), flush=True)

async def _seat(http):
    face = False
    try:
        async with http.get(ENGINE + "/", timeout=aiohttp.ClientTimeout(total=1.5)) as r: face = r.status == 200
    except Exception: pass
    busy = RT_OPEN["n"] > 0
    return {"s": MULTI_S, "port": PORT, "busy": busy, "face": face, "room": LK_ROOM, "served": RT_OPEN["served"],
            "state": "down" if not face else "busy" if busy else "free"}

async def session_one(request):
    async with aiohttp.ClientSession() as http: return web.json_response(await _seat(http), headers={"Cache-Control": "no-store"})

async def sessions_all(request):
    async def other(http, k):
        port = MULTI_PORT0 + k - 1
        try:
            async with http.get("http://127.0.0.1:%d/session" % port, timeout=aiohttp.ClientTimeout(total=2.5)) as r:
                d = await r.json()
                if r.status == 200 and d.get("s") == k: return d
        except Exception: pass
        return {"s": k, "port": port, "busy": False, "face": False, "state": "down"}
    async with aiohttp.ClientSession() as http:
        out = await asyncio.gather(*[(_seat(http) if k == MULTI_S else other(http, k)) for k in range(1, MULTI_N + 1)])
    return web.json_response({"n": MULTI_N, "me": MULTI_S, "sessions": list(out)}, headers={"Cache-Control": "no-store"})

PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Nova</title>
<script src="https://cdn.jsdelivr.net/npm/livekit-client@2/dist/livekit-client.umd.min.js"></script>
<style>
 *{box-sizing:border-box;margin:0;padding:0}
 html,body{height:100%;background:#000;color:#e9eef6;font-family:-apple-system,Segoe UI,Roboto,sans-serif;overflow:hidden}
 #stage{position:fixed;inset:0;background:#000;display:flex;align-items:center;justify-content:center}
 #v{width:100%;height:100%;object-fit:cover;object-position:50% 8.6%;background:transparent}
 #badge{position:fixed;left:18px;bottom:18px;display:flex;gap:8px;align-items:center;padding:8px 15px;
   background:rgba(10,12,20,.72);backdrop-filter:blur(8px);border:1px solid rgba(255,255,255,.09);
   border-radius:999px;font-size:14px;font-weight:500;z-index:5;opacity:0;transition:opacity .4s}
 #badge.show{opacity:1}
 #bdot{width:9px;height:9px;border-radius:50%;background:#3fbf7f}
 .badge.listening #bdot{background:#3fbf7f}
 .badge.thinking #bdot{background:#e0b056;animation:pulse 1s infinite}
 .badge.talking #bdot{background:#5aa2ff;animation:pulse .6s infinite}
 @keyframes pulse{0%,100%{opacity:1}50%{opacity:.3}}
 #mlvl{position:fixed;left:18px;bottom:54px;width:120px;height:4px;border-radius:2px;background:rgba(255,255,255,.1);overflow:hidden;z-index:5;opacity:0;transition:opacity .4s}
 #mlvl.show{opacity:1}
 #mfill{height:100%;width:0;background:#3fbf7f;transition:width .05s}
 #ttog{position:fixed;right:16px;bottom:16px;width:44px;height:44px;border-radius:50%;border:1px solid rgba(255,255,255,.12);
   background:rgba(10,12,20,.72);color:#cfd8e6;font-size:18px;cursor:pointer;z-index:6;opacity:0;transition:opacity .4s}
 #ttog.show{opacity:.85}
 #textlane{position:fixed;right:16px;bottom:72px;width:min(360px,86vw);max-height:58vh;display:none;flex-direction:column;
   background:rgba(12,16,24,.93);backdrop-filter:blur(10px);border:1px solid rgba(255,255,255,.1);border-radius:14px;overflow:hidden;z-index:6}
 #textlane.open{display:flex}
 #chat{flex:1;overflow:auto;padding:12px;display:flex;flex-direction:column;gap:8px}
 .b{max-width:88%;padding:8px 11px;border-radius:12px;font-size:14px;line-height:1.4}
 .b.u{align-self:flex-end;background:#22314c} .b.n{align-self:flex-start;background:#1a2130}
 .row{display:flex;gap:6px;padding:10px;border-top:1px solid rgba(255,255,255,.08)}
 #txt{flex:1;background:#0f1520;border:1px solid rgba(255,255,255,.12);color:#e9eef6;border-radius:9px;padding:9px}
 #send{background:#5aa2ff;color:#fff;border:0;border-radius:9px;padding:9px 14px;cursor:pointer}
 #poster{position:fixed;inset:0;display:none;align-items:center;justify-content:center;background:rgba(0,0,0,.45);backdrop-filter:blur(2px);z-index:4}
 #poster.show{display:flex}
 #poster .pill{padding:10px 22px;border-radius:999px;background:rgba(10,12,20,.82);border:1px solid rgba(255,255,255,.1);font-size:15px;color:#cfd8e6}
 #gate{position:fixed;inset:0;display:flex;flex-direction:column;gap:20px;align-items:center;justify-content:center;
   background:radial-gradient(circle at 50% 38%,#151b2c,#05060a);z-index:10}
 #gate h2{font-size:24px;font-weight:600;letter-spacing:.5px}
 #gstart{font-size:18px;padding:16px 36px;border:0;border-radius:999px;color:#fff;cursor:pointer;
   background:linear-gradient(135deg,#5aa2ff,#8a6cff);box-shadow:0 8px 30px rgba(90,120,255,.4);animation:breathe 2.4s ease-in-out infinite}
 @keyframes breathe{0%,100%{transform:scale(1)}50%{transform:scale(1.04)}}
 #gate p{color:#7c8aa0;font-size:13px}
</style></head><body>
<div id="stage"><video id="v" autoplay playsinline></video></div>
<div id="poster"><div class="pill">one sec…</div></div>
<div id="badge" class="badge listening"><span id="bdot"></span><span id="btext">Listening</span></div>
<div id="mlvl"><div id="mfill"></div></div>
<button id="ttog" title="show text">💬</button>
<div id="textlane">
  <div id="chat"></div>
  <div class="row"><input id="txt" placeholder="type to Nova…"><button id="send">Send</button></div>
</div>
<div id="gate">
  <h2>Nova</h2>
  <button id="gstart">tap to talk to Nova</button>
  <p>she'll say hi — just allow the mic</p>
</div>
<script>
const LK=window.LivekitClient||window.LiveKitClient;
const v=document.getElementById('v'),chat=document.getElementById('chat');
const badgeEl=document.getElementById('badge'),btext=document.getElementById('btext');
const poster=document.getElementById('poster'),mlvl=document.getElementById('mlvl'),mfill=document.getElementById('mfill');
function badge(state){badgeEl.className='badge '+state;btext.textContent=state==='thinking'?'Thinking':state==='talking'?'Talking':'Listening';}
function showUI(){badgeEl.classList.add('show');mlvl.classList.add('show');document.getElementById('ttog').classList.add('show');}
function log(t){try{console.log('[nova]',t);}catch(e){}}
function bubble(cls,t){const d=document.createElement('div');d.className='b '+cls;d.textContent=t;chat.appendChild(d);while(chat.children.length>120)chat.removeChild(chat.firstChild);chat.scrollTop=chat.scrollHeight;return d;}
let nLine=null,nBuf='';
function nDelta(t){nBuf+=t;if(!nLine)nLine=bubble('n','');nLine.textContent=nBuf;chat.scrollTop=chat.scrollHeight;}
function nEnd(){nLine=null;nBuf='';}
let uLine=null,uBuf='';
function uDelta(t){uBuf+=t;if(!uLine)uLine=bubble('u','');uLine.textContent='🎤 '+uBuf;chat.scrollTop=chat.scrollHeight;}
function uEnd(txt){if((txt||uBuf)&&!uLine)uLine=bubble('u','');if(uLine)uLine.textContent='🎤 '+(txt||uBuf);uLine=null;uBuf='';}
/* ---- LiveKit subscribe + poster/reconnect ---- */
let room=null;
async function joinRoom(){
  const r=await (await fetch('/token')).json();
  room=new LK.Room({adaptiveStream:false,dynacast:false});
  room.on(LK.RoomEvent.TrackSubscribed,(track,pub,p)=>{
    if(p.identity!=='nova-avatar')return;
    if(track.kind==='video'){track.attach(v);poster.classList.remove('show');}
    /* AUDIO PLAYBACK (bobo.md §0, applied 2026-08-05). attach() creates the <audio>
       element but nothing ever called play(), and autoplay was set AFTER attach — so when
       Chrome blocked autoplay the element stayed paused forever, with no log line anywhere
       saying so. She moved, the engine reported 911 audio stream puts, the bridge published
       the track, and the room was silent. This iframe is CROSS-ORIGIN
       (*.proxy.runpod.net inside a localhost page), so Chrome requires a gesture landing in
       THIS frame — the child's tap on the parent page does not carry across origins, which
       is why tapping "her" never helped. play() is now called, its rejection is LOGGED, and
       every gesture that reaches this frame retries it. */
    if(track.kind==='audio'){
      const a=track.attach();
      a.autoplay=true; a.muted=false; a.playsInline=true;
      document.body.appendChild(a);
      let _audioOK=false;                       // set true only once playback actually starts
      const tryPlay=()=>a.play()
        .then(()=>{ _audioOK=true; console.log('[AUDIO] playing'); log('[AUDIO] playing');
                    var _b=document.getElementById('unmute-btn'); if(_b) _b.remove(); })
        .catch(e=>{ console.warn('[AUDIO] blocked:',e.name,e.message); log('[AUDIO] blocked: '+e.name); });
      tryPlay();
      ['pointerdown','touchstart','keydown'].forEach(ev=>
        document.addEventListener(ev,tryPlay,{once:false,passive:true}));

      /* IN-FRAME UNBLOCK BUTTON 2026-08-05.
         Chrome grants autoplay only to the frame that receives the gesture. A hint drawn
         on the PARENT page cannot do that reliably, so previous attempts left a silent,
         moving Nova with no way out. This button lives INSIDE this cross-origin frame, so
         clicking it is unambiguously a gesture HERE. It is created only if playback is
         actually blocked, and removes itself the moment audio starts. */
      setTimeout(function(){
        if(_audioOK) return;
        if(document.getElementById('unmute-btn')) return;
        var b=document.createElement('button'); b.id='unmute-btn';
        b.textContent='🔊  TAP TO HEAR NOVA';
        b.style.cssText='position:fixed;left:50%;top:50%;transform:translate(-50%,-50%);z-index:99999;'+
          'font:700 22px system-ui,sans-serif;color:#1a1013;background:#ffd24a;border:0;'+
          'padding:20px 34px;border-radius:999px;box-shadow:0 10px 40px rgba(0,0,0,.5);cursor:pointer';
        b.onclick=function(){ a.muted=false; a.volume=1.0; tryPlay();
          setTimeout(function(){ if(_audioOK && b.parentNode) b.remove(); }, 400); };
        document.body.appendChild(b);
        console.warn('[AUDIO] still blocked after 1.5s -> showing in-frame unmute button');
      }, 1500);
    }
  });
  room.on(LK.RoomEvent.Reconnecting,()=>poster.classList.add('show'));
  room.on(LK.RoomEvent.Reconnected,()=>{poster.classList.remove('show');_rcDelay=2000;});
  room.on(LK.RoomEvent.Disconnected,()=>{poster.classList.add('show');scheduleReconnect();});
  await room.connect(r.url,r.token);log('joined '+r.room);
}
let _rcDelay=2000;function scheduleReconnect(){setTimeout(reconnect,_rcDelay);_rcDelay=Math.min(30000,Math.round(_rcDelay*1.8));}async function reconnect(){try{const r=await (await fetch('/token')).json();await room.connect(r.url,r.token);_rcDelay=2000;}catch(e){scheduleReconnect();}}
/* ---- brain WS ---- */
let ws,wsConns=0,_wsDelay=1500;
function connectWS(){
  /* FIX 2026-08-05: forward THIS page's query string to /rt. It used to build the URL from
     location.origin alone, so ?intro=freeze arrived at the iframe and died there -- the brain
     never saw it and always used the generic greeting. A preflight that put ?intro=freeze in
     the socket URL by hand passed while a real browser load produced no freeze intro. */
  const _qs=new URLSearchParams(location.search);
  /* STICKY LANG 2026-09-07: moving Nova from the intro to a game reparents this iframe,
     which RELOADS it — and the reload's URL sometimes lost ?lang=he, so the whole game
     restarted in English. Persist lang the first time we see it and read it back on any
     later load, so the brain always gets the right language even if the URL forgot it. */
  try{
    let _lg=_qs.get('lang');
    if(_lg){ localStorage.setItem('nova-lang', _lg); }
    else { _lg=localStorage.getItem('nova-lang'); if(_lg) _qs.set('lang', _lg); }
  }catch(_){}
  if(wsConns++) _qs.set('rc','1');                                  // seamless reconnect: no re-greet
  const _q=_qs.toString();
  const url=location.origin.replace('http','ws')+'/rt'+(_q?'?'+_q:'');
  /* SOCKET-OPEN SIGNAL 2026-08-05: tell the parent page the exact moment the socket is
     OPEN. The parent used to send persona/pick at iframe-load, when this socket is still
     CONNECTING and the bridge below silently drops anything it forwards. There is no error
     and no ack, so the page believes it succeeded. Now the parent waits for this. */
  ws=new WebSocket(url);
  ws.onopen=()=>{ _wsDelay=1500;
    try{ parent.postMessage({type:'ws-open'},'*'); }catch(_){}
  };
  ws.onclose=()=>{_wsDelay=Math.min(30000,Math.round((_wsDelay||1500)*1.8));setTimeout(connectWS,_wsDelay);};
  ws.onmessage=(ev)=>{const m=JSON.parse(ev.data);
    if(m.type==='ack'){ try{ parent.postMessage({type:'nova-ack',of:m.of,game:m.game},'*'); }catch(_){} }
    else if(m.type==='log')log(m.msg);
    else if(m.type==='you_delta')uDelta(m.delta||'');
    else if(m.type==='you_text'){uEnd(m.text||'');try{parent.postMessage({type:'kid-said',text:m.text||''},'*');}catch(_){}}
    else if(m.type==='nova_text')nDelta(m.delta);
    else if(m.type==='nova_done'){nEnd();try{parent.postMessage({type:'nova-said',text:m.text||''},'*');}catch(_){}}
    else if(m.type==='status'){
      if(m.speaking===true){micGated=true;nEnd();}
      else if(m.speaking===false){micGated=false;}
      if(m.state)badge(m.state);
      if(m.hearing)badge('listening');
      /* SPEECH-START 2026-08-05: state 'talking' is emitted at the audio RELEASE point --
         the real moment her voice starts, not when text was generated. The page needs it to
         measure LEAD_SPEECH and to schedule cues early enough to LAND on time. */
      try{ parent.postMessage({type:'nova-status', state:m.state||'', speaking:m.speaking},'*'); }catch(_){}
    }
  };
}
document.getElementById('send').onclick=()=>{const t=document.getElementById('txt');const m=t.value.trim();if(m&&ws&&ws.readyState===1){t.value='';bubble('u',m);ws.send(JSON.stringify({type:'text',text:m}));}};
document.getElementById('txt').addEventListener('keydown',e=>{if(e.key==='Enter')document.getElementById('send').click();});
document.getElementById('ttog').onclick=()=>document.getElementById('textlane').classList.toggle('open');
window.addEventListener('message',(e)=>{try{const d=e.data;if(d&&d.type==='nova-say'&&d.text&&ws&&ws.readyState===1){ws.send(JSON.stringify({type:'nova-say',text:d.text}));}if(d&&d.type==='nova-cue'&&d.intent&&ws&&ws.readyState===1){ws.send(JSON.stringify({type:'nova-cue',intent:d.intent,ctx:d.ctx||''}));}if(d&&d.type==='set-avatar'&&d.id){fetch('/set_avatar?id='+encodeURIComponent(d.id)).catch(()=>{});}if(d&&(d.type==='nova-persona'||d.type==='set_persona')&&d.text&&ws&&ws.readyState===1){ws.send(JSON.stringify({type:'persona',text:d.text}));}if(d&&d.type==='nova-fact'&&d.move&&ws&&ws.readyState===1){ws.send(JSON.stringify({type:'nova-fact',move:d.move}));}if(d&&d.type==='nova-pick'&&d.game&&ws&&ws.readyState===1){ws.send(JSON.stringify({type:'nova-pick',game:d.game}));}if(d&&d.type==='hold'&&ws&&ws.readyState===1){ws.send(JSON.stringify({type:'hold',on:!!d.on}));}if(d&&d.type==='game-start'&&ws&&ws.readyState===1){ws.send(JSON.stringify({type:'game-start'}));}}catch(_){}}); /* pitch-plan + intro brain: parent tells live Nova a detected move (nova-fact) or the chosen game (nova-pick) */
/* ---- mic capture ---- */
let ctx,micOn=false,micGated=false;
async function startMic(){
  const stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
  ctx=new AudioContext();if(ctx.state==='suspended')await ctx.resume();
  const src=ctx.createMediaStreamSource(stream);
  const proc=ctx.createScriptProcessor(4096,1,1);
  const ratio=ctx.sampleRate/24000;
  proc.onaudioprocess=(e)=>{
    const ch=e.inputBuffer.getChannelData(0);
    let peak=0;for(let i=0;i<ch.length;i++){const a=Math.abs(ch[i]);if(a>peak)peak=a;}
    mfill.style.width=Math.min(100,peak*180).toFixed(0)+'%';
    if(micGated)return;
    const n=Math.floor(ch.length/ratio),b=new Int16Array(n);
    for(let i=0;i<n;i++){let s=ch[Math.floor(i*ratio)];if(s>1)s=1;if(s<-1)s=-1;b[i]=s*0x7fff;}
    const u=new Uint8Array(b.buffer);let x='';for(let i=0;i<u.length;i++)x+=String.fromCharCode(u[i]);
    if(ws&&ws.readyState===1)ws.send(JSON.stringify({type:'audio',data:btoa(x)}));
  };
  src.connect(proc);proc.connect(ctx.destination);micOn=true;
}
/* ---- start (greet-first) ---- */
document.getElementById('gstart').onclick=async()=>{
  try{fetch('/set_avatar?id=nova_idle').catch(()=>{});}catch(_){}/* item1: always start calm nova_idle (freeze game may have left a gesture) */
  document.getElementById('gate').style.display='none';
  showUI();badge('listening');poster.classList.add('show');
  try{await joinRoom();}catch(e){log('room err '+e.message);}
  connectWS();
  try{await startMic();}catch(e){log('MIC BLOCKED '+e.message);}
};
/* DEADLOCK FIX 2026-08-06: inside the game this page sits in an INVISIBLE iframe under a
   "tap to wake Nova" card — the kid taps the card's middle, the tap falls through into
   this page, and it must count wherever it lands. Only the small centered button used to
   be clickable; a tap 20px off it did nothing, silently. Whole gate = start. */
document.getElementById('gate').addEventListener('click',(e)=>{
  const b=document.getElementById('gstart');
  if(e.target!==b) b.click();
});
</script>
<!-- SARAY FRAME-MODE PATCH v3 (2026-07-27) — v2 overscan-contain (hardened #v + !important,
     the approved specificity fix) KEPT VERBATIM + AMBIENT ROOM FILL merged in: a blurred
     cover-copy of her own stream sits BEHIND her so the room stretches over any gap.
     The live-cue smart-brain is untouched (it lives outside this block). -->
<style id="frame-mode-css">
  html, body { height:100%; margin:0; background:#14102b; overflow:hidden; }
  /* CALCULATED CROP (2026-07-28) — cover-crop makes letterboxing STRUCTURALLY IMPOSSIBLE:
     #v fills its box and shows source rows ~2%->55% = hip-up, no feet, mouth-seam safe.
     Replaces the old contain+overscan+ambient approach (which left black bars in a wide box).
     /* LAW-FACE-30: the face must never exceed 30% of displayed height */
  #v, #v.nova-frame, video.nova-frame, #v.mode-closeup, #v.mode-full,
  video.nova-frame.mode-closeup, video.nova-frame.mode-full {
    position:fixed!important; inset:0!important; left:0!important; top:0!important;
    width:100%!important; height:100%!important;
    object-fit:cover!important; object-position:50% 8.6%!important; background:transparent!important;
  }
  /* ambient kept behind purely as insurance; cover leaves no gap so it never shows */
  /* LAW-FRAME-TALK waist-up 8.6% (rows100-866, face22.6%) | LAW-FRAME-FULL freeze whole-body */
  #v.mode-full, video.nova-frame.mode-full { object-fit:contain!important; object-position:50% 50%!important; }
  #nova-ambient { position:fixed!important; inset:0!important; width:100%!important; height:100%!important;
    object-fit:cover!important; object-position:50% 8.6%!important; z-index:0!important; pointer-events:none; }
</style>
<script id="frame-mode-js">
(function(){
  var MODE = /[?&]intro=freeze/.test(location.search) ? 'full' : 'closeup';   // freeze = whole body by default
  function ensureAmbient(v){
    var a = document.getElementById('nova-ambient');
    if (!a) { a = document.createElement('video');
      a.id='nova-ambient'; a.muted=true; a.playsInline=true; a.autoplay=true;
      document.body.insertBefore(a, document.body.firstChild); }   // first child → paints behind everything
    try {
      if (v.srcObject && a.srcObject !== v.srcObject) { a.srcObject = v.srcObject; a.play().catch(function(){}); }
      else if (!v.srcObject && v.currentSrc && a.src !== v.currentSrc) { a.src = v.currentSrc; a.play().catch(function(){}); }
    } catch(_){}
  }
  function apply(){
    var v = document.querySelector('video:not(#nova-ambient)');  // the avatar stream element (never the ambient copy)
    if (!v) return setTimeout(apply, 500);    // stream not attached yet — retry
    v.classList.add('nova-frame');
    v.classList.remove('mode-closeup','mode-full');
    v.classList.add('mode-' + MODE);
    ensureAmbient(v);
  }
  window.addEventListener('message', function(e){
    try {
      var d = e.data;
      if (d && d.type === 'frame' && (d.mode === 'closeup' || d.mode === 'full')) {
        MODE = d.mode; apply();
        console.log('[frame-mode] →', MODE);
      }
    } catch(_){}
  });
  new MutationObserver(function(){ apply(); }).observe(document.body, {childList:true, subtree:true});
  apply();
})();
</script>

</body></html>"""

async def set_avatar_proxy(request):
    aid = (request.rel_url.query.get('id') or '').strip()
    hdr = {'Access-Control-Allow-Origin': '*'}
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(ENGINE + '/set_avatar', params={'id': aid},
                              timeout=aiohttp.ClientTimeout(total=8)) as r:
                body = await r.text()
                return web.Response(status=r.status, text=body,
                                    content_type='application/json', headers=hdr)
    except Exception as e:
        return web.json_response({'ok': False, 'err': str(e)}, status=502, headers=hdr)


async def freeze_page(request):
    # ONE-ORIGIN (2026-08-06): serve the freeze GAME from this origin so the game talks
    # to /token /rt /set_avatar first-party — no iframe, no permission delegation, no
    # postMessage bridge. Deploy step copies the file from the repo (pod/pages/).
    try:
        with open("/workspace/pages/animal-freeze.html", encoding="utf-8") as f:
            html = f.read()
    except FileNotFoundError:
        return web.Response(status=503, text="freeze page not deployed yet")
    return web.Response(text=html, content_type="text/html",
                        headers={"Cache-Control": "no-store"})

async def upgroove_page(request):
    # UP GROOVE game, first-party from the pod (mirrors freeze_page).
    try:
        with open("/workspace/pages/up-groove.html", encoding="utf-8") as f:
            html = f.read()
    except FileNotFoundError:
        return web.Response(status=503, text="upgroove page not deployed yet")
    return web.Response(text=html, content_type="text/html",
                        headers={"Cache-Control": "no-store"})

async def wave_page(request):
    try:
        with open("/workspace/pages/wave.html", encoding="utf-8") as f: html = f.read()
    except FileNotFoundError:
        return web.Response(status=503, text="wave page not deployed")
    return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-store"})

async def pulse_post(request):
    # PULSE (2026-08-28, ported from the volume copy 2026-08-30): the durable
    # end-of-game row. Appends a JSON line to the volume — verifiable with
    # `tail /workspace/pulse.log` (grader G4 reads it).
    try:
        data = await request.json()
    except Exception:
        return web.Response(status=400, text="bad json")
    row = {"ts": time.strftime("%Y-%m-%d %H:%M:%S")}
    if isinstance(data, dict):
        row.update({k: v for k, v in data.items() if k != "ts"})
    try:
        with open("/workspace/pulse.log", "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception as e:
        return web.Response(status=500, text=str(e))
    print("[PULSE]", row, flush=True)
    return web.json_response({"ok": True, "row": row})

async def beta_freeze_page(request):
    # BETA-TRACK STEP 2: the pod serves beta pages at /beta/... — same stack, separate
    # page. Deploy step copies beta/freeze.html from the repo to /workspace/pages/beta/.
    try:
        with open("/workspace/pages/beta/freeze.html", encoding="utf-8") as f:
            html = f.read()
    except FileNotFoundError:
        return web.Response(status=503, text="beta freeze page not deployed")
    return web.Response(text=html, content_type="text/html",
                        headers={"Cache-Control": "no-store"})

async def beta_wave_page(request):
    # b0.13 WAVE-FULL: the beta Wave game, first-party from the pod (mirrors beta_freeze_page).
    try:
        with open("/workspace/pages/beta/wave.html", encoding="utf-8") as f:
            html = f.read()
    except FileNotFoundError:
        return web.Response(status=503, text="beta wave page not deployed")
    return web.Response(text=html, content_type="text/html",
                        headers={"Cache-Control": "no-store"})

async def beta_upperbody_page(request):
    # b0.19 GAMES-3: beta Upper Body re-based on the shared engines (mirrors beta_wave_page).
    try:
        with open("/workspace/pages/beta/upperbody.html", encoding="utf-8") as f:
            html = f.read()
    except FileNotFoundError:
        return web.Response(status=503, text="beta upperbody page not deployed")
    return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-store"})

async def beta_novasays_page(request):
    # b0.21 NOVA-SAYS: beta Nova Says on the shared engines (mirrors beta_wave_page).
    try:
        with open("/workspace/pages/beta/novasays.html", encoding="utf-8") as f:
            html = f.read()
    except FileNotFoundError:
        return web.Response(status=503, text="beta novasays page not deployed")
    return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-store"})

async def beta_freeze4_page(request):
    # b0.27 FREEZE4: Freeze with Nova's live SoulX face in a side panel (mirrors beta_novasays_page).
    try:
        with open("/workspace/pages/beta/freeze4.html", encoding="utf-8") as f:
            html = f.read()
    except FileNotFoundError:
        return web.Response(status=503, text="beta freeze4 page not deployed")
    return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-store"})

async def beta_dance_page(request):
    # 2026-12-05 DANCE ALONG (docs/NOVA-DANCE-ALONG-2026-12-05.md): freeze4's live Nova around the founder's dance video.
    try:
        with open("/workspace/pages/beta/dance.html", encoding="utf-8") as f:
            html = f.read()
    except FileNotFoundError:
        return web.Response(status=503, text="beta dance page not deployed")
    return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-store"})

async def beta_energy_page(request):
    # 2026-12-06 ENERGY DANCE 2 (docs/NOVA-ENERGY-DANCE-2-2026-12-06.md): the rebuild - baked intro/outros/reactions, body
    # check, move cards; all in the browser (no live voice). The first build (beta/energy.html) stays in the repo, not served.
    try:
        with open("/workspace/pages/beta/energy2.html", encoding="utf-8") as f:
            html = f.read()
    except FileNotFoundError:
        return web.Response(status=503, text="beta energy2 page not deployed")
    return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-store"})

async def beta_energy_own_page(request):
    # 2026-12-06 ENERGY DANCE OWN (docs/NOVA-ENERGY-OWN-2026-12-06.md): Refael's own version - baked close-up intro with real
    # lips, a live "Are you ready?" turn, her live face in the dance, a live ending. Needs NOVA_LEAD (lead step READY).
    try:
        with open("/workspace/pages/beta/energy-own.html", encoding="utf-8") as f:
            html = f.read()
    except FileNotFoundError:
        return web.Response(status=503, text="beta energy-own page not deployed")
    return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-store"})

async def beta_energy4_page(request):
    # 2026-12-07 NOVA ENERGY DANCE v4 (beta/energy4.html, plan /home/claude/work/NOVA-ENERGY-DANCE-v4-PLAN.md): one split screen,
    # the Freeze v4 LEAD intro with a level-drop challenge (?intro=page-energy4, LEAD_CORE_E4), Ditto lips on her wide body in the
    # talking phases, the Energy Dance 2 game with her voice in the air. Needs NOVA_LEAD.
    try:
        with open("/workspace/pages/beta/energy4.html", encoding="utf-8") as f:
            html = f.read()
    except FileNotFoundError:
        return web.Response(status=503, text="beta energy4 page not deployed")
    return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-store"})

async def beta_energy7_page(request):
    # 2026-12-13 NOVA ENERGY DANCE v7 (beta/energy7.html): the Freeze v4 intro and live experience (?intro=page-energy7), the gold bar
    # instead of the shoulder light, then the Energy Dance. Needs NOVA_LEAD. docs/NOVA-ENERGY-DANCE-v7-2026-12-13.md
    try:
        with open("/workspace/pages/beta/energy7.html", encoding="utf-8") as f:
            return web.Response(text=f.read(), content_type="text/html", headers={"Cache-Control": "no-store"})
    except FileNotFoundError:
        return web.Response(status=503, text="beta energy7 page not deployed")
async def beta_energy6_page(request):
    # 2026-12-12 NOVA ENERGY DANCE v6 "on Ditto" (beta/energy6.html, plan /home/claude/work/nova-ditto-plan.html): one purple studio,
    # Ditto lips on her chest-up studio body for every talk, SoulX face moments in the dance, ?intro=page-energy6. Needs NOVA_LEAD.
    try:
        with open("/workspace/pages/beta/energy6.html", encoding="utf-8") as f:
            return web.Response(text=f.read(), content_type="text/html", headers={"Cache-Control": "no-store"})
    except FileNotFoundError:
        return web.Response(status=503, text="beta energy6 page not deployed")
async def beta_energy5_page(request):
    # 2026-12-07 NOVA ENERGY DANCE v5 (beta/energy5.html, docs/NOVA-ENERGY-DANCE-v5-2026-12-07.md): v4 + her silent FlashTalk gesture
    # clips (media/energy5/) with her live voice in the air, ?intro=page-energy5 (LEAD_CORE_E4 + LEAD_V5_RULES). Needs NOVA_LEAD.
    try:
        with open("/workspace/pages/beta/energy5.html", encoding="utf-8") as f:
            html = f.read()
    except FileNotFoundError:
        return web.Response(status=503, text="beta energy5 page not deployed")
    return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-store"})

async def beta_play_css(request):
    try:
        with open("/workspace/pages/beta/play.css", encoding="utf-8") as f:
            return web.Response(text=f.read(), content_type="text/css", headers={"Cache-Control": "no-store"})
    except FileNotFoundError:
        return web.Response(status=503, text="beta play.css not deployed")

async def avatar_check(request):
    # b0.21-novasays preflight: which of these bakes actually exist on the volume?
    # (Deterministic — replaces gallery-preview filename guessing. No silent fallbacks:
    # the page red-banners + refuses to start on any missing id.)
    ids = [i for i in (request.query.get("ids") or "").split(",") if i]
    root = "/workspace/data/avatars"
    missing = [i for i in ids if not os.path.isdir(os.path.join(root, i))]
    return web.json_response({"ok": not missing, "missing": missing})

async def beta_novasays_lib(request):
    # The page imports /beta/novasays.js AND /beta/novasays-music.js (the SneakyBed). Only the
    # first had a route, so V2 loaded its game library, 404'd on the music, and died before the
    # first bar — found 2026-09-23 with the console attached. One handler now serves both by
    # name, so adding a beta module never needs a matching route again.
    name = request.match_info.get("name", "novasays.js")
    try:
        with open("/workspace/pages/beta/" + name, encoding="utf-8") as f:
            js = f.read()
    except FileNotFoundError:
        return web.Response(status=503, text="beta " + name + " not deployed")
    return web.Response(text=js, content_type="application/javascript", headers={"Cache-Control": "no-store"})

async def upperbody_page(request):
    # UPPER BODY ISOLATION game (2026-08-27), first-party from the pod (mirrors freeze_page).
    try:
        with open("/workspace/pages/upperbody.html", encoding="utf-8") as f: html = f.read()
    except FileNotFoundError:
        return web.Response(status=503, text="upperbody page not deployed")
    return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-store"})

# PAGE ASSETS (2026-08-30, MACHINE-CERTIFY found the hole): the freeze page loads
# nova-session-rec.js / nova-ending.js / pod-registry.js and freezegame/* RELATIVE to
# the pod origin, but rt_lk never served them — so the SONG and the whole session
# recorder 404'd on every pod ("game with no melody"). Whitelisted files only.
_PAGE_ASSETS = ("nova-session-rec.js", "nova-ending.js", "pod-registry.js", "nova-joined-small.mp4")   # NOVA-FINAL: Up Groove's body/music clip (page-side bodies)
async def page_asset(request):
    name = request.match_info["name"]
    if name not in _PAGE_ASSETS:
        return web.Response(status=404, text="no such asset")
    p = os.path.join("/workspace/pages", name)
    if not os.path.isfile(p):
        return web.Response(status=404, text="asset not deployed")
    return web.FileResponse(p)

@web.middleware
async def cors_mw(request, handler):
    if request.method == "OPTIONS":
        resp = web.Response(status=204)
    else:
        resp = await handler(request)
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "*"
    return resp

# ── NOVA-GO4 · NOVA_REC=1 (default off): the player's own recording of the whole game (page flag `rec`) arrives here in
# 2-second pieces, POST /rec/<session>/<n>, and is appended to <NOVA_REC_DIR>/play/<session>.<webm|mp4>. POST
# /rec/<session>/end - or 20 s with no new piece - turns it into <NOVA_REC_DIR>/play-<session>.mp4 (h264 + aac, plays
# everywhere), which the pod's results server shows on :8099. Pieces must come in order (the page sends them one by one).
REC_ON = os.environ.get("NOVA_REC", "0") == "1"
REC_DIR = os.environ.get("NOVA_REC_DIR", "/root/out")
_rec = {}
def _rec_sid(request):
    import re as _r
    sid = request.match_info["sid"]; ext = "mp4" if request.query.get("ext") == "mp4" else "webm"
    return (sid, ext) if _r.fullmatch(r"[A-Za-z0-9\-]{6,40}", sid) else (None, ext)
async def _rec_finalize(sid):
    st = _rec.get(sid)
    if not st or st.get("done"): return
    st["done"] = True
    src, out = st["path"], os.path.join(REC_DIR, "play-" + sid + ".mp4")
    cmds = []
    # Chrome's mp4 recording = h264 picture (kept as is) + Opus sound, which phones and editors do not play in an mp4 -> aac
    if src.endswith(".mp4"): cmds.append(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out])
    cmds.append(["nice", "-n", "15", "ffmpeg", "-loglevel", "error", "-y", "-i", src, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                 "-pix_fmt", "yuv420p", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-r", "30", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out])
    for c in cmds:
        try:
            p = await asyncio.create_subprocess_exec(*c, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
            _, err = await p.communicate()
            if p.returncode == 0 and os.path.getsize(out) > 10000:
                print("[REC] ready:", out, os.path.getsize(out), "bytes from", st["n"], "pieces", flush=True); return
            print("[REC] ffmpeg failed:", (err or b"")[-200:].decode("utf-8", "replace"), flush=True)
        except Exception as _e:
            print("[REC] finalize err", str(_e)[:120], flush=True)
async def _rec_watch(sid):
    while sid in _rec and not _rec[sid].get("done"):
        await asyncio.sleep(5)
        if time.time() - _rec[sid]["last"] > 20: await _rec_finalize(sid)
async def rec_piece(request):
    if not REC_ON: return web.Response(status=404)
    sid, ext = _rec_sid(request)
    if not sid: return web.Response(status=400, text="bad session")
    part = request.match_info["n"]
    if part == "end":
        asyncio.create_task(_rec_finalize(sid)); return web.json_response({"ok": True, "file": "play-" + sid + ".mp4"})
    if not part.isdigit(): return web.Response(status=400)
    n = int(part); st = _rec.get(sid)
    if st is None:
        os.makedirs(os.path.join(REC_DIR, "play"), exist_ok=True)
        st = _rec[sid] = {"path": os.path.join(REC_DIR, "play", sid + "." + ext), "n": 0, "last": time.time(), "bytes": 0}
        asyncio.create_task(_rec_watch(sid)); print("[REC] session", sid, ext, flush=True)
    if st.get("done"): return web.Response(status=409, text="closed")
    if n != st["n"]: return web.json_response({"ok": n < st["n"], "want": st["n"]}, status=200 if n < st["n"] else 409)
    with open(st["path"], "ab") as f:
        async for chunk in request.content.iter_chunked(1 << 16):
            f.write(chunk); st["bytes"] += len(chunk)
    st["n"] += 1; st["last"] = time.time()
    if st["n"] % 15 == 1: print("[REC]", sid, "pieces", st["n"], "bytes", st["bytes"], flush=True)
    return web.json_response({"ok": True, "n": st["n"]})

# ── SESSION LOGS (2026-12-06, Refael's Energy Dance play left NO log): every game page (shared/session-log.js) sends its own
# log lines here in batches during the play and once more at the end (sendBeacon). Appended to
#   <NOVA_SESSIONS_DIR>/<YYYY-MM-DD>/<game>-<sid>.jsonl   (one JSON per line: the meta line first, then every event)
# and <game>-<sid>.summary.json is rewritten on each batch (screens reached, times, audio, fps, score, errors) so a play reads
# in one look. NOVA_SESSIONS_DIR = Nova's network volume on a fast-boot pod (survives the pod; set by nova_final_pod.sh);
# the pod's :8099 results server shows the same folder as /sessions/ (a link). tools/pod/nova_sessions.py <pod> pulls them.
SLOG_DIR = os.environ.get("NOVA_SESSIONS_DIR", "/workspace/sessions")
_slog = {}
def _slog_summary(path, st):
    import json as _j, statistics as _s
    ev, meta = [], {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try: o = _j.loads(line)
                except Exception: continue
                if o.get("_meta"): meta = o["_meta"]
                else: ev.append(o)
    except FileNotFoundError: return
    def det(e):
        d = e.get("detail", "")
        try: return _j.loads(d) if isinstance(d, str) and d[:1] in "{[" else d
        except Exception: return d
    screens, seen = [], None
    for e in ev:
        if e.get("kind") == "screen" and e.get("detail") not in (seen, None, "null", ""): seen = e.get("detail"); screens.append([e.get("t"), seen])
    kinds = {}
    for e in ev: kinds[e.get("kind")] = kinds.get(e.get("kind"), 0) + 1
    fps = [d.get("fps") for d in (det(e) for e in ev if e.get("kind") in ("state", "check", "fps")) if isinstance(d, dict) and isinstance(d.get("fps"), (int, float))]
    audio = [det(e) for e in ev if e.get("kind") in ("audio", "audio-fail", "audio-ok")]
    errs = [f'{e.get("t")} {e.get("kind")}: {str(e.get("detail"))[:160]}' for e in ev if e.get("kind") in ("FATAL", "error", "audio-fail", "refuse", "banner")]
    score = next((det(e) for e in reversed(ev) if e.get("kind") in ("result", "dance-end", "score", "ending")), None)
    said = [str(e.get("detail"))[:60] for e in ev if e.get("kind") == "say"]
    out = {"sid": st["sid"], "game": st["game"], "file": os.path.basename(path), "started": meta.get("started"), "screen": meta.get("screen"),
           "browser": meta.get("ua"), "lines": len(ev), "first_t": ev[0].get("t") if ev else None, "last_t": ev[-1].get("t") if ev else None,
           "ended": st.get("final", False), "how_it_ended": next((f'{e.get("kind")} {e.get("detail")}' for e in reversed(ev) if e.get("kind") in ("session-end", "pagehide")), "still open"), "screens": screens, "kinds": kinds,
           "fps": {"n": len(fps), "median": round(_s.median(fps), 1), "min": min(fps)} if fps else None,
           "audio_ok": (not any(isinstance(a, dict) and a.get("ok") is False for a in audio)) if audio else None, "audio": audio[-4:],
           "voice_lines": len(said), "voice_first": said[:3], "score": score, "errors": errs[:30], "batches": st.get("n", 0),
           "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    with open(path[:-6] + ".summary.json", "w", encoding="utf-8") as f: _j.dump(out, f, indent=1)
async def slog_post(request):
    import re as _r, json as _j
    sid = request.match_info["sid"]; game = _r.sub(r"[^a-z0-9_-]", "", (request.query.get("game") or "game").lower())[:24] or "game"
    if not _r.fullmatch(r"[A-Za-z0-9\-]{6,48}", sid): return web.Response(status=400, text="bad session")
    raw = await request.read()
    if len(raw) > 2_000_000: return web.Response(status=413)
    try: b = _j.loads(raw.decode("utf-8", "replace"))
    except Exception: return web.Response(status=400, text="bad json")
    st = _slog.get(sid)
    if st is None:
        day = time.strftime("%Y-%m-%d", time.gmtime()); d = os.path.join(SLOG_DIR, day); os.makedirs(d, exist_ok=True)
        st = _slog[sid] = {"sid": sid, "game": game, "path": os.path.join(d, f"{game}-{sid}.jsonl"), "n": 0}
        print("[SLOG] new session", sid, game, "->", st["path"], flush=True)
    with open(st["path"], "a", encoding="utf-8") as f:
        if b.get("meta"): f.write(_j.dumps({"_meta": b["meta"], "_seq": b.get("seq")}) + "\n")
        for e in b.get("events") or []: f.write(_j.dumps(e) + "\n")
    st["n"] += 1; st["final"] = st.get("final") or bool(b.get("final"))
    try: _slog_summary(st["path"], st)
    except Exception as _e: print("[SLOG] summary err", str(_e)[:120], flush=True)
    if b.get("final"): print("[SLOG] session ended", sid, flush=True)
    return web.json_response({"ok": True, "n": st["n"]})

app = web.Application(middlewares=[cors_mw])
app.router.add_post("/rec/{sid}/{n}", rec_piece)
app.router.add_post("/slog/{sid}", slog_post)
app.router.add_get("/", index)
app.router.add_get("/freeze", freeze_page)
app.router.add_get("/wave", wave_page)
app.router.add_get("/upgroove", upgroove_page)
app.router.add_get("/upperbody", upperbody_page)
app.router.add_get("/beta/freeze", beta_freeze_page)
app.router.add_get("/beta/wave", beta_wave_page)
app.router.add_get("/beta/upperbody", beta_upperbody_page)
app.router.add_get("/beta/novasays", beta_novasays_page)
app.router.add_get("/beta/freeze4", beta_freeze4_page)
app.router.add_get("/beta/dance", beta_dance_page)
app.router.add_get("/beta/energy", beta_energy_page)
app.router.add_get("/beta/energy-own", beta_energy_own_page)
app.router.add_get("/beta/energy4", beta_energy4_page)
app.router.add_get("/beta/energy5", beta_energy5_page)
app.router.add_get("/beta/energy6", beta_energy6_page)
app.router.add_get("/beta/energy7", beta_energy7_page)
app.router.add_get("/beta/play.css", beta_play_css)
app.router.add_get(r"/beta/{name:[A-Za-z0-9_.-]+\.js}", beta_novasays_lib)
app.router.add_get("/avatar_check", avatar_check)
app.router.add_post("/pulse", pulse_post)
app.router.add_get("/token", token)
app.router.add_get("/health", health)
if MULTI_N > 0:                                   # NOVA-MULTI: the seat is "busy" while a page's socket is open
    app.router.add_get("/rt", relay_counted); app.router.add_get("/session", session_one); app.router.add_get("/sessions", sessions_all)
else:
    app.router.add_get("/rt", relay)
app.router.add_get("/set_avatar", set_avatar_proxy)
app.router.add_get("/{name:nova-session-rec\\.js|nova-ending\\.js|pod-registry\\.js|nova-joined-small\\.mp4}", page_asset)
# game assets (song + pose clips) live on the volume next to the pages
try:
    os.makedirs("/workspace/pages/freezegame", exist_ok=True)
    app.router.add_static("/freezegame", "/workspace/pages/freezegame", show_index=False)
except Exception as _e:
    print(f"[FREEZEGAME] static route not mounted: {_e}", flush=True)
# her voice stings + bake gallery (parity with the volume copy this file replaced)
try:
    os.makedirs("/workspace/audio", exist_ok=True)
    app.router.add_static("/audio", "/workspace/audio", show_index=False)
except Exception as _e:
    print(f"[AUDIO] static route not mounted: {_e}", flush=True)
try:
    os.makedirs("/workspace/gallery", exist_ok=True)
    app.router.add_static("/gallery", "/workspace/gallery", show_index=True)
except Exception as _e:
    print(f"[GALLERY] static route not mounted: {_e}", flush=True)
# DETECTION (b0.10): pose engine modules + the self-hosted MediaPipe model. Deploy step
# copies repo shared/ and models/ next to the pages.
try:
    os.makedirs("/workspace/pages/shared", exist_ok=True)
    app.router.add_static("/shared", "/workspace/pages/shared", show_index=False)
except Exception as _e:
    print(f"[SHARED] static route not mounted: {_e}", flush=True)
try:
    os.makedirs("/workspace/pages/models", exist_ok=True)
    app.router.add_static("/models", "/workspace/pages/models", show_index=False)
except Exception as _e:
    print(f"[MODELS] static route not mounted: {_e}", flush=True)
# b0.13 WAVE: the game-clock videos (handywave.mp4 etc.) live on the volume under /media.
try:
    os.makedirs("/workspace/media", exist_ok=True)
    app.router.add_static("/media", "/workspace/media", show_index=False)
except Exception as _e:
    print(f"[MEDIA] static route not mounted: {_e}", flush=True)

# b0.27 FREEZE4: the page imports ./lib/*.js and ./freeze2/* (the freeze judge). Deploy copies them next to the page.
for _pfx, _dir in (("/beta/lib", "/workspace/pages/beta/lib"), ("/beta/freeze2", "/workspace/pages/beta/freeze2")):
    try:
        os.makedirs(_dir, exist_ok=True)
        app.router.add_static(_pfx, _dir, show_index=False)
    except Exception as _e:
        print(f"[FREEZE4] static {_pfx} not mounted: {_e}", flush=True)
# recorded test children (?replay=) — mounted ONLY when NOVA_TEST_CLIPS=1 (proof runs), never on a tester pod
if os.environ.get("NOVA_TEST_CLIPS", "0") == "1":
    try:
        os.makedirs("/workspace/pages/test/clips", exist_ok=True)
        app.router.add_static("/test/clips", "/workspace/pages/test/clips", show_index=False)
    except Exception as _e:
        print(f"[FREEZE4] /test/clips not mounted: {_e}", flush=True)

if __name__ == "__main__":
    web.run_app(app, host="0.0.0.0", port=PORT, print=None)
