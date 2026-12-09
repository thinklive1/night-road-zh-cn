"""Recover suspiciously short draft passages by translating whole sentences separately."""

import argparse
import re

from draft import Draft, LocalTranslator
from project import CHINESE, ROOT, WORK, load_json, prose_words, protected_tokens, write_json


SENTENCE_BREAK = re.compile(r'(?<=[.!?…])\s+(?=[A-Z“"(])|(?<=["”])\s+(?=[A-Z])')
WORD = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*")
NOISE = re.compile(r'[\ue000-\uf8ff]|(?:[?？]\s*){3,}|[（(](?:笑声|掌声)[)）]|(.{3,14})\1{3,}')


def china_length(text):
    return len(CHINESE.findall(prose_words(text)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--device', choices=('cpu', 'cuda'), default='cpu')
    args = parser.parse_args()
    old = load_json(WORK / 'machine.json', {})
    reviewed = load_json(ROOT / 'reviewed.json', {})
    edits = {}
    pending = []
    for source, target in old.items():
        if source in reviewed:
            continue
        nwords = len(WORD.findall(prose_words(source)))
        if nwords < 24 or china_length(target) >= 0.83 * nwords:
            continue
        parts = SENTENCE_BREAK.split(source)
        if len(parts) > 1:
            pending.append((source, target, parts, nwords))
    pending.sort(key=lambda item: china_length(item[1]) / item[3])
    print(f'{len(pending)} draft passages selected for a sentence-by-sentence pass', flush=True)
    model = Draft(LocalTranslator(ROOT / '.model', args.device, 3))
    for index in range(0, len(pending), 40):
        batch = pending[index:index + 40]
        result = iter(model.process([part for _, _, parts, _ in batch for part in parts]))
        for source, target, parts, nwords in batch:
            updated = ''.join(next(result) for _ in parts)
            length = china_length(updated)
            if (length >= max(0.85 * nwords, 1.2 * china_length(target))
                    and length <= nwords * 3.1 and not NOISE.search(updated)
                    and protected_tokens(source) == protected_tokens(updated)):
                edits[source] = updated
        if index % 240 == 0 or index + 40 >= len(pending):
            print(f'{min(index + 40, len(pending))}/{len(pending)} checked, {len(edits)} retained', flush=True)
    write_json(WORK / 'sentence-revisions.json', edits)


if __name__ == '__main__':
    main()
