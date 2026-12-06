# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 Pawel Pajor

"""Round trip: images -> dots-encode -> dots-codec reader.

Runs the installed command, from the environment of this Python.
Run from this directory:  .venv/bin/python -m unittest
"""

import importlib.metadata
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import dots
from PIL import Image

EXAMPLE = Path(__file__).resolve().parent / "example"
GIF = EXAMPLE / "heart.gif"
STILLS = sorted((EXAMPLE / "heart_frames").glob("frame???.png"))


def expected_blocks(image):
    """Rows of cell values, written out from PIX-1 independently of dotslib."""
    image = image.convert("L")
    width, height = image.size
    columns, rows = -(-width // 2), -(-height // 4)
    on = lambda x, y: x < width and y < height and image.getpixel((x, y)) >= 128
    return [
        [
            sum(1 << (dy * 2 + dx) for dy in range(4) for dx in range(2) if on(2 * cx + dx, 4 * cy + dy))
            for cx in range(columns)
        ]
        for cy in range(rows)
    ]


def load(path):
    with Image.open(path) as image:
        return image.copy()


def read_blocks(path):
    """The header and the block layer after each frame of a DOTS file."""
    with open(path, "rb") as f:
        reader = dots.Reader(f)
        composer = dots.Composer(reader.header)
        layers = []
        for frame in reader:
            composer.apply(frame)
            layers.append([[cell.block for cell in row] for row in composer.rows()])
    return reader.header, layers


def run(*args, check=True):
    command = Path(sys.executable).parent / "dots-encode"
    return subprocess.run([str(command), *args], check=check, capture_output=True)


class RoundTrip(unittest.TestCase):
    """The heart example: an animated GIF and the same frames as PNG stills.

    The expected cells come from the stills, so the GIF test also checks
    that both inputs give the same stream.
    """

    def setUp(self):
        self.dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.out = self.dir / "out.dots"
        self.frames = [load(path) for path in STILLS]

    def check(self, frames, frame_rate=10):
        header, layers = read_blocks(self.out)
        self.assertEqual((header.columns, header.rows), (8, 4))
        self.assertEqual(header.version, dots.Version(0, 2, 0))
        self.assertEqual(header.frame_rate, frame_rate)
        self.assertEqual(layers, [expected_blocks(f) for f in frames])

    def test_animated(self):
        run(str(GIF), "-o", str(self.out), "--frame-rate", "10")
        self.check(self.frames)

    def test_still(self):
        run(str(STILLS[0]), "-o", str(self.out))  # the default frame rate
        self.check(self.frames[:1], frame_rate=15)

    def test_series(self):
        run("-o", str(self.out), "--frame-rate", "10", *map(str, reversed(STILLS)))
        self.check(self.frames)

    def test_default_output(self):
        gif = self.dir / "heart.gif"
        gif.write_bytes(GIF.read_bytes())
        run(str(gif))
        self.assertTrue((self.dir / "heart.dots").exists())

    def test_frame_rate_range(self):
        for rate in ("0", "121"):
            result = run(str(GIF), "-o", str(self.out), "--frame-rate", rate, check=False)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"--frame-rate must be in 1..120", result.stderr)
        self.assertFalse(self.out.exists())

    def test_version(self):
        result = run("--version")
        self.assertEqual(result.stdout.decode().strip(),
                         f"dots-encode {importlib.metadata.version('dots-encode')}")

    def test_series_needs_output(self):
        result = run(*map(str, STILLS), check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"-o is required", result.stderr)


if __name__ == "__main__":
    unittest.main()
