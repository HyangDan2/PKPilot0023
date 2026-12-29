#!/usr/bin/env python3
"""Render Chunhyang 'greet' (입을 가리고 수줍게 한 손으로 우아하게 인사) skeleton review video & keyframe sheet.

Follows docs/standard/next-action.md Stage ① (뼈대 먼저 PO 확인):
- Color-coded FSM states: T0 Idle (slate), T1 Transition Cut 1..6 (amber), T2 Greet (rose), T1' Reverse (cyan)
- Shows 2x full 1.0x speed cycles (T0 -> T1 -> T2 -> T1' -> T0), then 0.25x slow-motion T1 and T1'
- Preserves Chunhyang's exact idle bone lengths and keeps feet anchored on the floor.
"""
import math
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = Path(__file__).resolve().parents[2] / 'work' / 'chunhyang'
OUT_DIR.mkdir(parents=True, exist_ok=True)
W, H = 1664, 2496

# Chunhyang Idle (T0) exact skeleton coordinates from assets/characters/chunhyang/idle/manifest.json
IDLE = {
    'crown': (840.0, 60.0),
    'face': (860.0, 280.0),
    'mouth': (862.0, 338.0),
    'neck': (815.0, 425.0),
    'chest': (855.0, 650.0),
    'hip': (865.0, 1180.0),
    'shoulder_left': (655.0, 520.0),
    'elbow_left': (565.0, 920.0),
    'wrist_left': (465.0, 1165.0),
    'hand_left': (430.0, 1270.0),
    'shoulder_right': (1010.0, 525.0),
    'elbow_right': (1100.0, 920.0),
    'wrist_right': (1200.0, 1150.0),
    'hand_right': (1240.0, 1265.0),
    'hip_left': (740.0, 1230.0),
    'knee_left': (715.0, 1615.0),
    'ankle_left': (650.0, 2220.0),
    'hip_right': (960.0, 1230.0),
    'knee_right': (950.0, 1615.0),
    'ankle_right': (985.0, 2220.0),
}

# FSM durations (seconds)
T1_DUR = 0.18   # 6 transition cuts (0.03s each)
T2_DUR = 2.40   # Shy graceful one-hand wave while covering mouth
T1R_DUR = 0.18  # Smooth reverse T1'
ACTION_DUR = T1_DUR + T2_DUR + T1R_DUR  # 2.76s

# Exact T1 6-cut arm keyframes (pose 0 = Idle, poses 1..6 = T1 cuts 1..6, pose 7 = T2 base)
# Viewer-LEFT arm: rises smoothly to lightly cover mouth (842, 345) with fingertips
# Viewer-RIGHT arm: rises gracefully out to the right side for a refined small-arc wave
LEFT_ARM_POSES = [
    # (elbow, wrist, hand)
    ((565, 920), (465, 1165), (430, 1270)),   # 0: T0 Idle
    ((580, 912), (535, 1140), (528, 1242)),   # 1: T1 Cut 1 (inward start)
    ((605, 895), (625, 1055), (650, 1142)),   # 2: T1 Cut 2 (crossing lower waist)
    ((638, 868), (710, 915),  (755, 975)),    # 3: T1 Cut 3 (passing obi/waist)
    ((665, 830), (768, 735),  (805, 650)),    # 4: T1 Cut 4 (rising past chest)
    ((688, 785), (795, 560),  (828, 465)),    # 5: T1 Cut 5 (approaching chin)
    ((705, 755), (812, 465),  (844, 362)),    # 6: T1 Cut 6 (hand lightly near mouth)
    ((712, 745), (816, 448),  (846, 348)),    # 7: T2 Base (shyly covering mouth)
]

