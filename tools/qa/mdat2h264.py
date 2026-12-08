#!/usr/bin/env python3
# rebuild an annex-b H.264 stream from an UNFINALIZED ffmpeg/libx264 mp4 (mdat of 4-byte-length NALs, no moov):
# SPS/PPS taken from a reference file encoded with the same x264 settings.
import sys, struct, subprocess
src, ref, out = sys.argv[1:4]
r = subprocess.run(['ffmpeg', '-v', 'error', '-i', ref, '-c', 'copy', '-bsf:v', 'h264_mp4toannexb', '-f', 'h264', '-'], capture_output=True).stdout
nals = [n for n in r.split(b'\x00\x00\x00\x01') if n]
hdr = b''.join(b'\x00\x00\x00\x01' + n for n in nals if (n[0] & 0x1f) in (7, 8))
b = open(src, 'rb').read(); i = 48; o = [hdr]; n = 0   # ftyp 32 + free 8 + mdat header 8 (size 0 = to the end)
while i + 4 <= len(b):
    L = struct.unpack('>I', b[i:i + 4])[0]
    if L <= 0 or i + 4 + L > len(b): break
    o.append(b'\x00\x00\x00\x01' + b[i + 4:i + 4 + L]); i += 4 + L; n += 1
open(out, 'wb').write(b''.join(o)); print('nals', n, 'bytes used', i, 'of', len(b))
