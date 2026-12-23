#!/usr/bin/env python3
"""Build an indexed copy of a LaTeX manuscript from a separate term list.

The manuscript is never modified. Usage:
    python3 make-index.py MAIN.tex TERMS.txt OUT.tex

Term-list syntax (one rule per line, '#' starts a comment):

    ENTRY                              phrase = the entry itself
    ENTRY = phrase1; phrase2           phrases to match (LaTeX source form)
    ENTRY = phrase [in LABEL]          only match inside the section with \\label{LABEL}
    ENTRY @ LABEL                      page range spanning that whole section
    ENTRY -> see OTHER                 cross-reference ("see also" works too)
    ENTRY1 | ENTRY2 = ...              several names for one thing: ENTRY1 gets
                                       the pages, ENTRY2 becomes "see ENTRY1"
    ENTRY [main]                       only the bolded definition(s); if none,
                                       the first mention in the book
    ENTRY [all]                        every section that mentions it
    ENTRY = phrase; -longer phrase     ignore matches inside "longer phrase"
    (default, see select(): rare terms get every section; widespread ones
     the definition plus sections about them: term in the (sub)subsection
     title, or heavily concentrated there)
    ENTRY @ "Title fragment"           range over the section whose title has it
    ENTRY @ eq:label                   just that spot (any non-section label)
    ENTRY @ eq:a .. eq:b               range from one label to another
    ENTRY @ ~"exact text"              just the spot where that text occurs
                                       (must be unique; indexed even in an
                                       excluded section)
    ENTRY @ TARGET [def]               the range is the defining treatment:
                                       printed bold, absorbing pages inside it
    exclude TARGET                     never index inside that section
    prologue TEXT                      note printed under the index heading
    (automatic: an entry "four-X" or "three-X" is also listed as
     "X, four-, see four-X")

ENTRY may use makeindex levels: "four-force!on a point charge".
A phrase also matches its plural (+s / +es). Matching is case-insensitive.
Indexed: the first match of each rule per (sub)(sub)section; a match that
is the bolded definition (\\textbf{...}) gets a bold page number and
takes priority over plain matches in that section.
"""
import bisect, re, sys

SECT = re.compile(r'\\(section|subsection|subsubsection)\*?\s*[\[{]')
LEVEL = {'section': 1, 'subsection': 2, 'subsubsection': 3}
SKIP_ENVS = ['equation', 'equation*', 'align', 'align*', 'gather', 'gather*',
             'multline', 'multline*', 'tikzpicture', 'displaymath']
SKIP_ARGS = ['label', 'ref', 'eqref', 'pageref', 'autoref', 'cite', 'url',
             'section', 'subsection', 'subsubsection', 'paragraph', 'caption',
             'addcontentsline', 'nomenclature', 'hypersetup', 'href',
             'includegraphics', 'pdfbookmark', 'phantomsection', 'index',
             'begin', 'end', 'vspace', 'hspace', 'setcounter', 'renewcommand',
             'newcommand', 'title', 'author', 'date',
             'texorpdfstring', 'shorttableofcontents', 'footnotetext',
             'thanks', 'markboth', 'markright']


def balanced(s, i):
    """s[i] == '{'; return index just past the matching '}'."""
    depth = 0
    while i < len(s):
        c = s[i]
        if c == '\\':
            i += 2
            continue
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return len(s)


