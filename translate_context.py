"""Translate the remaining draft locally, keeping resumable per-unit results."""

import argparse
import itertools
import json
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from project import CHINESE, ROOT, WORK, load_glossary, load_json, markup, prose_words, protected_tokens, render_text


WORD = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*")
MARKER = re.compile(r'<x([0-9]+)>', re.I)
ALT_MARKER = re.compile(r'【码([0-9]+)】')
HTML = re.compile(r'<[/!]?[A-Za-z][^<>]*>')
NON_TRANSLATION = re.compile(
    r'(^译文[:：]|</?(?:source|target)>|[\n\r\ufffd\ue000-\uf8ff]|\s(?:->|=>)\s'
    r'|语气(?:就)?像在店里砍价|语气认真，带着一丝求助时的迟疑和停顿)'
)
SPEAKERS = {
    'Julian': '朱利安说得快，惯用口语，常插一句玩笑，认真时收住。',
    'Lettow': '莱托平时克制礼貌，下命令时句子简短明确。',
    'Dove': '多芙直截了当，语气干脆，有时挖苦。',
    'Pattermuster': '帕特穆斯特说话粗声粗气，常不耐烦。',
    'Olivecrona': '奥利弗克罗娜措辞客气，话里常带试探和讥讽。',
    "D'Espine": '德斯潘讲究场面，用赞许或刻薄的玩笑掩饰交易条件。',
    'Chiara': '基娅拉语气从容，像在议事或谈生意，挖苦时也不急。',
    'Bat': '巴特说话随意，偶尔开玩笑。单数 they 用巴特或省略主语。',
    'Elena': '埃琳娜说话直白随意，像在店里谈价。',
    'Carlos': '卡洛斯口语随便，照原文保留粗口。',
    'Raúl': '劳尔做事认真，说到求助时有迟疑和停顿。',
    'Anna': '安娜谈房屋时亲切，说明手续和安全时明确。',
    'Caul': '考尔医生常像在描述实验结果，准确克制。',
    'Millicent': '米莉森特先问风险和实情，说话短，交代明确。',
    'Edouard': '爱德华爱用比方，常把自己的利害说成大事。',
}
SPEECH_TAG = re.compile(
    r'["”]\s*[,.!?]*\s*(?:Prince |Dr\. |the )?(' + '|'.join(map(re.escape, SPEAKERS))
    + r')\s+(?:says|asks|adds|snaps|mutters|laughs|continues|whispers)\b', re.I,
)
TERMS = load_glossary()
TERM_ALTERNATIVES = sorted(TERMS, key=len, reverse=True)
GLOSSARY = re.compile(r'(?<!\w)(?:' + '|'.join(map(re.escape, TERM_ALTERNATIVES)) + r')(?!\w)')


@lru_cache(maxsize=None)
def original_lines(scene):
    return (WORK / 'original' / scene).read_text(encoding='utf-8-sig').splitlines()


def context_for(scene, number):
    lines = original_lines(scene)
    current = lines[number - 1]
    indentation = len(current) - len(current.lstrip())
    surrounding = []
    for line in reversed(lines[max(0, number - 7):number - 1]):
        body = line.lstrip()
        if not body:
            continue
        if body.startswith(('*else', '*elseif', '*label', '*choice', '*fake_choice', '#')):
            break
        if not body.startswith('*') and len(line) - len(body) <= indentation:
            surrounding.append(body)
    return ' '.join(reversed(surrounding))[-260:]


def protect(source):
    placeholders = []
    parts = []
    for kind, text in markup(source):
        if kind == 'prose':
            parts.append(text)
        else:
            parts.append(f'<x{len(placeholders)}>')
            placeholders.append(text)
    return ''.join(parts), placeholders


def normalize(source, target, tokens):
    target = target.strip()
    match = re.fullmatch(r'<target>(.*?)</target>', target, re.S)
    if match:
        target = match[1].strip()
    target = ALT_MARKER.sub(lambda match: f'<x{match[1]}>', target)
    found = [int(match[1]) for match in MARKER.finditer(target)]
    if sorted(found) != list(range(len(tokens))):
        raise ValueError('altered placeholders')
    target = MARKER.sub(lambda match: tokens[int(match[1])], target)
    if protected_tokens(source) != protected_tokens(target):
        raise ValueError('unexpected game markup')
    if Counter(HTML.findall(target)) - Counter(HTML.findall(source)):
        raise ValueError('introduced HTML')
    han = len(CHINESE.findall(prose_words(target)))
    words = len(WORD.findall(prose_words(source)))
    if not han or (words >= 12 and not 0.70 * words <= han <= 2.75 * words):
        raise ValueError('suspicious translation length')
    if NON_TRANSLATION.search(target):
        raise ValueError('extraneous output')
    render_text(source, {source: target}, Counter())
    return target


