# vuvips

libvips for Vu, covering the most-used part of what [govips](https://github.com/davidbyttow/govips)
covers for Go. Add it to a program's `vu.pkg` with the `ffi` grant (`need ../vips ffi`), then `import vips`.
Building needs libvips (`brew install vips`, `apt install libvips-dev`).

```
import vips

fn main(ffi: Ffi) throws:
  vips.init(ffi)?
  let t = vips.thumbnail(ffi, "photo.jpg", 300, 300)?    # shrink-on-load
  let s = vips.sharpen(ffi, t, 0.5, 2.0, 3.0)?
  vips.save(ffi, s, "small.webp[Q=75]")?
  let bytes = vips.jpeg(ffi, s, 80, true)?               # encoded, metadata stripped
```

- Load and save: `load`, `load_bytes`, `save` (format from the suffix, options in brackets),
  `jpeg`, `png`, `webp`, `webp_lossless`, `avif` (bytes as a Str).
- Operations (each returns a new image): `thumbnail`, `thumbnail_bytes`, `thumbnail_image`, `resize`,
  `resize2`, `crop`, `smartcrop`, `rotate` (0/90/180/270), `autorotate`, `flip_horizontal`,
  `flip_vertical`, `to_srgb`, `to_grayscale`, `sharpen`, `blur`, `composite`, `embed`, `invert`,
  `modulate` (brightness and saturation multiply, hue in degrees; alpha kept), `strip`.
- Getters: `width`, `height`, `bands`, `format`, `interpretation`, `has_alpha`, `orientation`
  (EXIF, 1 when none), `average`.
- Errors: libvips's error buffer becomes the call's error (`vips: ...`).
- Memory: an `Image` is a handle with a drop function, so Vu calls `g_object_unref` exactly once
  when its owner goes; there is no `close()`. `live_images(ffi)` counts the images not yet freed, and
  `leak_check(ffi, true)` makes libvips list objects still alive at `shutdown`.
- Not thread-shared: like every extern function, these can't run inside a `par` loop. libvips itself
  uses its own worker threads for each operation.

The glue (`vips_glue.c`) declares the libvips prototypes it uses instead of including `vips/vips.h`,
so building needs no glib include paths; on macOS the compiler finds Homebrew's libraries in
/opt/homebrew/lib (or /usr/local/lib) for `link` lines.
