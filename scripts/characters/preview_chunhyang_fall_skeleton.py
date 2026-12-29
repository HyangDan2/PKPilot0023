#!/usr/bin/env python3
"""Render Chunhyang v2 'fall' (꽈당) skeleton preview sheet & MP4 (1x + slow-mo T1 slip/plop & T1R rise).

Full dynamic upper-body motion during the fall:
  1. Startled (0.00-0.14s): torso jolts back (-8 deg), head whips up, arms fling out/up in surprise.
  2. Slip & Off-balance (0.14-0.36s): foot slips, torso pitches sharply (-14 -> +18 deg) with horizontal sway,
     arms flail outward for balance then pull inward, knees buckle into crouch, skirt flares up slightly.
  3. Plop / Impact (0.36-0.56s): hips hit floor with damped bounce, torso folds forward (+21 -> +6 deg) on impact,
     head lags with inertia, left hand catches near floor/knee, right hand lands on lap, skirt drapes over thighs.
  4. Seated T2 (0.56-2.96s): tearful sob -> right arm lifts smoothly to wipe tears 3x -> lowers to lap -> shy smile.
  5. Rise T1R (2.96-3.76s): deep forward bow (+20 deg) to shift weight over feet -> rise through crouch with
     side-to-side sway -> straighten torso (-3 -> 0 deg) & open hands back to idle.
"""
import math
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw

W, H = 1664, 2496
FLOOR = 2430
SEAT = 985.0

START = 0.14
SLIP = 0.34
T1 = 0.56           # full slip + plop impact settle
T2 = 2.40           # seated cry -> wipe -> smile -> bow
UP = T1 + T2        # 2.96
RISE = 0.40
STAND = 0.18
OPEN = 0.22
STOOD = UP + RISE   # 3.36
END = round(STOOD + STAND + OPEN, 3)  # 3.76s

CRY = T1 + 0.24
RAISE = (T1 + 0.56, T1 + 0.90)
LOWER = (T1 + 1.50, T1 + 1.84)
SMILE = T1 + 1.78
BOW, HELD = 0.18, 0.12

# Standing torso-local coordinates
SHOULDER = {'left': np.array([655.0, 520.0]), 'right': np.array([1010.0, 525.0])}
HIP = np.array([835.0, 1180.0])
WAIST = np.array([835.0, 935.0])
NECK = np.array([835.0, 425.0])
HEAD_CENTER = np.array([835.0, 255.0])

# Forearm bones (elbow, palm) in torso-local space
BONE = {
    'idle_l':  (np.array([565.0, 920.0]),  np.array([430.0, 1270.0])),
    'idle_r':  (np.array([1100.0, 920.0]), np.array([1240.0, 1265.0])),
    'flail_l': (np.array([475.0, 740.0]),  np.array([290.0, 560.0])),   # startled/slip arm flung out!
    'flail_r': (np.array([1195.0, 725.0]), np.array([1385.0, 525.0])),  # startled/slip arm flung out!
    'brace_l': (np.array([540.0, 860.0]),  np.array([505.0, 1165.0])),  # reaching down to catch fall
    'brace_r': (np.array([1095.0, 855.0]), np.array([1050.0, 1130.0])),
    'lap_l':   (np.array([610.0, 880.0]),  np.array([785.0, 1125.0])),  # seated hand on lap/skirt
    'lap_r':   (np.array([1055.0, 880.0]), np.array([920.0, 1120.0])),  # seated hand on lap/skirt
    'wipe':    (np.array([1115.0, 645.0]), np.array([920.0, 320.0])),   # wiping tear
}

OUT_DIR = Path('/Users/jhshim/.gemini/antigravity/brain/27b9d3d4-0fe8-4338-aa7f-67652831e540')


def smooth(u):
    u = float(np.clip(u, 0.0, 1.0))
    return u * u * (3.0 - 2.0 * u)


def interp_keys(t, pts):
    if t <= pts[0][0]:
        return pts[0][1]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t0 <= t <= t1:
            return v0 + (v1 - v0) * smooth((t - t0) / max(1e-6, t1 - t0))
    return pts[-1][1]


