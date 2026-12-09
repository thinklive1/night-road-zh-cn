"""Run three separately recorded passes over a complete translation snapshot."""

import argparse
import hashlib
import itertools
import json
import re
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from urllib.error import URLError
from urllib.request import Request, urlopen

from project import ROOT, WORK, load_json, markup, prose_words, protected_tokens, translated_check, write_json
from translate_context import GLOSSARY, HTML, SPEAKERS, SPEECH_TAG, TERMS, context_for, normalize, original_lines, protect


PASSES = {
    'meaning': '只检查内容准确性。逐个英文分句查找对应的中文表述，再查遗漏、增写、主客体、否定、数量、时序和专名。缺一个分句就重译整条，不能只加标点。',
    'voice': '逐项校对说话口吻和中文表达。保留语气强弱、讥讽、口头禅、关系和人称。旁白用第二人称、玩家选项用第一人称。保留没说完的话和打断，不统一成人工客服语气。准确顺畅的译文保留。',
    'consistency': '逐项检查最终交稿。核对术语、前后照应、人物称谓、数字、检定条件以及和前后文拼接的半句。用简洁的中文和一致的标点，保留准确的语气。只修正有把握的错误。',
}


def load_jsonl(path, key):
    if not path.is_file():
        return {}
    with path.open(encoding='utf-8') as stream:
        return {item[key]: item for line in stream if line.strip() and line.endswith('\n')
                for item in [json.loads(line)]}


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def mask_target(target, tokens):
    positions = defaultdict(list)
    for i, token in reversed(list(enumerate(tokens))):
        positions[token].append(i)
    return ''.join(f'<x{positions[text].pop()}>' if kind != 'prose' else text
                   for kind, text in markup(target))


