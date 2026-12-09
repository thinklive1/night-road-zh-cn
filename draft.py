"""Generate a resumable local translation draft with protected game tokens."""

import argparse
import hashlib
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

from project import ROOT, WORK, eligible, load_glossary, load_json, markup, write_json


PUNCTUATION = str.maketrans(',!?;:', '，！？；：')


class LocalTranslator:
    def __init__(self, model, device, beam):
        self.dlls = []
        if os.name == 'nt':
            sys.path.insert(0, str(ROOT / '.deps'))
            for directory in os.environ.get('NIGHTROAD_DLL_PATH', '').split(os.pathsep):
                if directory:
                    self.dlls.append(os.add_dll_directory(directory))
        import ctranslate2
        import sentencepiece

        self.source = sentencepiece.SentencePieceProcessor(model_file=str(model / 'source.spm'))
        self.target = sentencepiece.SentencePieceProcessor(model_file=str(model / 'target.spm'))
        self.beam = beam
        self.translator = ctranslate2.Translator(str(model), device=device,
                                                compute_type='int8_float16' if device == 'cuda' else 'int8',
                                                inter_threads=2 if device == 'cpu' else 1, intra_threads=4)

    def translate(self, values):
        inputs = [['>>cmn_Hans<<', *self.source.encode(value, out_type=str), '</s>'] for value in values]
        results = self.translator.translate_batch(inputs, batch_type='tokens', max_batch_size=1536,
                                                  beam_size=self.beam, max_input_length=500,
                                                  max_decoding_length=500, repetition_penalty=1.08,
                                                  sampling_topk=1)
        return [self.target.decode(result.hypotheses[0]) for result in results]


