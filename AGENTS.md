# AGENTS.md

Shared instructions for every coding agent working in this repository. Codex and Antigravity read this file directly; Claude Code imports it through `CLAUDE.md`. Put project rules here, never in a tool-specific file or an agent's private memory.

## What this is

`petri` is a toy project to help a friend's lab count colonies in photographs of Petri dishes. `README.md` says what works and what the lab is after. Keep solutions small and easy to change.

**The goal is a hybrid tool that assists lab workers, not a method for automated counting.** Do not treat `petri` as research into a new detector, or as an implementation of a published one. Automate as much as possible, and make it easy for the researcher to correct and fine-tune each step. Judge a change by whether it helps them reach a count they trust with less work: better detection is one way, and easier correction is as good. When a step is uncertain, consider asking the researcher before making the algorithm more complex.

**The code and its tests are the only specification.** They record how things work now, not how they must stay. When the user asks for something that contradicts existing behavior, change the behavior and its tests.

**Do not write planning documents.** No requirements, roadmaps, design proposals, decision logs or lists of open questions, unless the user asks for one. `docs/expert_input.md` is one the user asked for: keep it. Explain a non-obvious choice in a comment next to the code. When a product choice is unclear, ask, or build the simplest version that can be tried and replaced.

## Commands

Run from the repository root.

```bash
# Setup
uv sync --locked
uv run --locked pre-commit install        # once per clone

# Run it. PETRI_DATA_DIR=.petri-dev keeps development data separate,
# and LANG=pt_BR.UTF-8 shows it in Portuguese until a language is chosen in the window.
uv run petri

# Tests. They need no screen. For a few of them, leave out -n 4, which starts 4 processes.
uv run --locked pytest -n 4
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

- `src/petri/`: `gui` (the app), `domain` (pure rules, and in `tuning` what the researcher tells about a plate), `storage` (SQLite, original files), `imaging` (decoding, orientation), `detection` (the dish and the colonies), `reporting` (annotated image, mask).
- `src/petri/detection/`: one module for each step, listed in `__init__.py`. `pipeline` puts them together, and the rest of `petri` uses only that. To replace a step, change its line there.
- `src/petri/gui/`: `app` (startup), `photographs` (opening, counting, saving, undo; no Qt), `outline` (reshaping the outline), `canvas` (drawing and mouse), `window` (screens and dialogs), `style` (colors, icon), `text` (both languages).
- `tests/`: `test_gui.py` drives the window with mouse and keyboard. `tests/fixtures/` has the photographs and the cases for the pure rules. `drawn_plate.py` draws a plate with known colonies.
- `tools/train_detector.py`: trains `detection/model.npz` and measures the whole detector.

**Keep `docs/expert_input.md` current.** It lists every place where the researcher's knowledge could improve the result, and whether the app allows it today. When you add, remove or change a step of the pipeline, or what the researcher can correct, update it in the same change. Add new places you notice, even if nobody is going to build them yet.

Things that are easy to break:

- **Coordinates** refer to the full-size photograph after EXIF rotation, from its top-left corner. See `domain/geometry.py`.
- **Saves** happen before a change is shown, so the window never shows work that a restart would lose. Tests must use a temporary data folder.
- **Every change can be undone**, instead of asking before it. Anything but a single marker is saved as a new revision, through `Photograph._change`, and undoing it deletes that revision: see `storage/migrations/0006_undo.sql`. A new kind of change goes the same way.
- **An automatic count is made again** when the outline or `Tuning` changes, and `carry_over` in `domain/corrections.py` brings the corrections along. Work done by hand must never be lost to a recount.
- **Existing data folders must keep opening.** A former web interface shared the database, so it can hold other projects, unused columns, and finished counts, which `petri` can no longer make. Those are not edited in place: changing one opens a new draft.
- **The model matches the steps before it.** After changing `plate`, `contrast`, `candidates` or `features`, train again. The tests on drawn plates may still pass with a model that no longer fits, so compare the measurements, update the table in `README.md`, and change `VERSION` in `pipeline.py`. What the researcher sets (`Tuning`) must leave the count as it is while nothing is set, as the model is trained that way.
- **Zero is a real result.** Do not show it for a plate that has not been counted.
- **Original photographs are never modified or deleted**, whether in `datasets/` or anywhere else. `petri` works on a copy in its workspace, and removing a photograph deletes only that copy.
- **One screen, without steps or modes to switch between.** Put a new control in the panel, or on the photograph itself, where it works at any time. Only the choice of what a click places changes what the mouse does.
- **The ticks** in the panel say what the researcher checked. Only what they do may tick something, never what `petri` did on its own: see `Photograph.is_checked`.
- **Interface text** goes in both languages: see `gui/text.py`. The language can change while the window is open, so give a widget its text with `Texts.show`, or set it in a method that runs again, such as `_refresh`. New error codes also need an entry in `PORTUGUESE_ERRORS`.
- **Explanations** go behind a `?` (`Help` in `gui/window.py`), not on the screen. Only what the researcher must notice, such as the state of the count, stays visible.
- **Database changes** go in a new numbered file in `storage/migrations/`.

## Conventions

- The lab runs Windows 11, possibly offline. Use `pathlib` and UTF-8, and close files before moving or deleting them.
- Never name a file or folder `aux`, `con`, `prn`, `nul`, `com1`–`com9` or `lpt1`–`lpt9`, with or without an extension: Windows cannot create them.
- Documents go in `docs/`, except those that tools expect in the root.
- Markdown file names are lowercase with underscores, except names that tools expect in capitals, such as `README.md`.
- Python is formatted with Black.

Pre-commit hooks check Windows names, Markdown names and Black. Fix what a hook reports; do not bypass it with `--no-verify`.

## Local datasets

`datasets/` is gitignored and very large (about 68 GB, tens of thousands of files). Avoid recursive searches or listings there, and never commit its contents. Start with `datasets/README.md`. The application and its tests do not need it.
