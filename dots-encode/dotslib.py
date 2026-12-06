# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 Pawel Pajor

"""dotslib: functionality used by dots_encode.

Converts frames to a DOTS stream (format version 0.2), written with the
Python port of dots-codec (package dots). Each frame is stored
as the difference to the previous state; the first frame is stored against
the all-0x00 initial state (CMP-1). No text layer is written. The header
frame-rate is set by --frame-rate; per-frame durations are not represented.
"""

import io
import math

import dots
import numpy as np

# PIX-1: pixel n of a 2x4 block (2 wide, 4 high) is bit n, row-major.
PIXEL_BITS = 1 << np.arange(8, dtype=np.int64)

# Ordered-dither threshold ranks, indexed [y][x]. The 2x4 matrix is exactly
# one cell, so the 8 pixels of every cell get 8 different thresholds: a flat
# area of level k/8 gives k pixels on per cell, and mid-grey is a checkerboard.
# It is the Bayer construction (bit-interleaved x^y and y) applied to 1 bit of
# x and 2 bits of y, then ranked to 0..7.
BAYER_2X4 = np.array([[0, 4], [6, 2], [1, 5], [7, 3]])
BAYER_4X4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])
DITHER = {"none": None, "bayer2x4": BAYER_2X4, "bayer4x4": BAYER_4X4}

# Image modes that Pillow converts to RGBA correctly (8 bits per channel).
# "I;16" (16-bit grayscale) is handled separately; every other mode is refused.
RGBA_MODES = ("1", "L", "LA", "P", "RGB", "RGBA")

# Luminance is kept in exact integers: (299 R + 587 G + 114 B) * A, which is
# 0 .. FULL, with FULL = 255 * 255000.
FULL = 255 * 255000


class ConversionError(Exception):
    """The input cannot be converted. The message names the cause."""


# ---------------------------------------------------------------------------
# Command-line options
# ---------------------------------------------------------------------------

def add_options(ap):
    ap.add_argument("--dither", choices=DITHER, default="none",
                    help="ordered dither with a fixed matrix, so static areas stay static between frames")
    ap.add_argument("--threshold", type=int, metavar="0-255",
                    help="pixel is on at or above this luminance (default 128); only with --dither none")
    ap.add_argument("--invert", action="store_true",
                    help="swap on and off; transparent pixels are black before this, so they become on")
    ap.add_argument("--frame-rate", type=int, default=15, metavar="HZ",
                    help="frames per second, 1 to 120 (default 15)")


def options_from_args(ap, args):
    """Validate the options added by add_options; returns (threshold, matrix, invert, frame_rate)."""
    if args.threshold is not None:
        if args.dither != "none":
            ap.error("--threshold cannot be combined with --dither")
        if not 0 <= args.threshold <= 255:
            ap.error("--threshold must be in 0..255")
    threshold = 128 if args.threshold is None else args.threshold
    if not 1 <= args.frame_rate <= 120:
        ap.error("--frame-rate must be in 1..120")
    return threshold, DITHER[args.dither], args.invert, args.frame_rate


# ---------------------------------------------------------------------------
# Encoded sizes, for planning runs
# ---------------------------------------------------------------------------

