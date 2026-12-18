#!/usr/bin/env bash
# Downloads the CC0 Poly Haven assets used by build_store.py into ./assets (curl: the API rejects Python's urllib).
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p assets; cd assets
pick() { python3 -c "import json,sys; d=json.load(sys.stdin); print(d$1)"; }
curl -sSf https://api.polyhaven.com/files/wide_street_01 | pick "['hdri']['2k']['hdr']['url']" | xargs curl -sSfo street_2k.hdr
get() {  # texture, resolution
  T=$(curl -sSf "https://api.polyhaven.com/files/$1")
  for k in Diffuse Rough nor_gl; do
    url=$(echo "$T" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d.get('$k',{}).get('$2',{}).get('jpg',{}).get('url',''))")
    [[ -n "$url" ]] && curl -sSfo "$1_$k.jpg" "$url"
  done
}
get granite_tile 2k; get oak_veneer_01 2k
get beige_wall_001 1k; get grey_plaster 1k; get fabric_pattern_07 1k
ls -l
