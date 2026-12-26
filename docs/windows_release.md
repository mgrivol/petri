# Windows packaging and release

[petri](../README.md) / `petri/docs/windows_release.md`

**Target** · Windows 11 using the user's default modern browser (Edge, Chrome, or Firefox). Because `petri` is a lightweight project rather than an enterprise product, it does not require a formal installer, code signing, administrator privileges, or locked-down OS configurations. A portable folder bundle with a launcher shortcut (or running directly with Python/uv if already installed) is sufficient.

## Build on Windows

Develop and run the main test suite on Linux. Because [PyInstaller builds for the host operating system](https://pyinstaller.org/en/stable/), build a Windows `.exe` bundle on a Windows 11 machine (or a Windows CI runner if convenient). A Linux executable cannot run directly on Windows.

The recommended lightweight packaging option is a PyInstaller one-folder bundle that keeps the executable, runtime libraries, and compiled frontend assets together in a zippable directory. No installer wizard or code-signing setup is required.

1. Check out the commit on Windows.
2. Restore dependencies from the lockfiles, run tests if desired, and build the Vite production bundle.
3. Include `frontend/dist/`, icons, fonts, migrations, and fixture resources in the packaging spec. Resolve bundled assets relative to the package as described in [PyInstaller runtime information](https://pyinstaller.org/en/stable/runtime-information.html).
4. Package the launcher and local service into a portable folder (optionally with a simple shortcut or `.bat` launcher).

The following PowerShell commands illustrate the proposed [build layout](development.md) once the scaffold exists:

```powershell
uv sync --locked
npm --prefix frontend ci
npm --prefix frontend run build
uv run --locked pyinstaller --clean packaging/windows/petri.spec
```

Unzipping the resulting folder and launching the executable (or shortcut) should be enough for the end user—no separate setup steps required.

## Startup and shutdown

1. Resolve the current user’s data directory (or a configured local folder). If another `petri` instance is already running for that user, reopen it after verifying it is `petri`.
2. Bind the service to `127.0.0.1` on an available port (falling back to another port on collision) and open the URL in the user's default browser.
3. Verify database availability, schema compatibility, and static asset readiness before opening the browser. Show a readable error and local log path if startup fails.
4. Serve compiled assets and `/api` from one loopback origin. Bundle frontend assets so routine use works offline without external requests. Validate origin/session token for state-changing requests and restrict file operations to managed IDs.
5. Keep the service alive if the browser tab is closed accidentally. On **Exit `petri`**, flush pending changes, stop active jobs, and exit cleanly.

## Files and updates

`PETRI_DATA_DIR` overrides the folder that holds `workspace` and `cache`.

Keep user data separate from the application folder so replacing the app folder does not wipe projects.

| Location | Contents and policy |
|---|---|
| Application folder | Portable executable, bundled runtime, and static files. Replace the folder to update. |
| `%LOCALAPPDATA%\Petri\workspace\` (or `$XDG_DATA_HOME/petri/workspace/` on Linux) | Local SQLite database and managed originals. Preserved when replacing the app folder. |
| `%LOCALAPPDATA%\Petri\cache\` | Regenerable previews. Safe to clear at any time. |
| `%LOCALAPPDATA%\Petri\logs\` | Bounded local diagnostics. |
| User-selected export destination | Reports and structured exports. Explain write failures and avoid silent replacement. |

Prefer a normal local folder (rather than a cloud-synced drive) for the active SQLite database so [SQLite write-ahead logging](https://www.sqlite.org/wal.html) works reliably.

## Backup and restore

- To back up a project, pause edits and copy the workspace folder (or use the [SQLite backup API](https://www.sqlite.org/backup.html) together with the managed originals).
- Prevent an older executable from silently opening an incompatible newer database schema; show a clear message instead.

## Windows 11 smoke-test checklist

Before sharing a Windows build, run a quick sanity check on Windows 11:

- [ ] Launch the portable bundle and verify `petri` opens in the default browser without requiring an internet connection.
- [ ] Verify repeated launch, closing and reopening the browser tab, and **Exit `petri`** stopping the background service.
- [ ] Import a few images (including a path with spaces or non-ASCII characters), complete a review, restart `petri`, and confirm the review persists.
- [ ] Export annotated PNG, JSON, CSV, and check browser print / Save as PDF.
- [ ] Confirm that replacing the app folder preserves existing workspace data.

These are lightweight checks to perform when cutting a Windows build, not a formal clean-room QA gate.

## Future classified review

The interface bundle needs no vision model. For classified reviews, verify the numbered legend and names with the bundled fonts, the uncertainty warning in both languages and replay of old unclassified records. For an evaluated processor, check artifact provenance and package all required resources locally. Test [T19–T21](test_plan.md#classified-review-cases) offline with representative files. A missing model must leave manual review, saved reports and exports usable. Record cold load, memory, cancellation and time to a verified result on the intended workstation under [Q12](open_questions.md#separate-scope-decisions).
