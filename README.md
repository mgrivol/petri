# petri

`petri` is a local web application for reviewing microbial colony counts in photographs of Petri dishes. The photograph stays on the workstation. The lab wants to reduce the time researchers spend counting while keeping every reported item visible and correctable.

**Project status** · Manual review works on Linux: import, dish outline, markers, autosave, completion, annotated image and printed report. CSV and JSON export, simulation and the Windows bundle are not implemented yet. The first milestone covers manual review and simulated results on Windows 11. A real detector requires separate evaluation.

## Intended assisted review

A typical session covers about five smartphone photographs. The [lab brief](docs/design/assisted_colony_review.md) defines the future workflow.

1. Open one dish photograph, confirm target species names and declare whether contamination is present.
2. Inspect the proposed dish ellipse.
3. Accept, adjust or draw the counting area.
4. Inspect the numbered, color-coded centers and suggested classifications.
5. Check the entire area, add, move, remove or reclassify points and explicitly complete the review.

The **reviewed target total** is the sum of counts for the named species. Report contamination instances and uncertain markers separately. Uncertainty leaves a visible warning and allows completion. Manual counting remains available. An unreviewable photograph has no final count. Only a completed review can report zero.

**The interface milestone uses unclassified markers.** Researchers place the outline manually, start from an empty set or a fixed simulation, correct points, save and export the chosen revision. Simulations are test data and must stay labeled after correction, reopening and export.

## Repository guide

Start with the [technical proposal](docs/design/colony_counting_pipeline.md) for the method and the [computer vision pipeline](docs/design/computer_vision_pipeline.md) for stage inputs, algorithms, failure handling and evaluation. The [research synthesis](docs/computer_vision_research_synthesis.md) reviews the evidence and alternatives.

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
| [Public datasets and evidence limits](docs/computer_vision_research_synthesis.md#73-public-datasets) | Interpret the local AGAR audit and phone-image references. Research datasets are outside Git. |

## Development and delivery

Develop and test primarily on Linux. The end user runs `petri` on Windows 11 in any modern desktop browser (Edge, Chrome, or Firefox). Delivery can be a simple portable Windows bundle with a launcher shortcut (or a local checkout if convenient)—no formal installer, code signing, or locked-down OS configuration is required. Routine use should work locally without needing an internet connection.

The planned stack is React, TypeScript and React-Konva in the browser, with Python, FastAPI, Pillow and SQLite on the same computer. The service delivers the compiled interface and API from one loopback address.

## Maintaining the specification

The requirements define intended behavior. The data model defines its meaning across the interface, storage and reports. The test plan describes how to verify it. Engineering examples are proposals until implemented. When an open decision changes behavior, update its requirement and test together, then record the decision and evidence in the question register.
