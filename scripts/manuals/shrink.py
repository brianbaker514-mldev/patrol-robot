"""Make a built HTML manual small and quiet offline:  shrink.py FOLDER
GIF animations -> still picture, big pictures -> at most 1400 pixels and 256 colours, videos -> text or link, site maps and build leftovers removed.
Things that pages load from the web are saved in FOLDER/_offline."""
import os
import re
import sys
import urllib.request
from pathlib import Path

from PIL import Image

root = Path(sys.argv[1])
still = {}
for g in root.rglob('*.gif'):
    im = Image.open(g)
    n = getattr(im, 'n_frames', 1)
    if n < 2:
        continue
    im.seek(n // 2)                       # the middle shows more than the often empty first frame
    im = im.convert('RGB')
    im.thumbnail((1000, 1000))
    im.save(f'{g}.jpg', quality=80)
    g.unlink()
    still[g.name] = g.name + '.jpg'
for p in root.rglob('*.png'):
    if p.stat().st_size > 150_000:
        im = Image.open(p).convert('RGBA')
        im.thumbnail((1400, 1400))
        im.quantize(256, method=Image.Quantize.FASTOCTREE).save(f'{p}.new', 'PNG', optimize=True)
        new = Path(f'{p}.new')
        new.replace(p) if new.stat().st_size < p.stat().st_size else new.unlink()
for pat in ('*.mp4', '*.webm', '*.map', 'sitemap.xml*', '.buildinfo', 'objects.inv'):
    for f in root.rglob(pat):
        f.unlink()
names = re.compile('|'.join(sorted(map(re.escape, still), key=len, reverse=True)) + r'(?!\.jpg)') if still else None


def frame(m):
    u = re.search(r'src="([^"]+)"', m[0])
    u = u[1].split('?')[0].replace('youtube.com/embed/', 'youtube.com/watch?v=') if u else ''
    return f'<p><em>[Video, internet needed: <a href="{u}">{u}</a>]</em></p>'


CDN = 'https://cdn.jsdelivr.net/npm/'
MERMAID, MATHJAX = CDN + 'mermaid@11.2.0/dist/mermaid.min.js', CDN + 'mathjax@3/es5/tex-svg.js'    # one file each


def local(url, page):
    """Save url once in FOLDER/_offline and return the path from this page to it."""
    f = root / '_offline' / re.sub(r'[^\w.-]+', '_', url.split('://')[1])
    if not f.exists():
        f.parent.mkdir(exist_ok=True)
        for i in range(5):
            try:
                f.write_bytes(urllib.request.urlopen(url, timeout=30).read())
                break
            except OSError:
                if i == 4:
                    raise
    return os.path.relpath(f, page.parent)


def offline(t, page):
    if 'mermaid.esm' in t:                # its web version is made of modules, which browsers refuse in a folder
        t = re.sub(r'<script type="module"[^>]*>(?:(?!</script>).)*?</script>\s*', '', t, flags=re.S)
        t = re.sub(r'<script src="[^"]*/d3@[^"]*"></script>', '', t)
        if 'class="mermaid' in t:
            t = t.replace('</head>', f'<script src="{local(MERMAID, page)}"></script>\n<script>'
                          'mermaid.initialize({startOnLoad: true});</script>\n</head>', 1)
    t = re.sub(r'src="[^"]*/tex-mml-chtml\.js"', lambda m: f'src="{local(MATHJAX, page)}"', t)
    t = re.sub(r'(<img[^>]*?src=")(https?://[^"]+)', lambda m: m[1] + local(m[2], page), t)
    return re.sub(r'href="(?:\.\./)+((?:eloquent|dashing|foxy|galactic|humble|iron|jazzy|kilted|lyrical)/)',
                  r'href="https://docs.ros.org/en/\1', t)


for h in root.rglob('*.html'):
    t = h.read_text(encoding='utf-8')
    t = re.sub(r'<iframe.*?</iframe>', frame, t, flags=re.S)
    t = re.sub(r'<video.*?</video>', '<p><em>[Video not included offline]</em></p>', t, flags=re.S)
    if names:
        t = names.sub(lambda m: still[m[0]], t)
    t = offline(t, h)
    h.write_text(t, encoding='utf-8')
print(root, len(still), 'animations replaced,', sum(f.stat().st_size for f in root.rglob('*') if f.is_file()) // 10**6, 'MB')
