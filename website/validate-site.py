#!/usr/bin/env python3
"""Check concrete single-file integration failures before deployment."""
import argparse
from collections import Counter
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import tempfile


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = []
        self.refs = []
        self.scripts = []
        self.script = None
        self.stack = []
        self.errors = []
        self.void = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
                     'link', 'meta', 'param', 'source', 'track', 'wbr'}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs:
            self.ids.append(attrs['id'])
        for key in ('aria-labelledby', 'aria-describedby', 'aria-controls'):
            if key in attrs:
                self.refs.extend(attrs[key].split())
        for key in ('href', 'xlink:href'):
            value = attrs.get(key, '')
            if value.startswith('#') and len(value) > 1:
                self.refs.append(value[1:])
        if tag == 'script':
            if attrs.get('src'):
                self.errors.append('Unexpected external script')
            self.script = []
        if tag not in self.void:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.void:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in self.void:
            return
        if tag == 'script' and self.script is not None:
            self.scripts.append(''.join(self.script))
            self.script = None
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f'Unbalanced closing tag {tag}; stack tail {self.stack[-3:]}')
            return
        self.stack.pop()

    def handle_data(self, data):
        if self.script is not None:
            self.script.append(data)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('page', type=Path)
    args = parser.parse_args()
    source = args.page.read_text()
    page = Page()
    page.feed(source)
    duplicates = [name for name, count in Counter(page.ids).items() if count > 1]
    missing = sorted(set(page.refs) - set(page.ids))
    errors = page.errors + ([f'Duplicate IDs: {duplicates}'] if duplicates else [])
    if page.stack:
        errors.append(f'Unclosed tags: {page.stack}')
    if missing:
        errors.append(f'Unresolved anchors or ARIA references: {missing}')
    if re.search(r'(?:<!--|/\*)\s*BUILD:', source):
        errors.append('Unresolved build markers')
    for required in ('desktop-demo', 'studio', 'hub', 'download', 'demo-tour'):
        if required not in page.ids:
            errors.append(f'Missing integrated module: {required}')
    with tempfile.TemporaryDirectory(prefix='aether-web-validation-') as tmp:
        for index, script in enumerate(page.scripts):
            file = Path(tmp) / f'script-{index}.js'
            file.write_text(script)
            result = subprocess.run(['node', '--check', str(file)], capture_output=True, text=True)
            if result.returncode:
                errors.append(result.stderr)
    report = {'passed': not errors, 'bytes': len(source.encode()), 'scripts': len(page.scripts),
              'ids': len(page.ids), 'errors': errors}
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if not errors else 1)


if __name__ == '__main__':
    main()
