# petri

`petri` is a tool for microbial colony counting from Petri dishes photographs. It sits in between a fully automatic program and a manual image labeling software, as local web application for reviewing microbial colony counts in photographs of Petri dishes. A researcher selects the dish, marks points on the image, checks the count and exports a report. The photograph stays on the workstation.

**Project status** · Manual review works on Linux: import, dish outline, markers, autosave, completion, annotated image and printed report. CSV and JSON export, simulation and the Windows bundle are not implemented yet. The first milestone covers manual review and simulated results on Windows 11. A real detector requires separate evaluation.

## Intended workflow

A typical session covers about five smartphone photographs. Researchers should be able to work offline, close `petri` and resume their saved reviews later.

1. Import photographs and identify each plate.
2. Fit a circle to the dish. Adjust it to an ellipse when the view is oblique.
3. Start a manual count or request a clearly labeled simulation for interface testing.
4. Add, move or remove markers. Check the total and explicitly complete the review.
5. Print a report or export the annotated image and structured results from the same saved revision.

**Simulated markers are test data.** A simulation remains labeled after correction, reopening and export. Real detection requires separate evaluation. An unreviewable image has no numeric result. Only a completed review can report zero.

## Repository guide

The repository root is `petri/`. This index belongs at `petri/README.md`. All links use repository-relative paths.

| Repository location | Use it to |
|---|---|
| [petri/docs/requirements.md](docs/requirements.md) | Check scope, priorities and acceptance requirements. |
| [petri/docs/workflow.md](docs/workflow.md) | Walk through the proposed researcher interface and recovery actions. |
| [petri/docs/tech_stack.md](docs/tech_stack.md) | Understand the architecture, technology choices and service boundaries. |
| [petri/docs/data_model.md](docs/data_model.md) | Implement coordinates, revisions, corrections and consistent exports. |
| [petri/docs/development.md](docs/development.md) | Set up the Linux development workflow and cross-platform checks. |
| [petri/docs/windows_release.md](docs/windows_release.md) | Package or run `petri` on Windows 11 and do a quick smoke check. |
| [petri/docs/test_plan.md](docs/test_plan.md) | Trace requirements to tests and run the pilot. |
| [petri/docs/open_questions.md](docs/open_questions.md) | Identify pending decisions, evidence needed and working assumptions. |
| [petri/docs/roadmap.md](docs/roadmap.md) | Plan implementation in independently testable milestones. |
| [petri/datasets/dataset_agar/README.md](datasets/dataset_agar/README.md) | Review the AGAR microbial colony dataset structure, classes, and annotation schemas. |

## Development and delivery

Develop and test primarily on Linux. The end user runs `petri` on Windows 11 in any modern desktop browser (Edge, Chrome, or Firefox). Delivery can be a simple portable Windows bundle with a launcher shortcut (or a local checkout if convenient)—no formal installer, code signing, or locked-down OS configuration is required. Routine use should work locally without needing an internet connection.

The planned stack is React, TypeScript and React-Konva in the browser, with Python, FastAPI, Pillow and SQLite on the same computer. The service delivers the compiled interface and API from one loopback address.

## Maintaining the specification

The requirements define intended behavior. The data model defines its meaning across the interface, storage and reports. The test plan describes how to verify it. Engineering examples are proposals until implemented. When an open decision changes behavior, update its requirement and test together, then record the decision and evidence in the question register.
