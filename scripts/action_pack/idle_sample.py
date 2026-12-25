#!/usr/bin/env python3
"""Write samples/idle/action.json: the manifest's natural idle, as action tracks."""
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]


def keys(end, *cues):
    """[amount, start, rise, hold, fall] cues, one after another, as [time, value] keys."""
    out = [[0, 0]]
    for amount, start, rise, hold, fall in sorted(cues, key=lambda cue: cue[1]):
        assert start > out[-1][0], 'cues overlap'
        for at, value in ((start, 0), (start + rise, amount), (start + rise + hold, amount), (start + rise + hold + fall, 0)):
            out.append([round(at, 3), round(value, 4)])
    return out + [[end, 0]]


def main():
    manifest = json.loads((ROOT / 'public/parts/manifest.json').read_text())
    rig, natural = manifest['rig'], manifest['naturalProfile']
    end = natural['period']
    head = rig['articulation']['head']['preferred']
    elbow = math.degrees(rig['gesture']['amplitude'] * rig['articulation']['arm']['preferred'])
    scaled = lambda cue, by: [cue[0] * by, *cue[1:]]
    action = {
        'format': 'pkp-action/1', 'id': 'idle', 'characterId': manifest['characterId'], 'label': 'Idle',
        'description': '현재 자연 Idle(24초)을 동작 형식으로 옮긴 것. 호흡·머리카락·눈 깜빡임은 엔진이 항상 더합니다.',
        'duration': end, 'loop': True,
        'tracks': {
            'rig.headTilt': keys(end, scaled(natural['head']['left'], head), scaled(natural['head']['right'], -head)),
            'rig.elbow': keys(end, *(scaled(natural['arm'][name], elbow) for name in ('lift', 'lower'))),
            'rig.wrist': keys(end, scaled(natural['arm']['wristCue'], math.degrees(1))),
            'rig.finger': keys(end, scaled(natural['finger']['cue'], math.degrees(1))),
        },
    }
    text = json.dumps(action, ensure_ascii=False, indent=2)
    text = re.sub(r'\[\s+([^\[\]{}]*?)\s+\]', lambda m: '[' + re.sub(r'\s*\n\s*', ' ', m[1]) + ']', text)
    out = ROOT / 'samples/idle/action.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text + '\n')
    print(out)


if __name__ == '__main__':
    main()
