# Profile Spec

The source of truth for the code in this repository. The weekly README refresh itself is specified by its own instructions in [`.github/profile-routine.md`](../../.github/profile-routine.md), which this spec does not repeat.

## 1. Goals and Non-Goals

### Goals

- Show on the profile page which languages Luke works in and when, drawn from the git history of every repository he owns, public and private.
- Recognize every language GitHub recognizes, the same way GitHub does, so a new language shows up without anyone editing a list.

### Non-Goals

- Counting lines of code → the heatmap counts commits that touch a language, because a commit is the unit of work and line counts reward generated and vendored files.
- Reading full file contents for every file → only files whose language can't be told from their name are read, because the clones are blob-less and fetching every blob of every repository would be slow (§2.2).
- Running Linguist's Bayesian classifier → it needs Ruby and its training samples. The rare file that the name, the heuristics, and the popular list can't settle is reported instead (§2.2).

## 2. Language Heatmap

`scripts/language-heatmap.py <clones-dir> <out-dir>` reads one bare, blob-less clone per repository from `<clones-dir>` and writes `languages-light.svg` and `languages-dark.svg` into `<out-dir>`. It runs on the system `python3` with the standard library only, because the weekly routine runs it with `python3 -I`.

### 2.1 Linguist Data

Language names, types, groups, colors, file extensions, file names, the popular list, and the content heuristics all come from [GitHub Linguist](https://github.com/github-linguist/linguist), pinned to one release and vendored as `scripts/linguist/linguist.json`. `scripts/update-linguist.py <tag>` regenerates that file from the release's `languages.yml`, `popular.yml`, and `heuristics.yml`. It translates the heuristics' Ruby regular expressions to Python ones and refuses to write the file if any pattern can't be translated or compiled.

- **AC-L1** → The script exits with an error naming the file when `scripts/linguist/linguist.json` is missing or unreadable, and writes no SVG.
- **AC-L2** → Every heuristic pattern in the vendored file compiles as a Python regular expression.
- **AC-L3** → The update script stops with an error naming the pattern when a Ruby pattern uses a construct it can't translate.

### 2.2 Telling a File's Language

Each path a commit touched gets one language, decided in this order, the same order Linguist uses where the data allows:

1. **File name** → a name Linguist lists under a language's `filenames` (such as `Dockerfile` or `.gitignore`).
2. **Extension** → the longest extension Linguist lists, so `.d.ts` beats `.ts`. Matching ignores case.
3. **Heuristics** → when an extension belongs to several languages, Linguist's heuristics for that extension run on the file's content, rule by rule, and the first rule that matches decides, as long as its language is one of the candidates. A path is read once, at its newest version (its last version, if it was deleted), and the script fetches those blobs into the blob-less clone in one batch per repository.
4. **Popular** → if the heuristics don't settle it, the one candidate on Linguist's popular list wins.
5. **Unresolved** → if there is still no single language, the path counts for no language, and the script names its extension and the number of such paths in its output.

A language that belongs to a Linguist group is counted as that group, so TSX counts as TypeScript and JSON with Comments as JSON. Every language of type `data` (JSON, YAML, TOML, XML, SVG, and so on) is counted in one row, `Config & Data`, so settings and data files show as one row rather than a dozen. Paths under `node_modules`, `dist`, `build`, `vendor`, `.godot`, `.import`, `addons`, `Pods`, `DerivedData`, and `coverage`, minified files, and lock files count for no language. A file Linguist doesn't know (an image, a font) counts for no language.

- **AC-L4** → A file named `Dockerfile` counts as Dockerfile, from its name alone.
- **AC-L5** → A `.rs` file whose content starts with `use std::fmt;` counts as Rust.
- **AC-L6** → A `.ts` file counts as TypeScript, and a `.ts` file whose content contains `<TS version=` counts as XML, which is a `data` language and so counts as `Config & Data`.
- **AC-L7** → A `.gd` file whose content starts with `extends Node` counts as GDScript.
- **AC-L8** → A `.tsx` file counts as TypeScript, through the TSX language's group.
- **AC-L9** → A `.png` file counts for no language.
- **AC-L10** → A `.h` file with no Objective-C or C++ markers counts as C.
- **AC-L11** → A path whose extension stays ambiguous after the heuristics and the popular list counts for no language, and the output names its extension.
- **AC-L12** → A file deleted in a later commit is classified by the content of its last version.
- **AC-L13** → An extension Linguist has never seen, such as `.zzz`, counts for no language and doesn't stop the run.

### 2.3 Counting

For each quarter and language, the script counts the commits that touched at least one file in that language, across all refs, without merges, and counts a commit only once even when several refs hold it. Only commits whose author name is `Luke Hollenback`, `Claude`, or `claude[bot]` count, because his agents' commits are his work.

- **AC-C1** → A commit by `Claude` counts, and a commit by `dependabot[bot]` doesn't.
- **AC-C2** → A commit that touches two Rust files and one Markdown file adds one to Rust and one to Markdown for its quarter.

### 2.4 Drawing

Each language gets a row, most commits first, with its Linguist color, and `Config & Data` uses `#db61a2`. The last ten years get a column per quarter, older years share one wide column, and the totals on the right cover all of history. The output names no repository, file, or commit. The first line the script prints is `<N> repositories, <M> rows: ...`, which the weekly routine checks against its own count.

- **AC-D1** → Neither SVG contains the name of any repository it was drawn from.
- **AC-D3** → Both SVGs are well-formed XML, even when a row's name holds a character XML reserves, such as the `&` in `Config & Data`.
- **AC-D4** → The grid starts to the right of the longest row name, so a long name such as `Game Maker Language` never overlaps a square.
- **AC-D2** → The first printed line starts with the number of repositories in `<clones-dir>`.

## Appendix: Resolved Decisions

- **Linguist instead of a hand-kept table (December 2026).** The old table silently dropped any extension nobody had added, such as `.less` and Godot's `.tscn`. Linguist is what GitHub itself uses, so the heatmap now agrees with GitHub's own language bar.
- **Vendored JSON instead of reading the YAML at run time.** Reading YAML would need PyYAML, and the routine runs the script on the system Python with no packages. The update script, which runs rarely, carries that dependency instead.
- **Data languages share one row.** Luke counts configuration because settings are much of how agents get programmed, and he chose one Config row for it. Linguist's `data` type also holds SVG, CSV, and Godot resources, so the row is named `Config & Data`.
- **No Bayesian classifier.** In Luke's repositories the heuristics and the popular list settle every ambiguous extension that occurs often. What they don't settle is reported, never guessed.
