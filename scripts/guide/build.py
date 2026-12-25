"""Makes one PDF from the chapters docs/guide/*.md.   python3 build.py PROJECT_FOLDER OUTPUT.pdf   (see build_guide.sh)

Written in Markdown with three additions:  # Title {.part} = page of a part,   !!! warning "Title" = coloured box,
$$ formula $$ = a small part of the LaTeX language (function math).  Chapters are numbered by their order.
"""
import glob
import html
import os
import re
import sys

import markdown
import weasyprint

ROOT, OUT = sys.argv[1], sys.argv[2]
SYMBOL = {'cdot': '·', 'pi': 'π', 'Delta': 'Δ', 'theta': 'θ', 'omega': 'ω', 'kappa': 'κ', 'sum': 'Σ', 'le': '≤', 'leftarrow': '←',
          'quad': '<span class="quad"></span>', ',': ' ', ' ': ' '}
WORD = {'sin', 'cos', 'tan', 'min', 'max'}


def math(s):
    """The LaTeX subset used in the guide -> HTML."""
    pos = 0

    def group():
        nonlocal pos
        if s[pos] == '{':
            pos += 1
            out = run('}')
            pos += 1
            return out
        return one()

    def one():
        nonlocal pos
        c = s[pos]
        pos += 1
        if c != '\\':
            if c.isalpha():
                m = re.match(r'[A-Za-z]*', s[pos:]).group()
                pos += len(m)
                return f'<i>{c + m}</i>'
            return {'-': '−', '<': '&lt;', '>': '&gt;'}.get(c, c)
        m = re.match(r'[A-Za-z]+|.', s[pos:]).group()
        pos += len(m)
        if m == 'frac':
            a, b = group(), group()
            return f'<span class="frac"><span class="num">{a}</span><span class="den">{b}</span></span>'
        if m == 'text':
            return group().replace('<i>', '').replace('</i>', '')
        if m in WORD:
            return ' ' + m
        return SYMBOL[m]                       # KeyError = a command that this small converter does not know

    def run(end):
        nonlocal pos
        out = []
        while pos < len(s) and s[pos] != end:
            if s[pos] in '_^':
                tag = 'sub' if s[pos] == '_' else 'sup'
                pos += 1
                out.append(f'<{tag}>{group()}</{tag}>')
            else:
                out.append(one())
        return ''.join(out)
    return f'<div class="math">{run(None)}</div>'


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


toc, body, number, ids = [], [], 0, set()


def chapter(text, numbered=True, code_class=''):
    """One Markdown file -> HTML, with chapter numbers and entries for the contents list."""
    global number
    text = re.sub(r'^\$\$ (.*) \$\$$', lambda m: math(m.group(1)), text, flags=re.M)
    h = markdown.markdown(text, extensions=['tables', 'fenced_code', 'codehilite', 'admonition', 'attr_list', 'sane_lists'],
                          extension_configs={'codehilite': {'guess_lang': False}})
    h = h.replace('<li>[ ] ', '<li class="box">').replace('src="img/', f'src="file://{ROOT}/docs/guide/img/')

    h = re.sub(r'<ol start="(\d+)">', lambda m: f'<ol style="counter-reset: list-item {int(m.group(1)) - 1}">', h)

    def head(m):
        global number
        level, attrs, title = int(m.group(1)), m.group(2), m.group(3)
        plain = re.sub('<.*?>', '', title)
        i = slug(plain)
        while i in ids:
            i += '-2'
        ids.add(i)
        if 'part' in attrs:
            toc.append(('part', i, plain))
            return f'<h1 class="part" id="{i}">{title}</h1>'
        if level == 1:
            label = ''
            if numbered:
                number += 1
                label = f'<span class="no">{number} </span>'
            toc.append(('chapter', i, label + html.escape(html.unescape(plain))))
            return f'<h1 id="{i}">{label}{title}</h1>'
        if level == 2 and numbered:
            toc.append(('section', i, plain))
        return f'<h{level} id="{i}">{title}</h{level}>'
    h = re.sub(r'<h([1-6])(.*?)>(.*?)</h\1>', head, h, flags=re.S)
    # "chapter 12" becomes a link; the targets are filled in at the end, when all chapters are known
    if numbered:
        h = re.sub(r'([Cc]hapters? )(\d+)', r'\1<a class="ref" href="#ch\2">\2</a>', h)
    body.append(f'<section class="{code_class}">{h}</section>')


files = sorted(glob.glob(f'{ROOT}/docs/guide/[0-9]*.md'))
for f in files:
    with open(f) as g:
        chapter(g.read(), numbered='glossary' not in f)

