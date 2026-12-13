# CLAUDE.md — Nova repo laws (auto-loaded every session)

1. Read CONTEXT.md first, then the skill for the job in .claude/skills/ (movement-tracking, game-cues-lights, performance-feedback-ai, game-vfx-juice, lexi-ux-patterns, ai-companion-presence).
2. All game work lands on branch `beta`. `main` is frozen: only PRs titled `PROMOTE vX.Y` (freeze files: `FREEZE-APPROVED` in the body). Tags `beta-b0.x-<name>`.
3. Build games ON the shared engines (pose-engine, mover-engine + rules, light-engine, nova-bridge, tiers) — never re-implement detection or lights inside a page. Template = beta/wave.html.
4. Laws: INPUT-LOCK · phase machine (lips only on the calm body; game voice in the air; holds mute) · live V2V voice only · truth-gate · consent gate · never negative · clock law · body map · no silent fallbacks (missing asset = red banner).
5. Every value is cited (a spec in docs/, ORIGINS, or measured) or marked QUESTION. A real gap you fill = `[CLI-FILL] what & why` in the report.
6. One bounded task per session. Evidence: logs + screenshots + a recording to Downloads + 3 beeps. Then HOLD for the founder.
7. Pods: Secure 4090, one pod per volume, watchdog self-stop, check RunPod balance before blaming capacity. Never touch Maya pods/files.
8. Bakes are treasure: never delete; use the Bake Factory only.
9. LIPS/BODY LAW (2026-12-13, v7 failure): pasted lips (Ditto) only on a near-still body (face-region motion < 1.2). A moving or
   swaying body NEVER gets pasted lips: she talks on the SoulX close-up (`introface`, the founder's pick C) and moves on the wide
   clips with her mouth closed. Moving body + Ditto = BLOCK, proven 2026-12-06 and again in v7. Do not retry it.
10. BAKE FRAMING LAW: never scale, zoom or pan a body bake beyond 1.05 (in the page or by re-baking it larger), and never mirror the
   live picture into the margins where her body can reach (roomExt is held from a rest frame). Framing is baked with >= 8 % safe
   margin; every new body clip passes `python3 tools/edge_check.py CLIP.mp4` before it is wired.
11. CLOCK LAW (reply): a reply time is measured from the child's REAL last word (page 'last-word' clock); a number without its
   clock named is not a result.
12. POD FACE LAW: the SoulX face server runs under a watchdog (auto-restart) and every scenario starts with a face health check. A
   dead face = restart and rerun; "skipped because the face died" is a FAILED run.
13. CANNED-SOUND LAW: any pre-made reaction sound has >= 8 variants, rotated, never twice in a row, pitch/speed jittered +-3 %.