def drop(t):
    if t < START:
        # Startled upward hop
        return -24.0 * math.sin(math.pi * min(1.0, t / START))
    if t < SLIP:
        # Knee buckle / slip downward
        u = (t - START) / (SLIP - START)
        return 360.0 * (u ** 1.4)
    if t < T1:
        # Fast plop onto floor with impact overshoot
        u = (t - SLIP) / (T1 - SLIP)
        if u < 0.65:
            return 360.0 + (SEAT + 32.0 - 360.0) * smooth(u / 0.65)
        return SEAT + 32.0 * math.cos(math.pi * (u - 0.65) / 0.35 * 1.0) * (1.0 - (u - 0.65) / 0.35 * 0.6)
    if t < UP:
        late = t - T1
        settle = 16.0 * math.exp(-8.0 * late) * math.sin(2.0 * math.pi * late / 0.28)
        sob = 7.0 * math.sin(2.0 * math.pi * (t - CRY) / 0.36) * smooth((t - CRY) / 0.10) * smooth((RAISE[0] + 0.12 - t) / 0.15)
        sink = 14.0 * smooth((t - (UP - HELD - BOW)) / BOW)
        return SEAT + settle + sob + sink
    if t < STOOD:
        u = (t - UP) / RISE
        return SEAT * (1.0 - smooth(u)) - 14.0 * math.sin(math.pi * u)
    return -14.0 * (1.0 - smooth((t - STOOD) / 0.16))


def torso_rotate(t):
    """Dynamic upper-body pitch/tilt (degrees): jolt back -> slip whip -> forward plop -> sob -> deep rise bow -> stand."""
    pts = [
        (0.00,   0.0),
        (0.07,  -8.5),   # startled jolt back!
        (START, -13.0),  # feet slipping forward -> torso tips back
        (0.24,  -6.0),   # mid-air balance struggle
        (SLIP,  +14.0),  # folding forward as knees buckle
        (0.46,  +22.0),  # PLOP impact fold forward!
        (T1,    +7.0),   # rebound upright-ish
        (CRY,   +6.0),   # seated tearful slump
        (RAISE[0], +7.5),
        (RAISE[1], +4.0),  # leans slightly toward wiping hand
        (LOWER[0], +4.5),
        (SMILE, +3.0),   # shy smile posture
        (UP - HELD - BOW, +3.0),
        (UP - HELD, +21.0),  # deep forward bow to stand up!
        (UP,    +20.0),
        (UP + 0.20, +16.0),  # rising while leaning over knees
        (STOOD, -3.5),   # overshoot straighten
        (STOOD + STAND, +1.0),
        (END,    0.0),
    ]
    return interp_keys(t, pts)


def torso_x(t):
    """Horizontal shift during slip/off-balance and rise sway."""
    pts = [
        (0.00,   0.0),
        (0.08, -22.0),   # startled recoil left
        (START, -34.0),  # off-balance left
        (0.28, +38.0),   # whips right as legs fold right
        (0.46, +18.0),   # plop settle
        (T1,     0.0),
        (UP - HELD - BOW, 0.0),
        (UP,   +28.0),   # shift weight onto knees
        (UP + 0.18, +36.0),
        (STOOD, -22.0),  # sway left as standing up
        (STOOD + STAND, +10.0),
        (END,    0.0),
    ]
    return interp_keys(t, pts)


def head_extra_rotate(t):
    """Secondary head inertia lagging behind torso tilt + expressive nods."""
    pts = [
        (0.00,   0.0),
        (0.09, -10.0),   # startled head jerk up
        (0.22, -12.0),   # eyes wide looking down as slipping
        (0.40, +14.0),   # head whips forward on impact
        (0.52, +16.0),
        (T1 + 0.10, +4.0),
        (CRY,   +8.0),   # sad head droop
        (RAISE[1], -4.0),
        (LOWER[0], +2.0),
        (SMILE, +10.0),  # cute shy head tilt
        (UP - HELD, +5.0),
        (UP + 0.22, -8.0),  # looks up while torso bows to rise
        (STOOD, +4.0),
        (END,    0.0),
    ]
    return interp_keys(t, pts)


def interp_bone(a, b, u):
    e0, p0 = BONE[a]
    e1, p1 = BONE[b]
    s = smooth(u)
    return e0 + (e1 - e0) * s, p0 + (p1 - p0) * s


