#!/usr/bin/env python3
"""lips_speed_soulx.py VOICE16K.wav FACE.png OUTDIR -- SoulX-FlashHead Lite: how small can one chunk be? (2026-12-16)

Run from SOULX_DIR with the SoulX python (/opt/ltenv). Same streaming math as Maya's live renderer
(maya-lt maya-ops/lt/flashhead_renderer.py, read-only): an 8 s rolling audio deque, wav2vec over it, a window of
frame_num frames that ENDS at the newest audio, the first motion_frames_num frames dropped. So a chunk of `slice` new
frames needs exactly `slice` frames of new voice and NO future voice: D = chunk length + render time.

The chunk size is the model's own frame_num (infer_params.yaml: 33, motion latents 2):
  slice = frame_num - motion_frames_num,  motion_frames_num = (motion_latents - 1) * vae_stride_t + 1
  the Lite VAE (LTX) packs 8 frames per latent -> frame_num must be 1 + 8k. Anything else is reported "not accepted".
Configs (LS_SOULX_CFGS, "frame_num:motion_latents:cached_audio_s"):
  33:2:8  today   (24 frames = 0.96 s)
  25:2:8          (16 frames = 0.64 s)
  17:2:8          ( 8 frames = 0.32 s)  -- the smallest step the VAE allows with today's motion context
  9:1:8           ( 8 frames = 0.32 s, only 1 motion frame of context)
  17:2:2          ( 0.32 s with a 2 s audio window instead of 8 s: less wav2vec work)
  21:2:8          (12 frames = 0.48 s) asked for -> not 1 + 8k, tried and reported
One process, the model loaded once; torch.compile recompiles per shape (automatic dynamic shapes OFF so every
config gets its own static kernels, like a pod that only ever runs that size). Per config:
  warm-up (3 silent chunks, timed, thrown away) -> her voice: 1 s silence + voice + 2 s silence, back to back ->
  ms per chunk (wall, incl. wav2vec + denoise + decode + copy to CPU) -> mp4 at the engine's own 512x512, her voice
  muxed with -c:v copy (TRUE-LOOK law) -> RESULT json line.
"""
import json, os, subprocess, sys, time, wave
from collections import deque
import numpy as np

voice, face, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
E = os.environ.get
SR, FPS, STEP = 16000, 25, 640
root = E("SOULX_ROOT", "/opt/soulxroot")
ckpt = E("SOULX_CKPT") or f"{root}/models/SoulX-FlashHead-1_3B"
w2v = E("WAV2VEC_DIR") or f"{root}/models/wav2vec2-base-960h"
sys.path.insert(0, os.getcwd())


def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)


import torch
import torch._dynamo as dyn
dyn.config.automatic_dynamic_shapes = False
dyn.config.cache_size_limit = 64
import flash_head.inference as FI

t0 = time.time()
pipe = FI.get_pipeline(world_size=1, ckpt_dir=ckpt, model_type="lite", wav2vec_dir=w2v)
stride = int(pipe.config.vae_stride[0])
log("loaded in", round(time.time() - t0, 1), "s; vae_stride_t", stride, "gpu", torch.cuda.get_device_name(0),
    "lossy_accel", E("FLASHHEAD_LOSSY_ACCEL"))

w = wave.open(voice); assert w.getframerate() == SR and w.getnchannels() == 1
v = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0
REP = int(E("LS_REPEAT", "1"))            # LS_REPEAT=N: her voice N times with 0.6 s pauses (drift check on a long talk)
track0 = np.concatenate([np.zeros(SR, np.float32)] + [np.concatenate([v, np.zeros(int(0.6 * SR), np.float32)]) for _ in range(REP)] + [np.zeros(2 * SR, np.float32)])
SUF = (f"_r{REP}" if REP > 1 else "") + ("_lossy" if E("FLASHHEAD_LOSSY_ACCEL") == "1" else "")

