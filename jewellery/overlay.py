"""Adds on-screen labels to the rendered stills using the palette in style.json.

  python3 overlay.py renders/ final/

wide/detail: "DRAMATISED RECONSTRUCTION" tag (required honesty label for a real-case recreation).
plan:        the same tag plus a legend for the coloured markers.
Font: DejaVu Sans Bold (swap FONT for the channel's brand font).
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, DST = sys.argv[1], sys.argv[2]
os.makedirs(DST, exist_ok=True)
S = json.load(open(os.path.join(HERE, "style.json")))
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
hexc = lambda k: "0x" + S[k].lstrip("#")

def tag():
    return (f"drawbox=x=48:y=44:w=610:h=58:color=black@0.55:t=fill,"
            f"drawbox=x=48:y=44:w=10:h=58:color={hexc('accent')}:t=fill,"
            f"drawtext=fontfile={FONT}:text='DRAMATISED RECONSTRUCTION':x=76:y=60:fontsize=30:fontcolor={hexc('text')}")

def legend():
    y = 1080 - 150
    return (f"drawbox=x=48:y={y}:w=470:h=110:color=black@0.55:t=fill,"
            f"drawbox=x=70:y={y + 22}:w=26:h=26:color={hexc('accent')}:t=fill,"
            f"drawtext=fontfile={FONT}:text='1-4  Posing as officers':x=112:y={y + 22}:fontsize=26:fontcolor={hexc('text')},"
            f"drawbox=x=70:y={y + 64}:w=26:h=26:color={hexc('secondary')}:t=fill,"
            f"drawtext=fontfile={FONT}:text='5-9  Store staff':x=112:y={y + 64}:fontsize=26:fontcolor={hexc('text')}")

for shot in ("wide", "lineup", "detail", "plan"):
    src = os.path.join(SRC, f"{shot}.png")
    if not os.path.exists(src): continue
    vf = tag() + ("," + legend() if shot == "plan" else "")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-vf", vf, os.path.join(DST, f"{shot}.png")], check=True)
    print("wrote", os.path.join(DST, f"{shot}.png"))