LISTINGS = [
    ('Settings of the robot', 'deploy/config.ini', 'ini'),
    ('Default values of the programs', 'src/patrol_robot_bringup/config/robot.yaml', 'yaml'),
    ('Launch file', 'src/patrol_robot_bringup/launch/robot.launch.py', 'python'),
    ('Start at boot', 'deploy/start_robot.sh', 'bash'),
    ('Nav2 settings', 'src/patrol_robot_navigation/config/nav2.yaml', 'yaml'),
    ('SLAM Toolbox settings', 'src/patrol_robot_navigation/config/slam.yaml', 'yaml'),
    ('Supervisor: rules', 'src/patrol_safety/patrol_safety/rules.py', 'python'),
    ('Supervisor: node', 'src/patrol_safety/patrol_safety/supervisor_node.py', 'python'),
    ('Example board: messages', 'src/patrol_example_robot/patrol_example_robot/speed_protocol.py', 'python'),
    ('Example board: bridge', 'src/patrol_example_robot/patrol_example_robot/speed_bridge.py', 'python'),
    ('Example board: program of the board', 'src/patrol_example_robot/firmware/speed_board/speed_board.ino', 'cpp'),
    ('Example: wheel odometry', 'src/patrol_example_robot/config/wheel_odometry.yaml', 'yaml'),
    ('Example: own node', 'src/patrol_example_robot/patrol_example_robot/battery_watch.py', 'python'),
    ('Example: mission', 'src/patrol_example_robot/patrol_example_robot/visit.py', 'python'),
    ('STM32: messages', 'src/patrol_stm_bridge/patrol_stm_bridge/stm_protocol.py', 'python'),
    ('STM32: bridge', 'src/patrol_stm_bridge/patrol_stm_bridge/bridge_node.py', 'python'),
    ('Scan matching', 'src/patrol_laser_odometry/src/scan_matcher.hpp', 'cpp'),
    ('LiDAR odometry', 'src/patrol_laser_odometry/src/laser_odometry_node.cpp', 'cpp'),
    ('Simulator', 'src/patrol_robot_simulation/patrol_robot_simulation/sim_node.py', 'python'),
    ('Robot model', 'src/patrol_robot_description/urdf/patrol_robot.urdf.xacro', 'xml'),
]
chapter('# Appendix: Program code {.part}\n\nThe most important files, copied automatically from the project when this PDF was made. '
        'The files in `~/patrol_ws` are the valid version: compare the date if they differ.\n', False)
for title, path, lang in LISTINGS:
    with open(f'{ROOT}/{path}') as g:
        code = g.read()
    assert '\n~~~~' not in code
    chapter(f'# {title}\n\nFile `{path}`\n\n~~~~{lang}\n{code}\n~~~~\n', False, 'listing')

numbers = {}
for kind, i, label in toc:
    m = re.match(r'<span class="no">(\d+)', label)
    if kind == 'chapter' and m:
        numbers[m.group(1)] = i
page = '\n'.join(body)
page = re.sub(r'href="#ch(\d+)"', lambda m: f'href="#{numbers[m.group(1)]}"', page)      # KeyError = a chapter that does not exist
contents = ''.join(f'<p class="{k}"><a href="#{i}">{t}</a></p>' for k, i, t in toc)

