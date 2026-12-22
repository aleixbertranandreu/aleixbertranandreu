"""python3 art/land.py ne_110m_admin_0_countries.geojson: the globe's mask (Natural Earth, public domain)."""
import json
import sys

from PIL import Image, ImageDraw

W, H = 4096, 2048
im = Image.new("L", (W, H))
d = ImageDraw.Draw(im)
for f in json.load(open(sys.argv[1]))["features"]:
    g = f["geometry"]
    for poly in [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]:
        for k, ring in enumerate(poly):
            d.polygon([((x + 180) / 360 * W, (90 - y) / 180 * H) for x, y, *_ in ring], fill=0 if k else 255)
im.resize((2048, 1024), Image.LANCZOS).save(__file__.rsplit("/", 1)[0] + "/land.png", optimize=True)
