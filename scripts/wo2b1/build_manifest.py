"""Write public/parts/manifest.json from the layout + the real PNG sizes.

The manifest is what the Idle renderer and the Part Inspector read: one layer
per independently generated part, its rect on the 1122x1402 scene canvas, its
z order and hair-sway weight, plus the provenance of every raw generation.
"""
import json
from PIL import Image

PARTS = "public/parts"
CANVAS = (1122, 1402)

PROVENANCE = {
    "background": dict(raw="assets/wo-0002b1/raw/background.png", plate="none (full-frame artwork)",
                       method="images CLI, text-to-image (no base image, no crop of concept B)",
                       note="빈 주점 내부: 앰버 라운지·병 선반·벨벳 체어·우측 창밖 성운·고리 행성·유리 큐브"),
    "body": dict(raw="assets/wo-0002b1/raw/body.png", plate="chroma green #00FF00",
                 method="images CLI, text-to-image (no base image)",
                 note="목 아래~힙, 베스트+롤업 셔츠+발광 헤드폰+링 펜던트, 양손 5지"),
    "head": dict(raw="assets/wo-0002b1/raw/head.png", plate="chroma green #00FF00",
                 method="images CLI, text-to-image (no base image)",
                 note="이마·볼·귀·두상 포함, 두피 기본 모발층, 눈은 눈꺼풀 상태로 비움(눈 파츠와 이중 렌더 방지)"),
    "eyes": dict(raw="assets/wo-0002b1/raw/eyes_open.png", plate="chroma green + flat skin plate",
                 method="images CLI, text-to-image x3 (open/half/closed), flat-plate 제거 후 앵커 정합",
                 note="3상태를 공통 텍스처 캔버스(480x300, D=250)에 정합 — rect 하나에서 스왑"),
    "hair_back": dict(raw="assets/wo-0002b1/raw/hair_back.png", plate="chroma green #00FF00",
                      method="images CLI, text-to-image (no base image)",
                      note="뒤에서 본 더블번+헤드폰 밴드+허리까지의 완전한 뒷머리"),
    "hair_side": dict(raw="assets/wo-0002b1/raw/hair_side.png", plate="chroma green #00FF00",
                      method="images CLI, text-to-image (no base image)",
                      note="좌우 긴 옆머리 두 갈래, 얼굴 없이 독립"),
    "hair_front": dict(raw="assets/wo-0002b1/raw/hair_front.png", plate="chroma green #00FF00",
                       method="images CLI, text-to-image (no base image)",
                       note="정수리 캡+이마 앞머리, 얼굴 구멍을 가진 독립 프런트 헤어"),
    "foreground": dict(raw="assets/wo-0002b1/raw/foreground.png", plate="chroma green #00FF00",
                       method="images CLI, text-to-image (no base image)",
                       note="바 카운터·촛대·꽃·코스터·유리잔·디캔터"),
}

Z = ["background", "hair_back", "body", "head", "eyes", "hair_side", "hair_front", "foreground"]
SWAY = {"background": 0.0, "hair_back": 0.45, "body": 0.0, "head": 0.08, "eyes": 0.0,
        "hair_side": 1.0, "hair_front": 0.75, "foreground": 0.0}
SRC = {"eyes": "parts/eyes_open.png"}


def main():
    lay = json.load(open(f"{PARTS}/layout.json"))
    layers = []
    for i, name in enumerate(Z):
        spec = lay["place"][name]
        if name == "eyes":
            w = spec["w"]
            im = Image.open(f"{PARTS}/eyes_open.png")
            h = round(w * im.height / im.width)
            entry = dict(name=name, src="parts/eyes_open.png", rect=[spec["x"], spec["y"], w, h],
                         z=i, sway=0.0,
                         states={s: f"parts/eyes_{s}.png" for s in ("open", "half", "closed")})
        else:
            w = spec["w"]
            im = Image.open(f"{PARTS}/{name}.png")
            h = round(w * im.height / im.width)
            entry = dict(name=name, src=f"parts/{name}.png", rect=[spec["x"], spec["y"], w, h],
                         z=i, sway=SWAY[name])
        entry.update(PROVENANCE[name])
        layers.append(entry)

    manifest = {
        "stage": {"w": CANVAS[0], "h": CANVAS[1]},
        "crownY": 210,
        "pivots": {"crown": [561, 210], "neck": [561, 520], "chest": [561, 700]},
        "eyeStates": {s: f"parts/eyes_{s}.png" for s in ("open", "half", "closed")},
        "reference": "reference/concept-dimensional-tavern-b.png",
        "pipeline": "WO-0002B.1 parts-first (independent generations, composite last)",
        "layers": layers,
    }
    json.dump(manifest, open(f"{PARTS}/manifest.json", "w"), ensure_ascii=False, indent=2)
    for l in layers:
        print(l["name"], l["rect"])


if __name__ == "__main__":
    main()
