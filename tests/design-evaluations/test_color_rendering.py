"""The "clipped" rendering of `dslib.color` checked against the pixels headless Chromium really paints.

Skipped when node, the playwright package or a browser is not available.
"""

import json
import shutil
import subprocess
import unittest
from pathlib import Path

from tests import helpers  # noqa: F401  (puts scripts/ on the path)
from dslib import color

HERE = Path(__file__).resolve().parent
UNAVAILABLE = 77
COLOURS = ["oklch(%g %g %d)" % (lightness / 20.0, chroma, hue)
           for lightness in range(2, 19, 2) for chroma in (0.05, 0.12, 0.2, 0.37) for hue in range(0, 360, 30)]


class ChromiumColourTests(unittest.TestCase):
    def test_clipped_rendering_matches_painted_pixels(self):
        node = shutil.which("node")
        if node is None:
            raise unittest.SkipTest("node is not installed")
        result = subprocess.run([node, str(HERE / "color_pixels.test.js"), json.dumps(COLOURS)], capture_output=True, encoding="utf-8", errors="replace", timeout=120)
        if result.returncode == UNAVAILABLE:
            raise unittest.SkipTest("playwright or its browser is not available: " + " ".join(result.stderr.split())[:300])
        self.assertEqual(result.returncode, 0, result.stderr)
        outside = 0
        for text, pixel in zip(COLOURS, json.loads(result.stdout)):
            parsed = color.parse_color(text)
            outside += color.out_of_srgb(parsed)
            clipped = color.renderings(parsed)[1]
            worst = max(abs(round(channel * 255) - painted) for channel, painted in zip(clipped[:3], pixel))
            self.assertLessEqual(worst, 1, "%s: computed %s, Chromium painted %s" % (text, color.to_hex(clipped), pixel))
        self.assertGreater(outside, 50)  # the sample really exercises clipping


if __name__ == "__main__":
    unittest.main()