def build_mask(body):
    """True = position may receive an index match."""
    n = len(body)
    ok = bytearray(b'\x01') * n

    def kill(a, b):
        ok[a:b] = b'\x00' * (b - a)

    # comments
    for m in re.finditer(r'(?<!\\)%.*', body):
        kill(m.start(), m.end())
    # environments
    for env in SKIP_ENVS:
        e = re.escape(env)
        for m in re.finditer(r'\\begin\{' + e + r'\}.*?\\end\{' + e + r'\}', body, re.S):
            kill(m.start(), m.end())
    # \[ \]  and \( \)
    for m in re.finditer(r'\\\[.*?\\\]|\\\(.*?\\\)', body, re.S):
        kill(m.start(), m.end())
    # inline $...$ (paired sequentially, skipping escaped and commented ones)
    dollars = [m.start() for m in re.finditer(r'(?<!\\)\$', body) if ok[m.start()]]
    for a, b in zip(dollars[0::2], dollars[1::2]):
        kill(a, b + 1)
    # bold text is a definition even inside math (e.g. law names in a
    # display): re-allow its argument unless it sits in a comment
    for m in re.finditer(r'\\textbf\{', body):
        a = m.end()
        b = balanced(body, a - 1) - 1
        line_start = body.rfind('\n', 0, a) + 1
        if re.search(r'(?<!\\)%', body[line_start:a]):
            continue
        ok[a:b] = b'\x01' * (b - a)
    # arguments of commands whose text must stay untouched
    for m in re.finditer(r'\\(' + '|'.join(SKIP_ARGS) + r')\*?(?![A-Za-z])', body):
        j = m.end()
        while True:
            while j < n and body[j] in ' \t':
                j += 1
            if j < n and body[j] == '[':
                k = body.find(']', j)
                j = k + 1 if k >= 0 else n
            elif j < n and body[j] == '{':
                j = balanced(body, j)   # skip every consecutive argument
            else:
                break
        kill(m.start(), j)
    # never inside comments or TikZ pictures, whatever the rules above did
    for m in re.finditer(r'(?<!\\)%.*', body):
        kill(m.start(), m.end())
    for m in re.finditer(r'\\begin\{tikzpicture\}.*?\\end\{tikzpicture\}', body, re.S):
        kill(m.start(), m.end())
    return ok


def sort_key(text):
    t = re.sub(r"\\[`'\"^~=.]\{?([A-Za-z])\}?", r'\1', text)
    t = re.sub(r'\\[A-Za-z]+\s*', '', t)
    t = t.replace('{', '').replace('}', '').replace('$', '').replace('--', '-')
    # alphabetize sub-entries like "of force" under "force" (Chicago style)
    t = re.sub(r'^(?:(?:and|of|in|on|via|with|from|as|for|by|the|a|an)\s+)+', '', t.strip(), flags=re.I)
    return t.strip()


def entry_arg(entry):
    parts = []
    for lvl in entry.split('!'):
        lvl = lvl.strip()
        k = sort_key(lvl)
        parts.append(lvl if k == lvl else f'{k}@{lvl}')
    return '!'.join(parts)


FUNCTION_WORD = re.compile(r'(?:and|of|in|on|via|with|from|as|for|by)\b')


def see_text(entry):
    """How an entry reads in a "see" reference: levels joined by ", ",
    or by a space before "of ...", "as ..." etc. ("conservation of energy")."""
    out = ''
    for lvl in (x.strip() for x in entry.split('!')):
        out += (' ' if FUNCTION_WORD.match(lvl) else ', ') + lvl if out else lvl
    return out


def malformed(text):
    """Why an entry would break LaTeX when typeset (None if it's fine)."""
    t = re.sub(r'\\[\\$%&#_{}]', '', text)     # escaped characters are harmless
    depth = 0
    for ch in t:
        depth += (ch == '{') - (ch == '}')
        if depth < 0:
            return 'unbalanced braces'
    if depth:
        return 'unbalanced braces'
    if t.count('$') % 2:
        return 'unpaired $'
    return None


def phrase_regex(p):
    words = p.split()
    pat = r'(?:\s+|~)'.join(re.escape(w) for w in words)
    if re.search(r'[^aeiou]y$', p, re.I):      # energy -> energies
        pat = pat[:-1] + r'(?:y|ies)'
    elif re.search(r'[A-Za-z]$', p):
        pat += r'(?:s|es)?'
    return re.compile(r'(?<![A-Za-z\\-])' + pat + r'(?![A-Za-z-])', re.I)


EXCLUDES = []
PROLOGUE = []


class Stale(Exception):
    """A rule points at a label or title that no longer exists."""


