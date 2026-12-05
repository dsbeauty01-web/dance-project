# PLAN: Energy Dance (Nova + Kling dance mp4): 2026-12-05

**Status:** plan only, no code yet. Waiting for Refael's go.
**One line:** the kid dances WITH Nova's dance video. The game rewards **energy and big body shapes**, not exact moves. Fun, live, no "wrong".

---

## 1. Core idea
- The big screen shows `media/kling-dance/nova_and_girls_dance_full.mp4`, played as a plain mp4. No bake, no lips, $0.
- The camera reads **how much** the kid moves, not **how exactly** they move.
- An **energy meter** fills as the kid moves. When it's full: FIRE mode, confetti, and Nova shouts.
- Nova's live voice cheers what the kid really did ("You went LOW!"). Her lips only move in the breaks.

## 2. Flow (about 4 minutes, hard cap 5)
| phase | time | what happens | Nova |
|---|---|---|---|
| HELLO | 15 s | greeting, the kid's name | live lips (calm talk clip) |
| WARM-UP | 5 s | calibration: kid moves freely, no score | voice: "Show me your wiggle!" |
| ROUND 1 | 40 s | dance mp4 segment 1 + energy meter | voice cheers in the air |
| BREAK | 10 s | 1 strength + 1 choice ("faster or slower?") | lips (talk clip / face bubble) |
| ROUND 2 | 40 s | segment 2, the meter fills faster | voice cheers |
| YOUR MOVE | 15 s | "Show me YOUR move!", the kid leads | voice cheers what she sees |
| BYE | 15 s | names 1 real moment, "come back tomorrow" | live lips |

## 3. The energy meter (the heart of it)
**Energy per frame** = average speed of the visible joints (wrists, elbows, shoulders, hips, knees, ankles), divided by **shoulder width** so near and far kids count the same.
- Smoothing: EMA 0.6/0.4 (movement-tracking skill, law 4).
- Joints only count if visibility ≥ 0.5 (MediaPipe) / score ≥ 0.35 (MoveNet), as `kp.js GATE`.
- **Per-kid calibration:** WARM-UP records p10/p90 of energy; "full effort" = p90 × 1.2. QUESTION: the 1.2 factor needs a test with a real kid.

**Meter behaviour:**
- Fills with energy above the kid's calm level (p10). Drains slowly: about 8 % per second, QUESTION: tune.
- Never drops below 0, and the kid never "loses".
- Tiers (stars, no numbers, kids tier):
  - 0–33 % warm glow
  - 33–66 % gold
  - 66–99 % ⭐ sparkles
  - 100 % 🔥 FIRE: confetti, louder music, and Nova shouts (once per round)

## 4. Big-shape bonuses (loose, not precise)
These are extra sparks on top of the meter, never pass/fail. Each fires at most once per 4 s.
| shape | camera check (loose) | spark + Nova line (≤6 words) |
|---|---|---|
| ARMS UP | both wrists above the nose | "Hands to the SKY!" |
| GO LOW | hip-center drops ≥ 25 % of torso below calibrated | "Whoa, you went LOW!" |
| SIDE SWING | shoulder-center x swings ≥ 0.5 shoulder-width each way, 2× | "Swing swing swing!" |
| HANDS TOGETHER | wrists closer than 0.3 shoulder-width | "Clap power!" |
| CROSS & UP | wrists cross the midline, then go above the nose | "Cross… and UP!" |
| HIP SWING | hip-center x wiggles (loose) | "Those HIPS!" |
| FEET | any ankle moves fast (vis ≥ 0.6) | "Happy feet!" |
| SPIN | shoulder width shrinks then grows within 1.5 s (QUESTION: test) | "You SPUN!" |

Thresholds are starting guesses, marked QUESTION. Tune on the test harness, then with 1 real kid.

## 5. Nova's feedback rules (performance-feedback-ai + tiers.js kids)
- Instant layer (<0.3 s): light flash + a phrase-bank line. Live layer: LLM only in the BREAK and at BYE.
- About 4 cheers per 1 tip. Tips are about the target and future-tense ("Next one, reach the light higher!").
- Cheers name the real moment. Never "great job", never trait praise, never negative words.
- No line during the same 2 s as another line, and no more than 1 line per 4 s mid-dance.
- BREAK: 1 strength ("you went LOW twice!") + 1 choice question. ≤3 lines.

## 6. Lights (game-cues-lights)
- The kid's silhouette or joints glow gold, brighter with energy.
- FIRE mode: the orb turns into a flame, confetti, a screen pulse on the beat.
- Never red. A low-energy moment = soft warm glow, no words.

## 7. Build: on the shared engines (repo law 3)
- Template: `beta/wave.html`. Pose: existing pose-engine / `lib/kp.js` names, never raw indices.
- New file: `beta/lib/energy-game.js`. Pure logic: `createEnergyGame({on, size})`, energy calc, meter, bonuses, events via `lib/events.js`.
- New page: `beta/energy.html` (mp4 player + meter HUD + lights + nova-bridge for voice).
- Tests: `energy-game` unit test with recorded keypoints (fake clock), no camera needed.

## 8. Step 1 (first build, $0, no GPU)
- ROUND 1 only: 40 s of the dance mp4, energy meter, FIRE mode, 3 bonuses (ARMS UP, GO LOW, SIDE SWING), phrase-bank voice.
- Evidence: a screen recording + log of energy values. Refael tests it on his phone.
- Then: BREAK with lips, YOUR MOVE round, the full flow.

## 9. Not doing
- No exact move grading, no score numbers, no bake of the dance clip, no lips on the dancing body.
