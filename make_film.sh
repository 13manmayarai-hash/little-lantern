#!/usr/bin/env bash
# Renders "Little Lantern" end to end: frames -> score -> little_lantern.mp4
# Needs: blender (4.0+), ffmpeg, python3 with numpy.
set -euo pipefail
cd "$(dirname "$0")"
SAMPLES="${SAMPLES:-48}"
RES="${RES:-960x540}"
blender -b -P build_scene.py -- --out renders --frames 1-480 --samples "$SAMPLES" --res "$RES" --save-blend little_lantern.blend
python3 score.py score_dry.wav
ffmpeg -loglevel error -y -i score_dry.wav \
  -af "highpass=f=60,aecho=0.8:0.7:60|113|167:0.35|0.25|0.18,lowpass=f=9000,loudnorm=I=-18:TP=-2" -ar 48000 score.wav
rm -f score_dry.wav
# light temporal denoise (this Blender build has no OIDN), then mux with the score
ffmpeg -loglevel error -y -framerate 24 -i renders/frame_%04d.png -i score.wav \
  -vf "hqdn3d=2:1.5:4:3,format=yuv420p" -c:v libx264 -preset slow -crf 18 \
  -c:a aac -b:a 192k -shortest -movflags +faststart little_lantern.mp4
echo "Done: little_lantern.mp4"
