# Linux development

[petri](../README.md) / `petri/docs/development.md`

Linux is the primary development and testing environment. Windows 11 is the target runtime for the end user. Keep paths, line endings, and file handling portable during Linux development, and smoke-test a Windows 11 bundle when sharing a build.

**Implementation status** · The scaffold, the review service, the manual review interface, the annotated PNG and the printed report exist, and the commands below work on Linux. Simulation, JSON and CSV export, the launcher and Windows packaging are not implemented. Nothing has been run on Windows yet.

## Repository layout

| Path from `petri/` | Responsibility |
|---|---|
| `README.md` and `docs/` | Project index, specification and verification procedures |
| `AGENTS.md` | Shared instructions for coding agents. `CLAUDE.md` only imports it |
| `dev.sh` | Starts both development servers |
| `pyproject.toml` and `uv.lock` | Python project, dependencies, test and packaging tools |
| `backend/src/petri/api/` | FastAPI application, routes, request and response schemas |
| `backend/src/petri/domain/` | Geometry and correction replay. Pure, mirrored in TypeScript |
| `backend/src/petri/storage/` | SQLite repository, numbered migrations and managed image files |
| `backend/src/petri/imaging/` | Decoding, EXIF orientation and derived display images |
| `backend/src/petri/reporting/` | Annotated image built from one saved revision |
| `backend/tests/` | Python unit, service, migration and recovery tests |
| `frontend/` | Vite application, `package.json` and `package-lock.json` |
| `frontend/src/domain/` | Outline, viewport and correction functions, without React or Konva |
| `frontend/src/state/` | Project, review and view stores, and the autosave queue |
| `frontend/src/features/` | Interface: projects, plates, viewer, inspector and report |
| `frontend/src/i18n/` | Interface text in English and Brazilian Portuguese, and Portuguese texts for error codes |
| `frontend/src/api/` | Client and generated API types |
| `frontend/e2e/` | Playwright workflows against the integrated application |
| `tests/fixtures/` | Shared synthetic images and expected geometry, correction and export cases |
| `packaging/windows/` | Planned: PyInstaller spec and installation assets |

Keep workspaces, real photographs, exports, logs, virtual environments and build products out of version control. Resolve paths with platform APIs. Treat filenames as labels. Use generated IDs for storage.

Planned siblings in `backend/src/petri/` are `simulation/` and `launcher.py`.

### Computer vision research

The [technical proposal](design/colony_counting_pipeline.md) and [developer pipeline](design/computer_vision_pipeline.md) describe future comparisons on existing photographs. The application setup below needs no detector, weights, GPU or datasets. Keep research dependencies and study data separate from the application environment. Record experiment versions, grouped partitions and per-image outcomes locally. Use shared synthetic examples for [classified replay](data_model.md#classified-replay-example) and coordinate checks. Keep real images and reference labels out of Git.

## Toolchain

- [uv](https://docs.astral.sh/uv/) installs the Python version in `.python-version`.
- Node.js 24 LTS, pinned in `.node-version`. Use a version manager such as [fnm](https://github.com/Schniz/fnm). The `npm` package in Ubuntu and Mint is built for Node 18, which is too old.
- Google Chrome for the browser tests. Set `PETRI_BROWSER_CHANNEL` to use another installed browser, for example `msedge`.
- No other system packages are required.

## Bootstrap contract

1. Select supported Python, uv, Node.js and npm versions. Pin the tested toolchain in the repository and use it in both build environments. Verify the React and Konva peer dependencies together.
2. Configure the root Python project to install the package in `backend/src/`. Include the API, test tools and Windows packaging dependencies in the appropriate dependency groups.
3. Create the frontend scripts `dev`, `typecheck`, `test:unit`, `api:check`, `test:e2e` and `build`. Use a Vite development proxy for `/api` and configure the production bundle for same-origin serving.
4. Generate and commit both lockfiles. Generate TypeScript definitions from the backend OpenAPI document. Ensure `api:check` compares against a freshly generated schema.
5. Provide an isolated development workspace and temporary workspaces for tests. Exercise a clean checkout on Linux and Windows before publishing these commands as supported setup instructions.

## Intended developer commands

Run these commands from the repository root. Initial dependency installation and browser provisioning can require internet access on the development machine.

```bash
uv sync --locked
npm --prefix frontend ci
uv run --locked pre-commit install
```

The last command installs the commit hooks, which run Black and check file names. The naming rules are in [AGENTS.md](../AGENTS.md#conventions).

Start the development service and the live-reloading interface together. The script prints the URL to open, and Ctrl+C stops both.

```bash
./dev.sh
```

Set `PETRI_API_PORT` or `PETRI_WEB_PORT` if port 8000 or 5173 is taken. To run the two servers in separate terminals instead:

```bash
uv run --locked uvicorn petri.api:app --host 127.0.0.1 --port 8000 --reload
```

```bash
npm --prefix frontend run dev -- --host 127.0.0.1
```

Use the URL printed by Vite. Proxy `/api` to the loopback service on port 8000. Restrict any development origin exceptions to the development configuration. The [Windows package](windows_release.md) serves the production build directly.

Development uses the same data directory as a normal run. Set `PETRI_DATA_DIR` to keep it separate; `.petri-dev/` is ignored by git:

```bash
PETRI_DATA_DIR=.petri-dev ./dev.sh
```

Interface text lives in `frontend/src/i18n/en.ts` and `pt-BR.ts`, not in components. A text missing from one of them fails the type check. The service reports problems in English with a stable code; add a Portuguese text for each new code to `ptErrors`, which a unit test checks.

Format Python with `uv run black backend tests/fixtures/make_images.py`.

After changing a request or response schema, run `npm --prefix frontend run api:generate`. After changing the synthetic images, run `uv run python tests/fixtures/make_images.py`.

## Verification before merging

```bash
uv run --locked pytest backend/tests
npm --prefix frontend run typecheck
npm --prefix frontend run api:check
npm --prefix frontend run test:unit
npm --prefix frontend run build
npm --prefix frontend run test:e2e
```

Configure the end-to-end script to start an isolated service with the compiled frontend, wait for readiness, run Playwright and shut down. Running the test suite on Linux covers routine changes; do a quick manual smoke check on Windows 11 when packaging a build.

| When | Linux | Windows 11 |
|---|---|---|
| Each change | Python and TypeScript tests, schema drift, production build and browser workflow | Not required |
| Sharing a build | Run the full test suite from locked dependencies | Package the bundle and run the [Windows 11 smoke-test checklist](windows_release.md#windows-11-smoke-test-checklist) |

### Cross-platform hygiene

- Use `pathlib` / platform APIs rather than hardcoded `/` or `\` separators. Match path casing exactly and handle spaces or non-ASCII characters in filenames.
- Use UTF-8 and explicit CSV newline handling (`newline=""` in Python). Test a comma, quotation mark and accented character in a label.
- Close file handles before moving, replacing or deleting files (Windows locks open files).
- Keep bundled read-only assets separate from the writable workspace. Launch from a directory other than the repository root.
- Use identical geometry fixtures for Python and TypeScript.

See [uv lock and sync](https://docs.astral.sh/uv/concepts/projects/sync/), [npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci/), [openapi-typescript CLI](https://openapi-ts.dev/cli) and [Playwright browser channels](https://playwright.dev/docs/browsers).
