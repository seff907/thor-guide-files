# Thor guide files

Offline game guides for the AYN Thor's bottom screen. The Thor Guides app
(seff907/thor-guides) syncs from this repo.

## Layout

- `guides/`: one self-contained `.html` file per game.
- `index.json`: list of guides (file, title, last updated, size, sha256). The app reads this
  to find new and changed guides. **Don't edit it by hand.** GitHub Actions rebuilds it.
- `scripts/check_guides.py`: the checks every guide must pass.
- `scripts/build_index.py`: rebuilds `index.json`.

## Rules

- **Keep a guide's file name forever.** The app keys saved progress to the file name, so
  renaming a guide starts its progress over. Updates replace the file under the same name.
- A guide only reaches the Thor once it passes the checks. On every push to `guides/`, the
  workflow checks every guide, then rebuilds `index.json` from the ones that pass. A guide
  that fails keeps its last good entry, so the Thor keeps the last good version, and a new
  guide that fails stays out until it's fixed. The run shows as failed so it gets noticed.

## What the checks cover

Works offline (nothing loaded from the internet), every script passes `node --check`, has a
`<title>`, and at 360×413, 393×451 and 432×496: no sideways scrolling, no script errors, pure
black background, no text under 13px, and tapping a step saves progress. Screenshots from
each run are saved as a workflow artifact named `screenshots`.

The checks can't tell whether a guide is *right*. Accuracy comes from how the guide is
researched; see the guide skill.

## Run the checks yourself

```
pip install playwright && python -m playwright install chromium
python scripts/check_guides.py               # every guide
python scripts/check_guides.py guides/x.html # one guide
```
