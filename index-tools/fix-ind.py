#!/usr/bin/env python3
"""Tidy makeindex output: drop page numbers that a bold page or a bold
range of the same entry already covers, and turn "see X" into X's own page
numbers when X is short (double posting)."""
import re
import sys

BOLD = r'\\hyperxindexformat\{\\textbf\}\{'
LOC = re.compile(r'(?P<bold>' + BOLD + r')?(?(bold)|\\hyperpage\{)(?P<n>\d+)\}')


def fix(block):
    bold_pages = set(re.findall(BOLD + r'(\d+)\}', block))
    bold_ranges = [(int(a), int(b))
                   for a, b in re.findall(BOLD + r'(\d+)--(\d+)\}', block)]

    def redundant(m):
        n = int(m.group('n'))
        if any(a <= n <= b for a, b in bold_ranges):
            return True
        return not m.group('bold') and m.group('n') in bold_pages

    # remove "LOC, " or ", LOC" for every redundant single-page locator
    out, pos = [], 0
    for m in LOC.finditer(block):
        if not redundant(m):
            continue
        start, end = m.start(), m.end()
        after = re.match(r',\s*', block[end:])
        if after:
            end += after.end()
        else:
            before = re.search(r',\s*$', block[pos:start])
            if before:
                start = pos + before.start()
        out.append(block[pos:start])
        pos = end
    out.append(block[pos:])
    return ''.join(out)


SHORT = 4   # "see X" becomes X's own pages when X has at most this many
SEE = re.compile(r'^\\hyperxindexformat\{\\see\{([^{}]*)\}\}\{\d+\}$')
ITEM = re.compile(r'^(\s*)\\(item|subitem|subsubitem) (.*)$', re.S)
FUNCTION_WORD = re.compile(r'(?:and|of|in|on|via|with|from|as|for|by)\b')


TOKEN = re.compile(r'\\(?:hyperpage|hyperxindexformat\{\\textbf\})\{([\d, -]+)\}')


def merge_ranges(locs):
    """Join a page range with an overlapping or adjacent one (or a page
    inside or next to it) of the same entry: "17--19, 19--20" -> "17--20".
    Bold wins. Lists holding anything but plain/bold pages are left alone."""
    toks = TOKEN.findall(locs)
    if not toks or ', '.join(m.group(0) for m in TOKEN.finditer(locs)) != locs:
        return locs
    spans = []                          # [first, last, bold, is_range]
    for m in TOKEN.finditer(locs):
        bold = 'textbf' in m.group(0)
        for part in m.group(1).split(', '):
            a, _, b = part.partition('--')
            spans.append([int(a), int(b or a), bold, bool(b)])
    out = []
    for sp in spans:
        prev = out[-1] if out else None
        if prev and (prev[3] or sp[3]) and sp[0] <= prev[1] + 1:
            prev[1] = max(prev[1], sp[1])
            prev[2] = prev[2] or sp[2]
            prev[3] = True
        else:
            out.append(sp)

    def show(sp):
        n = f'{sp[0]}--{sp[1]}' if sp[1] > sp[0] else f'{sp[0]}'
        return ('\\hyperxindexformat{\\textbf}{' if sp[2] else '\\hyperpage{') + n + '}'
    return ', '.join(show(sp) for sp in out)


def double_post(s):
    """Replace "see X" by X's page numbers when X is short (at most SHORT
    locators) and has no sub-entries: the reader is spared a second lookup.
    Longer targets, targets with sub-entries, and "see also" stay as they are."""
    head, _, rest = s.partition('\n\n')
    lines = rest.split('\n')
    entries = []                        # [indent, kind, name, locs] or raw line
    for line in lines:
        if line.startswith('\t\t') and entries and isinstance(entries[-1], list):
            entries[-1][3] += ' ' + line.strip()
            continue
        m = ITEM.match(line)
        if not m:
            entries.append(line)
            continue
        indent, kind, text = m.groups()
        cut = text.find(', \\hyper')
        name, locs = (text, '') if cut < 0 else (text[:cut], text[cut + 2:])
        entries.append([indent, kind, name.rstrip(', ').strip(), locs.strip()])
    for e in entries:                   # drop the trailing comma makeindex leaves
        if isinstance(e, list):
            e[3] = merge_ranges(e[3].strip().rstrip(',').strip())
    depth = {'item': 0, 'subitem': 1, 'subsubitem': 2}
    table, path = {}, []
    for i, e in enumerate(entries):
        if not isinstance(e, list):
            continue
        d = depth[e[1]]
        path = path[:d] + [e[2]]
        e.append(tuple(path))
        nxt = next((x for x in entries[i + 1:] if isinstance(x, list)), None)
        has_kids = nxt is not None and depth[nxt[1]] > d
        keys = {', '.join(path), ''.join((' ' if FUNCTION_WORD.match(x) else ', ') + x
                                         if j else x for j, x in enumerate(path))}
        for k in keys:
            table[k] = (e[3], has_kids)
    for e in entries:
        if not isinstance(e, list):
            continue
        m = SEE.match(e[3])
        if not m or ';' in m.group(1):
            continue
        target = table.get(m.group(1).strip())
        if not target:
            continue
        locs, has_kids = target
        n = len(re.findall(r'\\hyperpage\{|\\hyperxindexformat\{\\textbf\}', locs))
        if has_kids or not locs or '\\see' in locs or n > SHORT:
            continue
        e[3] = locs
    out = []
    for e in entries:
        if isinstance(e, list):
            out.append(f'{e[0]}\\{e[1]} {e[2]}' + (f', {e[3]}' if e[3] else ''))
        else:
            out.append(e)
    return head + '\n\n' + '\n'.join(out)


p = sys.argv[1]
s = open(p, encoding='utf8').read()
parts = re.split(r'(?=\\(?:sub)*item )', s)
s = ''.join(fix(b) for b in parts)
open(p, 'w', encoding='utf8').write(double_post(s))
