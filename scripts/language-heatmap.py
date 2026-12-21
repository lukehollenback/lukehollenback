"""Draw the profile's language heatmap from the git history of every repository (spec §2).

Usage: python3 scripts/language-heatmap.py <clones-dir> <out-dir>

<clones-dir> holds one bare, blob-less clone per repository. For each quarter and language, the
script counts the commits by Luke or his agents that touched at least one file in that language.
Languages come from GitHub Linguist's data, vendored in scripts/linguist/linguist.json (§2.1).
Most files are told apart by name alone. For the few whose extension several languages share,
the script fetches the newest version of each such file into the clone and runs Linguist's
heuristics on it (§2.2). The last ten years get a column per quarter, everything older shares
one wide column, and the totals on the right cover all of history. It writes
languages-light.svg and languages-dark.svg into <out-dir>. Only totals are written: no
repository, file, or commit is named in the output.
"""
import collections
import datetime
import json
import math
import os
import re
import subprocess
import sys
from xml.sax.saxutils import escape

LINGUIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'linguist', 'linguist.json')
DATA_ROW = 'Config & Data'    # Every Linguist language of type data shares this row (§2.2).
DATA_COLOR = '#db61a2'
NEUTRAL = '#8b949e'   # For a language Linguist gives no color, and for the legend.
SKIP = re.compile(r'(^|/)(node_modules|dist|build|vendor|\.godot|\.import|addons|Pods|DerivedData|coverage)/'
                  r'|\.min\.(js|css)$'
                  r'|(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|Package\.resolved|go\.sum|poetry\.lock|uv\.lock)$')
AUTHOR = re.compile(r'^(Luke Hollenback|Claude|claude\[bot\])$')
HEURISTIC_BYTES = 50 * 1024   # Linguist's heuristics read only this much of a file.
NO_OID = '0' * 40

THEMES = {
    'light': {'text': '#59636e', 'strong': '#1f2328', 'empty': '#eff2f5'},
    'dark': {'text': '#9198a1', 'strong': '#f0f6fc', 'empty': '#151b23'},
}
# How far each activity level moves a square from the empty color toward the language's color.
STRENGTH = [0, 0.3, 0.55, 0.8, 1.0]
WINDOW = 40   # Quarters shown one by one: the last ten years. Older ones share a single wide column.


class Linguist:
    """Linguist's way of naming a file's language, as far as names and heuristics go (§2.2)."""

    def __init__(self, data):
        self.languages = data['languages']
        self.popular = set(data['popular'])
        self.by_filename = collections.defaultdict(list)
        self.by_extension = collections.defaultdict(list)
        for name, lang in self.languages.items():
            for f in lang.get('filenames', []):
                self.by_filename[f].append(name)
            for e in lang.get('extensions', []):
                self.by_extension[e.lower()].append(name)
        self.heuristics = [
            (tuple(block['extensions']),
             [(rule['languages'],
               [(re.compile(c['pattern'], re.M) if c['pattern'] else None,
                 re.compile(c['negative'], re.M) if c['negative'] else None) for c in rule['all']])
              for rule in block['rules']])
            for block in data['heuristics']]

    @classmethod
    def load(cls, path=LINGUIST):
        """Fail fast without the vendored data (AC-L1): a heatmap with no languages is wrong, not empty."""
        try:
            with open(path, encoding='utf-8') as f:
                return cls(json.load(f))
        except (OSError, ValueError, KeyError) as e:
            sys.exit(f'Cannot read Linguist data from {path}: {e}. Run scripts/update-linguist.py <tag>.')

    def candidates(self, path):
        """Languages a path could be, by its exact file name, else by its longest known extension."""
        name = os.path.basename(path)
        if name in self.by_filename:
            return self.by_filename[name]
        lower = name.lower()
        for i, c in enumerate(lower):
            if c == '.' and i > 0 and lower[i:] in self.by_extension:
                return self.by_extension[lower[i:]]
        return []

    def needs_content(self, path, candidates):
        return len(candidates) > 1 and self._block(path) is not None

    def _block(self, path):
        lower = os.path.basename(path).lower()
        for extensions, rules in self.heuristics:
            if any(lower.endswith(e) for e in extensions):
                return rules
        return None

    def decide(self, path, candidates, content=None):
        """One language for a path, or None when nothing settles it (§2.2 steps 3 to 5)."""
        if len(candidates) <= 1:
            return candidates[0] if candidates else None
        rules = self._block(path) if content is not None else None
        if rules is not None:
            text = content[:HEURISTIC_BYTES].decode('utf-8', errors='replace')
            for languages, checks in rules:
                if all((p is None or p.search(text)) and (n is None or not n.search(text)) for p, n in checks):
                    narrowed = [lang for lang in languages if lang in candidates]
                    if narrowed:
                        candidates = narrowed
                    break
        if len(candidates) == 1:
            return candidates[0]
        popular = [c for c in candidates if c in self.popular]
        return popular[0] if len(popular) == 1 else None

    def row(self, language):
        """The heatmap row a language counts in: its group, or the shared data row."""
        lang = self.languages[language]
        if lang.get('type') == 'data':
            return DATA_ROW
        return lang.get('group', language)

    def color(self, row):
        if row == DATA_ROW:
            return DATA_COLOR
        return self.languages.get(row, {}).get('color', NEUTRAL)


