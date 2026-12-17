# REPORT — Can anything replace Ditto for Nova? (2026-12-17)

Web research only. No pods started, nothing installed, $0 spent.
Baseline to beat: Ditto on one 4090 = ~1.1-1.2 s per 1 s of voice (slightly too slow); SoulX-FlashHead Lite ~0.83 s (face-only).

## 1. The table

| Model | Commercial license? | Streaming live? | One 4090? | Body | Evidence |
|---|---|---|---|---|---|
| AURA 1.3B/5B (Kyutai+Snap) | NO — 1.3B weights CC BY-NC 4.0, 5B weights + code Snap NC (research only) | YES — causal, chunked, built for live | UNVERIFIED — only H100 numbers exist (~16-20.7 FPS @576p for 1.3B) | Portrait/talking head | [digitalapplied](https://www.digitalapplied.com/blog/kyutai-aura-live-speech-avatar-single-gpu), [llmreference](https://www.llmreference.com/model/kyutai-aura-1.3b), [Snap NC text](https://scancode-licensedb.aboutcode.org/snap-nc-2025.html). LICENSE file itself not fetchable here; two independent reports agree. **Demo only.** |
| AVTR-1 (Avaturn) | CONDITIONAL — AVTR-1 Community License allows commercial use under $10M/yr revenue, BUT bundled InsightFace SCRFD + 2D106 models are "non-commercial research use only" (swap promised in a future release), and the GitHub Streamer is PolyForm-NC 1.0.0 needing its own paid license | YES — 5-frame chunks, dual-stream audio (speech + listening track), active-listening idle | UNVERIFIED — 25 FPS single GPU; measured: L40 84 ms/chunk (2.4x real-time), A100 91 ms, RTX 4060 232 ms (0.86x, below real-time). No 4090 number published. Needs TensorRT 10 + Ampere+ | Portrait (near-frontal, head+shoulders; MODNet matting). NOT half/full body | [HF model card](https://huggingface.co/avaturn-live/avtr-1) |
| EchoMimic V2 (Ant) | YES — Apache-2.0 | NO — offline clip diffusion; accelerated = ~50 s per 120 frames on A100 (~10x too slow even on A100); no streaming mode in README | Runs on 4090D 24G (offline only) | Semi-body | [GitHub](https://github.com/antgroup/echomimic_v2) |
| EchoMimic V3 (Ant) | YES — Apache-2.0 | NO — Wan2.1-1.3B offline clip gen; paper: 5 s video in ~4 min with TeaCache; sliding-window for long clips, no real-time claim | Tested A100/4090D/V100 (offline) | Talking head + body | [HF](https://huggingface.co/BadToBest/EchoMimicV3), [paper](https://arxiv.org/html/2507.03905v4). Pixar-face quality: no evidence found, UNVERIFIED |
| HunyuanPortrait (Tencent) | NO — "intended solely for academic purposes"; builds on Stable Video Diffusion research license | NO — offline inference.py | Runs on 3090 24G (offline) | Portrait | [HF](https://huggingface.co/tencent/HunyuanPortrait). **Demo only.** |
| Alibaba LiveAvatar (re-check) | YES — Apache-2.0 | YES (TPP) | NO — TPP real-time needs FIVE GPUs ≥80GB (45 FPS on H800s); single-GPU mode needs 80GB; FP8 gets to 48GB. No 24GB path exists | Half-body+ | [GitHub](https://github.com/Alibaba-Quark/LiveAvatar). Still out; "future" only |
| SenseNova-Realita (SenseTime, Dec 10 2026, NEW) | UNVERIFIED — open weights, license not stated in coverage | YES — 17-frame chunks, audio-driven, up to 24 h | NO — real-time needs 4x RTX 5090 (27 FPS @544p); one 5090 runs ~1/5 real-time | Photo-to-character, moves | [comfyui-wiki](https://comfyui-wiki.com/en/news/2026-12-10-sensenova-realita), [repo](https://github.com/OpenSenseNova/SenseNova-Realita). "Future" only |
| StreamAvatar (Tsinghua/Tencent, paper) | NO RELEASE — no code/weights/license found | YES (paper) — 25 FPS, 1.2 s first-frame | NO — two H800s | Full body, gestures | [paper](https://arxiv.org/html/2512.22065v1) |
| AvatarForcing (Kling/Kuaishou, paper) | NO RELEASE — no code/weights/license found | YES (paper) — 25 FPS, 0.51 s end-to-end, 0.48 s look-ahead, 1.3B student | UNVERIFIED — "single GPU", model not named | Not stated | [paper](https://arxiv.org/pdf/2603.14331). Watch this one |
| JoyStreamer-Flash (JD, paper) | NO RELEASE found | Partial — 16 FPS single GPU, >30 FPS only multi-GPU | UNVERIFIED — GPU not named | Talking head | [paper](https://arxiv.org/pdf/2512.11423) |
| EchoAvatar (SIGGRAPH'26) | License UNVERIFIED; code claimed available | YES — 0.266 s steps, real-time on a 4090 | YES — but it outputs 3D MOTION (ARKit blendshapes) for a rigged 3D avatar, not video from Nova's 2D picture. Wrong pipeline for Nova | Full-body 3D rig | [paper page](https://huggingface.co/papers/2605.28272.md) |
| Linly-Talker-Stream | Apache-2.0 | Wrapper around wav2lip/MuseTalk/LiveTalking — the class Nova already outgrew | — | — | [README](https://raw.githubusercontent.com/Kedreamix/Linly-Talker-Stream/main/README.md) |

## 2. VERDICT

**KEEP DITTO.** No model on the list meets all three hard requirements with cited evidence today.

Why each near-miss fails:
- AURA: the only true streaming open model in Ditto's class — killed by license (NC weights + Snap NC code), and no 4090 numbers anyway. Demo only.
- AVTR-1: streaming yes, single-GPU yes-ish — but (a) no 4090 measurement exists (closest: L40 2.4x real-time, RTX 4060 below real-time), (b) commercial use is blocked TODAY by the NC InsightFace detector/landmark models and the PolyForm-NC streamer, (c) it is a head+shoulders portrait engine trained on real faces — it competes with SoulX-FlashHead Lite, not with Ditto on Nova's half-body room shot, and whether it even detects a Pixar face is UNVERIFIED.
- Everything else is either offline clip diffusion (EchoMimic V2/V3, HunyuanPortrait), multi-big-GPU (LiveAvatar 5x80GB, SenseNova-Realita 4x5090, StreamAvatar 2xH800), or unreleased paper-ware (AvatarForcing, JoyStreamer-Flash).

## 3. No test plan (conditions not met)

A ≤$1 AVTR-1 test on a 4090 becomes worth running only AFTER both of these flip:
1. Avaturn ships the promised InsightFace-free release (watch the [model card](https://huggingface.co/avaturn-live/avtr-1)) — until then any product use violates the InsightFace NC terms.
2. We accept that it would replace SoulX-FlashHead (face close-up), not Ditto (body) — it does not solve the wide-body problem at all.

## 4. Watchlist (re-check ~monthly)
- AvatarForcing (Kling): 0.51 s end-to-end at 25 FPS from a 1.3B student is exactly Nova's spec — if code+weights ever ship with a usable license, test immediately.
- AVTR-1 InsightFace-free release (see above).
- SenseNova-Realita quantized/distilled variants — currently 4x5090.

Everything marked UNVERIFIED above was not found in a primary source; nothing was guessed.
