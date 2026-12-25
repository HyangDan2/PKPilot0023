#!/usr/bin/env python3
"""Position and timing blockout for Offer Bottle. Schematic guides, not artwork."""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
SHOULDER = (722, 775)
# label, elbow, wrist, bottle (centre x, centre y, scale) or None
KEYS = [
    ('K0 0.0s idle', (780, 1168), (878, 947), None),
    ('K1 1.4s look down, hand under table', (835, 1140), (880, 1400), None),
    ('K2 3.0s grip and lift', (850, 1085), (915, 1240), (905, 1180, 1.0)),
    ('K3 4.6s offer (hold to 6.6s)', (800, 1110), (745, 1215), (690, 1150, 1.15)),
    ('K4 8.6s take back under table', (835, 1140), (890, 1330), (885, 1420, 1.0)),
]
BOTTLE = (115, 430)


def bottle(draw, cx, cy, scale):
    w, h = BOTTLE[0] * scale, BOTTLE[1] * scale
    top, bottom = cy - h / 2, cy + h / 2
    draw.rectangle((cx - w * .16, top, cx + w * .16, top + h * .32), outline=(255, 214, 90, 255), width=7)
    draw.rounded_rectangle((cx - w / 2, top + h * .30, cx + w / 2, bottom), radius=w * .28,
                           outline=(255, 214, 90, 255), width=7)


def main():
    master = Image.open(ROOT / 'assets/wo-0003/master.png').convert('RGBA')
    table = Image.open(ROOT / 'public/parts/foreground.png').convert('RGBA')
    panels = []
    for index, (label, elbow, wrist, held) in enumerate(KEYS):
        frame = Image.alpha_composite(master, Image.new('RGBA', master.size, (0, 0, 0, 90)))
        draw = ImageDraw.Draw(frame)
        if held:
            bottle(draw, *held)
        draw.line((SHOULDER, elbow, wrist), fill=(90, 230, 255, 255), width=14, joint='curve')
        for x, y in (SHOULDER, elbow, wrist):
            draw.ellipse((x - 17, y - 17, x + 17, y + 17), fill=(90, 230, 255, 255))
        # Below the counter the table occludes; only the offered bottle comes over it.
        if index != 3:
            frame.alpha_composite(table, (0, 1285))
        panel = frame.convert('RGB').resize((434, 579), Image.Resampling.LANCZOS)
        caption = Image.new('RGB', (434, 603), '#1d1b24')
        caption.paste(panel, (0, 0))
        ImageDraw.Draw(caption).text((8, 585), label, fill='white')
        panels.append(caption)
    sheet = Image.new('RGB', (434 * len(panels) + 4 * (len(panels) - 1), 603), '#000')
    for i, panel in enumerate(panels):
        sheet.paste(panel, (438 * i, 0))
    sheet.save(ROOT / 'docs/b03/storyboard-blockout.jpg', quality=88)


if __name__ == '__main__':
    main()
