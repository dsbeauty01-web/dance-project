# Nova's game lines: why they were dropped as "late", and the fix (2026-12-03)

Tool: `/home/claude/work/c-1203/gamelines.py <rtlk.log>` (the brain's own log) + the page log (when her voice really sounded).

## Before (4 whole games, pods 7od0u7lx724bgf and 3hz6rxz24xvttj; 3 lines lost to the empty OpenAI account are not counted)

17 lines asked: 8 spoken in their window, **6 dropped as late**, 3 dropped because the child's own words had the window.
- A line asked at the window's first moment was HEARD 1.85-2.69 s later (8 lines) and lasted 0.9-2.6 s.
- The windows are 4.37-5.79 s. So only a line under about 1.7-2.3 s fits; the two-sentence six-word lines
  ("So close! Statue still next time!") never did. The brain's own estimate was right (lines it let through ended 0.02-2.5 s
  before the close); the lines were too long for the real delay, and the ask cannot be earlier (the judge decides at hold-end).

## Fix (page flag `lines`, default off)

- Every line is one breath of 4 words or fewer; a miss stays future-tense with an outside focus, never negative.
- The page asks when the window has room for the measured start (2.7 s; 2.1 s with the fast start) + 1.6 s.
- With `introfast`: the tile starts a game line without waiting for its idle piece: 0.39-0.59 s to air (24 lines, 2 pods)
  instead of 0.44-1.34 s. The brain's late rule uses 0.8 s for such a page [CLI-FILL] and logs every line's verdict.
- Unchanged: one line per window, nothing in a hold, a late line is dropped, never played late.

## After (one whole game, pod f0usr7fjoz9ucy, C + lines=1)

5 asked, **5 spoken in their window, 0 dropped**. Heard 1.94-2.33 s after the ask, ended 0.79-2.45 s before the window closed.
Not proven: more than one game; a game where the child talks to her in a window; the flag without introfast; Hebrew.