cfgs = E("LS_SOULX_CFGS", "33:2:8,25:2:8,17:2:8,9:1:8,17:2:2,21:2:8").split(",")
for c in cfgs:
    F, ml, cs = [int(x) for x in c.split(":")]
    tag = f"f{F}_m{ml}_a{cs}{SUF}"
    res = {"tag": tag, "frame_num": F, "motion_latents": ml, "cached_audio_s": cs}
    if (F - 1) % stride:
        res["accepted"] = False; res["why"] = f"frame_num {F} is not 1 + {stride}k (the Lite VAE packs {stride} frames per latent)"
        print("RESULT", json.dumps(res), flush=True); json.dump(res, open(f"{out}/soulx_{tag}.json", "w"), indent=1); continue
    try:
        motion = (ml - 1) * stride + 1; sl = F - motion
        FI.infer_params["frame_num"] = F; FI.infer_params["motion_frames_latent_num"] = ml; FI.infer_params["motion_frames_num"] = motion
        tb = time.time()
        FI.get_base_data(pipe, cond_image_path_or_dir=face, base_seed=42, use_face_crop=True)
        cached = cs * SR; a_end = cs * FPS; a_start = a_end - F
        dq = deque([0.0] * cached, maxlen=cached)
        ms_emb, ms_gen = [], []

        def chunk(a):
            dq.extend(np.asarray(a, np.float32).tolist())
            torch.cuda.synchronize(); t1 = time.time()
            emb = FI.get_audio_embedding(pipe, np.array(dq), a_start, a_end)
            torch.cuda.synchronize(); t2 = time.time()
            vid = FI.run_pipeline(pipe, emb)[motion:]
            arr = vid.cpu().numpy().astype(np.uint8)
            t3 = time.time(); ms_emb.append((t2 - t1) * 1000); ms_gen.append((t3 - t2) * 1000)
            return arr

        warm = []
        for _ in range(3):
            tw = time.time(); chunk(np.zeros(sl * STEP, np.float32)); warm.append(round(time.time() - tw, 2))
        FI.get_base_data(pipe, cond_image_path_or_dir=face, base_seed=42, use_face_crop=True)   # fresh motion state, same shapes
        dq = deque([0.0] * cached, maxlen=cached); ms_emb.clear(); ms_gen.clear()
        n = int(np.ceil(len(track0) / (sl * STEP))); tr = np.pad(track0, (0, n * sl * STEP - len(track0)))
        ms, frames = [], []
        for k in range(n):
            tc = time.time(); f = chunk(tr[k * sl * STEP:(k + 1) * sl * STEP]); ms.append((time.time() - tc) * 1000)
            frames.append(f)
        fr = np.concatenate(frames, 0); H, W = fr.shape[1:3]
        vid = f"{out}/soulx_{tag}.v.mp4"; mp4 = f"{out}/soulx_{tag}.mp4"; wav = f"{out}/soulx_{tag}.wav"
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "25", "-i", "-",
                              "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", vid], stdin=subprocess.PIPE)
        p.stdin.write(np.ascontiguousarray(fr).tobytes()); p.stdin.close(); p.wait()
        with wave.open(wav, "wb") as ww:
            ww.setnchannels(1); ww.setsampwidth(2); ww.setframerate(SR)
            ww.writeframes((np.clip(tr[:len(fr) * STEP], -1, 1) * 32767).astype(np.int16).tobytes())
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", wav, "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", mp4])
        os.remove(vid)
        steady = sorted(ms[2:]) if len(ms) > 4 else sorted(ms)
        p50 = steady[len(steady) // 2]; p95 = steady[int(0.95 * (len(steady) - 1))]; chunk_ms = sl * 40
        res.update({"accepted": True, "motion_frames": motion, "slice_frames": sl, "chunk_ms": chunk_ms, "base_s": round(time.time() - tb, 1),
                    "warm_s": warm, "chunks": n, "render_ms_p50": round(p50, 1), "render_ms_p95": round(p95, 1), "render_ms_max": round(max(steady), 1),
                    "wav2vec_ms_p50": round(sorted(ms_emb)[len(ms_emb) // 2], 1), "gen_ms_p50": round(sorted(ms_gen)[len(ms_gen) // 2], 1),
                    "rtf_p95": round(p95 / chunk_ms, 3), "D_ms_p95": round(chunk_ms + p95), "D_ms_p50": round(chunk_ms + p50),
                    "first_chunk_ms": round(ms[0], 1), "out_wh": [int(W), int(H)], "frames": int(len(fr)), "mp4": os.path.basename(mp4),
                    "ms_all": [round(x) for x in ms]})
    except Exception as e:
        import traceback; traceback.print_exc()
        res.update({"accepted": False, "why": f"{type(e).__name__}: {str(e)[:300]}"})
    print("RESULT", json.dumps({k: res[k] for k in res if k != "ms_all"}), flush=True)
    json.dump(res, open(f"{out}/soulx_{tag}.json", "w"), indent=1)
    torch.cuda.empty_cache()
log("all done")
