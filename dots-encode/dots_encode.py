#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 Pawel Pajor

"""dots-encode: convert images to a DOTS stream (format version 0.2).

    dots-encode INPUT [-o OUTPUT.dots] [options]
    dots-encode -o OUTPUT.dots dir/frame???.png [options]

One input is read frame by frame: an animated image gives one DOTS frame
per image frame, a still image one. Several inputs are a numbered series,
what the shell pattern [name]???.[ext] expands to, with one or more ?
standing for the digits of a zero-led counter; each file is one frame, in
counter order, and -o is required. Silent on success.
"""

import argparse
import importlib.metadata
import re
from pathlib import Path

from PIL import Image, ImageSequence

import dotslib


def order_by_counter(paths):
    """Check the names against [name][counter].[ext] and return the paths sorted by counter."""
    parsed = []
    for path in paths:
        m = re.fullmatch(r"(.*?)([0-9]+)", path.stem)  # counter = trailing digits of the stem
        if m is None:
            raise dotslib.ConversionError(f"{path}: no counter before the extension")
        parsed.append((m[1], m[2], path))
    ref_name, ref_counter, ref_path = parsed[0]
    for name, counter, path in parsed:
        if name != ref_name:
            raise dotslib.ConversionError(f"{path}: name '{name}' differs from '{ref_name}' of {ref_path}")
        if len(counter) != len(ref_counter):
            raise dotslib.ConversionError(
                f"{path}: {len(counter)} counter digits, {len(ref_counter)} in {ref_path}")
    return [path for _, _, path in sorted(parsed, key=lambda item: item[1])]


def series_frames(paths):
    """(label, image) for each file of a series; each file must hold one frame."""
    for path in paths:
        with Image.open(path) as im:
            if getattr(im, "n_frames", 1) != 1:
                raise dotslib.ConversionError(f"{path}: {im.n_frames} frames, expected a still image")
            yield str(path), im


def encode(args, options):
    if len(args.input) == 1:
        with Image.open(args.input[0]) as im:
            frames = ((f"frame {i}", frame) for i, frame in enumerate(ImageSequence.Iterator(im)))
            return dotslib.encode_frames(frames, *options)
    return dotslib.encode_frames(series_frames(order_by_counter(args.input)), *options)


def version():
    """The version of the installed package; pyproject.toml is the one place it is set."""
    try:
        return importlib.metadata.version("dots-encode")
    except importlib.metadata.PackageNotFoundError:
        return "unknown (not installed)"


def main():
    ap = argparse.ArgumentParser(prog="dots-encode", description="Convert images to a DOTS stream.")
    ap.add_argument("input", type=Path, nargs="+",
                    help="one image, read frame by frame, or a series named [name]NNN.[ext], e.g. dir/frame???.png")
    ap.add_argument("-o", "--output", type=Path,
                    help="default for one input: INPUT with suffix .dots; required for a series")
    dotslib.add_options(ap)
    ap.add_argument("--version", action="version", version=f"%(prog)s {version()}")
    args = ap.parse_args()
    if len(args.input) > 1 and args.output is None:
        ap.error("-o is required with several inputs")
    options = dotslib.options_from_args(ap, args)

    try:
        stream = encode(args, options)
        (args.output or args.input[0].with_suffix(".dots")).write_bytes(stream)
    except (dotslib.ConversionError, OSError) as e:
        raise SystemExit(f"{ap.prog}: {e}") from None


if __name__ == "__main__":
    main()
