"""Draw the profile's language heatmap from the git history of every repository.

Usage: python3 scripts/language-heatmap.py <clones-dir> <out-dir>

<clones-dir> holds one clone per repository (bare, blob-less clones are enough, since only
file names are read). For each quarter and language, the script counts the commits by Luke
or his agents that touched at least one file in that language. The last ten years get a
column per quarter, everything older shares one wide column, and the totals on the right
cover all of history. It writes
languages-light.svg and languages-dark.svg into <out-dir>. Only totals are written: no
repository, file, or commit is named in the output.
"""
import collections
import datetime
import math
import os
import re
import subprocess
import sys

EXT = {
    '.ts': 'TypeScript', '.tsx': 'TypeScript', '.mts': 'TypeScript', '.astro': 'Astro',
    '.js': 'JavaScript', '.jsx': 'JavaScript', '.mjs': 'JavaScript', '.cjs': 'JavaScript',
    '.py': 'Python', '.go': 'Go', '.swift': 'Swift', '.gd': 'GDScript', '.gml': 'GML',
    '.lua': 'Lua', '.c': 'C', '.h': 'C', '.sh': 'Shell', '.bash': 'Shell', '.zsh': 'Shell',
    '.html': 'HTML', '.css': 'CSS', '.scss': 'CSS', '.sql': 'SQL', '.rs': 'Rust',
    '.java': 'Java', '.kt': 'Kotlin', '.cs': 'C#', '.rb': 'Ruby', '.php': 'PHP',
    '.vue': 'Vue', '.svelte': 'Svelte', '.dart': 'Dart', '.gdshader': 'GDShader',
    # Prose counts too: specs, READMEs, prompts, and skills are how agents get programmed.
    '.md': 'Markdown', '.mdx': 'Markdown', '.rst': 'Markdown', '.adoc': 'Markdown',
    '.json': 'Config', '.jsonc': 'Config', '.yaml': 'Config', '.yml': 'Config', '.toml': 'Config',
    '.ini': 'Config', '.cfg': 'Config', '.conf': 'Config', '.xml': 'Config', '.plist': 'Config',
    '.properties': 'Config',
}
# Files known by their whole name rather than their extension.
NAMES = {'dockerfile': 'Config', 'makefile': 'Config', '.gitignore': 'Config', '.dockerignore': 'Config',
         '.editorconfig': 'Config', '.gitattributes': 'Config',
         '.env': 'Config', '.env.example': 'Config'}
# Colors from GitHub Linguist, so each language looks the way it does elsewhere on GitHub.
DOT = {
    'TypeScript': '#3178c6', 'HTML': '#e34c26', 'CSS': '#663399', 'Swift': '#F05138',
    'Go': '#00ADD8', 'JavaScript': '#f1e05a', 'Python': '#3572A5', 'GDScript': '#355570',
    'Shell': '#89e051', 'C': '#555555', 'GML': '#71b417', 'Astro': '#ff5a03', 'Lua': '#000080',
    'C#': '#178600', 'SQL': '#e38c00', 'Rust': '#dea584', 'Java': '#b07219', 'Kotlin': '#A97BFF',
    'Ruby': '#701516', 'PHP': '#4F5D95', 'Vue': '#41b883', 'Svelte': '#ff3e00', 'Dart': '#00B4AB',
    'GDShader': '#478CBF', 'Markdown': '#083fa1', 'Config': '#db61a2',
}
NEUTRAL = '#8b949e'   # For a language with no color above, and for the legend.
SKIP = re.compile(r'(^|/)(node_modules|dist|build|vendor|\.godot|\.import|addons|Pods|DerivedData|coverage)/'
                  r'|\.min\.(js|css)$'
                  r'|(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|Package\.resolved|go\.sum|poetry\.lock|uv\.lock)$')
AUTHOR = re.compile(r'^(Luke Hollenback|Claude|claude\[bot\])$')

THEMES = {
    'light': {'text': '#59636e', 'strong': '#1f2328', 'empty': '#eff2f5'},
    'dark': {'text': '#9198a1', 'strong': '#f0f6fc', 'empty': '#151b23'},
}
# How far each activity level moves a square from the empty color toward the language's color.
STRENGTH = [0, 0.3, 0.55, 0.8, 1.0]
WINDOW = 40   # Quarters shown one by one: the last ten years. Older ones share a single wide column.


def language_of(path):
    name = os.path.basename(path).lower()
    return NAMES.get(name) or EXT.get(os.path.splitext(name)[1])


def collect(root):
    counts = collections.defaultdict(collections.Counter)
    repos = sorted(d for d in os.listdir(root) if not d.startswith('.'))
    for repo in repos:
        out = subprocess.run(
            ['git', '-C', os.path.join(root, repo), 'log', '--all', '--no-merges', '--no-renames',
             '--format=@@%H|%an|%ad', '--date=format:%Y-%m', '--name-only'],
            capture_output=True, text=True, check=True).stdout
        seen = set()
        for block in out.split('@@')[1:]:
            head, *files = block.strip().split('\n')
            sha, author, month = head.split('|')
            if sha in seen or not AUTHOR.match(author):
                continue
            seen.add(sha)
            year, mon = month.split('-')
            quarter = (int(year), (int(mon) - 1) // 3)
            for lang in {language_of(f) for f in files if f and not SKIP.search(f)} - {None}:
                counts[lang][quarter] += 1
    return counts, len(repos)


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


def render(rows, theme, today):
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
    left, top_pad, right = 96, 26, 52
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
        color = DOT.get(lang, NEUTRAL)
        out.append(f'<circle cx="{left - 84}" cy="{y + cell / 2}" r="4.5" fill="{visible(color, theme)}"/>')
        out.append(f'<text class="name" x="{left - 74}" y="{y + 10}">{lang}</text>')
        if has_earlier:
            out.append(square(left, y, wide, shade(color, level(earlier[lang] / older_quarters, top), theme), r * 0.01))
        for i, quarter in enumerate(quarters):
            fill = shade(color, level(c.get(quarter, 0), top), theme)
            out.append(square(grid_left + i * step, y, cell, fill, (i + 2) * 0.025 + r * 0.01))
        out.append(f'<text x="{grid_left + len(quarters) * step + 6}" y="{y + 10}">{sum(c.values()):,}</text>')

    base = top_pad + grid_h + 22
    out.append(f'<text x="{left}" y="{base}">Languages in my repos by commit over the past decade.</text>')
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
    counts, repo_count = collect(clones)
    if not counts:
        sys.exit('No commits found: refusing to draw an empty heatmap.')
    rows = rows_from(counts)
    today = datetime.date.fromisoformat(os.environ.get('HEATMAP_DATE', datetime.date.today().isoformat()))
    os.makedirs(out_dir, exist_ok=True)
    for theme in THEMES:
        with open(os.path.join(out_dir, f'languages-{theme}.svg'), 'w') as f:
            f.write(render(rows, theme, today))
    print(f'{repo_count} repositories, {len(rows)} rows: ' + ', '.join(f'{k} {sum(c.values())}' for k, c in rows))


if __name__ == '__main__':
    main()
