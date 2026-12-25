#!/usr/bin/env python3
"""Zip an action folder, or the current character as a complete package.

usage: pack.py <action-folder> <out.zip>
       pack.py --character <out.zip> [action-folder ...]
"""
import json
from pathlib import Path
import sys
import zipfile

PUBLIC = Path(__file__).resolve().parents[2] / 'public'


def write(out, files):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in sorted(files.items()):
            # Fixed timestamps: the same input always gives the same zip.
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED if name.endswith('.png') else zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    print(f'{out}  {len(files)} files  {out.stat().st_size / 1e6:.2f} MB')


def action_files(folder, prefix=''):
    """action.json and exactly the images it names."""
    folder = Path(folder)
    text = (folder / 'action.json').read_bytes()
    names = {part['src'] for part in json.loads(text).get('parts', [])}
    return {prefix + 'action.json': text, **{prefix + name: (folder / name).read_bytes() for name in names}}


def character_files(actions):
    manifest = json.loads((PUBLIC / 'parts/manifest.json').read_text())
    names = {manifest['reference'], *manifest['eyeStates'].values()}
    for layer in manifest['layers']:
        names |= {layer['src'], *layer.get('states', {}).values()}
    names |= set(manifest['rig'].get('gesture', {}).get('pieces', []))
    repair = manifest['rig'].get('articulation', {}).get('arm', {}).get('backgroundRepair')
    if repair:
        names.add(repair['src'])
    files = {name: (PUBLIC / name).read_bytes() for name in names}
    manifest['actions'] = []
    for folder in actions:
        prefix = f'actions/{Path(folder).resolve().name}/'
        files |= action_files(folder, prefix)
        manifest['actions'].append(prefix + 'action.json')
    files['parts/manifest.json'] = json.dumps(manifest, ensure_ascii=False, indent=2).encode()
    return files


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    if sys.argv[1] == '--character':
        write(sys.argv[2], character_files(sys.argv[3:]))
    else:
        write(sys.argv[2], action_files(sys.argv[1]))
