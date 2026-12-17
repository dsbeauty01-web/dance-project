# RUNBOOK — EchoMimic V2 on one RTX 4090 24GB: ONE Nova intro clip (2026-12-17)

Scope: one offline clip of Nova's fixed intro line (~6 s) from one reference image + one wav.
Measure: (a) runs in 24 GB, (b) min per second of video, (c) does the cartoon style survive.
Web-research only so far — nothing below was executed. Cost cap $1.50. Never touch maya paths.

## Verified facts (primary sources)
- Officially "tested on A100(80G) / RTX4090D (24G) / V100(16G)" — repo README: https://github.com/antgroup/echomimic_v2 → 24 GB is a vendor-tested config, so (a) is likely YES.
- Accelerated pipe: "~7mins/120frames to ~50s/120frames on A100" (9x) — same README + model card https://huggingface.co/BadToBest/EchoMimicV2/raw/main/README.md
- Default output 768x768 @ 24 fps, fp16, pose from .npy template dir, length capped at min(L, audio_sec*24, pose frame count) — infer.py argparse (mirror): https://huggingface.co/spaces/kp-forks/echomimic-v2/blob/main/infer.py and HF Space defaults: https://huggingface.co/spaces/fffiloni/echomimic-v2/blob/main/app.py
- Checkpoint sizes (HF tree https://huggingface.co/BadToBest/EchoMimicV2/tree/main, total 11.2 GB): denoising_unet 1.7G, denoising_unet_acc 3.4G, reference_unet 1.63G, motion_module 909M, motion_module_acc 1.82G, pose_encoder 1.7G. sd-vae-ft-mse, sd-image-variations-diffusers, whisper tiny.pt are separate downloads (README checkpoint table links them).
- Pose is REQUIRED: driving motion comes from a pose template dir of {i}.npy files; repo ships demo templates (default `assets/halfbody_demo/pose/01`), public Space runs 240-frame clips off that same template, so >=144 frames exist (fffiloni app.py). 6 s * 24 fps = 144 frames — fits.
- Paper limitations: needs predefined hand-pose sequences; weaker on non-cropped images — https://ar5iv.arxiv.org/html/2411.10061. Training data is real human video (HumanVid, half-body talking, talking heads). Cartoon/stylized input: no demo, issue, or paper figure found — UNVERIFIED. Style survival is exactly what this test decides.

## Install (pinned, from README; CUDA 12.4 wheels, fine on a CUDA 12.x 4090 host)
```bash
cd /root && git clone https://github.com/antgroup/echomimic_v2 && cd echomimic_v2
conda create -n echomimic python=3.10 -y && conda activate echomimic
pip install torch==2.5.1 torchvision==0.20.1 torchaudio==2.5.1 xformers==0.0.28.post3 --index-url https://download.pytorch.org/whl/cu124
pip install torchao --index-url https://download.pytorch.org/whl/nightly/cu124
pip install -r requirements.txt
pip install --no-deps facenet_pytorch==2.6.0
# ffmpeg: README wants static 4.4 + export FFMPEG_PATH=/path/to/ffmpeg-4.4-amd64-static
```

## Checkpoints (~15 GB total; aux repo sizes UNVERIFIED)
```bash
cd /root/echomimic_v2 && git lfs install
git clone https://huggingface.co/BadToBest/EchoMimicV2 pretrained_weights          # 11.2 GB
git clone https://huggingface.co/stabilityai/sd-vae-ft-mse pretrained_weights/sd-vae-ft-mse
git clone https://huggingface.co/lambdalabs/sd-image-variations-diffusers pretrained_weights/sd-image-variations-diffusers
pip install openai-whisper && python -c "import whisper; whisper.load_model('tiny', download_root='pretrained_weights/audio_processor')"  # -> audio_processor/tiny.pt
```

## The one inference run (accelerated pipe first — it is the cheap path)
Reference prep: Nova image should be half-body, roughly centered like the demo refs (plain resize to 768x768, no auto-align — fffiloni app.py). Pad /root/nova_face.png to square first.
```bash
mkdir -p assets/halfbody_demo/refimag/nova assets/halfbody_demo/audio/nova
cp /root/nova_face.png assets/halfbody_demo/refimag/nova/nova.png
cp /root/line.wav      assets/halfbody_demo/audio/nova/line.wav
python infer_acc.py --config='./configs/prompts/infer_acc.yaml' \
  --refimg_name nova/nova.png --audio_name nova/line.wav --pose_name 01 -L 144
# output: outputs/<model>-seed3407/.../01/*_sig.mp4  (768x768, 24fps, audio muxed)
```
Flag names verified against infer.py (mirror above); infer_acc.py should match but run `python infer_acc.py --help` first — UNVERIFIED. infer_acc.yaml contents (steps, *_acc.pth paths) UNVERIFIED — read the yaml before running; do not edit checkpoints, only confirm it points at the _acc files. If acc output lips are mushy, ONE retry with the standard pipe: `python infer.py --config='./configs/prompts/infer.yaml'` same flags plus `--steps 20` (default 30 wastes money).

## What to measure
1. VRAM: `nvidia-smi --query-gpu=memory.used --format=csv -l 5 > vram.log` during the run; note peak. OOM = fail (a); one retry at `-W 512 -H 512` only.
2. Time: wall-clock the python call; report min per 1 s of video = total_min / 6.
3. Style: freeze-frame vs reference — pink hair/cap/hoodie intact? Eyes/face gone "realistic"? Lips match the wav? Head+shoulder motion present (from pose 01)? Save 3 screenshots + the mp4.

## Cost cap $1.50 (Secure 4090 — check live RunPod price; ~$0.69/hr would give ~2h; price UNVERIFIED)
- 0:00–0:35 install env. Abort if pip dependency resolution still failing at 35 min.
- 0:35–1:00 checkpoints (~15 GB; RunPod pulls fast). Abort if <50% at 1:00.
- 1:00–1:10 smoke run `-L 48` (2 s) to catch OOM/path errors cheaply.
- 1:10–1:40 the real 144-frame run. Abort (stop pod) at 1:50 wall regardless; a 9x-accelerated 6 s clip should take ~1–2 min on a 4090 (ESTIMATE: 50 s/120f A100 scaled x1–2 for 4090), standard pipe ~6–13 min (ESTIMATE from 7 min/120f A100).
- Always: watchdog self-stop on the pod; stop pod immediately after copying outputs off.

## Biggest risks
1. Cartoon face out of distribution (training = real humans) → realistic drift or frozen face. UNVERIFIED either way; this is the test.
2. Body/hands: pose template 01 was captured from a real human; Nova's proportions may desync hands/shoulders (paper: predefined hand poses required).
3. infer_acc.yaml/flags mismatch vs this plan — 5 min of reading on-pod before spending GPU time.
