#!/bin/bash
# tools/energy2_media.sh - Energy Dance 2 baked media (plan docs/NOVA-ENERGY-DANCE-REBUILD-PLAN-2026-12-06.md section 3).
# The intro = her baked voice (audio/energy2/intro.mp3, tools/energy2_voice.py) over a montage of her OWN dance video
# (media/nova-dance-along.mp4): a wave hello, then each move clip cut in on its word. No lips: the voice is "in the air"
# over the dancing body (CONTEXT.md phase machine: game voice in the air, lips only on the calm body) - see the build doc.
# Word times: whisper-1 word timestamps + ffmpeg silencedetect -35 dB on intro.mp3 (2026-12-06, measured):
#   "Swing" 4.35-4.91, "Go low" 5.48-6.18, "And" 6.78-7.31, "Sky" 7.53-8.18, "Let's go" 8.55-9.42, end 9.67.
# A pause is added after "Swing" (+0.45 s) and after "Go low" (+0.30 s) so each move clip shows ~1.5 s (plan 3: "1.5 s move clips").
# Shots (seconds of nova-dance-along.mp4, picked on contact sheets 2026-12-06): wave 145.0-147.0, dance 140.0-142.35,
# SWING from 28.2 (her swing onset on media/nova-dance-ref.json), GO LOW from 34.6 (onset), SKY from 102.85 (arms up 103.6),
# LET'S GO 143.3-. Output: media/energy2-intro.mp4 (+ media/energy2-intro.json: the card times), media/energy2-outro.mp4
# (her wave 144.6-149.6, silent; the outro line is played over it), media/energy2-poster.jpg.
set -e
cd "$(dirname "$0")/.."
S=media/nova-dance-along.mp4; T=$(mktemp -d)
A=audio/energy2/intro.mp3
ffmpeg -loglevel error -y -i $A -af "atrim=0:4.91,asetpts=PTS-STARTPTS" $T/a1.wav
ffmpeg -loglevel error -y -i $A -af "atrim=4.91:6.20,asetpts=PTS-STARTPTS" $T/a2.wav
ffmpeg -loglevel error -y -i $A -af "atrim=6.20,asetpts=PTS-STARTPTS" $T/a3.wav
ffmpeg -loglevel error -y -f lavfi -i anullsrc=r=44100:cl=mono -t 0.45 $T/s1.wav
ffmpeg -loglevel error -y -f lavfi -i anullsrc=r=44100:cl=mono -t 0.30 $T/s2.wav
ffmpeg -loglevel error -y -f lavfi -i anullsrc=r=44100:cl=mono -t 0.60 $T/s3.wav
ffmpeg -loglevel error -y -i $T/a1.wav -i $T/s1.wav -i $T/a2.wav -i $T/s2.wav -i $T/a3.wav -i $T/s3.wav \
  -filter_complex "[0][1][2][3][4][5]concat=n=6:v=0:a=1" -ar 44100 -ac 1 $T/voice.wav
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $T/voice.wav)
# shots: start-in-source and length; the new word times = old + 0.45 after Swing, + 0.75 after Go low
#   0.00 wave(2.0) | 2.00 dance(2.35) | 4.35 SWING(1.58) | 5.93 LOW(1.60) | 7.53 SKY(1.77) | 9.30 GO(rest)
seg(){ ffmpeg -loglevel error -y -ss $1 -i $S -t $2 -an -vf "fps=30,scale=1280:720,setsar=1" -c:v libx264 -preset veryfast -crf 18 $T/$3.mp4; }
seg 145.0 2.00 v1; seg 140.0 2.35 v2; seg 28.2 1.58 v3; seg 34.6 1.60 v4; seg 102.85 1.77 v5
REST=$(python3 -c "print(round($DUR-9.30,3))"); seg 143.3 $REST v6
printf "file '%s'\n" $T/v1.mp4 $T/v2.mp4 $T/v3.mp4 $T/v4.mp4 $T/v5.mp4 $T/v6.mp4 > $T/list.txt
ffmpeg -loglevel error -y -f concat -safe 0 -i $T/list.txt -i $T/voice.wav -map 0:v -map 1:a -c:v libx264 -preset slow -crf 23 \
  -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart -shortest media/energy2-intro.mp4
cat > media/energy2-intro.json <<JSON
{ "src": "media/energy2-intro.mp4", "made_by": "tools/energy2_media.sh", "dur": $DUR,
  "cards": [ { "at": 4.35, "move": "swing", "word": "SWING!" }, { "at": 5.93, "move": "low", "word": "GO LOW!" },
             { "at": 8.28, "move": "sky", "word": "SKY!" }, { "at": 9.30, "move": "go", "word": "LET'S GO!" } ] }
JSON
ffmpeg -loglevel error -y -ss 144.6 -i $S -t 5.0 -an -vf "fps=30,scale=1280:720" -c:v libx264 -preset slow -crf 23 -pix_fmt yuv420p -movflags +faststart media/energy2-outro.mp4
ffmpeg -loglevel error -y -ss 145.6 -i $S -frames:v 1 -vf "scale=1280:720" -q:v 3 media/energy2-poster.jpg
rm -rf $T; ls -la media/energy2-*
