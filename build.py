from pathlib import Path
import sys
root = Path(__file__).resolve().parent
src = root / 'src'
html = (src / 'index.html').read_text(encoding='utf-8')
for token, filename in [('/*__CSS__*/','style.css'),('/*__ENGINE__*/','engine.js'),('/*__RENDERER__*/','renderer.js'),('/*__APP__*/','app.js')]:
    if html.count(token) != 1:
        raise SystemExit('Missing or duplicate token: '+token)
    data = (src / filename).read_text(encoding='utf-8')
    if filename.endswith('.js') and '</script' in data.lower():
        raise SystemExit('Unexpected script closing tag in '+filename)
    html = html.replace(token, data)
output = root / 'index.html'
if '--check' in sys.argv:
    if not output.exists() or output.read_text(encoding='utf-8') != html:
        raise SystemExit('Build mismatch; run python build.py')
    print('Build matches sources')
else:
    output.write_text(html, encoding='utf-8')
    print('Built index.html:', output.stat().st_size, 'bytes')
