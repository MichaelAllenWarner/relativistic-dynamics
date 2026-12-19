#!/usr/bin/env python3
"""Tidy makeindex output: drop page numbers that a bold page or a bold
range of the same entry already covers."""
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


p = sys.argv[1]
s = open(p, encoding='utf8').read()
parts = re.split(r'(?=\\(?:sub)*item )', s)
open(p, 'w', encoding='utf8').write(''.join(fix(b) for b in parts))
