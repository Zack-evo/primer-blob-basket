# primer-blob-basket

A Primer-style blue blob flicks a three-pointer into an old outdoor hoop on
a thick half-court plate floating in the air.

Inspired by [Primer Blobs](https://www.youtube.com/@PrimerBlobs) on YouTube.

![primer-blob-basket demo](blob_basket_shot.gif)

## Demo

- Walkthrough video: [Building a Blender shot with DeepSeek Flash V4.1 (1214) — from one prompt](https://youtu.be/3_N9qYLEnBk)
- GIF: `blob_basket_shot.gif` (5 s, 800×450, 20 fps)
- Video: `blob_basket_shot.mp4` (5 s, 1280×720, 24 fps)

[![Watch the walkthrough](https://img.youtube.com/vi/3_N9qYLEnBk/hqdefault.jpg)](https://youtu.be/3_N9qYLEnBk)

## Render

Requires Blender (tested with Blender 5.3.1) and its bundled Eevee engine.
The script uses `--factory-startup` and needs no external textures.

```sh
# Quick preview stills -> preview/
blender -b --factory-startup --python basket_shot.py -- preview

# Full 120-frame animation -> frames/
blender -b --factory-startup --python basket_shot.py -- frames

# Encode frames to MP4
ffmpeg -y -framerate 24 -i frames/f_%04d.png -c:v libx264 -pix_fmt yuv420p \
  -crf 16 -movflags +faststart blob_basket_shot.mp4

# Encode MP4 to GIF
ffmpeg -y -i blob_basket_shot.mp4 -vf "fps=20,scale=800:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=160:stats_mode=diff[p];[s1][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle" -loop 0 blob_basket_shot.gif
```

## Scene contents

- **Blob**: metaball body converted to mesh, squash-and-stretch animation,
  eyes raycast onto its right-facing side (no mouth, per the Primer reference).
- **Basketball**: [Blendkit "Basketball" by Kin Chen](https://www.blendkit.com/asset-gallery-detail/bdda5c9d-c713-4bec-a046-29cd6427e23d/)
  (CC0), appended from `assets/blendkit_basketball.blend` and normalized to
  radius 0.32 m. With no arm modeled, the ball hovers beside the blob's waist
  and is flicked toward the hoop on frame 20.
- **Hoop**: procedurally modeled old outdoor hoop (weathered arched backboard
  with red trim and target, red rim, blue pole with sleeve and bolted base
  slab, wire net with a swish shape key), styled after
  [CGTrader "Old Basketball Hoop Low-poly PBR"](https://www.cgtrader.com/3d-models/sports/equipment/old-basketball-hoop-low-poly-pbr)
  by we3d1234.
- **Court**: beveled half-court wooden plate floating in the air with fine
  lengthwise wood panels and painted markings (half-court boundary and
  half-circle, key and lane marks, free-throw circle, three-point arc,
  restricted arc).
- **Shot**: the blob stands behind the three-point arc and flicks the ball
  into the hoop; the ball swishes on frame 60.
- **HUD**: camera-parented score text, `5 8` → `6 8` at the swish.

## Files

- `basket_shot.py` — builds the whole scene and renders previews or frames.
- `basket_shot.blend` — saved scene from the last render.
- `assets/blendkit_basketball.blend` — CC0 basketball asset.
- `blob_basket_shot.mp4`, `blob_basket_shot.gif` — final renders.

`frames/`, `preview/`, `*.blend1`, and `__pycache__/` are git-ignored.
