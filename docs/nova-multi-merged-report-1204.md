## faces loaded (one after another)

| seat | ready | seconds to load | GPU memory after (MiB, busy %) |
|---|---|---|---|
| 1 | True | 106.2 | 6335, 0 |
| 2 | True | 110.2 | 12666, 33 |
| 3 | True | 106.2 | 18996, 56 |

## run r1n1: 1 child(ren) at once (Play taps 0.0 s apart)

GPU/CPU during the run: {'gpu_busy_mean': 25, 'gpu_busy_max': 98, 'gpu_mem_max_mib': 6335, 'cpu_load_mean': 2.7, 'cpu_load_max': 3.4, 'samples': 99}

| seat | reached the goodbye | clean turns | child stops -> her first sound, median (min-max) | late pieces | underruns | holes mid-sentence | draw ms p50 / p95 / max | draws on the slot | pictures/s published | pictures/s in the browser (intro / game) | lips vs voice (shift, fit) | voice speed | intro s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | True (goodbye) | 3 of 4 | 2502 ms (2366-2678) | 0 of 214 | 9 | 0 | 292 / 298 / 390 | 73 % | 25.0 | 25.0 / 25.0 | (20, 0.55) | {'n': 11, 'median': 0.997, 'min': 0.958, 'max': 1.03} | 41.1 |

all children of this run: 3 clean turns, child stops -> her first sound median 2502 ms (min 2366, max 2678)
  seat 1 turns: hi_im_shuki(NAME)=2366; my_dog_max(CHAT)=2502; i_like_hiphop(LIGHT)=spoke into her voice; kid_game(GAME)=spoke into her voice; kid_end(END)=2678 | pod clock {'n': 4, 'to_face_ms': 908, 'to_air_ms': 1305, 'engine_ms': 379, 'engine_max_ms': 397} | fast cuts 7 slot holds 3

## run r2n3: 3 child(ren) at once (Play taps 0.0 s apart)

GPU/CPU during the run: {'gpu_busy_mean': 73, 'gpu_busy_max': 100, 'gpu_mem_max_mib': 18996, 'cpu_load_mean': 5.7, 'cpu_load_max': 8.5, 'samples': 102}

| seat | reached the goodbye | clean turns | child stops -> her first sound, median (min-max) | late pieces | underruns | holes mid-sentence | draw ms p50 / p95 / max | draws on the slot | pictures/s published | pictures/s in the browser (intro / game) | lips vs voice (shift, fit) | voice speed | intro s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | True (goodbye) | 3 of 4 | 2947 ms (2673-2987) | 0 of 218 | 16 | 0 | 321 / 598 / 685 | 75 % | 25.0 | 25.0 / 25.0 | (-20, 0.55) | {'n': 10, 'median': 0.993, 'min': 0.985, 'max': 1.01} | 43.1 |
| 2 | True (goodbye) | 2 of 4 | 2970 ms (2628-2970) | 0 of 210 | 10 | 0 | 288 / 582 / 656 | 73 % | 25.0 | 25.0 / 25.0 | (0, 0.46) | {'n': 10, 'median': 0.995, 'min': 0.972, 'max': 1.011} | 37.3 |
| 3 | True (goodbye) | 3 of 4 | 2534 ms (2433-2548) | 0 of 211 | 11 | 0 | 286 / 557 / 624 | 78 % | 25.0 | 25.0 / 25.0 | (-60, 0.53) | {'n': 11, 'median': 0.996, 'min': 0.965, 'max': 1.018} | 40.2 |

all children of this run: 8 clean turns, child stops -> her first sound median 2673 ms (min 2433, max 2987)
  seat 1 turns: hi_im_shuki(NAME)=2987; my_dog_max(CHAT)=2947; i_like_hiphop(LIGHT)=spoke into her voice; kid_game(GAME)=12432; kid_end(END)=2673 | pod clock {'n': 4, 'to_face_ms': 1412, 'to_air_ms': 1829, 'engine_ms': 594, 'engine_max_ms': 660} | fast cuts 6 slot holds 1
  seat 2 turns: hi_im_shuki(NAME)=2628; my_dog_max(CHAT)=spoke into her voice; i_like_hiphop(LIGHT)=spoke into her voice; kid_game(GAME)=11510; kid_end(END)=2970 | pod clock {'n': 4, 'to_face_ms': 1534, 'to_air_ms': 2126, 'engine_ms': 592, 'engine_max_ms': 616} | fast cuts 7 slot holds 4
  seat 3 turns: hi_im_shuki(NAME)=2548; my_dog_max(CHAT)=2534; i_like_hiphop(LIGHT)=spoke into her voice; kid_game(GAME)=11934; kid_end(END)=2433 | pod clock {'n': 4, 'to_face_ms': 856, 'to_air_ms': 1386, 'engine_ms': 411, 'engine_max_ms': 530} | fast cuts 7 slot holds 2

## router (what the page showed)

- r1n1-router-auto: asked s=auto via seat 1 -> banner True, address ...://127.0.0.1:8765/beta/freeze4?lang=en&s=auto, words: '⛔ Nova is dancing with other friends right now ✨\nYour turn is coming - try again in a little bit!\nFor the operator: every seat of this pod is taken or down (1:b'
- r1n1-router-taken: asked s=1 via seat 1 -> banner True, address ...ttp://127.0.0.1:8765/beta/freeze4?lang=en&s=1, words: '⛔ Nova is dancing with other friends right now ✨\nYour turn is coming - try again in a little bit!\nFor the operator: seat 1 is taken (1:busy 2:down 3:down)\nTry a'
- r1n1-router-missing: asked s=9 via seat 1 -> banner True, address ...ttp://127.0.0.1:8765/beta/freeze4?lang=en&s=9, words: '⛔ Nova is still getting her dance room ready ✨\nAsk a grown-up to check the link, then try again!\nFor the operator: seat s=9 is not on this pod (it has 3: 1:busy'
- router-move: asked s=2 via seat 1 -> banner False, address ...ttp://127.0.0.1:8766/beta/freeze4?lang=en&s=2, words: ''
- r2n3-router-auto: asked s=auto via seat 1 -> banner True, address ...://127.0.0.1:8765/beta/freeze4?lang=en&s=auto, words: '⛔ Nova is dancing with other friends right now ✨\nYour turn is coming - try again in a little bit!\nFor the operator: every seat of this pod is taken or down (1:b'
- r2n3-router-taken: asked s=1 via seat 1 -> banner True, address ...ttp://127.0.0.1:8765/beta/freeze4?lang=en&s=1, words: '⛔ Nova is dancing with other friends right now ✨\nYour turn is coming - try again in a little bit!\nFor the operator: seat 1 is taken (1:busy 2:busy 3:busy)\nTry a'
- r2n3-router-missing: asked s=9 via seat 1 -> banner True, address ...ttp://127.0.0.1:8765/beta/freeze4?lang=en&s=9, words: '⛔ Nova is still getting her dance room ready ✨\nAsk a grown-up to check the link, then try again!\nFor the operator: seat s=9 is not on this pod (it has 3: 1:busy'
