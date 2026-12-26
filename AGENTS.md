# AGENTS.md

Shared instructions for every coding agent working in this repository. Codex and Antigravity read this file directly; Claude Code imports it through `CLAUDE.md`. Put project rules here, never in a tool-specific file or an agent's private memory, so that all agents follow the same ones.

## Current state

`petri` is a local web application for reviewing microbial colony counts in photographs of Petri dishes. Manual review works end to end on Linux: projects, import, outline, markers, autosave, completion, correction, annotated PNG and printed report. The interface and printed report are available in English (US) and Brazilian Portuguese. **Not implemented:** simulation, CSV and JSON export, the launcher and Windows packaging. `docs/roadmap.md` tracks progress. Update this section when that changes.

The first milestone covers manual review and *simulated* results from fixed fixtures. Building or validating a real detector is out of scope for it.

The [lab brief](docs/design/assisted_colony_review.md) governs future classified review. It calls for a researcher-confirmed ellipse and numbered, editable centers. The [technical proposal](docs/design/colony_counting_pipeline.md) and [developer pipeline](docs/design/computer_vision_pipeline.md) describe experiments. Real processing remains subject to Q12.

## Which document governs what

- `docs/requirements.md`: scope and acceptance (FR-xx, NFR-xx)
- `docs/data_model.md`: meaning of coordinates, revisions, corrections, counts and exports across all layers
- `docs/tech_stack.md`: architecture, state ownership, service operations, simulation job lifecycle
- `docs/development.md`: source layout, toolchain, commands
- `docs/workflow.md`: researcher-facing interactions and recovery behavior
- `docs/test_plan.md`: interface cases T01–T14 and future classified cases T15–T21, mapped to requirements
- `docs/windows_release.md`: packaging, startup and shutdown, data locations
- `docs/open_questions.md`: open questions (Qxx) with working assumptions, plus the decision log
- `docs/roadmap.md`: milestones M0–M3 with exit criteria

When a decision changes behavior, update the affected requirement, its test case and any data or deployment contract in the same change, and record the decision and evidence in the log in `open_questions.md`. Field names, schemas, operations and layout in the docs are proposals until implemented; the semantic rules are not.

## Conventions

- **Markdown file names** are lowercase with underscores, for example `docs/data_model.md`. The exceptions are names that tools or readers expect in capitals, such as `README.md`, `AGENTS.md` and `CLAUDE.md`.
- **Names must work on Windows.** Never name a file or folder `aux`, `con`, `prn`, `nul`, `com1`–`com9` or `lpt1`–`lpt9`, with or without an extension.
- **Python** is formatted with Black. No linter has been chosen.

Pre-commit hooks in `.pre-commit-config.yaml` check these. Fix what a hook reports; do not bypass it with `--no-verify`. When adding a rule that can be checked mechanically, add a hook for it too.

## Commands

Run from the repository root. Node 24 comes from fnm; if `node -v` reports 18, put `~/.local/share/fnm/aliases/default/bin` first on `PATH`.

```bash
# Setup
uv sync --locked
npm --prefix frontend ci
uv run --locked pre-commit install        # once per clone

# Development: both servers, prints the URL, Ctrl+C stops them
./dev.sh

# Or separately (two terminals; Vite proxies /api to port 8000)
uv run --locked uvicorn petri.api:app --host 127.0.0.1 --port 8000 --reload
npm --prefix frontend run dev -- --host 127.0.0.1

# Verification before merging
uv run --locked pytest backend/tests
npm --prefix frontend run typecheck
npm --prefix frontend run api:check      # generated TS types vs. fresh OpenAPI schema
npm --prefix frontend run test:unit      # Vitest
npm --prefix frontend run build
npm --prefix frontend run test:e2e       # builds, then Playwright with a temporary workspace

# After changing an API schema
npm --prefix frontend run api:generate

# Single tests
uv run --locked pytest backend/tests/test_file.py::test_name
npm --prefix frontend run test:unit -- path/to/file.test.ts -t "test name"
(cd frontend && npx playwright test --project=review -g "T06")   # needs a current build
```

Format Python with `uv run black backend tests/fixtures/make_images.py`. The Windows bundle must be built on Windows with PyInstaller (`packaging/windows/petri.spec`).

## Architecture

