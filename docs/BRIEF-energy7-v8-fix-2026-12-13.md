# BRIEF: Energy Dance v8 — fix the 8 errors of v7 (2026-12-13, approved direction: closeup-talk)

For the Nova agent (dance-project repo, branch of energy7/freeze4, pod/rt_lk.py). Execute in this order.
Founder's verdict on v7: hands pop at edges, lips don't match voice, intro talk flat, slow, canned sounds, face server died, café leak.
Hard rules: one flag per change (default off where it touches the live path), offline proof first, then ONE pod run, cap $1 total.
Do not invent new scope. Where this brief says QUESTION, stop and ask Refael.

## 0. FIRST: append these laws to the repo CLAUDE.md (they prevent the whole v7 round from repeating)

```
9. LIPS/BODY LAW: Ditto (or any pasted-lips engine) only on a near-still body (frame-diff motion < 1.2 in the
   face region). A moving/swaying body NEVER gets pasted lips — when she talks on a moving body, switch the SHOT
   to the SoulX closeup tile instead (talk = closeup, move = wide with mouth closed). Tested 2026-12-06: moving
   body + Ditto = BLOCK. Do not retry it.
10. BAKE FRAMING LAW: never scale, zoom or pan a body bake in the page beyond 1.05, and never mirror-extend
   (roomExt) over any pixel her body can reach. Framing changes are baked into the video (Bake Factory) with
   >= 8% safe margin on every edge. Every new body clip passes scripts/edge_check.py before it is wired.
11. CLOCK LAW (reply): every reported reply time is measured from the child's REAL last word (page 'last-word'
   clock), never from the VAD's end-of-turn. A number without its clock named is not a result.
12. POD FACE LAW: the SoulX face server runs under the watchdog (auto-restart + per-scenario preflight). A dead
   face server = restart and RERUN that scenario. "Skipped because the face died" is a FAILED run, not a result.
13. CANNED-SOUND LAW: any pre-made reaction clip needs >= 8 variants, rotated, never twice in a row, playbackRate
   jittered ±3%. Two identical plays in one session = bug.
```

## 1. Edge phantom (hands/body popping at pane edges) — error 1
Cause: the sway body is enlarged in the page and the edge extension mirrors her own body back in.
Fix (page side only, no new bake yet):
- Set every scale on `#novaWide` to <= 1.05. If the 1.3 enlargement lives in JS (the fit code near the
  `const v = $('nova'), w = $('novaWide')` block), remove it: object-fit:contain at 1.0.
- `roomExt` may only sample rows ABOVE her body box: clamp its source rect to `y < bodyTop - 8px`
  (bodyTop from the match-cut numbers already in the page comment). It must never mirror columns that contain her.
- Add `scripts/edge_check.py` and run it on idle_sway.mp4 + the pane crop numbers:
```python
# edge_check.py IN.mp4 scale  ->  FAIL if any body pixel enters the outer 2% band of the shown crop
import cv2, sys, numpy as np
cap = cv2.VideoCapture(sys.argv[1]); s = float(sys.argv[2]); bad = 0; n = 0
ok, bg = cap.read()                      # frame 0 = room reference
while True:
    ok, f = cap.read()
    if not ok: break
    n += 1
    d = cv2.cvtColor(cv2.absdiff(f, bg), cv2.COLOR_BGR2GRAY) > 28   # her = what moved vs frame 0
    h, w = d.shape; cw, ch = int(w/s), int(h/s)                     # the crop the page shows at scale s
    x0, y0 = (w-cw)//2, (h-ch)//2; band = int(cw*0.02)
    crop = d[y0:y0+ch, x0:x0+cw]
    if crop[:, :band].sum() + crop[:, -band:].sum() > 50: bad += 1
print("frames", n, "edge-hits", bad, "FAIL" if bad > n*0.02 else "PASS")
```
- Acceptance: PASS at the scale the page really uses, and 60 s of watching the intro shows no pop. $0.
- Only if PASS is impossible at scale 1.0: order a re-framed bake from the Bake Factory (margins >= 8%), gate it
  with edge_check + the lips gate. QUESTION to Refael before spending on a new bake.

## 2. Lips don't match the voice — error 2 (the main shot change)
Chosen method (A): talk = closeup, move = wide. Do NOT tune Ditto on the sway body.
- New flag `NOVA_E7_CLOSEUP_TALK=1` (energy7 + freeze4 intro only).
- On her turn start (the page event that fires when her first audio chunk arrives): switch `#novaPane` to the
  SoulX closeup tile (the existing shared/face-closeup.js module) with a 300 ms crossfade; the wide sway video
  keeps playing underneath, muted, mouth closed.
