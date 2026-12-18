---
name: blender-production
description: Build, render and deliver Blender scenes and animations in code (bpy 5.3.1, Cycles) to professional YouTube standards. Use for any Blender modelling, animation, product shot, render or video delivery task in this repo.
---

# Blender production: verified workflow

Everything here was tested in this repo's cloud sessions: a 4-core CPU container with no GPU. Re-check anything marked *measured* if the machine changes.

## Runtime

- **Use Blender 5.3.1 as the `bpy` module** (Python 3.13): `pip install bpy==5.3.1 numpy`. Run scripts with `python script.py -- --args`, not `blender -b -P`.
  - In the cloud environment it is preinstalled at `/home/user/realviz/.venv/bin/python`.
- The `bpy` module includes OpenImageDenoise. Check for it with `import _cycles; _cycles.with_openimagedenoise`.
- Ubuntu's `apt install blender` is **4.0.2 with no OIDN**. Use it only as a fallback, and expect grain.
- `download.blender.org` is blocked in the cloud environment. PyPI is allowed.
- **5.x API notes:**
  - `Material.use_nodes` and `World.use_nodes` are deprecated (always on). Guard them with `if bpy.app.version < (5,0,0)`.
  - The AgX look is `"AgX - Medium High Contrast"`. Look it up from the enum instead of hard-coding it.
  - `CUEW initialization failed` just means there is no CUDA. Ignore it.
- **GitHub Actions:** `actions/setup-python` 3.13, then `pip install bpy==5.3.1`, plus apt `libxrender1 libxi6 libxkbcommon0 libsm6 libgl1 libxxf86vm1 libxfixes3`. Verified working in `.github/workflows/render.yml`.

## Assets

- **Poly Haven** (CC0) is reachable through `api.polyhaven.com` and `dl.polyhaven.org`.
  - **Use curl.** The API returns 403 to Python's default urllib user agent.
  - Endpoints: `/assets?t=hdris|textures&c=<category>`, then `/files/<id>`. For textures, use keys `Diffuse`, `Rough` and `nor_gl` (Blender uses OpenGL normals).
  - See `realism/fetch_assets.sh`.
- Load roughness and normal maps as **Non-Color**.
- Before saving a `.blend` for a client, run `bpy.ops.file.pack_all()`, then re-open the file to check that every image reports `packed_file`.
- **Music:** the connected Epidemic Sound account can search but returns **FORBIDDEN on download**. Never use preview MP3s in a deliverable. Use a licensed track the client provides, or an original score (see `score.py`).

## Realism checklist (apply in this order)

1. **Real-world scale in metres.** Get real dimensions; for example, a mug is about 9.5 cm tall and 8 cm across.
2. **No perfectly sharp edges.** Use a bevel modifier, or round the profile points.
3. **Model from a profile where possible.** A Screw (lathe) modifier for round objects, bezier curves with bevel depth for handles and tubes, then Subdivision.
4. **Vary roughness** with noise or texture maps. Use Coat for glazes and varnish.
5. **PBR textures** (diffuse, roughness, normal) with box projection on object coordinates, scaled to real size.
6. **Light with an HDRI** plus one large soft area light as the key.
7. **Shoot like a real camera:** 50–85 mm for products, f/2.8–5.6, focus on the subject, rule of thirds.
8. **Cycles with OIDN and AgX.** Clamp indirect light around 10, and turn caustics off for speed.
9. **Small imperfections and supporting props**, such as coffee beans with their crease. Clean CG reads as fake.

## Process (never skip)

1. Render a **half-resolution, low-sample preview** of the key frames.
2. **Look at it** with the Read tool. For animation, build an ffmpeg `hstack`/`vstack` contact sheet of frames from every shot.
3. Fix what you see: framing, scale bugs, blown-out emission, darkness. Re-preview.
4. Only then run the full render, in the background, resumable (`use_overwrite=False`, `use_placeholder=True`).
5. After an interrupted render, delete 0-byte placeholder PNGs before resuming.
6. Watch the result before delivering: check frames, duration and the audio stream with ffprobe.

## Measured timings (4 cores, no GPU)

| Job | Time |
|---|---|
| 960×540, 32 spp, OIDN, simple scene | about 9 s per frame (480 frames ≈ 75 min) |
| 960×540, 48 spp, no OIDN (apt 4.0) | about 17 s per frame |
| 1920×1080 still, 256 spp, HDRI + PBR + DOF | about 9 min while another render shared the CPU |

## YouTube delivery spec

Match the creator's footage frame rate (24, 25, 30 or 60) and resolution. Default to 1920×1080, or 3840×2160 for 4K channels.

- **Video:** H.264 High profile, `yuv420p`, `-movflags +faststart`, progressive, square pixels.
- **Bitrate (SDR):** about 8 Mbps for 1080p at 24–30 fps, 12 Mbps at 60 fps; 35–45 Mbps for 4K at 24–30 fps, 53–68 Mbps at 60 fps. For masters, use CRF 16–18 instead.
- **Audio:** AAC-LC, 48 kHz, stereo, 384 kbps. Normalise to about −14 LUFS for a finished video, or leave headroom (about −18 LUFS, −2 dBTP) if the editor will mix it.
- **Thumbnails:** 1280×720 (16:9), JPG or PNG, under 2 MB.
- **Hand-off package:**
  - the final MP4
  - a ProRes or PNG sequence if their editor wants one
  - the packed `.blend`
  - the generating scripts
  - a credits/licence note for every asset (Poly Haven is CC0; music must be licensed to them)
- **Never fabricate** reviews, endorsements, metrics or real brands and logos in a deliverable unless the client supplies them and owns the rights.

## Repo map

- `build_scene.py`, `score.py`, `make_film.sh`: the Little Lantern animated short.
- `realism/build_mug.py`: realistic product-shot reference, with each technique tagged `[REALISM n]`.
- `realism/fetch_assets.sh`: downloads its CC0 assets.
