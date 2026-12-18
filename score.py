"""Original 20 s score for "Little Lantern", synthesized from scratch (no samples).
Writes score.wav (48 kHz stereo). Cues follow the film's frame timings at 24 fps."""
import numpy as np, wave, sys

SR, DUR = 48000, 20.5
t_all = np.arange(int(SR * DUR)) / SR
L = np.zeros_like(t_all); R = np.zeros_like(t_all)
rng = np.random.default_rng(3)

def hz(note):
    names = {"C": 0, "C#": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "Ab": 8, "A": 9, "Bb": 10, "B": 11}
    n, o = note[:-1], int(note[-1])
    return 440.0 * 2 ** ((names[n] + 12 * (o + 1) - 69) / 12)

def place(sig, start, pan=0.0, gain=1.0):
    i = int(start * SR); j = min(len(L), i + len(sig))
    s = sig[: j - i] * gain
    L[i:j] += s * np.sqrt(0.5 * (1 - pan)); R[i:j] += s * np.sqrt(0.5 * (1 + pan))

def bell(note, dur=2.5):
    f = hz(note); t = np.arange(int(SR * dur)) / SR
    env = np.exp(-t * 2.2) * np.minimum(1, t / 0.004)
    s = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 2.0 * t) * np.exp(-t * 4)
         + 0.18 * np.sin(2 * np.pi * f * 3.01 * t) * np.exp(-t * 7) + 0.08 * np.sin(2 * np.pi * f * 4.2 * t) * np.exp(-t * 10))
    return s * env

def pad(notes, start, dur, gain=0.12, attack=1.2, release=1.5):
    t = np.arange(int(SR * (dur + release))) / SR
    env = np.minimum(1, t / attack) * np.clip((dur + release - t) / release, 0, 1)
    s = np.zeros_like(t)
    for n in notes:
        f = hz(n)
        for det in (-0.12, 0.0, 0.12):      # slow chorus
            s += np.sin(2 * np.pi * f * (1 + det / 100) * t + rng.uniform(0, 6.28))
            s += 0.25 * np.sin(2 * np.pi * 2 * f * t + rng.uniform(0, 6.28))
    s *= env / (len(notes) * 3)
    place(s, start, pan=-0.25, gain=gain); place(s, start + 0.013, pan=0.25, gain=gain)

hop = lambda frame: frame / 24.0

# --- Shot 1 (0-5 s): dusk, Pip hops — warm C major pad, one plink per landing
pad(["C3", "G3", "B3", "E4"], 0.0, 5.0)
landings = [hop(6 + 21.2 * k) for k in range(1, 6)]
for tt, n in zip(landings, ["C5", "E5", "G5", "A5", "G5"]):
    place(bell(n, 1.6), tt, pan=-0.3, gain=0.22)
# --- Shot 2 (5-11 s): the wilted sprout — A minor, then F minor as the lantern dims
pad(["A2", "E3", "A3", "C4"], 5.0, 2.6)
pad(["F2", "C3", "Ab3", "C4"], 7.4, 2.4, gain=0.10)
for tt, n in [(6.0, "E5"), (6.9, "C5"), (7.8, "A4"), (8.6, "Ab4")]:
    place(bell(n, 2.5), tt, pan=0.2, gain=0.16)
# lantern flares (frame 232 ~ 9.7 s): rising swell into F major -> G
pad(["F2", "C3", "F3", "A3", "C4"], 9.4, 1.8, gain=0.16, attack=0.6)
pad(["G2", "D3", "G3", "B3", "D4"], 11.0, 1.6, gain=0.15, attack=0.4)
for k, n in enumerate(["C5", "D5", "E5", "G5"]):
    place(bell(n, 1.4), 9.7 + k * 0.28, pan=-0.2 + 0.13 * k, gain=0.14)
# --- Shot 3 (11-20.5 s): bloom, fireflies, happy hops — C major, arpeggios rising
pad(["C3", "G3", "C4", "E4", "B4", "D5"], 12.4, 7.0, gain=0.15, release=2.2)
arp = ["C5", "E5", "G5", "B5", "C6", "B5", "G5", "E5"]
for k in range(20):
    place(bell(arp[k % 8], 1.8), 12.5 + k * 0.25, pan=np.sin(k * 0.7) * 0.6, gain=0.11)
for k in range(28):  # firefly sparkles
    tt = 14.2 + k * 0.18 + rng.uniform(0, 0.08)
    place(bell(rng.choice(["E6", "G6", "C7", "D7"]), 0.9), tt, pan=rng.uniform(-0.8, 0.8), gain=0.045)
for tt, n in [(hop(398), "C6"), (hop(424), "E6")]:   # happy hop landings
    place(bell(n, 1.6), tt, gain=0.2)
place(bell("C5", 4.0), 18.6, gain=0.18); place(bell("G5", 4.0), 18.6, gain=0.12); place(bell("E6", 4.0), 18.65, gain=0.1)

# master fade-out and normalize
fade = np.clip((DUR - t_all) / 1.5, 0, 1); L *= fade; R *= fade
peak = max(np.abs(L).max(), np.abs(R).max()); L, R = L / peak * 0.8, R / peak * 0.8
out = (np.stack([L, R], 1) * 32767).astype("<i2")
with wave.open(sys.argv[1] if len(sys.argv) > 1 else "score_dry.wav", "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(out.tobytes())