def parse_terms(path):
    rules, xrefs = [], []
    for raw in open(path, encoding='utf8'):
        line = re.sub(r'(?<!\\)#.*', '', raw).strip()
        if not line:
            continue
        m = re.match(r'^exclude\s+(.+)$', line)
        if m:
            EXCLUDES.append(m.group(1).strip())
            continue
        m = re.match(r'^prologue\s+(.+)$', line)
        if m:
            PROLOGUE.append(m.group(1).strip())
            continue
        m = re.match(r'^(.+?)\s*->\s*(see also|see)\s+(.+)$', line)
        if m:
            xrefs.append((m.group(1), m.group(2), m.group(3)))
            continue
        rng = None
        m = re.search(r'\s@\s*(.+)$', line)
        if m:
            rng = m.group(1).strip()
            line = line[:m.start()].strip()
        flags = re.findall(r'\[([^\]]+)\]', line)
        line = re.sub(r'\s*\[[^\]]+\]', '', line).strip()
        scope = next((f[3:].strip() for f in flags if f.startswith('in ')), None)
        main_only = 'main' in flags
        every = 'all' in flags
        bold_range = 'def' in flags
        # " = " (with spaces) separates entry from phrases, so an entry
        # may itself contain math like $m=E_0/c^2$
        parts = re.split(r'\s=\s', line, maxsplit=1)
        entry, phr = parts[0], (parts[1] if len(parts) > 1 else '')
        entry = entry.strip()
        if phr.strip():
            phrases = [p.strip() for p in phr.split(';') if p.strip()]
        elif rng:
            phrases = []
        else:
            phrases = [entry.split('|')[0].split('!')[-1].strip()]
        stop = [p[1:].strip() for p in phrases if p.startswith('-')]
        phrases = [p for p in phrases if not p.startswith('-')]
        rules.append(dict(entry=entry, phrases=phrases, stop=stop, scope=scope,
                          range=rng, main=main_only, bold=bold_range, all=every))
    return rules, xrefs


def sections(body):
    """List of (start, level) for sectioning commands, plus end sentinel."""
    out = [(m.start(), LEVEL[m.group(1)]) for m in SECT.finditer(body)]
    return out


def span_of(target, body, secs):
    """target: a \\label key, or a "quoted" fragment of a section title."""
    if target.startswith('"'):
        frag = target.strip('"').lower()
        hits = [sec for sec in secs if frag in body[sec[0]:body.find('\n', sec[0])].lower()]
        if not hits:
            raise Stale(f'no section title contains {target}')
        start, lvl = hits[0]
        nl = body.find('\n', start)
        anchor = nl if nl != -1 else start
    else:
        i = body.find('\\label{' + target + '}')
        if i < 0:
            raise Stale(f'label not found: {target}')
        prev = [sec for sec in secs if sec[0] < i]
        if not prev:
            raise Stale(f'label not inside a section: {target}')
        start, lvl = prev[-1]
        anchor = i + len('\\label{' + target + '}')
    end = next((sec[0] for sec in secs if sec[0] > start and sec[1] <= lvl), len(body))
    return start, anchor, end


def label_pos(key, body):
    i = body.find('\\label{' + key + '}')
    if i < 0:
        raise Stale(f'label not found: {key}')
    return i, i + len('\\label{' + key + '}')


def locate(spec, body, secs):
    """Where an "@" target puts its index cues: (open, close) for a range,
    (pos, None) for a single spot.
      "Title fragment"   whole section with that title
      sec-label          whole section (label on the heading line)
      other-label        that spot only (equation, footnote, figure...)
      labelA .. labelB   range from one label to another
      ~"exact text"      that spot only (the text must occur exactly once)
    """
    if spec.startswith('~'):
        text = spec[1:].strip().strip('"')
        hits = body.count(text)
        if hits != 1:
            raise Stale(f'text {spec} found {hits} times (must be exactly once)')
        return body.index(text) + len(text), None
    if '..' in spec:
        a, b = (x.strip() for x in spec.split('..', 1))
        return label_pos(a, body)[1], label_pos(b, body)[1]
    if spec.startswith('"'):
        _, anchor, end = span_of(spec, body, secs)
        return anchor, end
    i, j = label_pos(spec, body)
    line_start = body.rfind('\n', 0, i) + 1
    if SECT.match(body, line_start) or SECT.search(body[line_start:i]):
        _, anchor, end = span_of(spec, body, secs)
        return anchor, end
    return j, None


# Which sections an entry lists. Rare terms (fewer than COMMON sections):
# every section that mentions them. Otherwise the definition (or first
# mention), plus the sections that are *about* the term:
#   - its name is in a (sub)subsection title (a range over that section)
#   - it is concentrated there: at least HEAVY mentions and HEAVY_RATIO times
#     the term's typical (median) count per section; at most EXTRA of these
# Common terms (fewer than PERVASIVE sections) also keep any section with
# DISCUSSED or more mentions.
COMMON = 8          # sections
PERVASIVE = 20      # sections
DISCUSSED = 3       # mentions within one section
HEAVY = 5           # mentions within one section
HEAVY_RATIO = 2.5   # times the median mentions per section
EXTRA = 6           # most concentrated sections kept per entry
GAP = 3000          # source chars (about a page): mentions in one section
                    # closer than this chain into a page range


