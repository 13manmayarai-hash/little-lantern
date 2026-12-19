# Little Lantern

A 20-second animated short made entirely in code with **Blender 5.3.1** (Cycles, OpenImageDenoise) and an original synthesized score.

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

Go to **Actions → Render film → Run workflow**. You can set the samples and resolution. The workflow also runs on pushes that change the scene, score or pipeline; a newer push cancels a render already running. It installs Blender 5.3.1 as the `bpy` Python module from PyPI. When it finishes, download the `little-lantern` artifact from the run page.

## Render locally

Requires Python 3.13, ffmpeg, and Blender 5.3.1 as a Python module:

```bash
python3 -m pip install bpy==5.3.1 numpy
```

```bash
./make_film.sh
```

```bash
SAMPLES=64 RES=1920x1080 ./make_film.sh
```

To use an installed Blender application (4.0 or newer) instead of the module:

```bash
USE_BLENDER_APP=1 ./make_film.sh
```

Rendering can be resumed: frames already in `renders/` are skipped. To render a few test frames:

```bash
python3 build_scene.py -- --out test --frames 60,180,360 --samples 32
```

To open the scene in Blender without rendering:

```bash
python3 build_scene.py -- --frames none --save-blend little_lantern.blend
```

## Notes

Denoising is turned on automatically when the Blender build includes OpenImageDenoise, as official builds and the `bpy` module do. Ubuntu's apt package (Blender 4.0) lacks it. On such a build, set `VIDEO_DENOISE=1` to apply a light denoise during the encode instead.

## Realistic product shot (`realism/`)

![Ceramic mug on a wooden table, rendered in Blender 5.3.1](realism/mug_1080p.jpg)

A reference scene for realistic modelling: a glazed ceramic mug of coffee on a wooden table, with coffee beans. Each technique is tagged `[REALISM n]` in `realism/build_mug.py`: real-world scale, bevelled edges, lathe-profile modelling, roughness variation with a clear coat, PBR textures, HDRI lighting, an 85 mm f/4 camera, and AgX with denoising.

```bash
realism/fetch_assets.sh
```

```bash
python3 realism/build_mug.py -- --out mug.png --samples 256 --save-blend mug.blend
```

The HDRI and wood textures are CC0 from [Poly Haven](https://polyhaven.com). The saved `.blend` has them packed inside, so it opens on any machine.

## For Claude Code sessions

`.claude/skills/blender-production/SKILL.md` records the verified workflow: runtime, asset sources, realism checklist, render QA process, measured timings and YouTube delivery spec.

## Jewellery-store reconstruction test (`jewellery/`)

A test for dramatised true-crime reconstructions: a generic 1980s-style jewellery showroom during a fake "raid". It has four shots: a wide view from the entrance, the staff line-up, a close-up at a gold counter, and a top-down floor plan with numbered position markers. The chosen look is **noir** (`style_frames.py --style noir`): a dark room, hard cold light through the shopfront and haze. There are no real store names, logos or likenesses. The figures are generic MakeHuman bodies (or faceless mannequins with `--figures mannequin`), and positions are placeholders to be replaced with the channel's research.

- `style.json`: the colour palette (placeholder) that every shot reads from. Swap in the channel's hex colours.
- `build_store.py`: builds and renders the scene: real-scale room, sun through the shopfront, light haze, textured surfaces, period props.
- `mh_human.py`: builds posable human figures from MakeHuman 1.1 data (body shape, rig, skin, clothes, hair, eyes), with clothes recoloured from the palette.
- `style_frames.py`: relights a saved `store.blend` in the noir or diorama look, from the `wide`, `lineup` or `detail` camera.
- `overlay.py`: adds the "DRAMATISED RECONSTRUCTION" tag and the plan-view legend in the palette colours.
- `fetch_assets.sh`: downloads the CC0 Poly Haven textures and HDRI.

```bash
jewellery/fetch_assets.sh
```

```bash
python3 jewellery/build_store.py -- --out jewellery/renders --samples 128 --save-blend jewellery/store.blend
```

```bash
python3 jewellery/style_frames.py -- --blend jewellery/store.blend --style noir --cam lineup --out jewellery/renders/lineup.png --pct 100 --samples 96
```

```bash
python3 jewellery/overlay.py jewellery/renders jewellery/final
```

**MakeHuman data** is not in this repo. `mh_human.py` reads it from `MH_DATA` (default `/home/user/mhdata/x/usr/share/makehuman/data`). Get it from the Debian/Ubuntu `makehuman-data` package and unpack it with `dpkg-deb -x`. That package marks the data AGPL-3. Check the licence before commercial use of renders made with it.
