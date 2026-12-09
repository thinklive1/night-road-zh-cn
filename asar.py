"""Read and rebuild Electron ASAR files while preserving unpacked entries."""

import hashlib
import json
import shutil
import struct
from pathlib import Path


def file_entries(tree, prefix=''):
    for name, entry in tree.items():
        path = f'{prefix}{name}'
        if 'files' in entry:
            yield from file_entries(entry['files'], path + '/')
        elif 'link' not in entry:
            yield path, entry


class Asar:
    def __init__(self, path):
        self.path = Path(path)
        self.stream = self.path.open('rb')
        marker, size, payload_size, json_size = struct.unpack('<4I', self.stream.read(16))
        if marker != 4 or payload_size != size - 4 or json_size > payload_size - 4:
            raise ValueError(f'Invalid ASAR header: {path}')
        self.header = json.loads(self.stream.read(json_size))
        self.start = 8 + size
        self.entries = dict(file_entries(self.header['files']))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.stream.close()

    def read(self, name):
        entry = self.entries[name]
        if entry.get('unpacked'):
            return (self.path.parent / (self.path.name + '.unpacked') / name).read_bytes()
        self.stream.seek(self.start + int(entry['offset']))
        data = self.stream.read(entry['size'])
        if len(data) != entry['size']:
            raise ValueError(f'Truncated ASAR entry: {name}')
        return data

    def write(self, output, replacements):
        output = Path(output)
        if output.resolve() == self.path.resolve():
            raise ValueError('Use a separate output file')
        unknown = set(replacements) - self.entries.keys()
        if unknown:
            raise ValueError(f'Unknown ASAR entries: {sorted(unknown)}')
        header = json.loads(json.dumps(self.header))
        written = []
        offset = 0
        for name, entry in file_entries(header['files']):
            if entry.get('unpacked'):
                if name in replacements:
                    raise ValueError(f'Unpacked entry cannot be overlaid: {name}')
                continue
            entry['offset'] = str(offset)
            if name in replacements:
                data = replacements[name]
                entry['size'] = len(data)
                if 'integrity' in entry:
                    minimum = entry['integrity']['blockSize']
                    blocks = [data[index:index + minimum] for index in range(0, len(data), minimum)] or [b'']
                    entry['integrity']['hash'] = hashlib.sha256(data).hexdigest()
                    entry['integrity']['blocks'] = [hashlib.sha256(block).hexdigest() for block in blocks]
            offset += entry['size']
            written.append(name)
        raw = json.dumps(header, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
        padded = (len(raw) + 3) & ~3
        with output.open('wb') as stream:
            stream.write(struct.pack('<4I', 4, padded + 8, padded + 4, len(raw)))
            stream.write(raw.ljust(padded, b'\0'))
            for name in written:
                data = replacements[name] if name in replacements else self.read(name)
                stream.write(data)


def copy_unpacked(source, output):
    source = Path(str(source) + '.unpacked')
    if source.is_dir():
        shutil.copytree(source, str(output) + '.unpacked', dirs_exist_ok=True)