def arm_pose(side, t):
    if side == 'left':
        if t < 0.10:
            return interp_bone('idle_l', 'flail_l', t / 0.10)
        if t < 0.28:
            return BONE['flail_l']
        if t < 0.44:
            return interp_bone('flail_l', 'brace_l', (t - 0.28) / 0.16)
        if t < T1 + 0.10:
            return interp_bone('brace_l', 'lap_l', (t - 0.44) / (T1 + 0.10 - 0.44))
        if t < STOOD + STAND:
            return BONE['lap_l']
        return interp_bone('lap_l', 'idle_l', (t - (STOOD + STAND)) / OPEN)
    else:
        if t < 0.10:
            return interp_bone('idle_r', 'flail_r', t / 0.10)
        if t < 0.28:
            return BONE['flail_r']
        if t < 0.44:
            return interp_bone('flail_r', 'brace_r', (t - 0.28) / 0.16)
        if t < T1 + 0.10:
            return interp_bone('brace_r', 'lap_r', (t - 0.44) / (T1 + 0.10 - 0.44))
        if t < RAISE[0]:
            return BONE['lap_r']
        if t < RAISE[1]:
            return interp_bone('lap_r', 'wipe', (t - RAISE[0]) / (RAISE[1] - RAISE[0]))
        if t < LOWER[0]:
            e, p = BONE['wipe']
            w = (t - RAISE[1]) / (LOWER[0] - RAISE[1])
            ang = math.radians(8.0 * math.sin(3.0 * 2.0 * math.pi * w) * math.sin(math.pi * w))
            v = p - e
            c, s = math.cos(ang), math.sin(ang)
            return e, e + np.array([v[0] * c - v[1] * s, v[0] * s + v[1] * c])
        if t < LOWER[1]:
            return interp_bone('wipe', 'lap_r', (t - LOWER[0]) / (LOWER[1] - LOWER[0]))
        if t < STOOD + STAND:
            return BONE['lap_r']
        return interp_bone('lap_r', 'idle_r', (t - (STOOD + STAND)) / OPEN)


def state_label(t):
    if t < START:
        return '1. Startled (-13 deg, arms flail)'
    if t < SLIP:
        return '2. Slip / Off-balance (crouch)'
    if t < T1:
        return '3. PLOP Impact (+22 deg fold!)'
    if t < RAISE[0]:
        return '4. Seated Cry (hands on lap)'
    if t < LOWER[1]:
        return '5. Cry + Wipe Tear'
    if t < UP - HELD - BOW:
        return '6. Shy Smile (hands on lap)'
    if t < UP:
        return '7. Deep Bow (+21 deg)'
    if t < STOOD:
        return '8. Rise (crouch + sway)'
    return '9. Open -> Idle'


