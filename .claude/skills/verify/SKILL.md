---
name: verify
description: How to test and runtime-verify a change to this profile repository's scripts (the language heatmap and the Linguist vendoring script). Use before committing a change under scripts/ or tests/.
---

# Verify

## Tests

Run every test with uv, on the standard library only:

```bash
uv run --no-project python -I -W error -m unittest discover -s tests -v
```

The tests build real git repositories in a temporary folder and clone them bare and blob-less over `file://`, so they need `git` but no network. Each test names the acceptance criterion it covers from `docs/specs/profile.md`.

## Drawing the Real Heatmap

1. Make one bare, blob-less clone per repository in a scratch folder outside this repository → `git clone --bare --filter=blob:none https://github.com/lukehollenback/<name>.git`. Private repositories must be attached to the session first.
2. Run the script the way the weekly routine does → `HEATMAP_DATE=$(TZ=America/Denver date +%F) python3 -I scripts/language-heatmap.py <clones> assets`.
3. Check the first printed line's repository count, and read the `Unresolved:` line. A new extension there means Linguist couldn't settle it, so look at why before publishing.
4. Look at both SVGs in a browser. Load each one through an HTML page with an `<img>` tag, because Playwright times out taking a full-page screenshot of an animated SVG opened directly. Check that no row name overlaps the grid.

## Updating Linguist

`scripts/update-linguist.py <tag>` regenerates `scripts/linguist/linguist.json` from a Linguist release (`uv run --script scripts/update-linguist.py v9.8.2`). If it refuses a pattern, extend `translate()` and add a test for the construct before vendoring. Then run the tests and redraw the heatmap.

## Lessons

- Fetching blobs by id into a blob-less clone needs `-c fetch.negotiationAlgorithm=noop`, as git's own lazy fetch does. Without it, git 2.43 fails with "did not send all necessary objects".
- Row names go into SVG text, so they must be XML-escaped (`Config & Data`).
