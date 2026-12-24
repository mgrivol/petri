# Technology stack and architecture

[petri](../README.md) / `petri/docs/tech_stack.md`

## Architecture decision

Use one local web application with separate modules for import, review, storage, simulation and reporting. A single Python service serves the compiled browser interface and the API from the same loopback origin. The browser owns interaction. The service owns durable state.

The laboratory chose a dedicated browser workflow for researchers. A napari plugin would change that workflow. Desktop wrappers, Docker Desktop, a LAN server and a distributed job queue add deployment work outside the current use case. Revisit deployment only if the access model changes.

## Technology choices

| Area | Selection | Responsibility |
|---|---|---|
| Browser | Any modern desktop browser (Edge, Chrome, or Firefox) | Run in the user's default browser on Windows 11 (and Chrome/Firefox on Linux during development). |
| Interface | React, strict TypeScript, Vite, Mantine | Build the plate list, viewer controls, dialogs and print view. Ship all compiled assets locally. |
| Graphics | Konva and react-konva | Capture gestures, display markers and edit the ROI. Keep geometry independent of canvas nodes. |
| State | Zustand and pure TypeScript functions | Share the active working copy and derive counts. Keep correction rules testable outside React. |
| Local service | Python, FastAPI, Uvicorn | Serve the interface, coordinate requests and control the application lifecycle. |
| Contract | Pydantic, OpenAPI, openapi-typescript, openapi-fetch | Validate requests and responses. Generate client types, check for drift and call the API through a small typed client. |
| Images | Pillow and Python standard library | Preserve originals, normalize orientation, generate previews and draw annotated images. |
| Persistence | SQLite through `sqlite3` and managed local files | Store revision data transactionally and retain original bytes separately. |
| Reporting | Python CSV and JSON writers, Pillow, browser print CSS | Build outputs from one saved revision. Consider ReportLab only if unattended PDF creation becomes necessary. |
| Tooling | uv, npm, PyInstaller | Lock dependencies and optionally bundle a portable Windows folder. |
| Testing | pytest, HTTPX, Vitest, Playwright | Exercise domain rules, service behavior, browser interaction and recovery. |

The lockfiles record the tested versions; a Windows build is still pending. Update React, React DOM, Konva and react-konva together. TypeScript stays on 5.x because openapi-typescript 7 does not support later versions.

## Runtime boundaries

```mermaid
flowchart TD
    UI["Browser workspace"] -->|Same origin| API["FastAPI service"]
    API -->|Import| Images["Image store"]
    API -->|Save or reopen| Review["Review module"]
    API -->|Request or cancel| Jobs["Simulation adapter"]
    Jobs -->|Candidate result| Review
    Review --> DB["SQLite"]
    API -->|Export by revision| Export["Report module"]
    Export -->|Read snapshot| DB
    Export -->|Read image| Images
```

The diagram shows module dependencies within one installation. The browser exchanges opaque IDs with the API. Only the service resolves file paths. The [data model](data_model.md) defines the shared coordinate and revision conventions.

### Browser state

| State | Owner and lifetime |
|---|---|
| Project, image identity, saved reviews and runs | Python repository, durable across restarts |
| Working review and pending saves | Per-review client state until acknowledged |
| Undo and redo | Active review session. Persist the resulting corrections separately. |
| Zoom, pan, filters, hover and tool choice | View state excluded from review history and exports |
| Interface language | Browser `localStorage` if the browser allows it, excluded from reviews and structured exports |
| Live gesture | Konva references until the gesture ends |

Use a viewport-sized stage with three logical layers for the background, marker set and selection or ROI controls. Disable hit testing on the background. Apply CSS brightness and contrast to the image surface alone. Keep marker strokes and hit targets legible in screen pixels.

During resize, preview the change through the [Konva Transformer](https://konvajs.org/api/Konva.Transformer.html). Disable flips. On completion, multiply the radii by the node scales once, reset both scales to one and validate the final geometry. A cancelled gesture restores its starting geometry.

All markers are drawn by one shape that stamps a prepared image per marker, and the viewer finds the marker under the pointer in canonical coordinates. The ROI uses standard Konva nodes. The [performance experiment](test_plan.md#performance-experiment) lists the first measurements. Add a spatial index only if picking becomes limiting.

### Service operations

These are proposed operations. Generate the definitive HTTP contract from the implementation once available.

| Operation | Required inputs | Success and failure behavior |
|---|---|---|
| Import | Project ID and image bytes | Return plate ID, canonical dimensions and preview reference per accepted image. Report per-file errors. |
| Open | Plate ID and optional revision ID | Return the saved snapshot, sequence and source. Distinguish a missing image from an empty review. |
| Save edits | Revision ID, expected sequence, request ID, number of applied operations to keep and operations to append | Commit once and return the sequence. Signal conflicts with HTTP 409 and preserve pending edits. |
| Start simulation | Plate ID, saved revision and sequence, fixture name and parameters | Capture the exact ROI and image identity. Return a job ID for polling. |
| Check or cancel | Job ID | Return the actual state and any supplied progress. Confirm cancellation before marking it complete. |
| Accept result | Job ID and expected input identity | Validate the result and create a separate review after explicit acceptance. Reject stale inputs. |
| Complete review | Revision ID, expected sequence and review decision | Recompute the total from stored edits, validate the status and freeze the snapshot and report metadata in one transaction. |
| Export | Format and a saved revision and sequence for each selected plate | Read a consistent snapshot. Reject missing or mismatched versions and explain affected plates. The PNG is `GET /api/revisions/{id}/annotated.png?sequence=N`; the interface saves pending edits before asking for it. |

### Simulation boundary

Use fixed marker fixtures on synthetic images. The adapter receives a read-only canonical image reference, ROI snapshot and validated settings. It returns stable marker IDs and centers, a module version and the supplied settings. The adapter has no access to the working edits or viewport.

Poll queued and running jobs. Show `cancel_requested` while cancellation is pending. A job ends in `completed`, `failed` or `cancelled`. Serialize completion and cancellation. If cancellation wins, discard late output. If completion wins, present the candidate without applying it. After a restart, mark abandoned jobs as `failed` with reason `interrupted` and allow retry with a new job ID.

The future processing module has the same boundary. Keep expensive work away from the HTTP event loop and define cancellation and cleanup before enabling it. A process manager, plugin registry and dedicated worker service are unnecessary for the fixture milestone.

[Linux development](development.md) · [Windows packaging](windows_release.md) · [Implementation sequence](roadmap.md)