def select(best, count, r):
    if not best or r.get('all') or (r.get('scope') and not r.get('main')):
        return best
    n = len(best)
    if n < COMMON and not r.get('main'):
        return best
    defs = {u: v for u, v in best.items() if v[0]}
    first = dict([min(best.items(), key=lambda kv: kv[1][1])])
    keep = dict(defs or first)
    if r.get('main'):
        return keep
    if n < PERVASIVE:
        keep.update((u, v) for u, v in best.items() if count[u] >= DISCUSSED)
    counts = sorted(count.values())
    median = counts[len(counts) // 2]
    heavy = sorted((u for u in best if u not in keep and count[u] >= HEAVY
                    and count[u] >= HEAVY_RATIO * median),
                   key=lambda u: -count[u])[:EXTRA]
    keep.update((u, best[u]) for u in heavy)
    return keep


def main(main_tex, terms, out_tex):
    src = open(main_tex, encoding='utf8').read()
    b0 = src.index('\\begin{document}') + len('\\begin{document}')
    b1 = src.rindex('\\end{document}')
    body = src[b0:b1]
    ok = build_mask(body)
    secs = sections(body)
    unit_starts = [s[0] for s in secs]
    rules, xrefs = parse_terms(terms)
    low = body.lower()
    excluded = []
    for target in EXCLUDES:          # sections never indexed (e.g. Influences)
        try:
            a, b = locate(target, body, secs)
        except Stale as e:
            print(f'WARNING (exclude skipped): {e}')
            continue
        st = max(x[0] for x in secs if x[0] <= a)
        ok[st:b] = b'\x00' * (b - st)
        excluded.append((st, b))

    def unit(pos):
        return bisect.bisect_right(unit_starts, pos)

    # section titles (masked for ordinary matching) and their extents
    # footnotes: TeX writes a footnote's index entries after the page's main
    # text, so a range must not open in one and close in the other
    notes = []
    for m in re.finditer(r'\\footnote(?:text)?(?:\[[^\]]*\])?\{', body):
        notes.append((m.end() - 1, balanced(body, m.end() - 1)))

    def note_of(pos):
        inner = [i for i, (a, b) in enumerate(notes) if a <= pos < b]
        return inner[-1] if inner else -1

    heads = {}   # unit -> (title text, anchor after heading line, end)
    for u, (st, lvl) in enumerate(secs, 1):
        nl = body.find('\n', st)
        nl = nl if nl != -1 else len(body)
        if lvl == 1 or any(a <= st < b for a, b in excluded):
            continue             # top-level titles are too broad to mean "about"
        end = next((x[0] for x in secs if x[0] > st and x[1] <= lvl), len(body))
        title = re.sub(r'\\label\{[^}]*\}', '', body[st:nl])
        heads[u] = (title, nl, end)

    # Every rule's matches, so that a match lying inside a longer match of
    # another rule ("spacetime" in "spacetime interval", "Lorentz four-force"
    # in "Lorentz four-force density") counts only for the longer term.
    def scan(r, lo, hi):
        found = []
        for p in r['phrases']:
            rx = phrase_regex(p)
            head = p.split()[0].lower()
            at = low.find(head, lo, hi)
            while at != -1:          # fast substring scan, regex only at hits
                m = rx.match(body, at, hi)
                at = low.find(head, at + 1, hi)
                if m and ok.find(0, m.start(), m.end()) == -1:
                    found.append((m.start(), m.end()))
        return found

    def scope_of(r):
        try:
            return span_of(r['scope'], body, secs)[::2] if r['scope'] else (0, len(body))
        except Stale:
            return None

    title_rx = {}                    # rule index -> compiled phrases
    matches = {}                     # rule index -> [(start, end)]
    ends_at = {}                     # start -> [end] over all rules
    title_spans = {u: [] for u in heads}
    for i, r in enumerate(rules):
        sc = scope_of(r)
        if sc is None or not r['phrases']:
            continue
        matches[i] = scan(r, *sc)
        stops = scan(dict(phrases=r['stop']), *sc) if r['stop'] else []
        for a, b in matches[i] + stops:
            ends_at.setdefault(a, []).append(b)
        title_rx[i] = [phrase_regex(p) for p in r['phrases']]
        for u, (title, anchor, _) in heads.items():
            if sc[0] <= anchor < sc[1]:
                for x in title_rx[i]:
                    title_spans[u].extend(m.span() for m in x.finditer(title))

    def inside_longer(a, b, starts):
        return any(d >= b and (c, d) != (a, b)
                   for c in range(max(0, a - 80), a + 1) for d in starts.get(c, ()))

    title_starts = {u: {} for u in heads}
    for u, sp in title_spans.items():
        for a, b in sp:
            title_starts[u].setdefault(a, []).append(b)

    see = {}      # alternative name -> the name that holds the pages
    inserts = []  # (pos, text)
    ranges = []   # (arg, open, close, bold, from_title, absorbed singles)
    singles = []  # (arg, pos, bold)
    stale = []
    stats = {}
    for ri, r in enumerate(rules):
        bad = malformed(r['entry'])
        if bad:
            stale.append(f'{r["entry"]}: {bad} in the entry')
            continue
        # several names for one thing: the first gets the pages, the
        # others become "see FIRST" (unless their parent already is a see)
        names = [e.strip() for e in r['entry'].split('|')]
        for alt in names[1:]:
            see.setdefault(alt, names[0])
        args = [entry_arg(names[0])]
        lo, hi = 0, len(body)
        try:
            if r['scope']:
                lo, _, hi = span_of(r['scope'], body, secs)
            if r['range']:
                open_at, close_at = locate(r['range'], body, secs)
                if close_at is not None and close_at < open_at:
                    raise Stale(f'range runs backwards: {r["range"]}')
        except Stale as e:
            stale.append(f'{r["entry"]}: {e}')
            continue
        if r['range']:
            for arg in args:
                if close_at is None:       # a single spot (equation, footnote...)
                    singles.append((arg, open_at, bool(r.get('bold'))))
                else:
                    ranges.append((arg, open_at, close_at, bool(r.get('bold')), False, []))
        best = {}  # unit -> (is_def, pos)
        count = {}  # unit -> number of mentions
        spots = {}  # unit -> [(start, end, is_def)]
        for ms, me in matches.get(ri, ()):
            if inside_longer(ms, me, ends_at):
                continue
            # a definition only if the phrase IS the whole bold text
            # (so "spacetime" inside \textbf{spacetime diagram} isn't)
            is_def = (body[max(0, ms - 8):ms] == '\\textbf{'
                      and body[me:me + 1] == '}')
            u = unit(ms)
            count[u] = count.get(u, 0) + 1
            spots.setdefault(u, []).append((ms, me, is_def))
            cur = best.get(u)
            if cur is None or (is_def and not cur[0]) or \
               (is_def == cur[0] and me < cur[1]):
                best[u] = (is_def, me)
        best = select(best, count, r)
        # sections whose title names the term: a range over the section
        titled = []
        if r['phrases'] and not r.get('main'):
            rxs = title_rx.get(ri, [])
            for u, (title, anchor, end) in heads.items():
                if lo <= anchor < hi and any(
                        not inside_longer(*m.span(), title_starts[u])
                        for x in rxs for m in x.finditer(title)):
                    if not any(a <= anchor < b for a, b, _ in titled):
                        titled.append((anchor, end, u))
        for anchor, end, _ in titled:
            inside = [u for u in best if anchor <= unit_starts[u - 1] < end
                      or u == unit(anchor)]
            bold = any(best[u][0] for u in inside)
            absorbed = [best.pop(u) for u in inside]
            for arg in args:
                ranges.append((arg, anchor, end, bold, True,
                               [(arg, pos, d) for d, pos in absorbed]))
        # within a kept section, mentions less than GAP apart chain into a
        # range (first to last mention); of the lone mentions, only the
        # section's chosen one (definition or first) is kept. Terms found in
        # PERVASIVE or more sections are vocabulary, not topics: no chaining.
        # Mentions in one footnote group the same way but give single pages.
        for u, (is_def, pos) in best.items():
            groups = []
            for ms, me, d in sorted(spots.get(u, [])):
                if groups and ms - groups[-1][-1][1] <= GAP and \
                        note_of(ms) == note_of(groups[-1][-1][0]):
                    groups[-1].append((ms, me, d))
                else:
                    groups.append([(ms, me, d)])
            if len(count) >= PERVASIVE or not any(len(g) > 1 for g in groups):
                singles.extend((arg, pos, is_def) for arg in args)
                continue
            if r.get('main'):            # [main]: only the chosen spot's chain
                groups = [g for g in groups if any(x[1] == pos for x in g)]
            for g in groups:
                d = any(x[2] for x in g)
                for arg in args:
                    if len(g) == 1:
                        if g[0][1] == pos:   # other lone mentions: dropped
                            singles.append((arg, pos, is_def))
                    elif note_of(g[0][0]) != -1:
                        # a footnote can break across pages, and a range
                        # inside one can come out unmatched (a bare, unlinked
                        # page number): list each mention's page instead
                        singles.extend((arg, x[1], x[2]) for x in g)
                    else:
                        ranges.append((arg, g[0][0], g[-1][1], d, True,
                                       [(arg, x[1], x[2]) for x in g]))
        stats[r['entry']] = len(best) + len(titled)

    # Ranges of one entry must not overlap (makeindex mismatches them):
    # explicit "@" ranges win; a title range that would overlap one is
    # dropped and the pages it absorbed come back as single pages.
    taken = {}
    for arg, a, b, bold, from_title, absorbed in sorted(
            ranges, key=lambda t: (t[4], t[1], -t[2])):
        spans = taken.setdefault(arg, [])
        if any(a < y and x < b for x, y, _ in spans):
            singles.extend(absorbed)
            continue
        spans.append((a, b, bold))
    for arg, pos, bold in singles:     # a definition inside a range makes it bold
        if bold:
            taken[arg] = [(x, y, rb or x <= pos <= y) for x, y, rb in taken.get(arg, [])]
    for arg, spans in taken.items():
        for a, b, bold in spans:
            inserts.append((a, f'\\index{{{arg}|({"textbf" if bold else ""}}}'))
            inserts.append((b, f'\\index{{{arg}|)}}'))
    for arg, pos, bold in singles:
        if any(x <= pos <= y for x, y, _ in taken.get(arg, [])):
            continue                     # already inside a range of the entry
        inserts.append((pos, f'\\index{{{arg}{"|textbf" if bold else ""}}}'))

    paged = {e.strip() for r in rules for e in r['entry'].split('|')[:1]}
    for alt, target in see.items():
        parent = alt.rsplit('!', 1)[0] if '!' in alt else None
        if parent in see:
            continue             # "energy!potential!sign" under a see entry
        if alt in paged:
            print(f'NOTE: "{alt}" has its own pages and also points to "{target}"')
        xrefs.append((alt, 'see', see_text(target)))

    # "four-jerk", "three-current density": also list under the kernel
    # ("jerk, four-, see four-jerk") unless that name is already used
    named = {a.strip() for a, _, _ in xrefs} | set(see) | paged
    for name in sorted(paged):
        m = re.match(r'^(four|three)-([^!]+)$', name)
        if m and f'{m.group(2)}!{m.group(1)}-' not in named:
            xrefs.append((f'{m.group(2)}!{m.group(1)}-', 'see', name))

    for a, kind, b in list(xrefs):
        bad = malformed(a) or malformed(b)
        if bad:
            stale.append(f'{a} -> {b}: {bad}')
            xrefs.remove((a, kind, b))
    for a, kind, b in xrefs:
        inserts.append((len(body), f'\\index{{{entry_arg(a)}|{kind.replace(" ", "")}{{{b}}}}}'))

    inserts.sort(key=lambda t: t[0])
    out, last = [], 0
    for pos, text in inserts:
        out.append(body[last:pos])
        out.append(text)
        last = pos
    out.append(body[last:])
    new_body = ''.join(out)

    pre = src[:b0]
    # Same-line insertions keep every line number identical to the
    # manuscript, so SyncTeX can be pointed back at the original file.
    pre = re.sub(r'(\\documentclass[^\n]*)\n',
                 r'\1\\usepackage{imakeidx}\\makeindex[intoc,columns=2,noautomatic]\n', pre, count=1)
    prologue = f'\\indexprologue{{{" ".join(PROLOGUE)}}}' if PROLOGUE else ''
    new = pre + new_body + '\\clearpage' + prologue + '\\printindex ' + src[b1:]
    assert new.count('\n') == src.count('\n')
    open(out_tex, 'w', encoding='utf8').write(new)

    dead = [e for e, c in stats.items() if c == 0 and not any(
        r['entry'] == e and r['range'] for r in rules)]
    print(f'{len(rules)} rules, {len(xrefs)} cross-refs, {len(inserts)} \\index commands')
    if dead:
        print('no matches for:', '; '.join(dead))
    for w in stale:
        print('WARNING (rule skipped, fix index-terms.txt):', w)


if __name__ == '__main__':
    main(*sys.argv[1:4])
