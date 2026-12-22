"""python3 art/cards.py RENDERS_DIR: finished pictures for the profile, in cards/."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "cards"
IN = Path(sys.argv[1]) if len(sys.argv) > 1 else Path()
CARDS = {
    "monolith": ((42, 36, 33), (250, 244, 236), "Monolith Cinema", "Real 1080p from a 1 GB projector"),
    "podstudio": ((255, 84, 38), (22, 8, 4), "PodStudio", "AirPods and Beats on Linux"),
    "trashuq": ((243, 239, 230), (22, 8, 4), "TrashUQ", "Small boards that learn together"),
    "egressmap": ((36, 92, 255), (244, 247, 255), "EgressMap", "Where a website sends your data"),
}


def rounded(im, r):
    m = Image.new("L", (im.width * 2, im.height * 2))
    ImageDraw.Draw(m).rounded_rectangle((0, 0, m.width - 1, m.height - 1), r * 2, fill=255)
    im = im.convert("RGBA")
    im.putalpha(m.resize(im.size, Image.LANCZOS))
    return im


def write(d, x, y, text, size, fill, tight):
    font = ImageFont.truetype(str(HERE / "archivo.ttf"), size)
    for ch, nxt in zip(text, text[1:] + " "):
        d.text((x, y), ch, font=font, fill=fill, anchor="ls")
        x += font.getlength(ch + nxt) - font.getlength(nxt) - size * tight


def main():
    OUT.mkdir(exist_ok=True)
    for name, (paper, ink, title, line) in CARDS.items():
        shot = Image.open(IN / f"{name}.png").convert("RGBA")
        k = 1200 / shot.width
        shot = shot.resize((1200, round(shot.height * k)), Image.LANCZOS)
        im = Image.new("RGBA", shot.size, (*paper, 255))
        im.alpha_composite(shot)
        d = ImageDraw.Draw(im)
        write(d, 64, 146, title, 112, ink, 0.045)
        write(d, 68, 212, line, 45, ink, 0.012)
        rounded(im, 36).save(OUT / f"{name}.webp", quality=90, method=6)


if __name__ == "__main__":
    main()
