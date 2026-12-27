#!/usr/bin/env python3
"""Stop when the parts of an action could get mixed up.

    python scripts/characters/check_art.py            # every character
    python scripts/characters/check_art.py hyangdani

Checks every picture of sources/<character>/art.json that has a `group` ("<action>/<group>"),
waiting or received, against the groups declared in sources/<character>/parts-<action>.json:
one picture draws one body part, sits in the folder of its group, and makes one layer named after it.
"""
import json
import sys
from pathlib import Path

SOURCES = Path(__file__).resolve().parents[2] / 'sources'


def check(folder):
    art = json.loads((folder / 'art.json').read_text())
    items = art['art'] + art.get('pending', [])
    plans = {p.stem[6:]: json.loads(p.read_text()) for p in sorted(folder.glob('parts-*.json'))}
    wrong, owner, files = [], {}, set()
    for item in items:
        if item['file'] in files:
            wrong.append(f"{item['file']} is listed twice")
        files.add(item['file'])
        for layer in item['layers']:
            owner.setdefault(layer, []).append(item)
    for action, plan in plans.items():
        for name, group in plan['groups'].items():
            for layer, part in group['parts'].items():
                if not layer.startswith(name + '_'):
                    wrong.append(f'{layer} must start with {name}_')
                if part['body'] not in plan['bodies']:
                    wrong.append(f"{layer}: unknown body part {part['body']}")
                if 'reuse' in part:
                    if layer in owner:
                        wrong.append(f'{layer} is reused from {part["reuse"]}, it needs no picture')
                    continue
                made = owner.get(layer, [])
                if len(made) > 1:
                    wrong.append(f"{layer} comes from {len(made)} pictures: {', '.join(i['file'] for i in made)}")
                for item in made:
                    home = f'gemini-{action}/{name}/{layer}.png'
                    if item['file'] != home:
                        wrong.append(f"{layer} must come from {home}, not {item['file']}")
                    if item.get('group') != f'{action}/{name}':
                        wrong.append(f"{item['file']}: group must be {action}/{name}")
    for item in items:
        if 'group' not in item:
            continue
        action, _, name = item['group'].partition('/')
        known = plans.get(action, {}).get('groups', {}).get(name, {}).get('parts', {})
        if item['use'] != 'part' or len(item['layers']) != 1:
            wrong.append(f"{item['file']} must be a part that makes exactly one layer")
        if item.get('set') != action:
            wrong.append(f"{item['file']}: set must be {action}, or another action's build picks it up")
        for layer in item['layers']:
            if layer not in known:
                wrong.append(f"{layer} is not planned in {item['group']}")
    return wrong, sum('group' in i for i in items)


def main():
    names = sys.argv[1:] or sorted(p.parent.name for p in SOURCES.glob('*/art.json'))
    failed = False
    for name in names:
        wrong, count = check(SOURCES / name)
        print(f'{name}: {count} grouped pictures, {len(wrong)} problems')
        for line in wrong:
            print('  ' + line)
        failed |= bool(wrong)
    sys.exit(failed)


if __name__ == '__main__':
    main()