One Python service (FastAPI, Uvicorn, Pillow, stdlib `sqlite3`) serves both the compiled React/TypeScript/react-konva frontend and `/api` from a single loopback origin. Layout: `backend/src/petri/{api,domain,storage,imaging,reporting}`, `frontend/src/{api,domain,state,features}`, `frontend/e2e/`, and `tests/fixtures/` (shared by both languages).

- **The service owns durable state; the browser owns interaction.** The browser only sees opaque IDs; only the service resolves file paths. View state (zoom, pan, filters, tool) never enters review history or exports.
- **Domain rules live outside React and Konva.** Geometry and corrections are pure TypeScript functions mirrored in Python. Both implementations must pass the same fixtures.
- **Saves are diffs of the applied operations:** `keep` the first n, then `append`. Undo is a smaller `keep`. See `frontend/src/state/saveQueue.ts` and `Repository.save_edits`.
- **Interface text lives in catalogs:** `frontend/src/i18n/`, English and Brazilian Portuguese, never literals in components. Stores keep problems as a code plus the English message, translated when shown. New service error codes need an entry in `ptErrors`. PNG captions, file names and API messages stay in English.
- **Simulation will be an adapter** that receives an image reference, ROI snapshot and settings, and has no access to working edits. Future marker proposals also take a frozen target list and contamination declaration. The outline proposal precedes ROI confirmation.

Rules that span several layers:

- **Coordinates:** the canonical frame is the full-resolution image after EXIF orientation is applied exactly once. Origin is the top-left edge, the first pixel center is `(0.5, 0.5)`, y points down, and values stay floating-point until rasterization. ROI is an `ellipse` with a clockwise `angle_deg`; boundary points count as inside.
- **Identity:** plate, revision, save sequence and job ID are distinct. Never use a filename, label or digest as a plate ID.
- **Revisions:** `reviewed` and `unreviewable` revisions are frozen. Correcting one creates a child draft; a changed ROI or replacement run creates a fresh draft. Never carry corrections across different inputs.
- **Counts:** derived by replaying ordered operations over the starting marker set. `final_count` is `null` unless the status is `reviewed`; zero is a valid result and must never stand in for missing, failed or unreviewable.
- **Future classified reviews** sum only the named target classes for the reviewed total. Keep contamination and Uncertain separate. Reclassification preserves ID, number and center. An uncertainty warning never blocks completion. Leave unclassified records unchanged.
- **Simulated source is permanent:** it survives correction, reopening and export, even if every marker is replaced, and must be visible in every output.
- **Saves:** each carries an expected sequence and a stable request ID. Check for an identical retry *before* checking the sequence; stale writes return HTTP 409 without changing state. Late job results never alter a newer review.
- **Exports:** pinned to one saved revision and sequence, with the original's SHA-256 checked first. Fail rather than fall back to a newer draft.

`docs/data_model.md` has a worked JSON/CSV example that serves as the replay and export reference (M2 exit criterion, T09). Compare marker IDs and positions, not just totals. Use the separate [classified example](docs/data_model.md#classified-replay-example) for future label and warning tests.

## Platform constraints

Development is on Linux; end users run Windows 11 with any modern browser. Routine use must work offline, so bundle all frontend assets (no CDN). Use `pathlib`, UTF-8 and `newline=""` for CSV, and close file handles before moving or deleting files. This is deliberately lightweight: no installer, code signing, Docker, LAN server, accounts or plugin system.

## Local datasets

`datasets/` is gitignored and very large (about 68 GB, tens of thousands of files). Avoid recursive searches or listings there, and never commit raw dataset files or archives. Research notes refer to local data. The application and interface tests require none of it.

- `datasets/ds_agar/` contains AGAR. See its `README.md` for acquisition setups, classes, JSON/COCO schemas and benchmarks. Check `AGAR_id_list.md` against annotation metadata. Images and annotations live in `data/dataset/` (`<id>.jpg`, `<id>.json`, `annotations.json`).
- `datasets/ds_solymosi/` contains public phone data for research comparisons.
- `datasets/ds_haemolysis/` contains separate third-party hemolysis classification code, notebooks and segment images. See its own `README.md`.
- `datasets/papers/`: reference research papers (local only, not tracked in git).
- `datasets/archives/`: the original downloads.
