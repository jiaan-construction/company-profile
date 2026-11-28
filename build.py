#!/usr/bin/env python3
"""从 Markdown 内容 生成 index.html（GitHub Pages 用）。

改了 .md 就跑一次 `python3 build.py`，再把 index.html 一起推。
只依赖标准库——这台机器上没装 markdown 库，也不打算为一页纸装。
"""
import html
import pathlib
import re

HERE = pathlib.Path(__file__).parent

# ── 极小 markdown 子集转换器 ────────────────────────────────
# 只支持这几份稿子实际用到的语法：h1-h3、表格、无序列表、引用、
# 分隔线、粗体、斜体、链接、行内代码、段落。不求通用，求可控。

def _inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r'`([^`]+)`', r'<code>\1</code>', t)
    t = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'(?<!\*)\*([^*\n]+)\*(?!\*)', r'<em>\1</em>', t)
    def link(m):
        text, href = m.group(1), m.group(2)
        if href.endswith('.md'):          # 站内 md 链接指向本页锚点
            href = '#' + re.sub(r'[^a-z0-9]+', '-', href[:-3].lower()).strip('-')
        ext = ' target="_blank" rel="noopener"' if href.startswith('http') else ''
        return f'<a href="{html.escape(href)}"{ext}>{text}</a>'
    return re.sub(r'\[([^\]]+)\]\(([^)]+)\)', link, t)


def md(src):
    out, lines, i, used_ids = [], src.split('\n'), 0, set()
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
        elif ln.startswith('|'):                                  # 表格
            block = []
            while i < len(lines) and lines[i].startswith('|'):
                block.append(lines[i]); i += 1
            cells = [[c.strip() for c in r.strip('|').split('|')] for r in block]
            sep = len(cells) > 1 and all(set(c) <= set('-: ') and '-' in c for c in cells[1])
            head, body = (cells[0], cells[2:]) if sep else (None, cells)
            out.append('<div class="tw"><table>')
            if head and any(c.strip() for c in head):   # 全空表头不渲染，否则出一条空灰带
                out.append('<thead><tr>' + ''.join(f'<th>{_inline(c)}</th>' for c in head) + '</tr></thead>')
            out.append('<tbody>')
            for row in body:
                out.append('<tr>' + ''.join(f'<td>{_inline(c)}</td>' for c in row) + '</tr>')
            out.append('</tbody></table></div>')
        elif re.match(r'^#{1,4} ', ln):                            # 标题
            lvl = len(ln) - len(ln.lstrip('#'))
            raw = ln[lvl:].strip()
            aliases = {"Overview": "overview", "Services": "services", "About": "about",
                       "首页": "overview", "核心服务": "services", "关于我们": "about"}
            slug = aliases.get(raw) or re.sub(r'[^a-z0-9]+', '-', raw.lower()).strip('-')
            if slug in used_ids:
                n = 2
                while f'{slug}-{n}' in used_ids:
                    n += 1
                slug = f'{slug}-{n}'
            if slug:
                used_ids.add(slug)
                out.append(f'<h{lvl} id="{slug}">{_inline(raw)}</h{lvl}>')
            else:
                out.append(f'<h{lvl}>{_inline(raw)}</h{lvl}>')
            i += 1
        elif ln.startswith('> '):                                  # 引用
            block = []
            while i < len(lines) and lines[i].startswith('>'):
                block.append(lines[i].lstrip('>').strip()); i += 1
            out.append('<blockquote>' + '<br>'.join(_inline(b) for b in block if b) + '</blockquote>')
        elif re.match(r'^[-*] ', ln):                              # 列表
            items = []
            while i < len(lines) and re.match(r'^[-*] ', lines[i]):
                items.append(lines[i][2:].strip()); i += 1
            out.append('<ul>' + ''.join(f'<li>{_inline(x)}</li>' for x in items) + '</ul>')
        elif re.match(r'^-{3,}$', ln.strip()):
            out.append('<hr>'); i += 1
        else:                                                      # 段落
            para = []
            while i < len(lines) and lines[i].strip() and not re.match(r'^(\||#{1,4} |> |[-*] |-{3,}$)', lines[i]):
                para.append(lines[i].strip()); i += 1
            out.append('<p>' + _inline('<br>'.join(para)).replace('&lt;br&gt;', '<br>') + '</p>')
    return '\n'.join(out)


def strip_h1(src):
    """去掉每份稿子的一级标题与紧随的副标题块——页面自己有 header。"""
    lines = src.split('\n')
    while lines and not lines[0].startswith('# '):
        lines.pop(0)
    lines.pop(0)
    while lines and (lines[0].startswith('**') or lines[0].startswith('*') or
                     lines[0].startswith('UEN') or not lines[0].strip() or
                     lines[0].startswith('> ')):
        lines.pop(0)
    return '\n'.join(lines)


