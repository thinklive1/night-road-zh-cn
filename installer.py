"""Install or restore a Night Road overlay for a specific Steam build."""

import argparse
import hashlib
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from asar import Asar


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def manifest_from(bundle):
    with zipfile.ZipFile(bundle) as archive:
        manifest = json.loads(archive.read('manifest.json'))
        entries = {}
        for name, fingerprint in manifest['file_sha256'].items():
            if not name.startswith('deploy/') or '..' in name.split('/'):
                raise ValueError(f'Invalid overlay entry: {name}')
            data = archive.read(name)
            if hashlib.sha256(data).hexdigest() != fingerprint:
                raise ValueError(f'Overlay checksum mismatch: {name}')
            entries[name] = data
    if manifest['app_id'] != 1290270:
        raise ValueError('This package is for a different Steam app')
    return manifest, entries


def install(game, bundle, restore=False):
    resources = game / 'resources'
    target = resources / 'app.asar'
    backup = resources / 'app.asar.night-road-zh-cn-original'
    stamp = resources / 'night-road-zh-cn.json'
    if not (game / 'NightRoad.exe').is_file() or not target.is_file():
        raise ValueError('Select the Night Road game directory')
    manifest, entries = manifest_from(bundle)
    current = sha(target)
    original = manifest['source_sha256']
    installed = json.loads(stamp.read_text(encoding='utf8')) if stamp.is_file() else {}
    if current not in {original, installed.get('installed_sha256'), installed.get('previous_sha256')}:
        raise ValueError('Current ASAR does not match this release or a previous installation')
    if restore:
        if current == original:
            print('原版已在使用。')
            return
        if not backup.is_file() or sha(backup) != original:
            raise ValueError('Original backup missing or changed')
    elif backup.is_file() and sha(backup) != original:
        raise ValueError('An existing backup belongs to a different version')
    with tempfile.TemporaryDirectory(prefix='night-road-zh-', dir=resources) as directory:
        replacement = Path(directory) / target.name
        if restore:
            shutil.copyfile(backup, replacement)
        else:
            if not backup.is_file():
                initial_backup = Path(directory) / backup.name
                shutil.copyfile(target, initial_backup)
                if sha(initial_backup) != original:
                    raise RuntimeError('Original changed while installing')
                initial_backup.replace(backup)
            with Asar(backup) as source:
                source.write(replacement, entries)
            with Asar(replacement) as result:
                for name, data in entries.items():
                    if result.read(name) != data:
                        raise RuntimeError(f'Cannot verify overlay entry: {name}')
        info = Path(directory) / stamp.name
        info.write_text(json.dumps({'version': manifest['version'], 'original_sha256': original,
                                    'installed_sha256': sha(replacement), 'previous_sha256': current},
                                   indent=2), encoding='utf8')
        if sha(target) != current:
            raise RuntimeError('Game files changed while preparing the replacement')
        info.replace(stamp)
        replacement.replace(target)
    print('已恢复原版。' if restore else '补丁已安装。')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('install', 'restore'))
    parser.add_argument('game', type=Path)
    adjacent = Path(__file__).with_name('NightRoad-zh-CN-overlay.zip')
    prior = adjacent.parent.parent / adjacent.name
    parser.add_argument('--bundle', type=Path, default=adjacent if adjacent.is_file() else prior)
    args = parser.parse_args()
    install(args.game, args.bundle, restore=args.action == 'restore')


if __name__ == '__main__':
    main()
