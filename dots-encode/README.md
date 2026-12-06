<!--
SPDX-License-Identifier: MIT OR Apache-2.0
Copyright (c) 2026 Pawel Pajor
-->

# dots-encode

Turns an animated GIF, a still image or a numbered series of images
into a [DOTS](https://github.com/PawelPajor/dots-stream) stream: an
animation on a grid of cells with eight dots each, the shape of a
Braille cell. Every pixel becomes one dot, on or off.

## TL;DR

```sh
pipx install "git+https://github.com/PawelPajor/dots-scripts#subdirectory=dots-encode"
git clone https://github.com/PawelPajor/dots-scripts
cd dots-scripts/dots-encode/example

dots-encode heart.gif --frame-rate 5                          # writes heart.dots
dots-encode -o heart2.dots --frame-rate 5 heart_frames/frame???.png
```

The first reads an animated GIF frame by frame; the second builds the
same stream from a series of PNG stills. To watch either, open it in VS
Code with [DOTS Viewer](https://github.com/PawelPajor/dots-vscode-viewer).

## Install

Needs Python 3.12 or later, and `git` (a dependency is installed from
GitHub). Either of:

```sh
pipx install "git+https://github.com/PawelPajor/dots-scripts#subdirectory=dots-encode"
uv tool install "git+https://github.com/PawelPajor/dots-scripts#subdirectory=dots-encode"
```

puts the command `dots-encode` on your `PATH`, in an environment of its
own. `pip install` with the same argument works in an environment you
manage yourself. Tested on Linux and macOS with Python 3.12 and 3.14.

## Usage

```sh
dots-encode INPUT [-o OUTPUT.dots] [options]
dots-encode -o OUTPUT.dots dir/frame???.png [options]
```

**One input** is read frame by frame: an animated image (GIF, WebP,
APNG, ...) gives one DOTS frame per frame, a still image a single one.
Any format Pillow reads will do. The output defaults to the input with
the suffix `.dots`.

**Several inputs** are a series, one frame per file, and `-o` is
required. Give them as a shell pattern, one `?` per digit of a counter:

```sh
dots-encode -o anim.dots frames/frame???.png
```

The files are ordered by their counter, whatever the order of the
arguments. The counter may start anywhere and have gaps. Every file must
have the same name before the counter, the same number of digits, and
the same image size:

```
frame000.png frame001.png frame002.png     ok
frame007.png frame008.png frame012.png     ok
frame000.png frame00a.png                  error: no counter
frame000.png frame_01.png                  error: name differs
frame000.png frame01.png                   error: digit count differs
```

Only the file names are compared, so keep a series in one directory.

`dots-encode` prints nothing on success and overwrites an existing
output. On failure it prints one line naming the cause, writes nothing,
and exits with 1 (2 for invalid options). `dots-encode --help` lists
the options; `dots-encode --version` prints the version.

### Options

| Option              | Meaning                                                                                       |
|---------------------|-----------------------------------------------------------------------------------------------|
| `-o`, `--output`    | Output file. Default for one input: the input with the suffix `.dots`. Required for a series. |
| `--threshold 0-255` | A pixel is on at or above this brightness. Default 128.                                       |
| `--dither`          | `none` (default) uses the threshold. `bayer2x4` or `bayer4x4` render shades as dot patterns.  |
| `--invert`          | Swap on and off: dark pixels become dots.                                                     |
| `--frame-rate HZ`   | Frames per second, 1 to 120, stored in the stream. Default 15.                                |

`--threshold` and `--dither bayer…` exclude each other. A stream
has one frame rate; the frame durations of a GIF, which can differ from
frame to frame, are not read.

### Size

Every pixel is a dot, so a 160×96 image gives a grid of 80×24 cells.
There is no resizing; scale the input first, for example with
ImageMagick:

```
magick big.gif -coalesce -resize 160x small.gif
```

## Details

- The grid is ceil(width / 2) columns by ceil(height / 4) rows. Missing
  pixels at the right and bottom edges are off.
- Brightness is 0.299 R + 0.587 G + 0.114 B of the 8-bit RGB value,
  scaled by alpha. Transparent pixels are therefore black, and with
  `--invert` they become on.
- Image modes: `1`, `L`, `LA`, `P`, `RGB`, `RGBA` and 16-bit grayscale
  (`I;16`, scaled to 8 bits by value / 257, rounded). Any other mode is
  an error.
- Ordered dithering uses a fixed matrix tiled from the top-left pixel.
  A pixel's result depends only on its own value and position, so
  unchanged pixels stay unchanged between frames. `bayer2x4` is one
  cell in size.
- The stream is DOTS format version 0.2, written with the Python port
  of [dots-codec](https://github.com/PawelPajor/dots-codec). Each frame
  stores only the cells that changed; the first frame is stored against
  the all-0x00 initial state (CMP-1).
- Runs never wrap rows. Within a row the smallest encoding is chosen,
  which can include re-sending unchanged cells when that is cheaper than
  starting a new run. This search is quadratic in the number of changed
  cells close together in a row; large inputs are untested.
- No text layer is written; every frame carries an empty one.

## Development

From this directory:

```
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/python -m unittest
```

`dots_encode.py` is the command, `dotslib.py` the conversion.
`test_roundtrip.py` converts the heart example and reads the result back
with dots-codec, cell by cell.

---

<a href="https://github.com/PawelPajor/dots-stream/blob/main/logo/README.md">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/PawelPajor/dots-stream/main/logo/dots-logo-dark.svg">
    <img alt="Logo" src="https://raw.githubusercontent.com/PawelPajor/dots-stream/main/logo/dots-logo-light.svg">
  </picture>
</a>
