# AGENTS.md

Shared instructions for every coding agent working in this repository. Codex and Antigravity read this file directly; Claude Code imports it through `CLAUDE.md`. Put project rules here, never in a tool-specific file or an agent's private memory.

## What this is

`petri` is a toy project to help a friend's lab count colonies in photographs of Petri dishes. `README.md` says what works and what the lab is after. Keep solutions small and easy to change.

**The code and its tests are the only specification.** They record how things work now, not how they must stay. When the user asks for something that contradicts existing behavior, change the behavior and its tests.

**Do not write planning documents.** No requirements, roadmaps, design proposals, decision logs or lists of open questions, unless the user asks for one. Explain a non-obvious choice in a comment next to the code. When a product choice is unclear, ask, or build the simplest version that can be tried and replaced.

## Commands

Run from the repository root.

```bash
# Setup
uv sync --locked
uv run --locked pre-commit install        # once per clone

# Run it. PETRI_DATA_DIR=.petri-dev keeps development data separate,
# and LANG=pt_BR.UTF-8 shows it in Portuguese.
uv run petri

# Tests. They need no screen.
uv run --locked pytest
uv run --locked pytest tests/test_file.py::test_name

# Format
uv run black src tests tools

# Train the detector and measure it, or only measure it. Both need datasets/. On 4 cores
# they take about 15 minutes, of which 4 are the measuring.
uv run --group train python tools/train_detector.py
uv run --group train python tools/train_detector.py --test
```

## How it works now

A desktop app in Python, built with PySide6, Pillow and `sqlite3`. Detection uses NumPy, OpenCV, SciPy and scikit-image.

- `src/petri/`: `gui` (the app), `domain` (pure rules), `storage` (SQLite, original files), `imaging` (decoding, orientation), `detection` (the dish and the colonies), `reporting` (annotated image, mask).
- `src/petri/detection/`: one module for each step, listed in `__init__.py`. `pipeline` puts them together, and the rest of `petri` uses only that. To replace a step, change its line there.
- `src/petri/gui/`: `app` (startup), `photographs` (opening, counting, saving; no Qt), `outline` (reshaping the outline), `canvas` (drawing and mouse), `window` (screens and dialogs), `style` (colors, icon), `text` (both languages).
- `tests/`: `test_gui.py` drives the window with mouse and keyboard. `tests/fixtures/` has the photographs and the cases for the pure rules. `drawn_plate.py` draws a plate with known colonies.
- `tools/train_detector.py`: trains `detection/model.npz` and measures the whole detector.

Things that are easy to break:

- **Coordinates** refer to the full-size photograph after EXIF rotation, from its top-left corner. See `domain/geometry.py`.
- **Saves** happen before a change is shown, so the window never shows work that a restart would lose. Tests must use a temporary data folder.
- **Existing data folders must keep opening.** A former web interface shared the database, so it can hold other projects, unused columns, and finished counts, which `petri` can no longer make. Those are not edited in place: changing one opens a new draft.
- **The model matches the steps before it.** After changing `plate`, `contrast`, `candidates` or `features`, train again. The tests on drawn plates may still pass with a model that no longer fits, so compare the measurements, update the table in `README.md`, and change `VERSION` in `pipeline.py`.
- **Zero is a real result.** Do not show it for a plate that has not been counted.
- **Original photographs are never modified.**
- **Interface text** goes in both languages: see `gui/text.py`. New error codes also need an entry in `PORTUGUESE_ERRORS`.
- **Database changes** go in a new numbered file in `storage/migrations/`.

## Conventions

- The lab runs Windows 11, possibly offline. Use `pathlib` and UTF-8, and close files before moving or deleting them.
- Never name a file or folder `aux`, `con`, `prn`, `nul`, `com1`–`com9` or `lpt1`–`lpt9`, with or without an extension: Windows cannot create them.
- Markdown file names are lowercase with underscores, except names that tools expect in capitals, such as `README.md`.
- Python is formatted with Black.

Pre-commit hooks check the last three. Fix what a hook reports; do not bypass it with `--no-verify`.

## Local datasets

`datasets/` is gitignored and very large (about 68 GB, tens of thousands of files). Avoid recursive searches or listings there, and never commit its contents. Start with `datasets/README.md`. The application and its tests do not need it.
