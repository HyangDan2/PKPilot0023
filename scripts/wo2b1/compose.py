"""WO-0002B.1 — composite the independent parts on the scene canvas.

Parts are placed with explicit x / y / width in a layout file (the eyes are
placed by their measured eye anchors so the three states stay registered).
Nothing is cut out of a finished artwork here: every layer is a separately
generated part whose own full silhouette is used as-is.
"""
import json, os, sys
from PIL import Image

CANVAS = (1122, 1402)
PARTS = "public/parts"
LAYOUT = os.path.join(PARTS, "layout.json")
EYE_METRICS = os.path.join(PARTS, "eye-metrics.json")

DEFAULT = {
    "canvas": list(CANVAS),
    "z": ["background", "hair_back", "body", "head", "eyes", "hair_side", "hair_front", "foreground"],
    "place": {
        "background": {"x": 0, "y": 0, "w": 1122},
        "hair_back": {"x": 241, "y": 42, "w": 640},
        "body": {"x": 321, "y": 560, "w": 480},
        "head": {"x": 451, "y": 268, "w": 220},
        "hair_side": {"x": 253, "y": 300, "w": 615},
        "hair_front": {"x": 411, "y": 246, "w": 300},
        "foreground": {"x": 0, "y": 1080, "w": 1122},
        "eyes": {"x": 504, "y": 371, "w": 127},
    },
}


def load_layout():
    with open(LAYOUT) as f:
        return json.load(f)


def place_on(canvas, name, spec, eye_state="open", dx=0, dy=0):
    src = f"eyes_{eye_state}.png" if name == "eyes" else name + ".png"
    im = Image.open(os.path.join(PARTS, src)).convert("RGBA")
    w = spec.get("w", im.width)
    h = round(w * im.height / im.width)
    if "h" in spec:
        h = spec["h"]
        w = round(h * im.width / im.height)
    im = im.resize((max(1, w), max(1, h)), Image.LANCZOS)
    canvas.alpha_composite(im, (int(spec["x"] + dx), int(spec["y"] + dy)))


def compose(eye_state="open", hidden=(), dxs=None, out="qa/composite-scratch.png", explode=0.0):
    lay = load_layout()
    canvas = Image.new("RGBA", tuple(lay["canvas"]), (0, 0, 0, 0))
    cx = lay["canvas"][0] / 2
    dxs = dxs or {}
    for name in lay["z"]:
        if name in hidden:
            continue
        spec = dict(lay["place"][name])
        if explode:
            spec["x"] = cx + (spec["x"] + spec.get("w", 0) / 2 - cx) * (1 + explode)
            spec["y"] = lay["canvas"][1] * explode * 0.30 + spec["y"] * (1 - explode * 0.10)
        place_on(canvas, name, spec, eye_state,
                 dx=dxs.get(name, [0, 0])[0], dy=dxs.get(name, [0, 0])[1])
    if out:
        path = out if os.path.dirname(out) else os.path.join(PARTS, out)
        os.makedirs(os.path.dirname(path), exist_ok=True) if os.path.dirname(path) else None
        canvas.save(path)
        print(path)
    return canvas


if __name__ == "__main__":
    over = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
    lay = load_layout()
    lay["place"].update(over.get("place", {}))
    with open(LAYOUT, "w") as f:
        json.dump(lay, f, indent=2)
    compose(out="qa/composite-scratch.png")