def translate(job, base, retry=False):
    source, locations = job['en'], job['locations']
    scene, number = locations[0]
    context = context_for(scene, number)
    protected, tokens = protect(source)
    matches = list(dict.fromkeys(GLOSSARY.findall(prose_words(source))))
    glossary = '；'.join(f'{term} 译作 {TERMS[term]}' for term in matches)
    attribution = SPEECH_TAG.search(source)
    voice = SPEAKERS.get(attribution[1], '') if attribution else ''
    if not voice and '"' in source and scene == 'talk_to_elena.txt':
        voice = '埃琳娜的台词用随意直接的口语；无明确说话人时照原文。'
    for attempt in range(2):
        context_note = f'上文（理解指代用）：{context}\n' if context and len(source) < 120 and '"' not in source else ''
        styled = MARKER.sub(lambda match: f'【码{match[1]}】', protected) if retry else protected
        marker_example = '【码0】' if retry else '<x0>'
        user = (f'{context_note if not attempt else ""}{glossary}\n{voice}\n'
                '把 <source> 和 </source> 之间的内容翻译成自然简洁的简体中文，保持原文人称和语气，'
                f'不得续写。原样保留 {marker_example} 这种标记。输出格式为 <target>译文</target>。\n'
                f'<source>{styled}</source>')
        max_tokens = min(700, 24 + 2 * len(WORD.findall(protected)) + 5 * len(tokens))
        payload = {
            'messages': [{'role': 'user', 'content': user}],
            'chat_template_kwargs': {'enable_thinking': False},
            'temperature': 0.35 if attempt == 0 else 0.05,
            'top_p': 0.6, 'top_k': 20, 'repeat_penalty': 1.05, 'max_tokens': max_tokens, 'stream': False,
        }
        request = Request(base + '/v1/chat/completions', data=json.dumps(payload).encode(),
                          headers={'Content-Type': 'application/json'})
        try:
            with urlopen(request, timeout=100) as response:
                item = json.load(response)['choices'][0]
            if item.get('finish_reason') == 'length':
                raise ValueError('model output truncated')
            return {'en': source, 'zh': normalize(source, item['message']['content'], tokens)}
        except (HTTPError, URLError, TimeoutError, ValueError, KeyError) as error:
            reason = str(error)
    return {'en': source, 'error': reason, 'location': [scene, number]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8097)
    parser.add_argument('--jobs', type=int, default=12)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--sample', action='store_true')
    parser.add_argument('--label', default='context', choices=('context', 'formatted'))
    parser.add_argument('--retry', action='store_true')
    args = parser.parse_args()
    base = f'http://127.0.0.1:{args.port}'
    with urlopen(base + '/health', timeout=10) as response:
        if json.load(response)['status'] != 'ok':
            parser.error('the local inference process is not ready')
    units = load_json(WORK / 'units.json', [])
    reviewed = load_json(ROOT / 'reviewed.json', {})
    path = WORK / (f'{args.label}-pilot.jsonl' if args.sample else f'{args.label}-draft.jsonl')
    previous = {}
    if path.is_file():
        for row in path.read_text(encoding='utf-8').splitlines():
            result = json.loads(row)
            previous[result['en']] = result
    pending = [unit for unit in units if unit['en'] not in reviewed and
               (unit['en'] not in previous or (args.retry and 'zh' not in previous[unit['en']]))]
    if args.sample:
        sample = {('1_just_getting_by.txt', 2455), ('2_into_the_sunset.txt', 428),
                  ('3_eagle_prince.txt', 587), ('3_eagle_prince.txt', 392),
                  ('4_hospital.txt', 1519), ('5_migrant_camp.txt', 2414),
                  ('9_club.txt', 1158), ('9_club.txt', 1177), ('auction.txt', 241),
                  ('auction.txt', 297), ('talk_to_elena.txt', 88), ('talk_to_elena.txt', 585),
                  ('6_ranch.txt', 1910), ('11_the_road.txt', 6539)}
        pending = [unit for unit in pending if any(tuple(location) in sample for location in unit['locations'])]
    if args.limit:
        pending = pending[:args.limit]
    start = time.monotonic()
    accepted = completed = 0
    with path.open('a', encoding='utf-8', newline='\n') as out, ThreadPoolExecutor(args.jobs) as executor:
        for group in itertools.batched(pending, args.jobs * 4):
            for row in executor.map(lambda item: translate(item, base, args.retry), group):
                out.write(json.dumps(row, ensure_ascii=False) + '\n')
                accepted += 'zh' in row
                completed += 1
            out.flush()
            print(f'{completed}/{len(pending)}, {accepted} accepted, {time.monotonic()-start:.1f}s', flush=True)
            if not accepted and completed == len(group):
                raise SystemExit(f'First batch produced no usable translations: {row["error"]}')


if __name__ == '__main__':
    main()
