"""Register the three eye states into one shared texture canvas.

Each state was drawn separately, so its iris/lash anchors sit at slightly
different places. This step scales and shifts each finished eye PNG so that the
same anchor midpoint and the same inter-ocular distance land on the same pixel
in a common canvas — the three states can then be swapped inside one rect
(idle blinking) without re-placing anything.
"""
import json
import numpy as np
from PIL import Image

PARTS = "public/parts"
W, H = 480, 300          # registered eye canvas
CX, CY = 240.0, 162.0    # anchor midpoint
D = 250.0                # inter-ocular distance in the registered canvas


def main():
    metrics = json.load(open(f"{PARTS}/eye-metrics.json"))
    for state in ("open", "half", "closed"):
        key = f"eyes_{state}"
        m = metrics[key]
        im = Image.open(f"{PARTS}/{key}.png").convert("RGBA")
        s = D / m["D"]
        w, h = round(im.width * s), round(im.height * s)
        im = im.resize((w, h), Image.LANCZOS)
        out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        x = round(CX - m["center"][0] * s)
        y = round(CY - m["center"][1] * s)
        out.alpha_composite(im, (x, y))
        out.save(f"{PARTS}/{key}.png")
        print(key, "scale %.4f" % s, "offset", (x, y), "->", (W, H))


if __name__ == "__main__":
    main()