def git(repo, *args, stdin=None):
    r = subprocess.run(['git', '-C', repo, *args], input=stdin, capture_output=True)
    if r.returncode:
        sys.exit(f'git {args[0]} failed in {repo}: {r.stderr.decode(errors="replace").strip()}')
    return r.stdout


def history(repo):
    """Each commit as (sha, author, 'YYYY-MM', paths), newest first, and each path's newest blob."""
    out = git(repo, 'log', '--all', '--no-merges', '--no-renames', '--raw', '--no-abbrev',
              '--format=@@%H|%an|%ad', '--date=format:%Y-%m').decode('utf-8', errors='replace')
    commits, newest = [], {}
    for block in out.split('@@')[1:]:
        head, *lines = block.strip().split('\n')
        sha, author, month = head.split('|')
        paths = []
        for line in lines:
            if not line.startswith(':'):
                continue
            meta, path = line.split('\t', 1)
            old_mode, new_mode, old, new, status = meta[1:].split()
            paths.append(path)
            # The newest version decides (AC-L12): a deleted file is read at its last content.
            oid, mode = (old, old_mode) if new == NO_OID else (new, new_mode)
            if path not in newest and mode.startswith('100'):
                newest[path] = oid
        commits.append((sha, author, month, paths))
    return commits, newest


def contents(repo, oids):
    """Fetch these blobs into the blob-less clone in one batch, then read them."""
    if not oids:
        return {}
    # Fetching blobs by id is what git's own lazy fetch does; noop negotiation is what makes it work.
    git(repo, '-c', 'fetch.negotiationAlgorithm=noop', 'fetch', '--quiet', '--no-tags', '--no-write-fetch-head', '--recurse-submodules=no',
        '--filter=blob:none', '--stdin', 'origin', stdin='\n'.join(oids).encode() + b'\n')
    out = git(repo, 'cat-file', '--batch', stdin='\n'.join(oids).encode() + b'\n')
    result, i = {}, 0
    for oid in oids:
        nl = out.index(b'\n', i)
        header = out[i:nl].split()
        if header[1] == b'missing':
            sys.exit(f'Blob {oid} is missing from {repo} after fetching it.')
        size = int(header[2])
        result[oid] = out[nl + 1:nl + 1 + size]
        i = nl + 1 + size + 1
    return result


