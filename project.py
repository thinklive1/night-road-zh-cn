"""Export, validate and package the Night Road Simplified Chinese text overlay."""

import argparse
import collections
import csv
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path

from asar import Asar


ROOT = Path(__file__).resolve().parent
WORK = ROOT / 'work'
VERSION = '0.3.0-preview'
PROOFREAD_VERSION = '0.4.39-preview'
DIST = ROOT / 'dist' / VERSION
SCENES = 'deploy/scenes/'
CHINESE = re.compile(r'[\u3400-\u9fff]')
COMMAND = re.compile(r'^\*([a-z_]+)(?:\s|$)', re.IGNORECASE)
OPTION = re.compile(r'^(?:\*(?:if|elseif|else|selectable_if|hide_reuse|allow_reuse|disable_reuse)\s+)', re.IGNORECASE)
DYNAMIC = re.compile(r'^\*(?:set|create|temp)\s+(\w+)\s+"([^"\n]*)"$', re.IGNORECASE)
MARK = re.compile(r'[$@]!{0,2}\{|\[/?(?:b|i|u|s|n|n/|hr/|color|size|url)(?:=[^\]]*)?\]', re.IGNORECASE)
CHECK_TERMS = {
    'STR': '力量', 'DEX': '敏捷', 'STA': '耐力', 'CHA': '魅力',
    'MAN': '操控', 'COM': '镇定', 'INT': '智力', 'WIT': '机敏', 'RES': '决心',
    'Academics': '学识', 'Athletics': '运动', 'Awareness': '警觉',
    'Clandestine': '潜行', 'Combat': '近战', 'Drive': '驾驶', 'Firearms': '枪械',
    'Intimidation': '威吓', 'Investigation': '调查', 'Leadership': '领导',
    'Persuasion': '说服', 'Streetwise': '街头门道', 'Subterfuge': '欺瞒',
    'Survival': '求生', 'Technology': '技术',
    'Julian': '朱利安', 'Camarilla': '秘盟', 'Vehicle Cost': '车辆价格',
}
ATTRIBUTE = r'(?:STR|DEX|STA|CHA|MAN|COM|INT|WIT|RES)'
CHECK_LABEL = re.compile(r'\[(?:Lower of |Higher of )?(?:' + ATTRIBUTE + r'\b|\$!?\{[^}]+\}\+)[^\[\]\n]*\]')
CHECK_VOCAB = re.compile(r'\b(?:' + '|'.join(map(re.escape, sorted(CHECK_TERMS, key=len, reverse=True))) + r')\b')
COMPOUND_CHECKS = {
    '[Lower of COM/STR+Combat]': '【镇定与力量取较低值＋近战】',
    '[MAN+Lower of Streetwise and Subterfuge]': '【操控＋街头门道与欺瞒取较低值】',
    '[WIT+Lower of Awareness and Survival]': '【机敏＋警觉与求生取较低值】',
}
RENDER_ONLY = {
    'weapon_check', 'ravnos_desc', 'auction_clothes_desc', 'blush_desc', 'feeding_desc',
    'camp_reaction', 'kill_bat',
}
DISPLAY_FRAGMENTS = {
    'I': '我', "I'm": '我', '"I': '「我', '"I…"': '「我……」', '"I\'m': '「我', '. I': '。我',
    '${first_next}, I': '${first_next}，我', '"${name}, I': '「${name}，我',
    'I ${fight_ready}.': '我${fight_ready}。', 'A': '一', 'a': '一',
    '11.': '11 日夜。', '18.': '18 日夜。', '25.': '25 日夜。',
    '.': '。', '."': '。」',
    '${clan_slur},"': '${clan_slur}。」', '${false_clan_slur},"': '${false_clan_slur}。」',
    "'s": '的', "${name}'s ${car_short}": '${name}的${car_short}',
    "${ghoul}'s ${ghoul_car_short}": '${ghoul}的${ghoul_car_short}',
    "${he_she}'s": '${he_she}', "$!{he_she}'s": '$!{he_she}',
    "${wolf_he_she}'s": '${wolf_he_she}', "$!{wolf_he_she}'s": '$!{wolf_he_she}',
    "9:40 p.m.": '晚上9:40', "8:30 p.m.": '晚上8:30', "1:35 a.m.": '凌晨1:35',
    "12:55 p.m.": '中午12:55', "8:25 p.m.": '晚上8:25', "8:05 p.m.": '晚上8:05',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_glossary():
    with (ROOT / 'glossary.tsv').open(encoding='utf8', newline='') as stream:
        rows = csv.DictReader(stream, delimiter='\t')
        return {row['英文']: row['简中'] for row in rows}


def translated_check(value):
    if value in COMPOUND_CHECKS:
        return COMPOUND_CHECKS[value]
    if not CHECK_LABEL.fullmatch(value):
        return None

    def translate_label(fragment):
        fragment = CHECK_VOCAB.sub(lambda match: CHECK_TERMS[match[0]], fragment)
        for source, target in ((', capped by ', '，上限为'), (', ', '，'), (' & ', ' 且 '), (' and ', '与')):
            fragment = fragment.replace(source, target)
        if 'Lower of ' in fragment:
            fragment = fragment.replace('Lower of ', '取较低者：', 1)
        if 'Higher of ' in fragment:
            fragment = fragment.replace('Higher of ', '取较高者：', 1)
        return fragment

    return '【' + ''.join(translate_label(fragment) if mode == 'prose' else fragment
                         for mode, fragment in markup(value[1:-1])) + '】'


def cut_balanced(value, start, left, right):
    depth = 0
    for i in range(start, len(value)):
        char = value[i]
        if char == left:
            depth += 1
        elif char == right:
            depth -= 1
            if depth == 0:
                return i
    return None


def markup(value):
    """Yield prose, literal substitutions, tags and multireplace expressions."""
    cursor = 0
    while match := MARK.search(value, cursor):
        start = match.start()
        if start > cursor:
            yield 'prose', value[cursor:start]
        if match.group().endswith('{'):
            close = cut_balanced(value, match.end() - 1, '{', '}')
            if close is None:
                yield 'literal', value[start:]
                return
            cursor = close + 1
            kind = 'multi' if value[start] == '@' else 'literal'
        else:
            kind = 'tag'
            cursor = match.end()
        yield kind, value[start:cursor]
    if cursor < len(value):
        yield 'prose', value[cursor:]


def multi_parts(value):
    begin = value.index('{') + 1
    args = value[begin:-1]
    expression_end = cut_balanced(args, 0, '(', ')') if args.startswith('(') else args.find(' ') - 1
    if expression_end is None or expression_end < 0 or args[expression_end + 1:expression_end + 2] != ' ':
        return None
    prefix = value[:begin + expression_end + 2]
    options = args[expression_end + 2:].split('|')
    return (prefix, options) if len(options) > 1 else None


def translation_parts(value):
    """Split multireplace alternatives while leaving nearby substitutions in context."""
    parts = []
    pending = []
    for kind, fragment in markup(value):
        branches = multi_parts(fragment) if kind == 'multi' else None
        if branches is None:
            pending.append(fragment)
            continue
        if pending:
            parts.append((True, ''.join(pending)))
            pending.clear()
        prefix, options = branches
        parts.append((False, prefix))
        for i, option in enumerate(options):
            if i:
                parts.append((False, '|'))
            if option:
                parts.extend(translation_parts(option))
        parts.append((False, '}'))
    if pending:
        parts.append((True, ''.join(pending)))
    return parts


def line_parts(line):
    offset = len(line) - len(line.lstrip())
    body = line[offset:]
    command = COMMAND.match(body)
    suffix = ''
    if body.startswith('#'):
        offset += 1
    elif command:
        name = command[1].lower()
        if OPTION.match(body) and '#' in body:
            offset += body.index('#') + 1
        elif name in {'page_break', 'finish', 'title'}:
            offset += command.end()
        elif name == 'achievement':
            head = re.match(r'^\*achievement\s+\S+\s+\S+\s+\d+\s+', body, re.IGNORECASE)
            if not head:
                return [(False, line)]
            offset += head.end()
        elif name in {'image', 'text_image'}:
            head = re.match(r'^\*\w+\s+\S+\s+(?:left|right|center)\s+', body, re.IGNORECASE)
            if not head:
                return [(False, line)]
            offset += head.end()
        elif (dynamic := DYNAMIC.match(body)) and dynamic[1] in RENDER_ONLY and dynamic[2] != 'undetermined':
            offset += dynamic.start(2)
            suffix = body[dynamic.end(2):]
        else:
            return [(False, line)]
    end = len(line) - len(suffix)
    return [(False, line[:offset]), *translation_parts(line[offset:end]), (False, suffix)]


def prose_words(value):
    return ''.join(text for kind, text in markup(value) if kind == 'prose')


def eligible(value):
    return bool(re.search(r'[A-Za-z]{2}', prose_words(value)) and value.strip() not in {
        'hidden', 'none', 'undetermined', 'true', 'false', 'OK',
    })


def scenes_from(asar):
    for name in sorted(asar.entries):
        if not name.startswith(SCENES) or not name.endswith('.txt'):
            continue
        raw = asar.read(name)
        compiled = json.loads(asar.read(name + '.json'))
        lines = raw.decode('utf-8-sig').split('\n')
        lines = [line.removesuffix('\r') for line in lines]
        if lines != compiled['lines']:
            raise ValueError(f'Original TXT and compiled lines differ: {name}')
        yield name, raw, compiled, lines


def scene_plan(lines):
    protected_indent = None
    for line in lines:
        indent = len(line) - len(line.lstrip())
        if line.strip() and protected_indent is not None and indent <= protected_indent:
            protected_indent = None
        if line.lstrip().lower().startswith('*scene_list'):
            protected_indent = indent
        if protected_indent is not None:
            yield [(False, line)]
        else:
            yield line_parts(line)


def scene_rows(asar):
    for name, _, _, lines in scenes_from(asar):
        for number, parts in enumerate(scene_plan(lines), 1):
            for can_translate, item in parts:
                if can_translate and eligible(item):
                    yield name.removeprefix(SCENES), number, item.strip()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def load_json(path, fallback):
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else fallback


def export(asar):
    grouped = collections.defaultdict(list)
    totals = collections.Counter()
    for scene, line, value in scene_rows(asar):
        grouped[value].append([scene, line])
        totals[scene] += 1
    write_json(WORK / 'units.json', [{'en': line, 'locations': locations} for line, locations in grouped.items()])
    write_json(WORK / 'counts.json', dict(totals))
    print(f'{len(totals)} files, {sum(totals.values())} text units, {len(grouped)} unique')


def protected_tokens(value):
    syntax = [(kind, item) for kind, item in markup(value) if kind != 'prose']
    return (collections.Counter((kind, item) for kind, item in syntax if kind != 'tag'),
            tuple(item for kind, item in syntax if kind == 'tag'))


def render_text(original, memory, stats):
    key = original.strip()
    fixed = DISPLAY_FRAGMENTS.get(key)
    target = fixed or translated_check(key) or memory.get(key)
    if fixed is None and not eligible(original):
        return original
    if not target or target == original.strip():
        stats['english'] += 1
        return original
    if protected_tokens(original) != protected_tokens(target) or any(x in target for x in ('\n', '\r')):
        raise ValueError(f'Protected tokens differ for {original[:120]!r} → {target[:120]!r}')
    if '|' in target and '|' not in original or target.startswith(('#', '*')) and not original.startswith(('#', '*')):
        raise ValueError(f'Unexpected ChoiceScript character in {target!r}')
    stats['fixed_display_fragments' if fixed else 'translated'] += 1
    left = original[:len(original) - len(original.lstrip())]
    right = original[len(original.rstrip()):]
    return left + target + right


def overlay(asar, memory, reviewed_by_line):
    changes = {}
    totals = collections.Counter()
    for path, raw, compiled, lines in scenes_from(asar):
        scoped = reviewed_by_line.get(path.removeprefix(SCENES), {})
        stats = collections.Counter()
        localized = []
        for number, parts in enumerate(scene_plan(lines), 1):
            overrides = scoped.get(str(number))
            line_memory = collections.ChainMap(overrides, memory) if overrides else memory
            try:
                localized.append(''.join(render_text(text, line_memory, stats) if translate else text
                                         for translate, text in parts))
            except ValueError as error:
                raise ValueError(f'{path}:{number}: {error}') from error
        totals.update(stats)
        if localized == lines:
            continue
        newline = '\r\n' if b'\r\n' in raw else '\n'
        bom = b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b''
        changes[path] = bom + newline.join(localized).encode('utf-8')
        # These fields describe the original control flow. Keeping the original CRC
        # avoids sending existing saves back to the beginning of a translated scene.
        compiled['lines'] = localized
        changes[path + '.json'] = json.dumps(compiled, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    from interface import interface_overlay
    changes.update(interface_overlay(asar))
    return changes, totals


def build(asar, output, proofread=False):
    from term_review import apply_term_review

    draft = load_json(WORK / 'machine.json', {})
    revised = load_json(WORK / 'sentence-revisions.json', {})
    reviewed = load_json(ROOT / 'reviewed.json', {})
    reviewed_by_line = load_json(ROOT / 'reviewed-by-line.json', {})
    review_summary = load_json(WORK / 'proofread-summary.json', {}) if proofread else {}
    if proofread:
        finalized = load_json(WORK / 'proofread-final.json', {})
        if not review_summary or not finalized:
            raise ValueError('Complete the three full proofread passes before building this bundle')
        draft.update(finalized)
        revised = {}
    corrected, corrections = apply_term_review(draft | revised, reviewed)
    memory = corrected | reviewed
    replacements, totals = overlay(asar, memory, reviewed_by_line)
    source_rows = list(scene_rows(asar))
    output.mkdir(parents=True, exist_ok=True)
    manifest = {'title': 'Vampire: The Masquerade — Night Road', 'app_id': 1290270,
                'version': PROOFREAD_VERSION if proofread else VERSION,
                'source_sha256': sha(asar.path.read_bytes()),
                'coverage': dict(totals),
                'reviewed_fragments': len({line for _, _, line in source_rows} & reviewed.keys()),
                'context_specific_reviews': sum(line in reviewed_by_line.get(scene, {}).get(str(number), {})
                                                for scene, number, line in source_rows),
                'source_matched_term_corrections': corrections,
                'sentence_retranslations': len(revised),
                'file_sha256': {name: sha(data) for name, data in replacements.items()}}
    if review_summary:
        manifest['full_proofread'] = review_summary
    with zipfile.ZipFile(output / 'NightRoad-zh-CN-overlay.zip', 'w', zipfile.ZIP_DEFLATED) as release:
        for name, data in replacements.items():
            release.writestr(name, data)
        release.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
        release.write(ROOT / 'installer.py', 'installer.py')
        release.write(ROOT / 'asar.py', 'asar.py')
        release.write(ROOT / 'README.md', 'README.md')
        release.write(ROOT / 'glossary.tsv', 'glossary.tsv')
        if proofread:
            release.write(ROOT / 'voice-guide.md', 'voice-guide.md')
    write_json(output / 'manifest.json', manifest)
    for name in ('README.md', 'installer.py', 'asar.py'):
        shutil.copyfile(ROOT / name, output / name)
    asar.write(output / 'app.asar', replacements)
    print(f'Overlay: {len(replacements)} files | {dict(totals)} | {len(reviewed)} reviewed units')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('export', 'build'))
    parser.add_argument('source', type=Path, help='Original resources/app.asar')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--proofread', action='store_true', help='Use the snapshot produced by the three full passes')
    args = parser.parse_args()
    with Asar(args.source) as asar:
        identity = json.loads(asar.read('package.json'))
        if identity.get('name') != 'night-road' or identity.get('products', {}).get('adfree') != 1290270:
            parser.error('The archive is not from Steam Night Road')
        if args.command == 'export':
            export(asar)
        else:
            output = args.output or (ROOT / 'dist' / PROOFREAD_VERSION if args.proofread else DIST)
            build(asar, output, args.proofread)


if __name__ == '__main__':
    main()
