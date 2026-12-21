"""Tests for scripts/language-heatmap.py and scripts/update-linguist.py (spec §2, docs/specs/profile.md).

They build real git repositories in a temporary folder, clone them bare and blob-less the way the
weekly routine does, and run the real script on them. Dates and the heatmap's "today" are fixed.
"""
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest
import warnings
import xml.dom.minidom

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / 'scripts' / 'language-heatmap.py'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


heatmap = load('language_heatmap', SCRIPT)
update = load('update_linguist', ROOT / 'scripts' / 'update-linguist.py')

GIT_ENV = {
    'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_SYSTEM': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1',
    'GIT_COMMITTER_NAME': 'Test', 'GIT_COMMITTER_EMAIL': 'test@example.com',
    'HOME': tempfile.gettempdir(), 'PATH': os.environ['PATH'],
}


class Repo:
    """A source repository that serves blob-less clones and blobs by id, like GitHub does."""

    def __init__(self, folder):
        self.path = folder
        os.makedirs(folder)
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'uploadpack.allowFilter', 'true')
        self.git('config', 'uploadpack.allowAnySHA1InWant', 'true')
        self.day = 0

    def git(self, *args, env=None):
        return subprocess.run(['git', '-C', self.path, *args], check=True, capture_output=True,
                              env={**GIT_ENV, **(env or {})}).stdout.decode()

    def commit(self, author, files=(), delete=(), date='2026-11-15'):
        for name, content in files:
            full = os.path.join(self.path, name)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, 'w') as f:
                f.write(content)
            self.git('add', name)
        for name in delete:
            self.git('rm', '-q', name)
        self.day += 1
        stamp = f'{date}T12:{self.day:02d}:00'
        self.git('commit', '-q', '-m', 'change', env={
            'GIT_AUTHOR_NAME': author, 'GIT_AUTHOR_EMAIL': 'a@example.com',
            'GIT_AUTHOR_DATE': stamp, 'GIT_COMMITTER_DATE': stamp})

    def clone_into(self, clones):
        dest = os.path.join(clones, os.path.basename(self.path) + '.git')
        subprocess.run(['git', 'clone', '-q', '--bare', '--filter=blob:none', f'file://{self.path}', dest],
                       check=True, capture_output=True, env=GIT_ENV)
        return dest


class HeatmapCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.clones = os.path.join(self.tmp.name, 'clones')
        os.makedirs(self.clones)
        self.linguist = heatmap.Linguist.load()

    def repo(self, name):
        return Repo(os.path.join(self.tmp.name, 'src', name))

    def counts(self, *repos):
        for r in repos:
            r.clone_into(self.clones)
        env_before = os.environ.copy()
        os.environ.update(GIT_ENV)
        try:
            counts, n, unresolved = heatmap.collect(self.clones, self.linguist)
        finally:
            os.environ.clear()
            os.environ.update(env_before)
        return {row: sum(c.values()) for row, c in counts.items()}, n, unresolved

    def run_script(self, linguist_path=None):
        out = os.path.join(self.tmp.name, 'out')
        env = {**GIT_ENV, 'HEATMAP_DATE': '2026-12-21'}
        script = SCRIPT
        if linguist_path is not None:
            # Run a copy of the script whose vendored data is somewhere else (AC-L1).
            copy = pathlib.Path(self.tmp.name) / 'scripts' / 'language-heatmap.py'
            copy.parent.mkdir(exist_ok=True)
            copy.write_text(SCRIPT.read_text())
            script = copy
        return subprocess.run([sys.executable, '-I', str(script), self.clones, out],
                              capture_output=True, text=True, env=env), out


class LinguistData(HeatmapCase):
    def test_missing_data_stops_the_run(self):  # AC-L1
        r = self.repo('one')
        r.commit('Luke Hollenback', [('a.py', 'print(1)\n')])
        r.clone_into(self.clones)
        result, out = self.run_script(linguist_path='missing')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('linguist.json', result.stderr)
        self.assertFalse(os.path.exists(os.path.join(out, 'languages-light.svg')))

    def test_every_vendored_pattern_compiles(self):  # AC-L2
        with open(heatmap.LINGUIST, encoding='utf-8') as f:
            data = json.load(f)
        patterns = [c[k] for b in data['heuristics'] for rule in b['rules'] for c in rule['all']
                    for k in ('pattern', 'negative') if c[k]]
        self.assertGreater(len(patterns), 100)
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            for p in patterns:
                re.compile(p, re.M)

    def test_untranslatable_ruby_pattern_is_refused(self):  # AC-L3
        with self.assertRaises(update.TranslationError) as e:
            update.translate(r'\p{Alpha}+')
        self.assertIn(r'\p{Alpha}+', str(e.exception))

    def test_ruby_constructs_are_translated(self):  # AC-L3
        self.assertEqual(update.translate(r'\A\z'), r'\A\Z')
        self.assertEqual(update.translate(r'^\s+(?i)db\s'), r'^\s+(?i:db\s)')
        self.assertEqual(update.translate(r'[\s&&[^\r\n]]'), r'[^\S\r\n]')