CSS = '''
@page { size: A4; margin: 21mm 18mm 20mm 20mm;
  @bottom-right { content: counter(page); font: 9pt "DejaVu Sans"; color: #555 }
  @bottom-left { content: string(chap); font: 8pt "DejaVu Sans"; color: #777 } }
@page :first { @bottom-right { content: none } @bottom-left { content: none } }
body { font: 9.6pt/1.5 "DejaVu Sans", sans-serif; color: #1b1b1b }
h1 { font-size: 20pt; line-height: 1.25; color: #1f3b57; break-before: page; margin: 0 0 7mm; string-set: chap content() }
h1 .no { display: inline-block; min-width: 13mm; color: #b9770e }
h1.part { font-size: 27pt; border-bottom: 1.2mm solid #b9770e; padding: 75mm 0 5mm }
h2 { font-size: 13.5pt; color: #1f3b57; margin: 8mm 0 2.5mm; break-after: avoid }
h3 { font-size: 11pt; color: #1f3b57; margin: 5.5mm 0 2mm; break-after: avoid }
p { margin: 0 0 3mm; orphans: 3; widows: 3 }
a { color: #1f5f99; text-decoration: none }
li { margin-bottom: 1mm } li.box { list-style: "\\2610\\00a0\\00a0" }
code { font: 8.4pt "DejaVu Sans Mono", monospace; background: #f0f2f4; padding: 0 0.6mm; overflow-wrap: anywhere }
.codehilite { background: #f6f7f8; border-left: 0.8mm solid #8aa4bd; margin: 0 0 4mm; padding: 2mm 3mm }
.codehilite pre { margin: 0; font: 7.7pt/1.42 "DejaVu Sans Mono", monospace; white-space: pre-wrap; overflow-wrap: anywhere }
.codehilite code { background: none; padding: 0; font: inherit }
section:not(.listing) .codehilite { break-inside: avoid-page }
.listing h1 { font-size: 15pt; margin-bottom: 3mm } .listing .codehilite pre { font-size: 6.5pt; line-height: 1.36 }
table { border-collapse: collapse; width: 100%; margin: 1mm 0 5mm; font-size: 8.6pt; line-height: 1.4 }
th { background: #1f3b57; color: white; text-align: left; font-weight: bold } thead { display: table-header-group }
th:empty { padding: 0 } td, th { border: 0.25mm solid #c5ced6; padding: 1.4mm 2mm; vertical-align: top } tr { break-inside: avoid }
td code { font-size: 7.7pt; overflow-wrap: break-word } th code { background: none; font-weight: bold } td:empty { height: 6mm }
img { display: block; margin: 2mm auto 1mm; max-width: 100%; max-height: 150mm }
p.fig { break-inside: avoid; text-align: center; font-size: 8.4pt; color: #555; margin: 3mm 0 5mm }
.math { text-align: center; font: 11pt "DejaVu Serif", serif; margin: 2mm 0 5mm }
.frac { display: inline-block; vertical-align: middle; text-align: center; margin: 0 1mm } .num { display: block; border-bottom: 0.3mm solid #222; padding: 0 1mm }
.den { display: block; padding: 0 1mm } sub, sup { font-size: 70%; line-height: 0 } .quad { display: inline-block; width: 8mm }
.admonition { border-left: 1.4mm solid #2e7d5b; background: #edf6f1; padding: 2.5mm 4mm 0.5mm; margin: 3mm 0 5mm; break-inside: avoid }
.admonition.warning { border-color: #c77d0a; background: #fdf4e3 } .admonition.danger { border-color: #b03a2e; background: #fbeae8 }
.admonition-title { font-weight: bold; margin-bottom: 1mm }
.toc h1 { string-set: chap "Contents" } .toc p { margin: 0; font-size: 9pt } .toc a { color: #1b1b1b }
.toc a::after { content: leader(".") target-counter(attr(href), page) }
.toc .part { font-weight: bold; margin: 5mm 0 1mm; color: #1f3b57 } .toc .chapter { margin: 1.6mm 0 0.3mm; font-weight: bold }
.toc .no { display: inline-block; width: 9mm } .toc .section { padding-left: 9mm; font-size: 8.3pt; color: #444 }
.cover { padding-top: 60mm } .cover h1 { font-size: 34pt; break-before: auto; string-set: chap "" } .cover p { font-size: 13pt; color: #444 }
'''
from pygments.formatters import HtmlFormatter  # noqa: E402
CSS += HtmlFormatter(style='tango').get_style_defs('.codehilite').replace('background: #f8f8f8;', '')
page = re.sub(r'<p>(<img alt="(.*?)".*?>)</p>', r'<p class="fig">\1\2</p>', page)
cover = ('<div class="cover"><h1>Patrol Robot</h1><p><b>Complete guide for users and developers</b></p>'
         '<p>Understand it, build it, install it, operate it, change it</p><p>ROS 2 Jazzy · Nav2 · SLAM Toolbox · without internet</p>'
         '<p style="font-size:10pt;margin-top:60mm">Version 0.9. Tested in a simulator, not yet on a real robot: see chapter 1.</p></div>')
doc = (f'<html lang="en"><head><meta charset="utf-8"><title>Patrol Robot: complete guide</title><style>{CSS}</style></head><body>{cover}'
       f'<div class="toc"><h1>Contents</h1>{contents}</div>{page}</body></html>')
missing = [p for p in re.findall(r'src="file://(.*?)"', doc) if not os.path.isfile(p)]
assert not missing, missing
r = weasyprint.HTML(string=doc).render()
r.write_pdf(OUT)
anchors = {}
for n, pg in enumerate(r.pages, 1):
    for a in pg.anchors:
        anchors.setdefault(a, n)
print(len(r.pages), 'pages; program code from page', anchors['appendix-program-code'])
