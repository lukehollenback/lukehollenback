"""Draw the profile's language heatmap from the git history of every repository.

Usage: python3 scripts/language-heatmap.py <clones-dir> <out-dir>

<clones-dir> holds one clone per repository (bare, blob-less clones are enough, since only
file names are read). For each quarter and language, the script counts the commits by Luke
or his agents that touched at least one file in that language, then writes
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
    'GDShader': '#478CBF', 'Markdown': '#083fa1', 'Config': '#db61a2', 'Other': '#8b949e',
}
SKIP = re.compile(r'(^|/)(node_modules|dist|build|vendor|\.godot|\.import|addons|Pods|DerivedData|coverage)/'
                  r'|\.min\.(js|css)$'
                  r'|(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|Package\.resolved|go\.sum|poetry\.lock|uv\.lock)$')
AUTHOR = re.compile(r'^(Luke Hollenback|Claude|claude\[bot\])$')
MIN_TOTAL = 10   # Languages with fewer commits than this are grouped as Other.
MAX_ROWS = 14

THEMES = {
    'light': {'text': '#59636e', 'strong': '#1f2328', 'empty': '#eff2f5'},
    'dark': {'text': '#9198a1', 'strong': '#f0f6fc', 'empty': '#151b23'},
}
# How far each activity level moves a square from the empty color toward the language's color.
STRENGTH = [0, 0.3, 0.55, 0.8, 1.0]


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
    ranked = sorted(counts, key=lambda k: -sum(counts[k].values()))
    keep = [k for k in ranked if sum(counts[k].values()) >= MIN_TOTAL][:MAX_ROWS]
    rows = [(k, counts[k]) for k in keep]
    other = collections.Counter()
    for k in ranked:
        if k not in keep:
            other.update(counts[k])
    if other:
        rows.append(('Other', other))
    return rows


def rgb(hex_color):
    h = hex_color.lstrip('#')
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def mix(a, b, f):
    return '#' + ''.join(f'{round(x + (y - x) * f):02x}' for x, y in zip(rgb(a), rgb(b)))


def luminance(hex_color):
    lin = [(v / 255) / 12.92 if v / 255 <= 0.04045 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in rgb(hex_color)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def shade(lang, lv, theme):
    """The color of a square: the language's own color, fainter at lower activity."""
    t = THEMES[theme]
    color = DOT.get(lang, DOT['Other'])
    if theme == 'dark' and luminance(color) < 0.12:
        color = mix(color, '#ffffff', 0.35)   # Very dark language colors would vanish on a dark page.
    return mix(t['empty'], color, STRENGTH[lv])


def level(n, top):
    if n == 0:
        return 0
    return max(1, min(4, math.ceil(4 * math.log1p(n) / math.log1p(top))))


def render(rows, theme, today):
    t = THEMES[theme]
    first = min(q for _, c in rows for q in c)
    start_year = first[0]
    quarters = [(y, q) for y in range(start_year, today.year + 1) for q in range(4)
                if (y, q) <= (today.year, (today.month - 1) // 3)]
    top = max(n for _, c in rows for n in c.values())
    cell, gap = 12, 3
    step = cell + gap
    left, top_pad, right = 96, 26, 52
    width = left + len(quarters) * step - gap + right
    grid_h = len(rows) * step - gap
    height = top_pad + grid_h + 30
    font = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}" class="hm-{theme}" role="img" '
           f'aria-label="Heatmap of commits per language per quarter since {start_year}">',
           '<style>',
           f'.hm-{theme} text{{font-family:{font};font-size:11px;fill:{t["text"]}}}',
           f'.hm-{theme} .name{{fill:{t["strong"]}}}',
           '.c{opacity:0;animation:pop .35s ease-out forwards}',
           '@keyframes pop{from{opacity:0;transform:scale(.3)}to{opacity:1;transform:scale(1)}}',
           '@media (prefers-reduced-motion:reduce){.c{animation:none;opacity:1}}',
           '</style>']

    for i, (y, q) in enumerate(quarters):
        if q == 0:
            out.append(f'<text x="{left + i * step}" y="{top_pad - 9}">{y}</text>')

    for r, (lang, c) in enumerate(rows):
        y = top_pad + r * step
        out.append(f'<circle cx="{left - 84}" cy="{y + cell / 2}" r="4.5" fill="{DOT.get(lang, DOT["Other"])}"/>')
        out.append(f'<text class="name" x="{left - 74}" y="{y + 10}">{lang}</text>')
        for i, quarter in enumerate(quarters):
            x = left + i * step
            lv = level(c.get(quarter, 0), top)
            delay = i * 0.025 + r * 0.01
            out.append(f'<rect class="c" x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2.5" '
                       f'fill="{shade(lang, lv, theme)}" style="animation-delay:{delay:.3f}s;'
                       f'transform-origin:{x + cell / 2}px {y + cell / 2}px"/>')
        out.append(f'<text x="{left + len(quarters) * step + 6}" y="{y + 10}">{sum(c.values()):,}</text>')

    base = top_pad + grid_h + 22
    out.append(f'<text x="{left}" y="{base}">Popular languages in my repos by commit.</text>')
    lx = width - right - 5 * step - 30
    out.append(f'<text x="{lx - 30}" y="{base}">Less</text>')
    for i in range(5):
        out.append(f'<rect x="{lx + i * step}" y="{base - 10}" width="{cell}" height="{cell}" rx="2.5" '
                   f'fill="{shade("Other", i, theme)}"/>')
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