def collect(root, linguist):
    counts = collections.defaultdict(collections.Counter)
    unresolved = collections.Counter()
    repos = sorted(d for d in os.listdir(root) if not d.startswith('.'))
    seen = set()
    for repo in repos:
        path_ = os.path.join(root, repo)
        commits, newest = history(path_)
        paths = {p for _, _, _, ps in commits for p in ps if not SKIP.search(p)}
        cands = {p: linguist.candidates(p) for p in paths}
        wanted = {p: newest[p] for p in paths if linguist.needs_content(p, cands[p]) and p in newest}
        blobs = contents(path_, sorted(set(wanted.values())))
        language = {}
        for p in paths:
            lang = linguist.decide(p, cands[p], blobs.get(wanted.get(p)))
            if lang is None and len(cands[p]) > 1:
                unresolved[os.path.splitext(p)[1].lower() or os.path.basename(p)] += 1   # AC-L11
            language[p] = linguist.row(lang) if lang else None
        for sha, author, month, ps in commits:
            # A commit on several refs, or in a fork and its source, counts once (§2.3).
            if sha in seen or not AUTHOR.match(author):
                continue
            seen.add(sha)
            year, mon = month.split('-')
            quarter = (int(year), (int(mon) - 1) // 3)
            for row in {language.get(p) for p in ps} - {None}:
                counts[row][quarter] += 1
    return counts, len(repos), unresolved


def rows_from(counts):
    """Every language gets a row, most commits first."""
    return sorted(counts.items(), key=lambda kv: -sum(kv[1].values()))


def rgb(hex_color):
    h = hex_color.lstrip('#')
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def mix(a, b, f):
    return '#' + ''.join(f'{round(x + (y - x) * f):02x}' for x, y in zip(rgb(a), rgb(b)))


def luminance(hex_color):
    lin = [(v / 255) / 12.92 if v / 255 <= 0.04045 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in rgb(hex_color)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def visible(color, theme):
    """Lighten very dark language colors on the dark theme, where they would vanish."""
    if theme == 'dark' and luminance(color) < 0.12:
        return mix(color, '#ffffff', 0.35)
    return color


def shade(color, lv, theme):
    """The color of a square: the language's own color, fainter at lower activity."""
    return mix(THEMES[theme]['empty'], visible(color, theme), STRENGTH[lv])


def level(n, top):
    if n == 0:
        return 0
    return max(1, min(4, math.ceil(4 * math.log1p(n) / math.log1p(top))))


def render(rows, theme, today, colors):
    t = THEMES[theme]
    now = (today.year, (today.month - 1) // 3)
    # The last WINDOW quarters, oldest first, ending with the current one.
    quarters = [divmod(now[0] * 4 + now[1] - i, 4) for i in range(WINDOW - 1, -1, -1)]
    earlier = {lang: sum(n for q, n in c.items() if q < quarters[0]) for lang, c in rows}
    has_earlier = any(earlier.values())
    top = max(n for _, c in rows for q, n in c.items() if q >= quarters[0])
    # The wide column shows an average quarter of the older years, so it shades like the others.
    first = min(q for _, c in rows for q in c)
    older_quarters = max(1, (quarters[0][0] - first[0]) * 4 + quarters[0][1] - first[1])
    cell, gap = 12, 3
    step = cell + gap
    # Labels start at x=22. The grid starts after the longest name, so long Linguist names such as
    # Game Maker Language never run into it (AC-D4). 6.4 px per character fits 11 px system sans.
    label_end = 22 + math.ceil(max(len(lang) for lang, _ in rows) * 6.4)
    left, top_pad, right = max(96, label_end + 8), 26, 52
    wide = 2 * cell + gap                         # The column for everything before the window.
    grid_left = left + (wide + gap + 3 if has_earlier else 0)
    width = grid_left + len(quarters) * step - gap + right
    grid_h = len(rows) * step - gap
    height = top_pad + grid_h + 30
    font = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}" class="hm-{theme}" role="img" '
           f'aria-label="Heatmap of commits per language per quarter since {quarters[0][0]}'
           f'{", with earlier years combined in the first column" if has_earlier else ""}">',
           '<style>',
           f'.hm-{theme} text{{font-family:{font};font-size:11px;fill:{t["text"]}}}',
           f'.hm-{theme} .name{{fill:{t["strong"]}}}',
           '.c{opacity:0;animation:pop .35s ease-out forwards}',
           '@keyframes pop{from{opacity:0;transform:scale(.3)}to{opacity:1;transform:scale(1)}}',
           '@media (prefers-reduced-motion:reduce){.c{animation:none;opacity:1}}',
           '</style>']

    def square(x, y, w, fill, delay):
        return (f'<rect class="c" x="{x}" y="{y}" width="{w}" height="{cell}" rx="2.5" fill="{fill}" '
                f'style="animation-delay:{delay:.3f}s;transform-origin:{x + w / 2}px {y + cell / 2}px"/>')

    if has_earlier:
        out.append(f'<text x="{left + wide / 2}" y="{top_pad - 9}" text-anchor="middle">…</text>')
    for i, (y, q) in enumerate(quarters):
        if q == 0:
            out.append(f'<text x="{grid_left + i * step}" y="{top_pad - 9}">{y}</text>')

    for r, (lang, c) in enumerate(rows):
        y = top_pad + r * step
        color = colors[lang]
        out.append(f'<circle cx="12" cy="{y + cell / 2}" r="4.5" fill="{visible(color, theme)}"/>')
        out.append(f'<text class="name" x="22" y="{y + 10}">{escape(lang)}</text>')   # AC-D3
        if has_earlier:
            out.append(square(left, y, wide, shade(color, level(earlier[lang] / older_quarters, top), theme), r * 0.01))
        for i, quarter in enumerate(quarters):
            fill = shade(color, level(c.get(quarter, 0), top), theme)
            out.append(square(grid_left + i * step, y, cell, fill, (i + 2) * 0.025 + r * 0.01))
        out.append(f'<text x="{grid_left + len(quarters) * step + 6}" y="{y + 10}">{sum(c.values()):,}</text>')

    base = top_pad + grid_h + 22
    out.append(f'<text x="{left}" y="{base}">Popular languages in my repos by commit.</text>')
    lx = width - right - 5 * step - 30
    out.append(f'<text x="{lx - 30}" y="{base}">Less</text>')
    for i in range(5):
        out.append(f'<rect x="{lx + i * step}" y="{base - 10}" width="{cell}" height="{cell}" rx="2.5" '
                   f'fill="{shade(NEUTRAL, i, theme)}"/>')
    out.append(f'<text x="{lx + 5 * step + 4}" y="{base}">More</text>')
    out.append('</svg>')
    return '\n'.join(out) + '\n'


def main():
    clones, out_dir = sys.argv[1], sys.argv[2]
    linguist = Linguist.load()
    counts, repo_count, unresolved = collect(clones, linguist)
    if not counts:
        sys.exit('No commits found: refusing to draw an empty heatmap.')
    rows = rows_from(counts)
    today = datetime.date.fromisoformat(os.environ.get('HEATMAP_DATE', datetime.date.today().isoformat()))
    os.makedirs(out_dir, exist_ok=True)
    for theme in THEMES:
        with open(os.path.join(out_dir, f'languages-{theme}.svg'), 'w') as f:
            f.write(render(rows, theme, today, {lang: linguist.color(lang) for lang, _ in rows}))
    print(f'{repo_count} repositories, {len(rows)} rows: ' + ', '.join(f'{k} {sum(c.values())}' for k, c in rows))
    # Paths no rule could settle are named by extension, never silently guessed (AC-L11).
    print('Unresolved: ' + (', '.join(f'{e} {n}' for e, n in unresolved.most_common()) or 'none'))


if __name__ == '__main__':
    main()