RIGHT_ARM_POSES = [
    # (elbow, wrist, hand)
    ((1100, 920), (1200, 1150), (1240, 1265)),  # 0: T0 Idle
    ((1106, 912), (1222, 1105), (1268, 1205)),  # 1: T1 Cut 1 (elbow lifts out)
    ((1114, 898), (1252, 1015), (1308, 1095)),  # 2: T1 Cut 2 (forearm swings up)
    ((1120, 882), (1268, 895),  (1328, 945)),   # 3: T1 Cut 3 (horizontal pass)
    ((1122, 868), (1262, 770),  (1316, 780)),   # 4: T1 Cut 4 (rising to chest height)
    ((1120, 856), (1244, 675),  (1288, 635)),   # 5: T1 Cut 5 (approaching shoulder height)
    ((1116, 848), (1232, 622),  (1268, 545)),   # 6: T1 Cut 6 (poised for graceful wave)
    ((1115, 845), (1230, 612),  (1262, 528)),   # 7: T2 Base (graceful open wave pose)
]

HEAD_TILTS = [0.0, -0.5, -1.2, -2.1, -3.0, -3.8, -4.4, -4.6]
TORSO_LEANS = [0.0, -0.15, -0.35, -0.55, -0.8, -1.0, -1.15, -1.2]
HIP_DROPS = [0.0, 1.0, 2.5, 4.0, 5.2, 6.0, 6.5, 6.5]

# Graceful gathered leg stance: knees & ankles draw gently closer together along floor y=2220
LEFT_LEG_POSES = [
    # (hip, knee, ankle)
    ((740, 1230), (715, 1615), (650, 2220)),  # 0: T0 Idle (wide)
    ((742, 1231), (722, 1616), (664, 2220)),  # 1: T1 Cut 1
    ((745, 1232), (732, 1618), (684, 2220)),  # 2: T1 Cut 2
    ((748, 1234), (744, 1619), (706, 2220)),  # 3: T1 Cut 3
    ((751, 1235), (754, 1621), (726, 2220)),  # 4: T1 Cut 4
    ((753, 1236), (762, 1622), (740, 2220)),  # 5: T1 Cut 5
    ((755, 1236), (766, 1622), (748, 2220)),  # 6: T1 Cut 6
    ((756, 1236), (768, 1622), (752, 2220)),  # 7: T2 Base (gracefully gathered)
]

RIGHT_LEG_POSES = [
    # (hip, knee, ankle)
    ((960, 1230), (950, 1615), (985, 2220)),  # 0: T0 Idle (wide)
    ((958, 1231), (944, 1616), (974, 2220)),  # 1: T1 Cut 1
    ((955, 1232), (935, 1617), (958, 2220)),  # 2: T1 Cut 2
    ((952, 1234), (924, 1618), (940, 2220)),  # 3: T1 Cut 3
    ((949, 1235), (914, 1619), (924, 2220)),  # 4: T1 Cut 4
    ((947, 1236), (906, 1620), (912, 2220)),  # 5: T1 Cut 5
    ((945, 1236), (901, 1620), (906, 2220)),  # 6: T1 Cut 6
    ((944, 1236), (898, 1620), (902, 2220)),  # 7: T2 Base (gracefully gathered)
]


def rot_pt(pt, pivot, deg):
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    dx, dy = pt[0] - pivot[0], pt[1] - pivot[1]
    return (pivot[0] + dx * c - dy * s, pivot[1] + dx * s + dy * c)


def lerp(a, b, u):
    return a + (b - a) * u


def lerp_pt(a, b, u):
    return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)


