"""Audit all source occurrences and report language issues for editorial review."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from project import CHINESE, ROOT, WORK, load_json, prose_words, render_text, translated_check, write_json
from proofread_full import load_jsonl
from term_review import apply_term_review
from translate_context import NON_TRANSLATION, WORD


ARTIFACTS = re.compile(r'缩略语秘盟|预聘员|保留者|翻译如下|新译文|【译文】|备用链接|(?:原文|译文)[:：]|<\/?(?:source|target)>|\ufffd|[\ue000-\uf8ff]')
DOUBLE_END = re.compile(r'[。！？][.,]|[。]{2,}|[，]{2,}')
ENGLISH_CLAUSE = re.compile(r"\b(?:[A-Za-z]{2,}(?:['’][A-Za-z]+)? +){3,}[A-Za-z]{2,}\b")
NUMBERS = re.compile(r'(?<![\w.])\$?\d+(?:(?:[.:,])\d+)*(?:%)?')
SPEECH = re.compile(r'^\s*["“「]')


def issues(en, zh):
    try:
        render_text(en, {en: zh}, Counter())
    except ValueError:
        yield 'protected_code'
    english = prose_words(en)
    chinese = prose_words(zh)
    han = len(CHINESE.findall(chinese))
    words = len(WORD.findall(english))
    if not han:
        yield 'no_chinese'
    if han < 0.75 * words and words >= 15:
        yield 'possible_missing_clause'
    if han > 2.8 * words and words >= 8:
        yield 'possible_extra_clause'
    if ARTIFACTS.search(chinese) or NON_TRANSLATION.search(chinese):
        yield 'draft_artifact'
    if ENGLISH_CLAUSE.search(chinese):
        yield 'english_phrase'
    if DOUBLE_END.search(chinese):
        yield 'repeated_punctuation'
    if SPEECH.match(english) and not SPEECH.match(chinese):
        yield 'missing_dialogue_opening'
    if NUMBERS.findall(english) and not any(char.isdigit() for char in chinese):
        yield 'number_spelled_out_or_missing'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--draft', type=Path, help='Use a completed JSON snapshot as the current draft')
    parser.add_argument('--output', type=Path, default=WORK / 'last-audit.json')
    args = parser.parse_args()
    archived = load_json(WORK / 'machine.json', {}) | load_json(WORK / 'sentence-revisions.json', {})
    model = {key: row['zh'] for key, row in load_jsonl(WORK / 'formatted-draft.jsonl', 'en').items() if 'zh' in row}
    automated = load_json(args.draft, {}) if args.draft else model
    manual = load_json(ROOT / 'reviewed.json', {})
    scoped = load_json(ROOT / 'reviewed-by-line.json', {})
    base = archived | automated
    memory = apply_term_review(base, manual)[0] | manual
    totals = Counter()
    per_scene = {}
    flags = []
    for unit in load_json(WORK / 'units.json', []):
        en = unit['en']
        for scene, n in unit['locations']:
            scoped_zh = scoped.get(scene, {}).get(str(n), {}).get(en)
            zh = translated_check(en) or (scoped_zh if scoped_zh is not None else memory.get(en, en))
            found = list(issues(en, zh))
            totals.update(found)
            counts = per_scene.setdefault(scene, Counter())
            counts['occurrences'] += 1
            counts['manual'] += scoped_zh is not None or en in manual
            counts['new_draft'] += en in automated and en not in manual and scoped_zh is None
            if found:
                flags.append({'scene': scene, 'line': n, 'issues': found, 'en': en, 'zh': zh})
    summary = {'scenes': len(per_scene), 'occurrences': sum(rows['occurrences'] for rows in per_scene.values()),
               'signals': dict(totals), 'by_scene': per_scene}
    write_json(args.output, {'summary': summary, 'flags': flags})
    print(json.dumps({key: value for key, value in summary.items() if key != 'by_scene'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
