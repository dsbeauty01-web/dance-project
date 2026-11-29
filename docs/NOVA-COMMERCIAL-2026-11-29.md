# Nova, 2026-11-29: fixes after Refael's play on pod irhhnbsiteic1e (his list + what the logs showed)

| # | His words / the log | Cause (measured) | Fix | Proof |
|---|---|---|---|---|
| 1 | voice and lips flicker | slow host: late 18/97, underruns 56, picture stopped 3 s twice | launcher speed gate (docs/NOVA-LAUNCHER.md) | pod run |
| 2 | "when I am fully quiet the input shows random text" ("However,", "Totally." taken as his name) | room noise, live mic boost up to x8; realtime confidence -1.47..-4.90 and the second transcriber heard other words every time; his real sentence -0.09 | TWO EARS (pod/rt_lk.py LIVE2_UNSURE -1.2): unsure AND the two transcribers share no word = noise: no turn, no "say that again?", nothing on screen. Under lead the "You:" bubble shows accepted words only | rig `noise`: "Tauride." dropped silently |
| 3 | her room should reach the blurry border | margins were a blurred, stretched copy of her | `#roomExt`: the outer 16 % of her own picture, mirrored into the margins (wall and floor continue) | rig screenshot 4-intro |
| 4 | she should appear in a magical way, only when ready | 280 ms fade from a blurred picture of her | waiting = soft night + twinkles; reveal = a glowing ring opens from her chest, sparkles, a 4-note chime, 1.1 s; still gated by leadReveal (brain + voice + flowing picture) | browser strip |
| 5 | "she was monologuing; maybe 2 attempts, then she does not talk to herself" | every unanswered step had a backup line and the game started for nobody | NO MONOLOGUE (LEAD_T.pushMax 2): after two unanswered lines of hers she waits silently, light on, no pass, no game; an accepted turn or a real lift carries on; the wait is not on the intro clock | rig `silent`, `noise`, `late` |
| 6 | scoring: "a direct timer on the movement: freeze, 2.5 s, no movement or only tiny" | the judge already works that way (2.5 s, 0.6 s to stop, breaks on 0.25 s over 1.0 shoulder-widths/s) but the screen showed nothing of it | the ring is the judge's clock: fills over the hold, disappears at the moment a movement is counted (`judge timer stopped`) | his play |

Not changed: the judge's thresholds (measured, test suites green). Not fixed: names misheard by the transcriber
("Shuki" -> "Shaquille" in the rig), Hebrew for the new lines' voice, the phone button.
