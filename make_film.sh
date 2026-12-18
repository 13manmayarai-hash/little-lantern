#!/usr/bin/env bash
# Renders "Little Lantern" end to end: frames -> score -> little_lantern.mp4
#
# Default: Blender 5.3.1 as the `bpy` Python module (pip install bpy==5.3.1 numpy, Python 3.13).
#   PYTHON=path/to/python ./make_film.sh
# Alternative: a Blender application on PATH (4.0+):
#   USE_BLENDER_APP=1 ./make_film.sh
# Needs ffmpeg in both cases.
set -euo pipefail
cd "$(dirname "$0")"
PYTHON="${PYTHON:-python3}"
SAMPLES="${SAMPLES:-32}"
RES="${RES:-960x540}"
ARGS=(-- --out renders --frames 1-480 --samples "$SAMPLES" --res "$RES" --save-blend little_lantern.blend)

if [[ "${USE_BLENDER_APP:-0}" == 1 ]]; then
  blender -b -P build_scene.py "${ARGS[@]}"
else
  "$PYTHON" build_scene.py "${ARGS[@]}"
fi

"$PYTHON" score.py score_dry.wav
ffmpeg -loglevel error -y -i score_dry.wav \
  -af "highpass=f=60,aecho=0.8:0.7:60|113|167:0.35|0.25|0.18,lowpass=f=9000,loudnorm=I=-18:TP=-2" -ar 48000 score.wav
rm -f score_dry.wav

# Builds without OpenImageDenoise (e.g. Ubuntu's apt Blender) leave grain: set VIDEO_DENOISE=1 for a light hqdn3d pass.
VF="format=yuv420p"
[[ "${VIDEO_DENOISE:-0}" == 1 ]] && VF="hqdn3d=2:1.5:4:3,$VF"
ffmpeg -loglevel error -y -framerate 24 -i renders/frame_%04d.png -i score.wav \
  -vf "$VF" -c:v libx264 -preset slow -crf 18 \
  -c:a aac -b:a 192k -shortest -movflags +faststart little_lantern.mp4
echo "Done: little_lantern.mp4"