DOCS = {
    'en':    'Company-Profile-EN.md',
    'zh':    '公司简介_中文.md',
    'track': 'Track-Record.md',
    'certs': 'Certifications.md',
    'certs_zh': 'Certifications-ZH.md',
}
def clean(h):
    """去掉段首那条 <hr>——原稿里它是用来隔开抬头的，页面已经有信头了。"""
    return h[4:].lstrip() if h.startswith('<hr>') else h


def split_named(html):
    parts = {"overview": "", "services": "", "about": ""}
    for chunk in re.split(r'(?=<h2 id=")', html):
        matched = re.match(r'<h2 id="(overview|services|about)">', chunk)
        if matched:
            parts[matched.group(1)] += chunk
    return parts


def drop_opening_heading(html):
    return re.sub(r'^<h2 id="overview">.*?</h2>\s*', '', html, count=1, flags=re.S)


TRACK_TERMS = {
    'Aviation-related': '航空相关',
    'CBD high-rise': '中央商务区高层',
    'Commercial / conservation': '商业／历史建筑保护',
    'Commercial & residential': '商业及住宅',
    'HDB / BTO': '组屋／预购组屋',
    'HDB / public housing': '组屋／公共住宅',
    'Hotel / commercial': '酒店／商业',
    'Industrial / commercial': '工业／商业',
    'Industrial / food factory': '工业／食品厂',
    'Industrial / plant': '工业／厂房',
    'Industrial / warehousing': '工业／仓储',
    'Industrial': '工业',
    'Institutional / public': '机构／公共设施',
    'Public / community': '公共／社区设施',
    'Residential / BTO': '住宅／预购组屋',
    'Utilities / substation': '公用设施／变电站',
    'Water & port infrastructure': '水务及港口基建',
    'Water infrastructure': '水务基建',
    'Tower crane': '塔吊',
    'Tower crane · day & night': '塔吊 · 日夜班',
    'Tower crane · night': '塔吊 · 夜班',
    'Tower crane · 24-hour': '塔吊 · 24 小时轮班',
    'Luffing crane': '动臂塔吊',
    'Ongoing': '进行中',
    'Completed': '已完工',
    'Demobilised': '已撤场',
    'Earlier engagement': '过往项目',
    '—': '—',
}


def track_zh(source):
    rows = ['| # | 项目 | 总包 | 工程类别 | 机型／班次 | 开始年份 | 状态 |',
            '|---|---|---|---|---|---|---|']
    for line in source.splitlines():
        if re.match(r'^\| \d+ \|', line):
            cells = [cell.strip() for cell in line.strip('|').split('|')]
            for index in (3, 4, 6):
                cells[index] = TRACK_TERMS[cells[index]]
            rows.append('| ' + ' | '.join(cells) + ' |')
    return '\n'.join([
        '## 项目业绩',
        '',
        '项目状态截至 **2026 年 10 月 31 日**。',
        '',
        *rows,
        '',
        '**状态说明**。已完工指工程已完成。已撤场指嘉安司机已离开工地。过往项目指派驻已结束、结束日期无记录。',
    ])


sources = {k: strip_h1((HERE / v).read_text(encoding='utf-8')) for k, v in DOCS.items()}
sources['track_zh'] = track_zh(sources['track'])
body = {k: clean(md(src)) for k, src in sources.items()}
en, zh = split_named(body['en']), split_named(body['zh'])
en['overview'] = drop_opening_heading(en['overview'])
zh['overview'] = drop_opening_heading(zh['overview'])
for part in (en, zh):
    for name in part:
        part[name] = part[name].replace(' id="overview"', '').replace(' id="services"', '').replace(' id="about"', '')
page = (HERE / 'template.html').read_text(encoding='utf-8')
for key, value in {
    '<!--OVERVIEW_EN-->': en['overview'], '<!--SERVICES_EN-->': en['services'], '<!--ABOUT_EN-->': en['about'],
    '<!--OVERVIEW_ZH-->': zh['overview'], '<!--SERVICES_ZH-->': zh['services'], '<!--ABOUT_ZH-->': zh['about'],
    '<!--TRACK_EN-->': body['track'], '<!--TRACK_ZH-->': body['track_zh'],
    '<!--CERTS_EN-->': body['certs'], '<!--CERTS_ZH-->': body['certs_zh'],
}.items():
    if key not in page:
        raise SystemExit('template missing ' + key)
    page = page.replace(key, re.sub(r'(<h[1-4]) id="[^"]+"', r'\1', value))
(HERE / 'index.html').write_text(page, encoding='utf-8')
print('index.html 已生成', (HERE / 'index.html').stat().st_size, 'bytes')