def leb128_len(value):
    """Octets of value as a leb128."""
    return max(1, (value.bit_length() + 6) // 7)


# ---------------------------------------------------------------------------
# Image -> blocks
# ---------------------------------------------------------------------------

def _rgba(frame):
    """int64 array (height, width, 4) of 8-bit R, G, B, A."""
    if frame.mode == "I;16":
        gray = (np.asarray(frame, dtype=np.int64) + 128) // 257  # 0..65535 -> 0..255, rounded
        return np.stack([gray, gray, gray, np.full_like(gray, 255)], axis=-1)
    if frame.mode not in RGBA_MODES:
        raise ConversionError(f"unsupported image mode {frame.mode}")
    return np.asarray(frame.convert("RGBA"), dtype=np.int64)


def frame_to_bits(frame, threshold, matrix, invert):
    """bool array (height, width), True = pixel on. Transparent counts as black."""
    a = _rgba(frame)
    lum = (299 * a[..., 0] + 587 * a[..., 1] + 114 * a[..., 2]) * a[..., 3]
    if matrix is None:
        bits = lum >= threshold * 255000
    else:
        h, w = lum.shape
        mh, mw = matrix.shape
        tiled = np.tile(matrix, (-(-h // mh), -(-w // mw)))[:h, :w]
        bits = lum * (2 * matrix.size) >= (2 * tiled + 1) * FULL
    return ~bits if invert else bits


def bits_to_blocks(bits, columns, rows):
    """Pack pixels into a (rows, columns) uint8 array, padding with off pixels."""
    padded = np.zeros((rows * 4, columns * 2), dtype=bool)
    padded[:bits.shape[0], :bits.shape[1]] = bits
    cells = padded.reshape(rows, 4, columns, 2).transpose(0, 2, 1, 3)
    return (cells.reshape(rows, columns, 8) * PIXEL_BITS).sum(axis=2).astype(np.uint8)


# ---------------------------------------------------------------------------
# Delta encoding
# ---------------------------------------------------------------------------

def best_partition(cols, y_len):
    """Cheapest split of sorted changed columns into runs (inclusive pairs).

    A run covers every cell from its first to its last column, so unchanged
    cells inside it are re-sent. Cost is the exact encoded size.
    """
    n = len(cols)
    best = [0] * (n + 1)
    parent = [0] * (n + 1)
    for i in range(1, n + 1):
        cost_i = None
        for j in range(i):
            count = cols[i - 1] - cols[j] + 1
            cost = best[j] + 1 + leb128_len(cols[j]) + y_len + leb128_len(count) + count
            if cost_i is None or cost < cost_i:
                cost_i, parent[i] = cost, j
        best[i] = cost_i
    runs = []
    i = n
    while i > 0:
        runs.append((cols[parent[i]], cols[i - 1]))
        i = parent[i]
    runs.reverse()
    return runs


def plan_row(changed, y, max_header):
    """Runs for one row. Changed cells separated by at least max_header
    unchanged cells are never joined (splitting there always pays), which only
    bounds the search; the plan stays minimal."""
    y_len = leb128_len(y)
    runs = []
    start = 0
    for i in range(1, len(changed) + 1):
        if i == len(changed) or changed[i] - changed[i - 1] - 1 >= max_header:
            runs.extend(best_partition(changed[start:i], y_len))
            start = i
    return runs


def block_runs(prev, cur):
    """The runs that turn the block layer prev into cur."""
    rows, columns = cur.shape
    max_header = 1 + leb128_len(columns - 1) + leb128_len(rows - 1) + leb128_len(columns)
    runs = []
    for y in range(rows):
        changed = np.flatnonzero(prev[y] != cur[y]).tolist()
        if not changed:
            continue
        for first, last in plan_row(changed, y, max_header):
            runs.append(dots.BlockRun(dots.Position(first, y), cur[y, first:last + 1].tobytes()))
    return runs


def encode_stream(frames, frame_rate):
    rows, columns = frames[0].shape
    header = dots.Header(columns=columns, rows=rows, frame_rate=frame_rate)
    out = io.BytesIO()
    try:
        with dots.Writer(out, header) as writer:
            prev = np.zeros((rows, columns), dtype=np.uint8)
            for cur in frames:
                writer.write(dots.Frame(blocks=block_runs(prev, cur)))
                prev = cur
    except dots.Error as e:
        raise ConversionError(f"refused by dots-codec: {e}") from None
    return out.getvalue()


def encode_frames(frames, threshold, matrix, invert, frame_rate):
    """Encode (label, image) pairs as a DOTS stream and return its bytes.

    The grid comes from the first image; every other image must have the same
    size. Images are consumed one at a time and only their blocks are kept.
    Raises ConversionError, prefixed with the label of the offending image.
    """
    blocks = []
    size = None
    for label, frame in frames:
        if size is None:
            size = frame.size
            columns, rows = math.ceil(size[0] / 2), math.ceil(size[1] / 4)
        elif frame.size != size:
            raise ConversionError(f"{label}: size {frame.size[0]}x{frame.size[1]}, "
                                  f"expected {size[0]}x{size[1]}")
        try:
            bits = frame_to_bits(frame, threshold, matrix, invert)
        except ConversionError as e:
            raise ConversionError(f"{label}: {e}") from None
        blocks.append(bits_to_blocks(bits, columns, rows))
    if not blocks:
        raise ConversionError("no frames")
    return encode_stream(blocks, frame_rate)
