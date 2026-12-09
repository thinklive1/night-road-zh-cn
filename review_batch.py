"""Import line-numbered review batches against the pinned original scenes."""

import argparse
import re
from collections import Counter
from pathlib import Path

from asar import Asar
from project import ROOT, eligible, load_json, render_text, scene_plan, scenes_from, write_json


def review_changes(source, batches):
    with Asar(source) as archive:
        scenes = {name.rsplit('/', 1)[-1]: list(scene_plan(lines))
                  for name, _, _, lines in scenes_from(archive)}
    changes = {}
    scene_changes = {}
    for path in batches:
        scene = ''
        for row, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
            if not line or line.startswith('#'):
                continue
            if line.startswith('@ '):
                scene = line[2:].strip()
                if scene not in scenes:
                    raise ValueError(f'{path.name}:{row} unknown scene {scene}')
                continue
            number, separator, data = line.partition('\t')
            if not separator or not number.isdecimal() or not scene:
                raise ValueError(f'{path.name}:{row} use the original line number followed by a tab')
            n = int(number)
            parts = [source.strip() for editable, source in scenes[scene][n - 1] if editable and eligible(source)]
            targets = [value.strip() for value in re.split(r'\s*¦\s*', data)]
            if len(parts) != len(targets) or not all(targets):
                raise ValueError(f'{scene}:{n} has {len(parts)} translatable parts, got {len(targets)}')
            for en, zh in zip(parts, targets):
                if zh == '~':
                    continue
                if zh.startswith('^'):
                    zh = zh[1:]
                    memory = scene_changes.setdefault(scene, {}).setdefault(str(n), {})
                else:
                    memory = changes
                if not zh:
                    raise ValueError(f'{scene}:{n} empty translation for {en!r}')
                if en in memory and memory[en] != zh:
                    raise ValueError(f'{scene}:{n} conflicting translations for shared fragment {en!r}')
                render_text(en, {en: zh}, Counter())
                memory[en] = zh
    return changes, scene_changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('batches', nargs='+', type=Path)
    args = parser.parse_args()
    path = ROOT / 'reviewed.json'
    prior = load_json(path, {})
    changes, scene_changes = review_changes(args.source, args.batches)
    print(f'{len(changes)} aligned text units, {len(changes.keys() - prior.keys())} newly reviewed')
    write_json(path, prior | changes)
    if scene_changes:
        scene_path = ROOT / 'reviewed-by-line.json'
        saved = load_json(scene_path, {})
        for name, lines in scene_changes.items():
            scene = saved.setdefault(name, {})
            for number, translations in lines.items():
                scene.setdefault(number, {}).update(translations)
        print(f'{sum(len(parts) for lines in scene_changes.values() for parts in lines.values())} context-specific translations')
        write_json(scene_path, saved)


if __name__ == '__main__':
    main()
