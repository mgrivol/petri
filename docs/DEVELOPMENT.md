# Linux development

[Petri](../README.md) / `petri/docs/DEVELOPMENT.md`

Linux is the primary development and testing environment. Windows 11 is the target runtime for the end user. Keep paths, line endings, and file handling portable during Linux development, and smoke-test a Windows 11 bundle when sharing a build.

**Implementation status** · This guide proposes a source layout and command interface for the initial scaffold. The documentation package contains Markdown only. The commands below require the application modules, manifests, scripts and lockfiles described here.

## Proposed repository layout

| Path from `petri/` | Responsibility |
|---|---|
| `README.md` and `docs/` | Project index, specification and verification procedures |
| `pyproject.toml` and `uv.lock` | Python project, dependencies, test and packaging tools |
| `backend/src/petri/` | API, import, review rules, storage, fixtures, reporting and launcher |
| `backend/tests/` | Python unit, service, migration and recovery tests |
| `frontend/` | Vite application, `package.json` and `package-lock.json` |
| `frontend/src/` | Viewer, inspector, plate list, domain functions, generated API types and tests |
| `tests/fixtures/` | Shared synthetic images and expected geometry, correction and export cases |
| `tests/e2e/` | Playwright workflows against the integrated application |
| `packaging/windows/` | PyInstaller spec and installation assets |

Keep workspaces, real photographs, exports, logs, virtual environments and build products out of version control. Resolve paths with platform APIs. Treat filenames as labels. Use generated IDs for storage.

## Bootstrap contract

1. Select supported Python, uv, Node.js and npm versions. Pin the tested toolchain in the repository and use it in both build environments. Verify the React and Konva peer dependencies together.
2. Configure the root Python project to install the package in `backend/src/`. Include the API, test tools and Windows packaging dependencies in the appropriate dependency groups.
3. Create the frontend scripts `dev`, `typecheck`, `test:unit`, `api:check`, `test:e2e` and `build`. Use a Vite development proxy for `/api` and configure the production bundle for same-origin serving.
4. Generate and commit both lockfiles. Generate TypeScript definitions from the backend OpenAPI document. Ensure `api:check` compares against a freshly generated schema.
5. Provide an isolated development workspace and temporary workspaces for tests. Exercise a clean checkout on Linux and Windows before publishing these commands as supported setup instructions.

## Intended developer commands

After scaffolding, run these commands from the repository root. Initial dependency installation and browser provisioning can require internet access on the development machine.

```bash
uv sync --locked
npm --prefix frontend ci
```

Use separate terminals for the development service and the live-reloading interface.

```bash
uv run --locked uvicorn petri.api:app --host 127.0.0.1 --port 8000 --reload
```

```bash
npm --prefix frontend run dev -- --host 127.0.0.1
```

Use the URL printed by Vite. Proxy `/api` to the loopback service on port 8000. Restrict any development origin exceptions to the development configuration. The [Windows package](WINDOWS_RELEASE.md) serves the production build directly.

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
| Sharing a build | Run the full test suite from locked dependencies | Package the bundle and run the [Windows 11 smoke-test checklist](WINDOWS_RELEASE.md#windows-11-smoke-test-checklist) |

### Cross-platform hygiene

- Use `pathlib` / platform APIs rather than hardcoded `/` or `\` separators. Match path casing exactly and handle spaces or non-ASCII characters in filenames.
- Use UTF-8 and explicit CSV newline handling (`newline=""` in Python). Test a comma, quotation mark and accented character in a label.
- Close file handles before moving, replacing or deleting files (Windows locks open files).
- Keep bundled read-only assets separate from the writable workspace. Launch from a directory other than the repository root.
- Use identical geometry fixtures for Python and TypeScript.

See [uv lock and sync](https://docs.astral.sh/uv/concepts/projects/sync/), [npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci/), [openapi-typescript CLI](https://openapi-ts.dev/cli) and [Playwright browser channels](https://playwright.dev/docs/browsers).
