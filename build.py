#!/usr/bin/env python3
"""从 Markdown 内容 生成 index.html（GitHub Pages 用）。

改了 .md 就跑一次 `python3 build.py`，再把 index.html 一起推。
只依赖标准库——这台机器上没装 markdown 库，也不打算为一页纸装。
"""
import datetime as dt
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


def track_snapshot(source):
    date = re.search(r'Project status as at \*\*([\d A-Za-z]+)\*\*\.', source)
    groups = re.search(r'Main contractor groups: \*\*(\d+)\*\*\.', source)
    if not date or not groups:
        raise ValueError('Track Record requires a snapshot date and contractor group count')
    as_of = dt.datetime.strptime(date[1], '%d %B %Y').date()
    rows = [[cell.strip() for cell in line.strip('|').split('|')]
            for line in source.splitlines() if re.match(r'^\| \d+ \|', line)]
    if not rows or any(len(row) != 7 or not row[1] or not row[2] for row in rows):
        raise ValueError('Invalid project rows')
    if [int(row[0]) for row in rows] != list(range(1, len(rows) + 1)):
        raise ValueError('Project rows must be numbered once in order')
    group_count = int(groups[1])
    if not 1 <= group_count <= len({row[2] for row in rows}):
        raise ValueError('Contractor group count does not match the track record')
    active = sum(row[-1] == 'Ongoing' for row in rows)
    date_zh = f'{as_of.year} 年 {as_of.month} 月 {as_of.day} 日'
    return rows, len(rows), group_count, active, date[1], date_zh


def certification_signature(source, chinese=False):
    result = []
    for line in source.splitlines():
        if not line.startswith('| '):
            continue
        cells = [cell.strip() for cell in line.strip('|').split('|')]
        if len(cells) != 3:
            raise ValueError('Invalid certification row')
        product, credential, expiry = cells
        match = re.search(r'(\d{4}) 年 (\d+) 月 (\d+) 日' if chinese else r'\d+ [A-Za-z]+ \d{4}', expiry)
        if not match:
            continue
        date = dt.date(*map(int, match.groups())) if chinese else dt.datetime.strptime(match[0], '%d %B %Y').date()
        keys = tuple(re.findall(r'\b[A-Z]+\d+[A-Z\d]*\b|\b\d+/[A-Z]+/\d+\b', credential))
        status = ('已于' in expiry and '到期' in expiry, '续办中' in expiry) if chinese else ('Expired' in expiry, 'Renewal in progress' in expiry)
        result.append((keys, date, status))
    return result


def track_zh(source, date, groups):
    rows = ['| # | 项目 | 总包 | 工程类别 | 机型／班次 | 开始年份 | 状态 |',
            '|---|---|---|---|---|---|---|']
    for source_row in source:
        cells = source_row.copy()
        for index in (3, 4, 6):
            cells[index] = TRACK_TERMS[cells[index]]
        rows.append('| ' + ' | '.join(cells) + ' |')
    return '\n'.join([
        '## 项目业绩',
        '',
        f'项目状态截至 **{date}**。',
        '',
        f'总包集团：**{groups}** 家。',
        '',
        *rows,
        '',
        '**状态说明**。已完工指工程已完成。已撤场指嘉安司机已离开工地。过往项目指派驻已结束、结束日期无记录。',
    ])


sources = {k: strip_h1((HERE / v).read_text(encoding='utf-8')) for k, v in DOCS.items()}
rows, total, groups, active, date_en, date_zh = track_snapshot(sources['track'])
sources['track_zh'] = track_zh(rows, date_zh, groups)
signatures = certification_signature(sources['certs'])
if len(signatures) != 4 or signatures != certification_signature(sources['certs_zh'], chinese=True):
    raise ValueError('English and Chinese certification numbers, dates or statuses differ')
body = {k: clean(md(src)) for k, src in sources.items()}
en, zh = split_named(body['en']), split_named(body['zh'])
if not all(en.values()) or not all(zh.values()):
    raise ValueError('Company profile is missing a translated section')
en['overview'] = drop_opening_heading(en['overview'])
zh['overview'] = drop_opening_heading(zh['overview'])
for part in (en, zh):
    for name in part:
        part[name] = part[name].replace(' id="overview"', '').replace(' id="services"', '').replace(' id="about"', '')
page = (HERE / 'template.html').read_text(encoding='utf-8')
for key, value in {
    '<!--STAT_SITES-->': str(total), '<!--STAT_GROUPS-->': str(groups), '<!--STAT_ACTIVE-->': str(active),
    '<!--SNAPSHOT_EN-->': date_en, '<!--SNAPSHOT_ZH-->': date_zh,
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
