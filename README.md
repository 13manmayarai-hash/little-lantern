# Little Lantern

A 20-second animated short made entirely in code with Blender (Cycles) and an original synthesized score.

At dusk, a small lantern robot hops across a field to a wilted sprout. It leans in and shines its lantern brighter. The sprout straightens, grows, and blooms into a glowing flower that releases fireflies into the night sky.

| Shot | Frames | Time | What happens |
|---|---|---|---|
| 1 — Wide | 1–120 | 0–5 s | The robot hops across the field (squash & stretch) |
| 2 — Close | 121–264 | 5–11 s | It finds the wilted sprout, dims, then leans in and flares its lantern |
| 3 — Crane | 265–480 | 11–20 s | The flower blooms, fireflies rise, happy hops, camera cranes up to the stars |

## Files

- `build_scene.py`: builds the whole scene, animation, cameras and render settings, then renders.
- `score.py`: synthesizes the original music (no samples) timed to the film's cues.
- `make_film.sh`: full pipeline: frames → score → `little_lantern.mp4`.
- `.github/workflows/render.yml`: renders the film on GitHub Actions and uploads the MP4 and `.blend` as an artifact.

## Render on GitHub

Go to **Actions → Render film → Run workflow**. You can set the samples and resolution. The workflow also runs on pushes that change the scene, score or pipeline. When it finishes, download the `little-lantern` artifact from the run page.

At the default 960×540 and 48 samples, a 4-core CPU machine took about 17 s per frame, so about 2¼ hours for all 480 frames. The job timeout is 350 minutes.

## Render locally

Requires Blender 4.0+, ffmpeg, and Python 3 with numpy.

```bash
./make_film.sh
```

```bash
SAMPLES=128 RES=1920x1080 ./make_film.sh
```

Rendering can be resumed: frames already in `renders/` are skipped. To render a few test frames:

```bash
blender -b -P build_scene.py -- --out test --frames 60,180,360 --samples 32
```

To open the scene in Blender without rendering:

```bash
blender -b -P build_scene.py -- --frames none --save-blend little_lantern.blend
```

## Notes

Ubuntu's Blender package is built without the OpenImageDenoise denoiser, so `make_film.sh` applies a light temporal denoise (`hqdn3d`) during the encode. With an official Blender build from blender.org, you can enable `use_denoising` in `build_scene.py` instead.
