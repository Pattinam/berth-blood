#!/usr/bin/env python3
"""Writes src/icons.blood from assets/icons/*.svg: Blood on Linux draws no SVG files, but it draws lines
and curves with one control point, and berth's icons are nothing else once their arcs are cut up.

    tools/icons-to-blood.py        # needs fontTools (Debian: python3-fonttools)
"""
import pathlib, textwrap
import re

from fontTools.cu2qu import curve_to_quadratic
from fontTools.pens.basePen import BasePen
from fontTools.svgLib.path import parse_path

HERE = pathlib.Path(__file__).resolve().parent.parent


class Strokes(BasePen):
    """Collects x0 y0, cx cy, x1 y1 of every piece; a line has its control point in its middle."""

    def __init__(self):
        super().__init__(None)
        self.all, self.at, self.first = [], (0, 0), (0, 0)

    def _moveTo(self, p):
        self.at = self.first = p

    def _lineTo(self, p):
        if p != self.at:
            self.all.append((*self.at, (self.at[0] + p[0]) / 2, (self.at[1] + p[1]) / 2, *p))
        self.at = p

    def _qCurveToOne(self, c, p):
        self.all.append((*self.at, *c, *p))
        self.at = p

    def _curveToOne(self, a, b, p):
        q = curve_to_quadratic([self.at, a, b, p], 0.05)
        for i in range(1, len(q) - 1):
            end = q[-1] if i == len(q) - 2 else ((q[i][0] + q[i + 1][0]) / 2, (q[i][1] + q[i + 1][1]) / 2)
            self._qCurveToOne(q[i], end)

    def _closePath(self):
        self._lineTo(self.first)


def shapes(text):
    """Rectangles with round corners, and circles, as paths."""
    out = []
    for tag, rest in re.findall(r"<(rect|circle)([^>]*)>", text):
        v = {k: float(n) for k, n in re.findall(r' (x|y|width|height|rx|cx|cy|r)="([\d.]+)"', rest)}
        if tag == "circle":
            x, y, r = v["cx"], v["cy"], v["r"]
            out.append(f"M{x - r} {y}a{r} {r} 0 0 1 {2 * r} 0a{r} {r} 0 0 1 {-2 * r} 0z")
        else:
            x, y, w, h, r = v["x"], v["y"], v["width"], v["height"], v.get("rx", 0.01)
            a = f"a{r} {r} 0 0 1"
            out.append(f"M{x + r} {y}h{w - 2 * r}{a} {r} {r}v{h - 2 * r}{a} {-r} {r}h{2 * r - w}{a} {-r} {-r}v{2 * r - h}{a} {r} {-r}z")
    return out


names, starts, numbers = [], [0], []
for f in sorted((HERE / "assets/icons").glob("*.svg")):
    pen, text = Strokes(), f.read_text()
    for d in re.findall(r'<path[^>]*? d="([^"]+)"', text.replace("<path d", "<path  d")) + shapes(text):
        parse_path(d, pen)
    names.append(f.stem)
    numbers += [round(v, 2) for s in pen.all for v in s]
    starts.append(len(numbers) // 6)


def listed(words):
    return textwrap.wrap(", ".join(words), 100, initial_indent="    ", subsequent_indent="    ",
                         break_on_hyphens=False, break_long_words=False)


out = [
    "/// Written by tools/icons-to-blood.py from assets/icons (the with icons set, MIT). Do not edit.",
    "namespace berth.icons",
    "",
    f"pub const NAMES: [str; {len(names)}] = [", *listed(f'"{n}"' for n in names), "]",
    "",
    "/// Where the strokes of each icon begin.",
    f"pub const STARTS: [u64; {len(starts)}] = [", *listed(map(str, starts)), "]",
    "",
    "/// x0 y0, the control point, x1 y1, in a square of 24.",
    f"pub const STROKES: [f32; {len(numbers)}] = [", *listed(repr(float(v)) for v in numbers), "]",
]
(HERE / "src/icons.blood").write_text("\n".join(out) + "\n")
print(f"{len(names)} icons, {starts[-1]} strokes")
