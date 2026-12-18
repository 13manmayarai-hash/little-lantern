#!/usr/bin/env bash
# Downloads the CC0 Poly Haven assets used by build_mug.py into ./assets.
# (Poly Haven's API rejects Python's default client, so this uses curl.)
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p assets; cd assets
pick() { python3 -c "import json,sys; d=json.load(sys.stdin); print(d$1)"; }
curl -sSf https://api.polyhaven.com/files/brown_photostudio_02 | pick "['hdri']['2k']['hdr']['url']" | xargs curl -sSfo studio_2k.hdr
T=$(curl -sSf https://api.polyhaven.com/files/wood_table_001)
echo "$T" | pick "['Diffuse']['2k']['jpg']['url']" | xargs curl -sSfo wood_diff_2k.jpg
echo "$T" | pick "['Rough']['2k']['jpg']['url']"   | xargs curl -sSfo wood_rough_2k.jpg
echo "$T" | pick "['nor_gl']['2k']['jpg']['url']"  | xargs curl -sSfo wood_nor_gl_2k.jpg
ls -l
