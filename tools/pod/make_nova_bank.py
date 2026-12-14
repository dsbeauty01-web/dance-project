#!/usr/bin/env python3
"""tools/pod/make_nova_bank.py - 2026-12-14 ALIVE BODY. Build Nova's MOTION BANK for the Ditto server (motion_bank.py):
one mp4 = her idle segments + her gesture clips, every one starting and ending on the SAME key frame (Kling 4, start frame =
end frame = media/bake-softcalm/start_square_1080.png), + bank.json.

    python3 tools/pod/make_nova_bank.py OUT_DIR name:kind:clip.mp4 [name:kind:clip.mp4 ...]
      kind = idle | gesture.  Clips must already be 1080x1080, 25 fps, mouth closed (bench/lips_pro/close_mouth_stable.py)
      and gated (head motion p95 <= 2.5 % of face, tools/lipcheck/gold_gate.py body).
Each segment is trimmed TAIL frames before its raw end so the scheduler can crossfade the junction over the clip's own tail."""
import json, os, subprocess, sys

TAIL = 5   # = DITTO_JUNCTION_XFADE default (motion_bank.py)


def nframes(p):
    return int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries", "stream=nb_read_frames",
                               "-of", "csv=p=0", p], capture_output=True, text=True).stdout.strip())


def main(out_dir, specs):
    os.makedirs(out_dir, exist_ok=True)
    segs, pos, lst = [], 0, os.path.join(out_dir, "concat.txt")
    with open(lst, "w") as f:
        for sp in specs:
            name, kind, clip = sp.split(":", 2); n = nframes(clip)
            f.write("file '%s'\n" % os.path.abspath(clip))
            segs.append({"name": name, "kind": kind, "start": pos, "end": pos + n - TAIL, "raw": [pos, pos + n]}); pos += n
    video = "nova_bank_square.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-an", "-r", "25", "-c:v", "libx264", "-crf", "14",
                    "-preset", "slow", "-pix_fmt", "yuv420p", "-g", "25", os.path.join(out_dir, video)], check=True)
    os.remove(lst)
    total = nframes(os.path.join(out_dir, video)); assert total == pos, (total, pos)
    bank = {"video": video, "fps": 25, "frames": total, "segments": segs,
            "aliases": {"hello": "wave", "nod": "listen", "laugh": "cheer", "win": "cheer"}}
    json.dump(bank, open(os.path.join(out_dir, "nova_bank_square.json"), "w"), indent=1)
    print(json.dumps(bank))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
