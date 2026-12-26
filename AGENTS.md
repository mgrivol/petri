# AGENTS.md

Shared instructions for every coding agent working in this repository. Codex and Antigravity read this file directly; Claude Code imports it through `CLAUDE.md`. Put project rules here, never in a tool-specific file or an agent's private memory.

## What this is

`petri` is a toy project to help a friend's lab count colonies in photographs of Petri dishes. `README.md` says what works and what the lab is after. Keep solutions small and easy to change.

**The code and its tests are the only specification.** They record how things work now, not how they must stay. When the user asks for something that contradicts existing behavior, change the behavior and its tests.

**Do not write planning documents.** No requirements, roadmaps, design proposals, decision logs or lists of open questions, unless the user asks for one. Explain a non-obvious choice in a comment next to the code. When a product choice is unclear, ask, or build the simplest version that can be tried and replaced.

## Commands

Run from the repository root. Node 24 comes from fnm; if `node -v` reports 18, put `~/.local/share/fnm/aliases/default/bin` first on `PATH`.

```bash
# Setup
uv sync --locked
npm --prefix frontend ci
uv run --locked pre-commit install        # once per clone

# Desktop app. PETRI_DATA_DIR=.petri-dev keeps development data separate,
# and LANG=pt_BR.UTF-8 shows it in Portuguese.
uv run petri

# Web interface: both servers, prints the URL, Ctrl+C stops them
./dev.sh

# Checks
uv run --locked pytest backend/tests
npm --prefix frontend run typecheck
npm --prefix frontend run api:check      # generated TS types vs. fresh OpenAPI schema
npm --prefix frontend run test:unit      # Vitest
npm --prefix frontend run test:e2e       # builds, then Playwright (needs Google Chrome) with a temporary workspace

# After changing an API schema
npm --prefix frontend run api:generate

# Single tests
uv run --locked pytest backend/tests/test_file.py::test_name
npm --prefix frontend run test:unit -- path/to/file.test.ts -t "test name"
(cd frontend && npx playwright test --project=review -g "marker edits")   # needs a current build

# Format Python
uv run black backend tests/fixtures/make_images.py
```

## How it works now

Two interfaces share the same Python code (Pillow, `sqlite3`) and data folder. The desktop app (PySide6) calls it directly and is meant to replace the web interface, where a FastAPI service serves both `/api` and the compiled React, TypeScript and react-konva code.

- `backend/src/petri/`: `gui` (desktop app), `api` (routes, schemas), `domain` (pure rules), `storage` (SQLite, original files), `imaging` (decoding, orientation), `reporting` (annotated image).
- `backend/src/petri/gui/`: `photographs` (opening, counting, saving; no Qt), `outline` (reshaping the outline), `canvas` (drawing and mouse), `window` (screens and dialogs), `text` (both languages).
- `frontend/src/`: `domain` (pure rules), `state` (stores, autosave), `features` (interface), `i18n` (text), `api` (client, generated types).
- `frontend/e2e/`: browser tests. `tests/fixtures/`: cases shared by both languages.

Things that are easy to break:

- **Coordinates** refer to the full-size photograph after EXIF rotation, from its top-left corner. See `domain/geometry.py`.
- **Outline and correction rules exist twice**, in Python and TypeScript. Change both, and the shared fixtures.
- **Desktop saves** happen before a change is shown, so the window never shows work that a restart would lose. Tests must use a temporary data folder.
- **Web saves** send only the difference and may be retried, so a repeated request must not apply twice. See `state/saveQueue.ts` and `Repository.save_edits`.
- **Finished counts are not edited in place.** Correcting one opens a new draft, so an earlier result is never lost.
- **Zero is a real result.** Do not show it for a plate that has not been counted.
- **Original photographs are never modified.**
- **Interface text** goes in both languages: `gui/text.py` for the desktop app, `i18n/en.ts` and `i18n/pt-BR.ts` for the web. New error codes also need an entry in `PORTUGUESE_ERRORS` and `ptErrors`.
- **Database changes** go in a new numbered file in `storage/migrations/`.
- **TypeScript stays on 5.x** because openapi-typescript 7 does not support later versions. Update React, React DOM, Konva and react-konva together.

## Conventions

- The lab runs Windows 11, possibly offline. Bundle frontend assets (no CDN), use `pathlib` and UTF-8, and close files before moving or deleting them.
- Never name a file or folder `aux`, `con`, `prn`, `nul`, `com1`–`com9` or `lpt1`–`lpt9`, with or without an extension: Windows cannot create them.
- Markdown file names are lowercase with underscores, except names that tools expect in capitals, such as `README.md`.
- Python is formatted with Black.

Pre-commit hooks check the last three. Fix what a hook reports; do not bypass it with `--no-verify`.

## Local datasets

`datasets/` is gitignored and very large (about 68 GB, tens of thousands of files). Avoid recursive searches or listings there, and never commit its contents. Start with `datasets/README.md`. The application and its tests do not need it.