def smoothstep(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def eval_pose_chain(poses, f):
    """Evaluate smoothly interpolated (elbow, wrist, hand) along 0..7 pose chain."""
    f = max(0.0, min(len(poses) - 1.0, f))
    i = min(int(math.floor(f)), len(poses) - 2)
    u = smoothstep(f - i)
    p0, p1 = poses[i], poses[i + 1]
    return (lerp_pt(p0[0], p1[0], u), lerp_pt(p0[1], p1[1], u), lerp_pt(p0[2], p1[2], u))


def eval_scalar_chain(vals, f):
    f = max(0.0, min(len(vals) - 1.0, f))
    i = min(int(math.floor(f)), len(vals) - 2)
    return lerp(vals[i], vals[i + 1], smoothstep(f - i))


def skeleton_at(t_action):
    """Return (joints_dict, state_name, cut_num, info_text, color_rgb) for action time t_action."""
    pts = dict(IDLE)

    if t_action < 0.0 or t_action >= ACTION_DUR:
        # T0 Idle subtle breathing
        t_idle = t_action if t_action < 0 else (t_action - ACTION_DUR)
        breath = math.sin(t_idle * 2 * math.pi / 4.8)
        torso_rot = 0.4 * math.sin(t_idle * 2 * math.pi / 12.0)
        head_rot = -1.2 * math.sin(t_idle * 2 * math.pi / 12.0)
        for k in ('chest', 'neck', 'shoulder_left', 'shoulder_right', 'elbow_left', 'wrist_left', 'hand_left',
                  'elbow_right', 'wrist_right', 'hand_right', 'face', 'mouth', 'crown'):
            p = (pts[k][0], pts[k][1] - 2.4 * breath)
            pts[k] = rot_pt(p, pts['hip'], torso_rot)
        for k in ('face', 'mouth', 'crown'):
            pts[k] = rot_pt(pts[k], pts['neck'], head_rot)
        return pts, 'T0 IDLE', 0, 'Idle breathing (baseline)', (130, 170, 215)

    if t_action < T1_DUR:
        u = t_action / T1_DUR
        f = u * 7.0
        cut = min(6, int(u * 6) + 1)
        l_arm = eval_pose_chain(LEFT_ARM_POSES, f)
        r_arm = eval_pose_chain(RIGHT_ARM_POSES, f)
        l_leg = eval_pose_chain(LEFT_LEG_POSES, f)
        r_leg = eval_pose_chain(RIGHT_LEG_POSES, f)
        hip_drop = eval_scalar_chain(HIP_DROPS, f)
        hip_sway_x = 0.0
        torso_rot = eval_scalar_chain(TORSO_LEANS, f)
        head_rot = eval_scalar_chain(HEAD_TILTS, f)
        state, col = 'T1 TRANSIENT', (250, 185, 70)
        info = f'Cut {cut}/6 (raise arms + gather legs gracefully)'
    elif t_action < T1_DUR + T2_DUR:
        t2 = t_action - T1_DUR
        u = t2 / T2_DUR
        # Envelope so wave & body sway start and end smoothly at 0
        env = math.sin(min(1.0, t2 / 0.30) * math.pi / 2) * math.sin(min(1.0, (T2_DUR - t2) / 0.30) * math.pi / 2)
        # 2.5 graceful, unhurried wave cycles on viewer-right forearm & wrist
        wave_phase = t2 * 2 * math.pi * (2.5 / T2_DUR)
        fore_deg = 9.0 * math.sin(wave_phase) * env
        wrist_deg = 15.0 * math.sin(wave_phase - 0.45) * env
        # Organic left-right body sway (feet planted, hips & knees shift weight softly, head lags gently)
        sway_phase = t2 * 2 * math.pi * (1.25 / T2_DUR)
        hip_sway_x = 16.0 * math.sin(sway_phase) * env
        torso_rot = -1.2 + 2.3 * math.sin(sway_phase) * env
        head_rot = -4.6 + 2.6 * math.sin(sway_phase - 0.45) * env
        hip_drop = HIP_DROPS[7] + 2.2 * abs(math.sin(sway_phase)) * env
        # Subtle breathing & sway follow-through on mouth-covering left arm
        l_float = 2.4 * math.sin(sway_phase - 0.3) * env

        l_el, l_wr, l_ha = LEFT_ARM_POSES[7]
        l_wr = rot_pt(l_wr, l_el, l_float)
        l_ha = rot_pt(l_ha, l_el, l_float)
        l_arm = (l_el, l_wr, l_ha)

        r_el, r_wr, r_ha = RIGHT_ARM_POSES[7]
        r_wr = rot_pt(r_wr, r_el, fore_deg)
        r_ha = rot_pt(rot_pt(r_ha, r_el, fore_deg), r_wr, wrist_deg)
        r_arm = (r_el, r_wr, r_ha)
        l_leg = LEFT_LEG_POSES[7]
        r_leg = RIGHT_LEG_POSES[7]
        cut = 0
        state, col = 'T2 GREET', (245, 95, 130)
        info = f'Sway {hip_sway_x:+.0f}px / torso {torso_rot:+.1f}° / wave fore {fore_deg:+.1f}°'
    else:
        u = (t_action - (T1_DUR + T2_DUR)) / T1R_DUR
        f = (1.0 - u) * 7.0
        cut = max(1, 6 - int(u * 6))
        l_arm = eval_pose_chain(LEFT_ARM_POSES, f)
        r_arm = eval_pose_chain(RIGHT_ARM_POSES, f)
        l_leg = eval_pose_chain(LEFT_LEG_POSES, f)
        r_leg = eval_pose_chain(RIGHT_LEG_POSES, f)
        hip_drop = eval_scalar_chain(HIP_DROPS, f)
        hip_sway_x = 0.0
        torso_rot = eval_scalar_chain(TORSO_LEANS, f)
        head_rot = eval_scalar_chain(HEAD_TILTS, f)
        state, col = "T1' RETURN", (85, 215, 235)
        info = f'Reverse Cut {cut}/6 -> Idle'

    # Apply gathered legs + subtle weight shift (ankles planted, knees follow 45%, hips 100%)
    l_hip, l_knee, l_ank = l_leg
    r_hip, r_knee, r_ank = r_leg
    pts['hip_left'] = (l_hip[0] + hip_sway_x, l_hip[1] + hip_drop)
    pts['knee_left'] = (l_knee[0] + hip_sway_x * 0.45, l_knee[1] + hip_drop * 0.5)
    pts['ankle_left'] = l_ank
    pts['hip_right'] = (r_hip[0] + hip_sway_x, r_hip[1] + hip_drop)
    pts['knee_right'] = (r_knee[0] + hip_sway_x * 0.45, r_knee[1] + hip_drop * 0.5)
    pts['ankle_right'] = r_ank
    pts['hip'] = (pts['hip'][0] + hip_sway_x, pts['hip'][1] + hip_drop)

    # Apply torso lean/sway around hip to upper body
    pts['elbow_left'], pts['wrist_left'], pts['hand_left'] = l_arm
    pts['elbow_right'], pts['wrist_right'], pts['hand_right'] = r_arm
    for k in ('chest', 'neck', 'shoulder_left', 'shoulder_right', 'elbow_left', 'wrist_left', 'hand_left',
              'elbow_right', 'wrist_right', 'hand_right', 'face', 'mouth', 'crown'):
        p = (pts[k][0] + hip_sway_x, pts[k][1] + hip_drop)
        pts[k] = rot_pt(p, pts['hip'], torso_rot)
    # Apply shy head tilt around neck
    for k in ('face', 'mouth', 'crown'):
        pts[k] = rot_pt(pts[k], pts['neck'], head_rot)
    return pts, state, cut, info, col


def draw_frame(base_bg, pts, state, cut, info, col, t_action, speed_label):
    im = base_bg.copy()
    draw = ImageDraw.Draw(im, 'RGBA')

    # Scale factor from 1664x2496 -> 720x1080
    sx = im.width / W
    sy = im.height / H
    def S(p):
        return (p[0] * sx, p[1] * sy)

    # Legs (highlighted in active state so the gathered stance is clearly visible!)
    leg_col = col if state != 'T0 IDLE' else (170, 185, 205)
    for a, b in [('hip_left', 'knee_left'), ('knee_left', 'ankle_left'),
                 ('hip_right', 'knee_right'), ('knee_right', 'ankle_right')]:
        draw.line([S(pts[a]), S(pts[b])], fill=(*leg_col, 230), width=5)

    # Torso & head bones
    static_bones = [
        ('hip', 'chest'), ('chest', 'neck'),
        ('shoulder_left', 'chest'), ('chest', 'shoulder_right'),
        ('neck', 'face'), ('face', 'crown'),
    ]
    for a, b in static_bones:
        draw.line([S(pts[a]), S(pts[b])], fill=(170, 185, 205, 210), width=4)

    # Head oval + mouth target indicator
    fc = S(pts['face'])
    draw.ellipse([fc[0]-32, fc[1]-40, fc[0]+32, fc[1]+40], outline=(210, 220, 235, 190), width=3)
    mc = S(pts['mouth'])
    draw.ellipse([mc[0]-6, mc[1]-4, mc[0]+6, mc[1]+4], fill=(255, 130, 150, 220))

    # Viewer-LEFT arm (mouth-covering arm) — rose/gold accent
    l_col = col if state != 'T0 IDLE' else (130, 170, 215)
    for a, b, w in [('shoulder_left', 'elbow_left', 6), ('elbow_left', 'wrist_left', 6), ('wrist_left', 'hand_left', 5)]:
        draw.line([S(pts[a]), S(pts[b])], fill=(*l_col, 245), width=w)
    # Fan fingers silhouette on mouth-covering hand
    lh = S(pts['hand_left'])
    draw.ellipse([lh[0]-13, lh[1]-13, lh[0]+13, lh[1]+13], fill=(*l_col, 160), outline=(255, 255, 255, 230), width=2)

    # Viewer-RIGHT arm (graceful waving arm) — bright accent
    r_col = (255, 140, 180) if state == 'T2 GREET' else col
    for a, b, w in [('shoulder_right', 'elbow_right', 6), ('elbow_right', 'wrist_right', 6), ('wrist_right', 'hand_right', 5)]:
        draw.line([S(pts[a]), S(pts[b])], fill=(*r_col, 245), width=w)
    rh = S(pts['hand_right'])
    draw.ellipse([rh[0]-14, rh[1]-14, rh[0]+14, rh[1]+14], fill=(*r_col, 175), outline=(255, 255, 255, 240), width=2)

    # Draw joint dots
    for k, p in pts.items():
        if k == 'mouth':
            continue
        sp = S(p)
        r = 5 if k in ('elbow_left', 'wrist_left', 'elbow_right', 'wrist_right', 'neck', 'hip') else 4
        draw.ellipse([sp[0]-r, sp[1]-r, sp[0]+r, sp[1]+r], fill=(255, 255, 255, 240), outline=(25, 28, 36, 255), width=1)

    # Top HUD bar
    draw.rectangle([0, 0, im.width, 86], fill=(16, 18, 26, 225))
    draw.rectangle([16, 16, 220, 52], fill=(*col, 230))
    draw.text((28, 26), f'{state}' + (f' #{cut}' if cut else ''), fill=(15, 16, 22, 255))
    draw.text((236, 22), f'Chunhyang Greet Skeleton  |  {speed_label}  |  t={t_action:+.2f}s', fill=(235, 240, 248, 255))
    draw.text((236, 48), info, fill=(185, 198, 215, 255))

    # Bottom legend
    draw.rectangle([0, im.height - 36, im.width, im.height], fill=(16, 18, 26, 210))
    draw.text((16, im.height - 26), 'Left hand: shy mouth-cover  |  Right hand: graceful wave (fore +-8.5 deg, wrist +-14 deg, 2.4s)  |  T1: 0.18s (6 cuts)', fill=(190, 200, 215, 255))
    return im


def main():
    # Prepare faded key_idle.png background at 720x1080 (exact 2:3 ratio of 1664x2496)
    out_w, out_h = 720, 1080
    ref = Image.open(ROOT / 'assets/characters/chunhyang/idle/images/reference.png').convert('RGBA')
    ref = ref.resize((out_w, out_h), Image.LANCZOS)
    bg = Image.new('RGBA', (out_w, out_h), (24, 26, 36, 255))
    # Dim reference to 30% opacity
    r_arr = np.array(ref, dtype=np.float32)
    r_arr[..., 3] *= 0.30
    bg.alpha_composite(Image.fromarray(r_arr.astype(np.uint8), 'RGBA'))
    base_bg = bg.convert('RGB')

    # 1. Build video frames:
    # - 2x full normal-speed cycles: t in [-0.7s .. ACTION_DUR + 0.7s] at 60fps
    # - 0.25x slow-motion T1: t in [-0.05s .. T1_DUR + 0.15s]
    # - 0.25x slow-motion T1': t in [T1_DUR + T2_DUR - 0.15s .. ACTION_DUR + 0.05s]
    fps = 60
    schedule = []
    once = [i / fps for i in range(-42, int((ACTION_DUR + 0.7) * fps))]
    for t in once * 2:
        schedule.append((t, '1.0x'))
    # Slow-mo T1 (0.25x -> 240 steps/s)
    t_s = -0.05
    while t_s <= T1_DUR + 0.15:
        schedule.append((t_s, '0.25x SLOW (T1)'))
        t_s += 1.0 / (fps * 4)
    # Slow-mo T1' (0.25x)
    t_s = T1_DUR + T2_DUR - 0.15
    while t_s <= ACTION_DUR + 0.05:
        schedule.append((t_s, "0.25x SLOW (T1')"))
        t_s += 1.0 / (fps * 4)

    mp4_path = OUT_DIR / 'chunhyang_greet_skeleton.mp4'
    writer = imageio_ffmpeg.write_frames(
        str(mp4_path), (out_w, out_h), fps=fps, codec='libx264',
        output_params=['-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart']
    )
    writer.send(None)
    for t, label in schedule:
        pts, state, cut, info, col = skeleton_at(t)
        frame = draw_frame(base_bg, pts, state, cut, info, col, t, label)
        writer.send(np.asarray(frame).tobytes())
    writer.close()
    print(f'Saved {mp4_path} ({len(schedule)/fps:.1f}s)')

    # 2. Keyframe contact sheet (10 key moments: T0, T1 Cut 1..6, T2 Wave A, T2 Wave B, T1' Return)
    moments = [
        (-0.2, 'T0 Idle'),
        (0.015, 'T1 Cut 1'),
        (0.045, 'T1 Cut 2'),
        (0.075, 'T1 Cut 3'),
        (0.105, 'T1 Cut 4'),
        (0.135, 'T1 Cut 5'),
        (0.165, 'T1 Cut 6'),
        (T1_DUR + 0.45, 'T2 Wave +'),
        (T1_DUR + 1.00, 'T2 Wave -'),
        (T1_DUR + T2_DUR + 0.09, "T1' Return"),
    ]
    tw, th = 300, 450
    sheet = Image.new('RGB', (tw * 5, th * 2), (18, 20, 28))
    for idx, (t, lbl) in enumerate(moments):
        pts, state, cut, info, col = skeleton_at(t)
        fr = draw_frame(base_bg, pts, state, cut, info, col, t, lbl).resize((tw, th), Image.LANCZOS)
        sheet.paste(fr, ((idx % 5) * tw, (idx // 5) * th))
    sheet_path = OUT_DIR / 'chunhyang_greet_skeleton_sheet.png'
    sheet.save(sheet_path)
    print(f'Saved {sheet_path}')


if __name__ == '__main__':
    main()