- On her turn end + 1.2 s of her silence: crossfade back to wide.
- The wide body NEVER gets Ditto lips while this flag is on; remove the lips feed from the wide path so it cannot slip.
- Spoken moments already using the SoulX tile in the dance keep working unchanged.
- Acceptance (pod): a 60 s intro take where every spoken line is on the closeup; avsync lips corr >= 0.45 on the
  closeup segments; zero visible lip movement on the wide body. Feel target: talk looks alive, no statue, no slip.

## 3. Flat intro talk — error 3
- The new prompt blocks (LEAD_E7_STYLE / NEVER / EXAMPLES in pod/rt_lk.py) are written but never pod-proven. Prove
  them in the same pod run: 6 turns, assert per turn: 6–16 words, no greeting after turn 1, >= 4 of 6 turns echo
  one of the child's words, no banned phrase. The test file test/energy7_brain_test.py already checks offline;
  add the same assertions to the pod transcript check in tools/pod/e7_proof.py.
- Voice stays coral, LEAD_SPEED 1.05. Change nothing else about the voice in this round.

## 4. Slow replies — error 4 (target: first sound <= 1.2 s from the child's real last word)
Two measures, both behind flags, measured separately in the pod run:
- a) `NOVA_E7_EARLY=1`: fire the existing speak_now boundary at the page's 'nova:kid-quiet' signal (0.34 s after the
  last word, shared/nova-bridge.js already emits it and already forwards the mic level) instead of waiting for the
  server VAD's kid_stopped — ONLY for the NAME and READY turns, and cancel (response.cancel + drop audio) if voice
  resumes within 500 ms. Respect the existing boundary queue (the audit in rt_lk.py forbids raw response.create —
  go through speak_now, do not add a second create path).
- b) Pre-made personal lines: the moment the name is caught, background-generate and cache 2 cheer variants and one
  "let's go" WITH the name (same realtime voice, generated during the bar game while nobody listens); at the win,
  play the cached line instantly (0 s brain wait) and only then let the live brain continue. Cache dies at session end.
- Report both clocks per turn (last-word clock + VAD clock) in the run table. No other latency knobs this round.

## 5. Canned "Ooh/Mm-hm" — error 5
- Generate 8 more coral variants per sound with the existing tools/e7_coral_voice.py list (total >= 12 files in
  audio/energy7_coral/), lengths 0.4–0.9 s, peak -6.8 dB like the originals.
- In shared/smart-react.js REACT: clips list grows to the new names; add `playbackRate = 0.97 + Math.random()*0.06`
  where the clip is played. Rotation already forbids a repeat — keep it.
- With fix 4 live, raise REACT.gapMs 8000 -> 12000 (fewer fillers once her real word is fast).

## 6. SoulX face server dies — error 6
- Pod side, in the run script that starts the face server:
```bash
( while true; do
    python3 face_server.py >> /workspace/logs/face.log 2>&1
    echo "FACE_RESTART $(date -u +%T) rc=$?" >> /workspace/logs/face.log; sleep 2
  done ) &
```
- tools/pod/e7_proof.py: before EVERY scenario, curl the face health endpoint; not healthy in 20 s -> kill the page,
  wait for the watchdog restart, RERUN the scenario. A scenario may rerun at most twice, then mark FAILED (never SKIPPED).

## 7. Café voice leaks into the game — error 7
- In the dance phase the open mic makes NO turns: on the pod, while phase == dance, drop VAD-born turns
  (kid_stopped from server VAD) entirely; only `tap-talk` and `kid-type` reach the brain. This is the existing
  "holds mute" law applied to the dance. Flag `NOVA_E7_DANCE_MUTE=1`, default ON for energy7.

## 8. The unproven scenarios — error 8
- After 6 + 7: rerun scenario 3 (weak network — harness order already fixed: load page fully, THEN throttle) and a
  typed-only run. Same pod, same session.

## Pod run (ONE run, after all offline tests pass)
- 4090, cap $1, watchdog on, scenarios: 1 normal (closeup-talk on), 3 weak network, 4 typed, 7 café-in-dance.
- Deliver to Refael in chat: the full recording of run 1, the run table (both clocks), edge_check output, and three
  lines: result / cost / what is still weak. Judge rules unchanged (spec/acceptance.json decides GREEN).
- QUESTION for Refael (do not decide alone): the ~30 s intro shortening — cut her bar praise short when the child is
  already under, and/or start the 3-2-1 inside her "let's go". Ship v8 without it unless he answers.