def proofread(entries, stage, base):
    terms = {}
    source_rows = []
    for i, (unit, target, _) in enumerate(entries):
        source = unit['en']
        protected, tokens = protect(source)
        scene, line = unit['locations'][0]
        row = {'id': str(i), 'en': protected, 'zh': mask_target(target, tokens)}
        terms.update((term, TERMS[term]) for term in GLOSSARY.findall(prose_words(source)))
        if stage != 'meaning':
            original = original_lines(scene)[line - 1].lstrip()
            if original.startswith('#') or (original.startswith('*') and '#' in original):
                row['role'] = '玩家选项'
            elif not original.startswith('*'):
                row['role'] = '场景叙述或对白'
            cue = SPEECH_TAG.search(source)
            if cue and cue[1] in SPEAKERS:
                row['voice'] = SPEAKERS[cue[1]]
            if len(source) < 140:
                row['context'] = context_for(scene, line)
                if len(unit['locations']) > 1:
                    row['reuse_context'] = [context_for(other, number)[:130]
                                            for other, number in unit['locations'][1:3]]
        source_rows.append(row)
    prompt = (PASSES[stage] + '\n逐项读完所有条目，以 id 为键，返回 JSON 对象。'
              '每项的值只写完整的新译文、"KEEP"（原译可用），或 "CHECK"（有疑点但没把握更正）。'
              '新译文逐一保留 <x0> 等占位符，不要抄回有错误的原译，不要留下未译的普通英语单词。'
              '参考上下文，但不要翻译上下文或续写。若有 reuse_context，这句话还会在这些地方出现，'
              '修改不能只适合当前一个场景。'
              '\n示例：en="They were ruthless and paranoid, but I trusted them." '
              'zh="但我信任他们"。译文遗漏前半句，回答「他们心狠手辣又疑心重，可我还是信得过他们。」。'
              f'\n术语：{json.dumps(terms, ensure_ascii=False)}\n'
              f'待校对：\n{json.dumps(source_rows, ensure_ascii=False)}')
    keys = [row['id'] for row in source_rows]
    schema = {'type': 'object', 'properties': {key: {'type': 'string'} for key in keys},
              'required': keys, 'additionalProperties': False}
    payload = {
        'messages': [{'role': 'user', 'content': prompt}],
        'response_format': {'type': 'json_schema', 'json_schema': {'schema': schema}},
        'chat_template_kwargs': {'enable_thinking': False},
        'temperature': 0.15, 'max_tokens': 1900, 'stream': False,
    }
    request = Request(base + '/v1/chat/completions', data=json.dumps(payload).encode(),
                      headers={'Content-Type': 'application/json'})
    try:
        with urlopen(request, timeout=120) as response:
            result = json.load(response)['choices'][0]
        if result.get('finish_reason') == 'length':
            raise ValueError('review output exhausted its token budget')
        review = json.loads(result['message']['content'])
        if review.keys() != set(keys) or not all(isinstance(value, str) for value in review.values()):
            raise ValueError('incomplete review result')
        rows = [{'id': int(key), 'status': value.lower() if value in ('KEEP', 'CHECK') else 'edit',
                 'text': value} for key, value in review.items()]
    except (URLError, TimeoutError, ValueError, KeyError) as error:
        if len(entries) > 1:
            middle = len(entries) // 2
            return proofread(entries[:middle], stage, base) + proofread(entries[middle:], stage, base)
        rows = [{'id': 0, 'status': 'error', 'text': str(error)}]

    reviewed = []
    for row in rows:
        (unit, target, manual) = entries[row['id']]
        source = unit['en']
        item = {'key': digest(source), 'input': digest(target), 'status': row['status']}
        if row['status'] == 'edit':
            try:
                proposed = normalize(source, row['text'], protect(source)[1])
                if proposed == target:
                    item['status'] = 'keep'
                elif manual:
                    item.update(status='check', note='Different wording suggested for human-reviewed text', candidate=proposed)
                else:
                    item['zh'] = proposed
            except ValueError as error:
                item.update(status='check', note=str(error))
        elif row['status'] in {'check', 'error'}:
            item['note'] = row['text']
        reviewed.append(item)
    return reviewed


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('stage', choices=tuple(PASSES))
    cli.add_argument('--port', type=int, default=8098)
    cli.add_argument('--jobs', type=int, default=8)
    cli.add_argument('--size', type=int, default=10)
    cli.add_argument('--limit', type=int)
    cli.add_argument('--overlap', action='store_true', help='Review ready draft rows while the translation job is running')
    cli.add_argument('--candidate', action='store_true', help='Use independent calibration ledgers for a pilot')
    args = cli.parse_args()
    base = f'http://127.0.0.1:{args.port}'
    with urlopen(base + '/health', timeout=10) as response:
        if json.load(response)['status'] != 'ok':
            cli.error('the local reviewer is not ready')
    units = load_json(WORK / 'units.json', [])
    manual = load_json(ROOT / 'reviewed.json', {})
    draft = load_json(WORK / 'machine.json', {}) | load_json(WORK / 'sentence-revisions.json', {})
    records = load_jsonl(WORK / 'formatted-draft.jsonl', 'en')
    new_draft = {key: row['zh'] for key, row in records.items()
                 if 'zh' in row and protected_tokens(key) == protected_tokens(row['zh'])
                 and not (Counter(HTML.findall(row['zh'])) - Counter(HTML.findall(key)))}
    draft.update(new_draft)
    draft.update(manual)
    for unit in units:
        source = unit['en']
        if check := translated_check(source):
            draft[source] = check
    stages = list(PASSES)
    prefix = 'pilot-proofread' if args.candidate else 'proofread'
    path = WORK / f'{prefix}-{args.stage}.jsonl'
    previous_counts = {}
    for earlier in stages[:stages.index(args.stage)]:
        ledger = load_jsonl(WORK / f'{prefix}-{earlier}.jsonl', 'key')
        previous_counts[earlier] = Counter(row['status'] for row in ledger.values())
        for unit in units:
            source = unit['en']
            row = ledger.get(digest(source), {})
            if not (args.candidate or args.overlap) and (row.get('input') != digest(draft[source]) or row.get('status') == 'error'):
                cli.error(f'The {earlier} pass is still incomplete at {unit["locations"][0]}')
            if row.get('input') == digest(draft[source]) and 'zh' in row:
                draft[source] = row['zh']
    ledger = load_jsonl(path, 'key')
    pending = []
    for unit in units:
        source = unit['en']
        if args.overlap and source not in records and source not in manual:
            continue
        previous = ledger.get(digest(source), {})
        if previous.get('input') != digest(draft[source]) or previous.get('status') == 'error':
            pending.append((unit, draft[source], source in manual))
    if args.limit:
        pending = pending[:args.limit]
    counts = Counter()
    start = time.monotonic()
    with path.open('a', encoding='utf-8', newline='\n') as out, ThreadPoolExecutor(args.jobs) as pool:
        for batch in itertools.batched(itertools.batched(pending, args.size), args.jobs):
            for rows in pool.map(lambda group: proofread(group, args.stage, base), batch):
                for row in rows:
                    counts[row['status']] += 1
                    ledger[row['key']] = row
                    out.write(json.dumps(row, ensure_ascii=False) + '\n')
            out.flush()
            print(f'{args.stage}: {counts.total()}/{len(pending)} {dict(counts)} ({time.monotonic()-start:.0f}s)', flush=True)
            if counts.total() <= args.jobs * args.size and counts['error'] == counts.total():
                raise SystemExit('First batch failed without a valid review response')
    if not args.candidate and args.stage == stages[-1] and len(ledger) == len(units):
        for unit in units:
            source = unit['en']
            row = ledger[digest(source)]
            if row.get('input') != digest(draft[source]) or row.get('status') == 'error':
                raise SystemExit(f'Final pass has unresolved processing errors at {unit["locations"][0]}')
            if row.get('input') == digest(draft[source]) and 'zh' in row:
                draft[source] = row['zh']
        write_json(WORK / 'proofread-final.json', {key: text for key, text in draft.items() if key not in manual})
        previous_counts[args.stage] = Counter(row['status'] for row in ledger.values())
        write_json(WORK / 'proofread-summary.json', {
            'unique_source_units': len(units),
            'new_translation_candidates': len(new_draft),
            'passes': previous_counts,
        })


if __name__ == '__main__':
    main()