def draw_frame(t, scale=0.34):
    cw, ch = int(W * scale), int(H * scale)
    im = Image.new('RGB', (cw, ch), (18, 22, 32))
    dr = ImageDraw.Draw(im)

    def pt(p):
        return (float(p[0] * scale), float(p[1] * scale))

    # Floor & center reference guides
    dr.line([(20, FLOOR * scale), (cw - 20, FLOOR * scale)], fill=(70, 85, 110), width=2)
    dr.line([(835 * scale, 50 * scale), (835 * scale, FLOOR * scale)], fill=(35, 42, 58), width=1)

    dy = drop(t)
    dx = torso_x(t)
    t_deg = torso_rotate(t)
    h_deg = head_extra_rotate(t)
    rot = math.radians(t_deg)
    c, s = math.cos(rot), math.sin(rot)

    def xf_torso(p):
        v = p - HIP
        rv = np.array([v[0] * c - v[1] * s, v[0] * s + v[1] * c])
        return HIP + rv + np.array([dx, dy])

    neck_w = xf_torso(NECK)
    hrot = math.radians(t_deg + h_deg)
    hc_cos, hc_sin = math.cos(hrot), math.sin(hrot)

    def xf_head(p):
        v = p - NECK
        rv = np.array([v[0] * hc_cos - v[1] * hc_sin, v[0] * hc_sin + v[1] * hc_cos])
        return neck_w + rv

    # Skirt silhouette morph: standing -> flared up mid-drop -> seated wide drape over thighs
    u_seat = smooth((dy - 260.0) / (SEAT - 260.0))
    u_air = math.sin(math.pi * float(np.clip((dy - 40.0) / (SEAT - 80.0), 0.0, 1.0))) if t < T1 else 0.0
    st_skirt = np.array([[695, 925], [995, 925], [1055, 1320], [645, 1320]], float)
    air_skirt = np.array([[695, 925], [995, 925], [1135, 1245], [565, 1265]], float)
    se_skirt = np.array([[695, 925], [995, 925], [1200, 1275], [555, 1345]], float)
    sk = st_skirt * (1.0 - u_seat) + se_skirt * u_seat
    sk = sk * (1.0 - 0.55 * u_air) + air_skirt * (0.55 * u_air)
    # Skirt lags behind torso tilt when seated so it rests flat on thighs
    sk_rot = math.radians(t_deg * (1.0 - 0.72 * u_seat))
    sc, ss = math.cos(sk_rot), math.sin(sk_rot)
    sk_pts = []
    for p in sk:
        v = p - HIP
        rv = np.array([v[0] * sc - v[1] * ss, v[0] * ss + v[1] * sc])
        sk_pts.append(pt(HIP + rv + np.array([dx, dy])))
    dr.polygon(sk_pts, fill=(48, 54, 76), outline=(255, 175, 80))

    # Legs skeleton
    hip_w = xf_torso(HIP)
    if dy < 160:
        for sx in (-100, 100):
            knee = np.array([835 + sx + dx * 0.3, 1780 + dy * 0.35])
            ankle = np.array([835 + sx * 0.9, FLOOR])
            dr.line([pt(hip_w + np.array([sx * 0.65, 0])), pt(knee), pt(ankle)], fill=(120, 210, 255), width=5)
    elif dy < 660:
        for sx in (-70, 70):
            knee = np.array([965 + sx * 0.7 + dx * 0.3, 1810 + (dy - 160) * 0.55])
            ankle = np.array([785 + sx * 0.8, FLOOR])
            dr.line([pt(hip_w + np.array([sx * 0.55, 0])), pt(knee), pt(ankle)], fill=(120, 240, 190), width=5)
    else:
        for knee, ankle in (
            (np.array([1030, 2385]), np.array([610, 2335])),
            (np.array([1215, 2345]), np.array([760, 2285])),
        ):
            dr.line([pt(hip_w), pt(knee), pt(ankle)], fill=(255, 150, 210), width=5)

    # Spine & shoulders & head
    dr.line([pt(hip_w), pt(xf_torso(WAIST)), pt(neck_w)], fill=(245, 245, 255), width=6)
    dr.line([pt(xf_torso(SHOULDER['left'])), pt(xf_torso(SHOULDER['right']))], fill=(245, 245, 255), width=5)
    hc = xf_head(HEAD_CENTER)
    r = 122 * scale
    dr.ellipse([hc[0] * scale - r, hc[1] * scale - r, hc[0] * scale + r, hc[1] * scale + r], outline=(255, 225, 175), width=3)
    # Gaze arrow on head so head tilt is unmistakable
    nose = xf_head(HEAD_CENTER + np.array([45, 15]))
    dr.line([pt(hc), pt(nose)], fill=(255, 210, 120), width=3)

    # Arms
    for side, col in (('left', (95, 230, 255)), ('right', (255, 125, 120))):
        el, pa = arm_pose(side, t)
        if side == 'right' and RAISE[0] <= t <= LOWER[1]:
            col = (255, 220, 85)
        elif t < T1:
            col = (255, 175, 100) if side == 'right' else (110, 255, 210)
        p_sh, p_el, p_pa = pt(xf_torso(SHOULDER[side])), pt(xf_torso(el)), pt(xf_torso(pa))
        dr.line([p_sh, p_el, p_pa], fill=col, width=5)
        for j in (p_sh, p_el, p_pa):
            dr.ellipse([j[0] - 4, j[1] - 4, j[0] + 4, j[1] + 4], fill=(255, 255, 255))

    dr.text((12, 10), f't={t:.2f}s | torso {t_deg:+.0f}deg', fill=(240, 245, 255))
    dr.text((12, 28), state_label(t), fill=(180, 220, 255))
    return im


if __name__ == '__main__':
    # 7-panel keyframe sheet showing EVERY phase of the fall!
    samples = [0.10, 0.28, 0.46, 0.90, 1.50, 2.86, 3.16]
    frames = [draw_frame(t, scale=0.22) for t in samples]
    tw, th = frames[0].size
    sheet = Image.new('RGB', (tw * len(frames) + 8 * (len(frames) + 1), th + 16), (10, 12, 18))
    for i, fr in enumerate(frames):
        sheet.paste(fr, (8 + i * (tw + 8), 8))
    sheet_path = OUT_DIR / 'chunhyang_fall_skeleton_sheet.png'
    sheet.save(sheet_path)

    # MP4: 1x full + 0.25x slow-mo of T1 slip/plop + 0.35x slow-mo of T1R rise
    ts = (
        list(np.linspace(0, END, int(END * 30)))
        + list(np.linspace(0, T1 + 0.25, 75))
        + list(np.linspace(UP - 0.25, END, 65))
    )
    f0 = draw_frame(0.0, scale=0.30)
    size = (f0.width // 16 * 16, f0.height // 16 * 16)
    mp4_path = OUT_DIR / 'chunhyang_fall_skeleton.mp4'
    writer = imageio_ffmpeg.write_frames(str(mp4_path), size, fps=30, codec='libx264', output_params=['-crf', '20', '-movflags', '+faststart'])
    writer.send(None)
    for t in ts:
        writer.send(np.asarray(draw_frame(t, scale=0.30).resize(size, Image.LANCZOS)).tobytes())
    writer.close()
    print('Saved:', sheet_path, mp4_path)
