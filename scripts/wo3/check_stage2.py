#!/usr/bin/env python3
"""Verify repeated Stage 2 publication and an interrupted generation in a disposable copy."""
import hashlib
import os
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = Path(os.environ.get('PK23_STAGE2_EVIDENCE', ROOT / 'docs/wo-0005-evidence/gate-b')).resolve()
MASTER = Path('assets/wo-0003/master.png')
REFERENCE = Path('public/master/b.png')
MANIFEST = Path('public/parts/manifest.json')
BASELINE = '1d444524b8028eea09d3f14395733611302fcbd1'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inspect(root):
    raw = (root / MANIFEST).read_bytes()
    manifest = json.loads(raw)
    layers = manifest['layers']
    assert [layer['name'] for layer in layers] == [
        'background', 'hair_back', 'body', 'head', 'eyes', 'mouth',
        'hair_side', 'hair_front', 'foreground'
    ]
    assert [layer['z'] for layer in layers] == list(range(len(layers)))
    assert manifest['eyeStates'] == layers[4]['states']
    assert layers[4]['rect'] == [452, 352, 292, 200] and layers[5]['rect'] == [507, 500, 96, 74]
    assert all(sha((root / name).read_bytes()) == digest
               for name, digest in manifest['generation']['sources'].items())
    assert sha((root / manifest['generation']['script']).read_bytes()) == manifest['generation']['scriptSha256']
    hashes = {}
    for layer in layers:
        paths = layer.get('states', {'default': layer['src']})
        assert layer['src'] in paths.values()
        for source in paths.values():
            entry = manifest['assets'][source]
            path = root / 'public' / source
            file_hash = sha(path.read_bytes())
            with Image.open(path) as image:
                rgba = image.convert('RGBA')
                pixel_hash = sha(rgba.tobytes())
                assert image.format == 'PNG' and list(image.size) == layer['rect'][2:]
                assert image.mode == entry['pngMode']
                assert list(rgba.getchannel('A').getextrema()) == entry['alphaRange']
                assert entry['layer'] == layer['name']
            assert entry['rect'] == layer['rect']
            assert (file_hash, pixel_hash) == (entry['sha256'], entry['rgbaSha256'])
            hashes[source] = {'sha256': file_hash, 'rgbaSha256': pixel_hash}
    assert set(hashes) == set(manifest['assets'])
    return {'manifestSha256': sha(raw), 'assets': hashes}


def main():
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    runs = []
    for i in range(1, 4):
        ret = subprocess.run([sys.executable, 'scripts/wo3/stage2_parts.py'], cwd=ROOT,
                             check=True, capture_output=True, text=True)
        (EVIDENCE / f'stage2-run-{i}.txt').write_text(ret.stdout)
        runs.append(inspect(ROOT))
    assert runs[0] == runs[1] == runs[2]

    artwork = {}
    for asset in (MASTER, REFERENCE):
        original = subprocess.check_output(['git', 'show', f'{BASELINE}:{asset}'], cwd=ROOT)
        artwork[str(asset)] = sha((ROOT / asset).read_bytes())
        assert artwork[str(asset)] == sha(original)

    with TemporaryDirectory(prefix='pkpilot-stage2-failure-') as temp:
        root = Path(temp)
        for name in ('assets/wo-0003', 'public', 'scripts/wo3'):
            shutil.copytree(ROOT / name, root / name)
        # Use the current rig metadata with the legacy PNG paths as the previous publication.
        previous = json.loads((root / MANIFEST).read_bytes())
        mouth = next(layer for layer in previous['layers'] if layer['name'] == 'mouth')
        candidate = (root / 'public' / mouth['src']).parent
        for layer in previous['layers']:
            if layer['name'] == 'eyes':
                layer['states'] = {state: f'parts/eyes_{state}.png' for state in layer['states']}
                layer['src'] = layer['states']['open']
                previous['eyeStates'] = layer['states']
            elif layer['name'] == 'mouth':
                layer['src'] = 'parts/mouth.png'
        old = (json.dumps(previous, ensure_ascii=False, indent=2) + '\n').encode()
        (root / MANIFEST).write_bytes(old)
        damaged = candidate / 'mouth.png'
        damaged.write_bytes(b'incomplete candidate')
        fail = subprocess.run([sys.executable, 'scripts/wo3/stage2_parts.py'], cwd=root,
                              capture_output=True, text=True)
        assert fail.returncode != 0 and 'different content' in fail.stderr, fail.stderr
        assert (root / MANIFEST).read_bytes() == old
        for layer in json.loads(old)['layers']:
            for src in layer.get('states', {'default': layer['src']}).values():
                path = root / 'public' / src
                assert path.read_bytes() == (ROOT / 'public' / src).read_bytes()
        shutil.rmtree(candidate)
        subprocess.run([sys.executable, 'scripts/wo3/stage2_parts.py'], cwd=root,
                       check=True, stdout=subprocess.DEVNULL)
        assert inspect(root) == runs[0]

    data = {'runs': runs, 'approved_artwork': artwork, 'partial_failure': {
        'injected': 'incomplete candidate mouth PNG in a disposable copy',
        'exit_code': fail.returncode, 'prior_manifest_and_assets_preserved': True,
        'retry_matches_verified_manifest': True,
    }}
    (EVIDENCE / 'stage2-qa.json').write_text(json.dumps(data, indent=2) + '\n')
    print('Stage 2 verified: three identical generations, prior manifest survives failure, retry matches')


if __name__ == '__main__':
    main()