class Detection(HeatmapCase):
    def test_dockerfile_by_name(self):  # AC-L4
        r = self.repo('docker')
        r.commit('Luke Hollenback', [('Dockerfile', 'FROM alpine\n')])
        self.assertEqual(self.counts(r)[0], {'Dockerfile': 1})

    def test_rust_by_content(self):  # AC-L5
        r = self.repo('rust')
        r.commit('Claude', [('src/main.rs', 'use std::fmt;\nfn main() {}\n')])
        self.assertEqual(self.counts(r)[0], {'Rust': 1})

    def test_typescript_and_qt_translations(self):  # AC-L6
        r = self.repo('ts')
        r.commit('Luke Hollenback', [('app.ts', 'export const x = 1;\n')])
        r.commit('Luke Hollenback', [('i18n/de.ts', '<?xml version="1.0"?>\n<TS version="2.1">\n</TS>\n')])
        self.assertEqual(self.counts(r)[0], {'TypeScript': 1, heatmap.DATA_ROW: 1})

    def test_gdscript_by_content(self):  # AC-L7
        r = self.repo('godot')
        r.commit('Luke Hollenback', [('player.gd', 'extends Node\nfunc _ready():\n\tpass\n')])
        self.assertEqual(self.counts(r)[0], {'GDScript': 1})

    def test_tsx_counts_as_typescript(self):  # AC-L8
        r = self.repo('tsx')
        r.commit('Luke Hollenback', [('App.tsx', 'export const App = () => <div/>;\n')])
        self.assertEqual(self.counts(r)[0], {'TypeScript': 1})

    def test_png_is_no_language(self):  # AC-L9
        r = self.repo('png')
        r.commit('Luke Hollenback', [('icon.png', 'not really a png')])
        self.assertEqual(self.counts(r)[0], {})

    def test_plain_header_is_c(self):  # AC-L10
        r = self.repo('c')
        r.commit('Luke Hollenback', [('lib.h', 'int add(int a, int b);\n')])
        self.assertEqual(self.counts(r)[0], {'C': 1})

    def test_unsettled_extension_is_reported(self):  # AC-L11
        self.assertGreater(len(self.linguist.candidates('site.vhost')), 1)
        self.assertFalse(self.linguist.needs_content('site.vhost', self.linguist.candidates('site.vhost')))
        r = self.repo('vhost')
        r.commit('Luke Hollenback', [('site.vhost', 'server {}\n'), ('a.py', 'print(1)\n')])
        counts, _, unresolved = self.counts(r)
        self.assertEqual(counts, {'Python': 1})
        self.assertEqual(unresolved, {'.vhost': 1})
        result, _ = self.run_script()
        self.assertIn('Unresolved: .vhost 1', result.stdout)

    def test_deleted_file_uses_its_last_content(self):  # AC-L12
        r = self.repo('deleted')
        r.commit('Luke Hollenback', [('x.ts', '<?xml version="1.0"?>\n<TS version="2.1">\n</TS>\n'),
                                     ('README.md', '# Hi\n')])
        r.commit('Luke Hollenback', delete=['x.ts'])
        # Both commits touched x.ts, and its last content was a Qt translation, so both are data.
        self.assertEqual(self.counts(r)[0], {heatmap.DATA_ROW: 2, 'Markdown': 1})

    def test_unknown_extension_is_no_language(self):  # AC-L13
        r = self.repo('unknown')
        r.commit('Luke Hollenback', [('notes.zzz', 'x'), ('a.py', 'print(1)\n')])
        counts, _, unresolved = self.counts(r)
        self.assertEqual(counts, {'Python': 1})
        self.assertEqual(unresolved, {})


class Counting(HeatmapCase):
    def test_agents_count_and_bots_do_not(self):  # AC-C1
        r = self.repo('authors')
        r.commit('Claude', [('a.py', 'print(1)\n')])
        r.commit('dependabot[bot]', [('b.py', 'print(2)\n')])
        self.assertEqual(self.counts(r)[0], {'Python': 1})

    def test_one_count_per_language_per_commit(self):  # AC-C2
        r = self.repo('multi')
        r.commit('Luke Hollenback', [('a.rs', 'fn a() {}\n'), ('b.rs', 'fn b() {}\n'), ('README.md', '# Hi\n')])
        self.assertEqual(self.counts(r)[0], {'Rust': 1, 'Markdown': 1})


class Drawing(HeatmapCase):
    def make_repos(self):
        r = self.repo('secret-project')
        r.commit('Luke Hollenback', [('a.json', '{}\n'), ('main.gml', 'x = 1;\n')], date='2026-10-01')
        r.commit('Claude', [('README.md', '# Secret project\n')], date='2014-05-01')
        r.clone_into(self.clones)
        other = self.repo('second')
        other.commit('Luke Hollenback', [('a.go', 'package main\n')])
        other.clone_into(self.clones)
        result, out = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        return result, [pathlib.Path(out, f'languages-{t}.svg').read_text() for t in ('light', 'dark')]

    def test_no_repository_names(self):  # AC-D1
        _, svgs = self.make_repos()
        for svg in svgs:
            self.assertNotRegex(svg.lower(), r'secret-project|\bsecond\b')

    def test_first_line_counts_repositories(self):  # AC-D2
        result, _ = self.make_repos()
        self.assertTrue(result.stdout.splitlines()[0].startswith('2 repositories, '))

    def test_svgs_are_well_formed(self):  # AC-D3
        _, svgs = self.make_repos()
        for svg in svgs:
            self.assertIn('Config &amp; Data', svg)
            xml.dom.minidom.parseString(svg)

    def test_grid_starts_after_longest_name(self):  # AC-D4
        _, svgs = self.make_repos()
        for svg in svgs:
            self.assertIn('>Game Maker Language<', svg)
            first_square = min(float(x) for x in re.findall(r'<rect class="c" x="([\d.]+)"', svg))
            self.assertGreaterEqual(first_square, 22 + len('Game Maker Language') * 6.4)


if __name__ == '__main__':
    unittest.main()
