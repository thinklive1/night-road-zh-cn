"""Verify a packed build and extract an isolated renderer for local smoke tests."""

import argparse
import json
from pathlib import Path

from asar import Asar
from project import DIST, WORK, SCENES, scene_plan, protected_tokens, sha


def verify(original, result, manifest):
    if sha(original.path.read_bytes()) != manifest['source_sha256']:
        raise ValueError('Wrong original archive for this release')
    assert original.entries.keys() == result.entries.keys()
    fingerprints = manifest['file_sha256']
    checked_scenes = 0
    for name, entry in original.entries.items():
        if entry.get('unpacked'):
            assert entry == result.entries[name]
            continue
        expected = sha(original.read(name)) if name not in fingerprints else fingerprints[name]
        assert sha(result.read(name)) == expected, name
        if not name.startswith(SCENES) or not name.endswith('.txt.json'):
            continue
        old = json.loads(original.read(name))
        new = json.loads(result.read(name))
        lines = result.read(name.removesuffix('.json')).decode('utf-8-sig').replace('\r\n', '\n').split('\n')
        assert new['lines'] == lines, name
        assert len(old['lines']) == len(lines), name
        assert {key: val for key, val in old.items() if key != 'lines'} == {
            key: val for key, val in new.items() if key != 'lines'}, name
        for i, (before, after) in enumerate(zip(scene_plan(old['lines']), scene_plan(lines)), 1):
            assert len(before) == len(after), (name, i)
            for (translatable, source), (status, target) in zip(before, after):
                assert translatable == status, (name, i)
                if translatable:
                    assert protected_tokens(source) == protected_tokens(target), (name, i)
                else:
                    assert source == target, (name, i)
        checked_scenes += 1
    assert checked_scenes
    print(f'ASAR verified: {checked_scenes} scenes, {len(fingerprints)} overlay files, TXT/JSON, labels and CRC.')


def extract_renderer(asar, directory):
    for name in asar.entries:
        if name.startswith('deploy/'):
            path = directory / name.removeprefix('deploy/')
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(asar.read(name))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('--dist', type=Path, default=DIST)
    parser.add_argument('--extract', action='store_true')
    args = parser.parse_args()
    manifest = json.loads((args.dist / 'manifest.json').read_text(encoding='utf8'))
    with Asar(args.original) as original, Asar(args.dist / 'app.asar') as localized:
        verify(original, localized, manifest)
        if args.extract:
            extract_renderer(localized, WORK / 'renderer')


if __name__ == '__main__':
    main()
