# Milestone beta-b0.10-freeze (2026-12-05)

Refael, after playing it live (pod ddrnwgjs92prqe, 2026-12-05): "Freeze is decent, close to commercial level - lock it."

Locked at commit e39850e (branch nova-lead-fast). Launch:
`NF_BRANCH=nova-lead-fast NF_PROOF_LANG=en NF_LIVE2=1 NF_LEAD=1 DITTO_PRIME=26 python3 -u tools/pod/nova_go.py <sha of the tag> 50 3`
Play: `/beta/freeze4?lang=en`

## What is in it
- Ditto full-body intro and ending (live lips, her room), magic reveal, shimmer voice.
- Faster, shorter, more natural lines (NOVA-HUMAN-2026-12-04); listening sounds (mm-hm) in her voice.
- Music-synced game: 8 freezes, ticks before each freeze, frozen-screen window, graded judge (gold/silver).
- No correction wording in the game; ending = one short line (gold count) + "did you have fun?" + one goodbye.
- Loud-room hearing gate (rig-tested), game lines on time.
- Launcher with a speed gate (slow machines thrown away), RunPod main + Vast.ai backup.

## Known open (not blockers for this milestone)
- Answer time ~2.2-2.5 s (target 1.5 s). Lips so-so in full body (small face).
- Never tested with a real child, on a phone, in Hebrew, or in a real noisy room.
- One child per machine with Ditto ($0.89/h).

The previous keep point beta-b0.9-freeze-keep (ab19eb6) stays.
