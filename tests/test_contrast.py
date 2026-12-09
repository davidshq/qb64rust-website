"""The text and background colors of static/site.css meet WCAG 2.1 AA: a contrast ratio of 4.5 to 1.

Each pair the pages use is listed below, by the CSS variable or the fixed color of each side. Run this file
alone to see every ratio: python -m unittest tests.test_contrast -v
"""

import re
import unittest
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "static" / "site.css").read_text(encoding="utf-8")


def variables(block):
    return dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", block))


LIGHT = variables(CSS.split(":root {", 1)[1].split("}", 1)[0])
DARK = {**LIGHT, **variables(CSS.split("@media (prefers-color-scheme: dark) {", 1)[1]
                             .split(":root {", 1)[1].split("}", 1)[0])}

# (what it is, text, background). A name is a variable of the theme; a #hex is the same in both themes.
PAIRS = [
    ("body text", "ink", "paper"), ("body text on a card", "ink", "card"), ("muted text", "muted", "paper"),
    ("muted text on a card", "muted", "card"), ("links", "link", "paper"), ("links on a card", "link", "card"),
    ("inline code", "ink", "code-bg"), ("code: keywords", "link", "code-bg"), ("code: strings", "ok", "code-bg"),
    ("code: comments", "muted", "code-bg"), ("code: numbers", "amber-ink", "code-bg"),
    ("card tags", "amber-ink", "card"), ("badge: supported", "ok", "card"), ("badge: rejected", "bad", "card"),
    ("top bar links", "on-navy-muted", "navy"), ("top bar, current", "on-navy", "navy"),
    ("hero lead", "#dde2f7", "navy-2"), ("hero note", "on-navy-muted", "navy-2"),
    ("button text on amber", "#1b1300", "amber"), ("search button text", "on-navy-muted", "#1c2a66"),
    ("example output", "#e3e8ff", "#05081a"), ("window: code", "#f0f0f0", "qb-blue"),
    ("window: string", "#ffe680", "qb-blue"), ("window: comment", "#9fe2ff", "qb-blue"),
    ("window: terminal", "#d0d7f2", "#05081a"), ("window: prompt", "#8d98cc", "#05081a"),
    ("window: tab names", "on-navy-muted", "#1a2459"), ("the line of a kept page", "#1b1300", "amber"),
]
LIGHT_ONLY = [("sidebar, current page", "#ffffff", "navy"), ("step numbers", "#ffffff", "navy")]
DARK_ONLY = [("sidebar, current page", "#1b1300", "amber"), ("step numbers", "#1b1300", "amber")]


def luminance(hex_color):
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def ratio(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class Contrast(unittest.TestCase):
    def check(self, theme, pairs):
        for what, fg, bg in pairs:
            f = fg if fg.startswith("#") else theme[fg]
            b = bg if bg.startswith("#") else theme[bg]
            with self.subTest(what):
                self.assertGreaterEqual(round(ratio(f, b), 2), 4.5, f"{what}: {f} on {b}")

    def test_light(self):
        self.check(LIGHT, PAIRS + LIGHT_ONLY)

    def test_dark(self):
        self.check(DARK, PAIRS + DARK_ONLY)

    def test_both_themes_were_read(self):
        self.assertIn("ink", LIGHT)
        self.assertNotEqual(LIGHT["ink"], DARK["ink"])


if __name__ == "__main__":
    unittest.main()
