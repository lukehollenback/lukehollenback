#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6"]
# ///
"""Vendor GitHub Linguist's language data for the language heatmap (spec §2.1).

Usage: scripts/update-linguist.py <linguist-tag>     e.g. v9.8.2

Downloads languages.yml, popular.yml, and heuristics.yml from that Linguist release, keeps the
fields the heatmap reads, translates the heuristics' Ruby regular expressions to Python ones, and
writes scripts/linguist/linguist.json. It refuses to write anything if a pattern can't be
translated or compiled (AC-L3), so the heatmap never runs with a rule that silently does nothing.
"""
import json
import pathlib
import re
import sys
import urllib.request
import warnings

RAW = 'https://raw.githubusercontent.com/github-linguist/linguist/{tag}/lib/linguist/{name}'
OUT = pathlib.Path(__file__).resolve().parent / 'linguist' / 'linguist.json'

# Ruby constructs with a known Python spelling. Anything else Ruby-only fails the translation.
LITERAL = [
    (r'[\s&&[^\r\n]]', r'[^\S\r\n]'),   # Ruby class intersection: whitespace except line breaks.
    (r'\z', r'\Z'),                     # End of string.
    (r'\h', r'[0-9a-fA-F]'),            # Hex digit.
]
UNSUPPORTED = re.compile(r'&&|\\[GKRX]|\\p\{|\(\?~')


class TranslationError(ValueError):
    pass


def translate(pattern):
    """Return the Python spelling of one Ruby (Onigmo) pattern, compiled with re.MULTILINE.

    In Ruby, ^ and $ always match at line breaks and the m flag means what Python calls s.
    A flag group in the middle of a Ruby pattern covers the rest of its enclosing group, which
    Python only accepts as a scoped group, so a top-level one becomes (?flags:rest).
    """
    p = pattern
    for ruby, python in LITERAL:
        p = p.replace(ruby, python)
    if UNSUPPORTED.search(p):
        raise TranslationError(f'unsupported Ruby construct in {pattern!r}')
    p = p.replace('(?-m)', '')
    p = re.sub(r'\(\?([a-z]*)m([a-z]*)([:)])', lambda m: f'(?{m[1]}s{m[2]}{m[3]}', p)
    p = scope_inline_flags(p, pattern)
    check(p, pattern)
    return p


def scope_inline_flags(p, original):
    """Turn a top-level flag group, like a(?i)b, into a scoped one, a(?i:b).

    Scoping it even at the start keeps the pattern valid once union() wraps it in (?:...).
    """
    depth, i, in_class = 0, 0, False
    while i < len(p):
        c = p[i]
        if c == '\\':
            i += 2
            continue
        if in_class:
            in_class = c != ']'
        elif c == '[':
            in_class = True
            if p[i + 1:i + 2] == ']':
                i += 1
        elif c == '(':
            m = re.match(r'\(\?([a-z]+)\)', p[i:])
            if m:
                if depth:
                    raise TranslationError(f'nested inline flag group in {original!r}')
                rest = scope_inline_flags(p[i + len(m[0]):], original)
                return p[:i] + f'(?{m[1]}:' + rest + ')'
            depth += 1
        elif c == ')':
            depth -= 1
        i += 1
    return p


def union(patterns):
    """Ruby's Regexp.union of several patterns, as Linguist builds it from a list."""
    if isinstance(patterns, str):
        return translate(patterns)
    joined = '|'.join(f'(?:{translate(p)})' for p in patterns)
    check(joined, patterns)
    return joined


def check(p, original):
    """Compile p as the heatmap will, treating Python's warnings about Ruby-only syntax as errors."""
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        try:
            re.compile(p, re.MULTILINE)
        except (re.error, FutureWarning) as e:
            raise TranslationError(f'{original!r} does not compile in Python: {e}') from e


def fetch(tag, name):
    import yaml   # Only the download needs it, so translate() stays testable with the standard library.
    with urllib.request.urlopen(RAW.format(tag=tag, name=name), timeout=60) as r:
        return yaml.safe_load(r.read())


def condition(rule, named):
    """One check of a rule: a pattern that must match and one that must not."""
    if 'named_pattern' in rule:
        return {'pattern': union(named[rule['named_pattern']]), 'negative': None}
    return {
        'pattern': union(rule['pattern']) if 'pattern' in rule else None,
        'negative': union(rule['negative_pattern']) if 'negative_pattern' in rule else None,
    }


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    tag = sys.argv[1]
    languages = fetch(tag, 'languages.yml')
    popular = fetch(tag, 'popular.yml')
    heuristics = fetch(tag, 'heuristics.yml')
    named = heuristics['named_patterns']

    errors = []
    rules_out = []
    for block in heuristics['disambiguations']:
        rules = []
        for rule in block['rules']:
            try:
                checks = [condition(r, named) for r in rule.get('and', [rule])]
            except TranslationError as e:
                errors.append(str(e))
                continue
            langs = rule['language']
            rules.append({'languages': [langs] if isinstance(langs, str) else langs,
                          'all': [c for c in checks if c['pattern'] or c['negative']]})
        rules_out.append({'extensions': [e.lower() for e in block['extensions']], 'rules': rules})
    if errors:
        sys.exit('Refusing to write linguist.json:\n' + '\n'.join(errors))

    data = {
        'source': f'https://github.com/github-linguist/linguist/tree/{tag}/lib/linguist',
        'version': tag,
        'languages': {
            name: {k: lang[k] for k in ('type', 'color', 'group', 'extensions', 'filenames') if k in lang}
            for name, lang in sorted(languages.items())
        },
        'popular': popular,
        'heuristics': rules_out,
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False, sort_keys=True) + '\n')
    print(f'Wrote {OUT} from Linguist {tag}: {len(languages)} languages, '
          f'{len(rules_out)} heuristic blocks.')


if __name__ == '__main__':
    main()
