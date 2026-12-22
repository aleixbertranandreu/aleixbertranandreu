"""python3 art/slides.py: what the projector shows."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
W, H = 2400, 900
INK = (22, 8, 4)
SLIDES = [
    ((255, 84, 38), INK, ["Aleix", "Bertran"], 430),
    ((243, 239, 230), INK, ["AI engineer,", "down to the metal."], 222),
    ((36, 92, 255), (244, 247, 255), ["Also fixed", "this projector."], 262),
]


def main():
    for n, (paper, ink, lines, size) in enumerate(SLIDES):
        im = Image.new("RGB", (W * 2, H * 2), paper)
        d = ImageDraw.Draw(im)
        font = ImageFont.truetype(str(HERE / "archivo.ttf"), size * 2)
        lead = size * 2 * 0.86
        y = H - lead * (len(lines) - 1) / 2 + size * 2 * 0.35
        for i, line in enumerate(lines):
            x = 170
            for ch, nxt in zip(line, line[1:] + " "):
                d.text((x, y + i * lead), ch, font=font, fill=ink, anchor="ls")
                x += font.getlength(ch + nxt) - font.getlength(nxt) - size * 2 * 0.05
        im.resize((W, H), Image.LANCZOS).save(HERE / f"slide{n}.png")


main()
