from pathlib import Path
import base64, hashlib, json, argparse

root = Path(__file__).parent
template = (root / 'page.html').read_text()
font = base64.b64encode((root / 'manrope-latin.woff2').read_bytes()).decode()
font_css = '@font-face{font-family:Manrope;src:url(data:font/woff2;base64,' + font + ') format("woff2");font-style:normal;font-weight:400 800;font-display:swap}'
gallery = json.loads((root / 'gallery-data.json').read_text())
for entry in gallery:
    asset = (root / entry.pop('file')).resolve()
    if not asset.is_relative_to(root.resolve()) or asset.suffix != '.png':
        raise SystemExit('Invalid native gallery source')
    entry['image'] = 'data:image/png;base64,' + base64.b64encode(asset.read_bytes()).decode()
replacements = {
    'FONT_CSS': font_css,
    'FONT_LICENSE': (root / 'OFL-Manrope.txt').read_text().replace('--', '—'),
    'STYLES': (root / 'site.css').read_text(),
    'DESKTOP_CSS': (root / 'desktop.css').read_text(),
    'DESKTOP_HTML': (root / 'desktop.html').read_text(),
    'DESKTOP_JS': (root / 'desktop.js').read_text(),
    'RELEASE_JS': (root / 'release.js').read_text(),
    'UI_JS': (root / 'ui.js').read_text(),
    'STUDIO_CSS': (root / 'studio.css').read_text(),
    'STUDIO_HTML': (root / 'studio.html').read_text(),
    'STUDIO_JS': (root / 'studio.js').read_text().replace('/* BUILD:WALLPAPER_JSON */', json.dumps((root / 'wallpaper-prism.svg').read_text()).replace('</script', '<\\/script')),
    'GALLERY_CSS': (root / 'gallery.css').read_text(),
    'GALLERY_HTML': (root / 'gallery.html').read_text(),
    'GALLERY_JS': (root / 'gallery.js').read_text().replace('/* BUILD:GALLERY_JSON */', json.dumps(gallery).replace('</script', '<\\/script')),
    'HUB_CSS': (root / 'hub.css').read_text(),
    'HUB_HTML': (root / 'hub.html').read_text(),
    'HUB_JS': (root / 'hub.js').read_text(),
}
for key, value in replacements.items():
    template = template.replace('<!-- BUILD:' + key + ' -->', value)
if '<!-- BUILD:' in template:
    raise SystemExit('Unresolved build slot')
parser = argparse.ArgumentParser(description='Build the self-contained Aether website')
parser.add_argument('--output', type=Path, default=root / 'index.html')
args = parser.parse_args()
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(template)
preview = root / 'preview'
(preview / 'dist').mkdir(parents=True, exist_ok=True)
(preview / '.openai').mkdir(exist_ok=True)
(preview / '.openai' / 'hosting.json').write_text(json.dumps({'static': {'directory': 'dist'}}))
(preview / 'dist' / 'index.html').write_text(template)
print(json.dumps({'bytes':len(template.encode()),'sha256':hashlib.sha256(template.encode()).hexdigest()}))
