#!/usr/bin/env python3
"""Makes the two pictures of the README, light at the left and dark at the right, from the demo.

    tools/blood-local.sh shots && tools/pictures.py

They are the only pictures in Git, and each new version of them stays there for good: make them anew only when
Berth has come to look different. It needs Pillow, and what tools/desktop.sh needs.
"""
import subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent.parent
WIDE, HIGH = 1920, 1200
# What is pressed for each: a container chosen in the list, and the same one open.
STEPS = {
    "projects": "at:900,180 key:l key:j key:j wait:1",
    "container": "at:900,180 key:l key:j key:j key:enter wait:1.5",
}


def take(job):
    name, dark, folder = job
    out = f"{folder}/{name}{dark}.png"
    # The pointer is gone before the last picture, and a new window has to grow to the screen first.
    subprocess.run([HERE / "tools/desktop.sh", "--own-home", "--size", "1280x800", "--scale", "2", "--press",
                    f"{STEPS[name]} shot:{out}", f"{folder}/last-{name}{dark}.png", HERE / "berth-shots", "talk",
                    *([dark] if dark else [])], check=True, stdout=subprocess.DEVNULL)
    return Image.open(out).convert("RGB").resize((WIDE, HIGH), Image.LANCZOS)


with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(2) as pool:
    jobs = [(name, dark, folder) for name in STEPS for dark in ("", "dark")]
    made = list(pool.map(take, jobs))
    for i, name in enumerate(STEPS):
        light, dark = made[2 * i:2 * i + 2]
        # The edge between them leans, so that nobody takes it for a part of the window. Drawn large, it is smooth.
        mask = Image.new("L", (WIDE * 4, HIGH * 4))
        lean = WIDE * 4 * 0.08
        ImageDraw.Draw(mask).polygon([(WIDE * 2 + lean, 0), (WIDE * 4, 0), (WIDE * 4, HIGH * 4),
                                      (WIDE * 2 - lean, HIGH * 4)], fill=255)
        light.paste(dark, mask=mask.resize((WIDE, HIGH), Image.LANCZOS))
        light.quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE) \
             .save(HERE / f"design/{name}.png", optimize=True)
        print(f"design/{name}.png")