class Draft:
    def __init__(self, translator):
        self.translator = translator
        self.glossary = load_glossary()
        self.short = {key.casefold(): value for key, value in self.glossary.items()}
        terms = [re.escape(term) for term in sorted(self.glossary, key=len, reverse=True) if term != 'haven']
        terms.append(r"haven(?!['’]t)")
        self.term_pattern = re.compile(r'(?<!\w)(?:' + '|'.join(terms) + r')(?!\w)')

    def terms(self, prose):
        cursor = 0
        for match in self.term_pattern.finditer(prose):
            yield False, prose[cursor:match.start()]
            yield True, self.glossary[match.group()]
            cursor = match.end()
        yield False, prose[cursor:]

    def pieces(self, value):
        for kind, fragment in markup(value):
            if kind == 'prose':
                yield from self.terms(fragment)
            else:
                yield True, fragment

    def protect(self, pieces):
        substitutions = {}
        words = []
        for fixed, text in pieces:
            if fixed:
                placeholder = str(830021000 + len(substitutions))
                substitutions[placeholder] = text
                words.append(f' {placeholder} ')
            else:
                words.append(text)
        return ''.join(words), substitutions

    def restore(self, result, substitutions):
        result = unicodedata.normalize('NFKC', result)
        for placeholder, value in substitutions.items():
            key = re.compile(r'(?<!\d)' + r'[ ,]*'.join(placeholder) + r'(?!\d)')
            result, count = key.subn(lambda _: value, result)
            if count != 1:
                return None
        return self.polish(result)

    @staticmethod
    def polish(text):
        text = text.replace(' | ', ' ／ ').replace('|', '／')
        text = re.sub(r'(?<=[\u3400-\u9fff]) +(?=[\u3400-\u9fff，。！？；：])', '', text)
        text = re.sub(r'(?<=[\u3400-\u9fff])([,!?;:])(?=\s|[\u3400-\u9fff]|$)',
                      lambda match: match[1].translate(PUNCTUATION), text)
        text = re.sub(r'(?<=[\u3400-\u9fff])\.(?=\s|$)', '。', text)
        return text.strip()

    def fallbacks(self, unresolved):
        phrases = list(dict.fromkeys(text.strip() for _, pieces in unresolved
                                      for fixed, text in pieces if not fixed and eligible(text)))
        replacements = dict(zip(phrases, self.translator.translate(phrases))) if phrases else {}
        for i, pieces in unresolved:
            result = []
            for fixed, text in pieces:
                if not fixed and text.strip() in replacements:
                    left = text[:len(text) - len(text.lstrip())]
                    right = text[len(text.rstrip()):]
                    result.append(left + replacements[text.strip()] + right)
                else:
                    result.append(text)
            yield i, self.polish(''.join(result))

    def process(self, values):
        result = [None] * len(values)
        queue = []
        for i, value in enumerate(values):
            direct = self.short.get(value.casefold())
            if direct:
                result[i] = direct
                continue
            pieces = list(self.pieces(value))
            text, substitutions = self.protect(pieces)
            if not re.search(r'[a-zA-Z]{2}', text):
                result[i] = self.polish(''.join(part for _, part in pieces))
                continue
            queue.append((i, text, pieces, substitutions))
        if not queue:
            return result
        translations = self.translator.translate([text for _, text, _, _ in queue])
        unresolved = []
        for (i, _, pieces, substitutions), translation in zip(queue, translations):
            restored = self.restore(translation, substitutions)
            if restored is None:
                unresolved.append((i, pieces))
            else:
                result[i] = restored
        for i, text in self.fallbacks(unresolved):
            result[i] = text
        result = [text.removeprefix('#').strip() or original for text, original in zip(result, values)]
        return result


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--device', default='cpu', choices=('cuda', 'cpu'))
    args.add_argument('--beam', type=int, default=2)
    args.add_argument('--limit', type=int)
    args.add_argument('--refresh', help='Retranslate source units matching this Python regular expression')
    args.add_argument('--model', default=ROOT / '.model', type=Path)
    params = args.parse_args()
    settings = load_json(params.model / 'manifest.json', {})
    for item in settings.get('files', []):
        file = params.model / item['name']
        with file.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != item['sha256']:
                raise ValueError(f'Model file checksum mismatch: {file.name}')
    model = LocalTranslator(params.model, params.device, params.beam)
    draft = Draft(model)
    reviewed = load_json(ROOT / 'reviewed.json', {})
    target = WORK / 'machine.json'
    memory = load_json(target, {})
    if params.refresh:
        pattern = re.compile(params.refresh)
        memory = {key: value for key, value in memory.items() if not pattern.search(key)}
    units = load_json(WORK / 'units.json', [])
    pending = [unit['en'] for unit in units if unit['en'] not in memory and unit['en'] not in reviewed]
    intro = {unit['en'] for unit in units if any(name == '1_just_getting_by.txt' for name, _ in unit['locations'])}
    pending.sort(key=lambda value: (value not in intro, len(value)))
    if params.limit:
        pending = pending[:params.limit]
    print(f'{len(pending)} units pending on {params.device}, {len(memory)} cached, {len(reviewed)} reviewed', flush=True)
    start = time.monotonic()
    from project import protected_tokens
    rejected = load_json(WORK / 'rejected.json', {})
    for offset in range(0, len(pending), 128):
        batch = pending[offset:offset + 128]
        for en, zh in zip(batch, draft.process(batch)):
            if (protected_tokens(en) == protected_tokens(zh) and not zh.startswith(('#', '*'))
                    and '\n' not in zh and '\r' not in zh and ('|' not in zh or '|' in en)):
                memory[en] = zh
                rejected.pop(en, None)
            else:
                rejected[en] = zh
        if offset % 512 == 0 or offset + 128 >= len(pending):
            temporary = target.with_suffix('.tmp')
            write_json(temporary, memory)
            temporary.replace(target)
            write_json(WORK / 'rejected.json', rejected)
            print(f'{min(offset + 128, len(pending))}/{len(pending)} processed, '
                  f'{len(rejected)} flagged, {time.monotonic() - start:.0f}s', flush=True)


if __name__ == '__main__':
    main()
