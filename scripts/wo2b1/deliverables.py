"""Build the WO-0002B.1 QA deliverables from the exports and the QA captures."""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont

QA = "qa/shots"
PARTS = "public/parts"
RAW = "assets/wo-0002b1/raw"
OUT = "/workspace/downloads/pkpilot0023-wo-0002b1"

BG = (16, 13, 22)
INK = (236, 231, 242)
MUTED = (154, 145, 168)
ACCENT = (182, 162, 255)
MINT = (127, 227, 200)


def font(size, bold=False):
    for path in ("/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf",
                 "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Bold.otf"):
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()


def checker(size, cell=16, a=(42, 36, 49), b=(34, 29, 42)):
    im = Image.new("RGB", size, a)
    d = ImageDraw.Draw(im)
    for y in range(0, size[1], cell):
        for x in range(0, size[0], cell):
            if (x // cell + y // cell) % 2:
                d.rectangle([x, y, x + cell - 1, y + cell - 1], fill=b)
    return im


def fit(im, box, pad=8):
    w, h = box
    s = min((w - pad * 2) / im.width, (h - pad * 2) / im.height)
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)


def contact_sheet():
    manifest = json.load(open(f"{PARTS}/manifest.json"))
    rows = []
    for layer in manifest["layers"]:
        if layer["name"] == "eyes":
            for st in ("open", "half", "closed"):
                rows.append((f"eyes_{st}", f"{RAW}/eyes_{st}.png", f"{PARTS}/eyes_{st}.png",
                             layer["method"], layer["plate"]))
        else:
            rows.append((layer["name"], layer["raw"], layer["src"].replace("parts/", f"{PARTS}/"),
                         layer["method"], layer["plate"]))

    cw, ch, head = 300, 300, 210
    W = 120 + 2 * cw + 40
    H = head + len(rows) * (ch + 26) + 40
    sheet = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(sheet)
    d.text((40, 34), "PKPilot0023 — WO-0002B.1 · Part Contact Sheet", font=font(30, True), fill=INK)
    d.text((40, 78), "각 파츠는 독립 생성 원화(images CLI, text-to-image)이며, 오른쪽은 단색 배경 제거 후 최종 알파 PNG입니다.",
           font=font(17), fill=MUTED)
    d.text((40, 106), "완성 원화의 크롭·분할·인페인팅은 사용하지 않았습니다. 왼쪽 = 생성 원본, 오른쪽 = public/parts 최종 PNG(체커보드 = 투명).",
           font=font(17), fill=MUTED)
    d.text((120 + cw // 2, 150), "RAW GENERATION", font=font(17, True), fill=ACCENT, anchor="ma")
    d.text((120 + cw + 20 + cw // 2, 150), "FINAL ALPHA PNG", font=font(17, True), fill=MINT, anchor="ma")

    y = head
    for name, raw, final, method, plate in rows:
        box = (cw, ch)
        cell_raw = Image.new("RGB", box, (26, 22, 33))
        im = Image.open(raw).convert("RGBA")
        t = fit(im, box)
        cell_raw.paste(t, ((cw - t.width) // 2, (ch - t.height) // 2), t)
        sheet.paste(cell_raw, (120, y))
        cell_fin = checker(box)
        fim = Image.open(final).convert("RGBA")
        t2 = fit(fim, box)
        cell_fin.paste(t2, ((cw - t2.width) // 2, (ch - t2.height) // 2), t2)
        sheet.paste(cell_fin, (120 + cw + 20, y))
        d.rectangle([120, y, 120 + cw + 20 + cw, y + ch], outline=(52, 44, 64))
        d.text((38, y + ch // 2 - 26), name, font=font(20, True), fill=INK)
        d.text((38, y + ch // 2 - 2), f"{fim.width}×{fim.height}", font=font(15), fill=MUTED)
        d.text((120, y + ch + 4), f"{method}", font=font(14), fill=MUTED)
        y += ch + 26

    sheet.save(f"{OUT}/parts-contact-sheet.png")
    print(f"{OUT}/parts-contact-sheet.png", sheet.size)


def stress_grid():
    items = [("hair_front", "앞머리 hair_front"), ("hair_side", "옆머리 hair_side"), ("head", "머리 head")]
    cols = [("hidden", "Hidden (숨김)"), ("idle1", "1× Idle 변위"), ("idle2", "2× Idle 변위")]
    cw, ch = 420, 525
    lab_w, head = 190, 168
    W = lab_w + len(cols) * (cw + 14) + 34
    H = head + len(items) * (ch + 54) + 26
    sheet = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(sheet)
    d.text((34, 30), "PKPilot0023 — WO-0002B.1 · Occlusion Stress Test (QA-04)", font=font(30, True), fill=INK)
    d.text((34, 74), "앞머리·옆머리·머리를 각각 숨김 / Idle 1× / Idle 2× 변위로 옮긴 상태. 검증: 빈 공간 없음 · 이중 이미지 없음 · 비정상 복원(늘어난 픽셀·흐린 메꿈) 없음.",
           font=font(16), fill=MUTED)
    d.text((34, 100), "Idle 변위 = 엔진 공식(머리 흔들림 진폭 13px × sway, 머리/눈 호흡 bob 2px)을 대상 파츠에만 적용.",
           font=font(16), fill=MUTED)
    for ci, (_, label) in enumerate(cols):
        x = lab_w + ci * (cw + 14)
        d.text((x + cw // 2, 138), label, font=font(19, True), fill=ACCENT, anchor="ma")
    y = head
    for part, label in items:
        d.text((34, y + ch // 2), label, font=font(20, True), fill=INK)
        for ci, (suffix, _) in enumerate(cols):
            src = f"{QA}/stress-{part}-{suffix}.png"
            im = Image.open(src).convert("RGB")
            t = fit(im, (cw, ch), pad=2)
            x = lab_w + ci * (cw + 14)
            sheet.paste(t, (x + (cw - t.width) // 2, y + (ch - t.height) // 2))
            d.rectangle([x, y, x + cw, y + ch], outline=(52, 44, 64))
        y += ch + 54
    sheet.save(f"{OUT}/occlusion-stress-test.png")
    print(f"{OUT}/occlusion-stress-test.png", sheet.size)


def compare():
    ref = Image.open("public/reference/concept-dimensional-tavern-b.png").convert("RGB")
    comp = Image.open(f"{QA}/composite.png").convert("RGB")
    scale_h = 1100
    ref2 = ref.resize((int(ref.width * scale_h / ref.height), scale_h), Image.LANCZOS)
    comp2 = comp.resize((int(comp.width * scale_h / comp.height), scale_h), Image.LANCZOS)
    blend = Image.blend(ref2.resize(comp2.size), comp2, 0.5)

    gap, head, foot = 22, 150, 60
    W = 34 + ref2.width + gap + comp2.width + gap + comp2.width + 34
    H = head + scale_h + foot
    sheet = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(sheet)
    d.text((34, 30), "PKPilot0023 — WO-0002B.1 · Composite vs Reference", font=font(30, True), fill=INK)
    d.text((34, 76), "왼쪽은 PO 승인 시안 B(Design Reference 전용, 어떤 파츠도 이 그림에서 분리하지 않음), 가운데가 독립 파츠로 새로 합성한 Composite, 오른쪽은 50% 겹쳐 본 비교입니다.",
           font=font(16), fill=MUTED)
    x = 34
    for im, label in ((ref2, "REFERENCE (승인 시안 B)"), (comp2, "COMPOSITE (Parts First)"), (blend, "OVERLAY 50%")):
        d.text((x + im.width // 2, head - 26), label, font=font(18, True), fill=ACCENT, anchor="ma")
        sheet.paste(im, (x, head))
        x += im.width + gap
    d.text((34, head + scale_h + 18), "동일 인물·의상·공간을 유지하되, 이번 합성은 모두 독립 생성 파츠로만 구성했습니다. 얼굴·손·머리 실루엣의 미세한 차이는 개별 생성에서 오는 것으로, 파츠별 재생성으로 교정합니다.",
           font=font(15), fill=MUTED)
    sheet.save(f"{OUT}/composite-vs-reference.png")
    print(f"{OUT}/composite-vs-reference.png", sheet.size)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    contact_sheet()
    stress_grid()
    compare()
