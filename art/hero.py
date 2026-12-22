"""python3 art/hero.py RENDERS_DIR: the slides as one moving picture, cards/hero.webp, and a still."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from cards import OUT, rounded

IN = Path(sys.argv[1])
SIZE = (1520, 714)
HOLD, STEPS, STEP = 3600, 7, 45


def linear(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def display(x):
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - 0.055)


def finish(x):
    return rounded(Image.fromarray((display(x) * 255 + 0.5).clip(0, 255).astype("uint8")), 24)


# Light adds up, so fading between two renders in linear light is what the room would do.
rooms = [linear(np.asarray(Image.open(IN / f"room{n}.png").convert("RGB").resize(SIZE, Image.LANCZOS)) / 255.0) for n in range(3)]
frames, times = [], []
for n, room in enumerate(rooms):
    after = rooms[(n + 1) % len(rooms)]
    frames.append(finish(room))
    times.append(HOLD)
    for k in range(1, STEPS + 1):
        t = k / (STEPS + 1)
        frames.append(finish(room * (1 - t) ** 1.6 + after * t**1.6))
        times.append(STEP)
frames[0].save(OUT / "hero.webp", save_all=True, append_images=frames[1:], duration=times, loop=0, quality=82, method=4, minimize_size=False)
frames[0].save(OUT / "hero-still.webp", quality=90, method=6)
print((OUT / "hero.webp").stat().st_size // 1024, "KB")
