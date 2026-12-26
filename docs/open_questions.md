# Open questions and decisions

[petri](../README.md) / `petri/docs/open_questions.md`

Questions Q01 through Q13 track project assumptions and decisions. Open items have a working assumption so development can continue. Closed items are recorded in the decision log below.

## Before the first Windows trial

| ID | Question | Suggested owner and evidence | Working assumption |
|---|---|---|---|
| Q01 | Which files reach Windows after normal smartphone transfer? | Researcher supplies unmodified transferred examples from each phone type. Record formats, dimensions, byte sizes and orientation metadata. | Support JPEG and PNG. If routine files arrive as HEIC/HEIF, validate a decoder before the pilot. |
| Q03 | Which physical boundary defines the ROI, and does one ellipse cover it? | Have researchers independently mark the intended ring on uncropped photographs. Compare the visible surface, inner edge and outer rim, including peripheral centers, oblique views and clipped rims. | One dish per image and a researcher-confirmed, contained ellipse. Touching the frame is allowed. Extending beyond it fails FR-06. [AGAR examples](computer_vision_research_synthesis.md#23-working-assumptions-and-evidence-available) show frame contact in 5000 and peripheral colonies in 1000 and 12000. No physical ring is assumed. |
| Q04 | How many markers must remain responsive? | Researchers estimate typical and high counts. Developer compares representative files against the synthetic cases in T11. | Five images per session for testing. No fixed marker or image-count ceiling. |

## Before pilot sign-off

| ID | Question | Suggested owner and evidence | Working assumption |
|---|---|---|---|
| Q05 | When does the whole image become unreviewable? Are specific reason codes needed? | Researchers adjudicate examples with obscured points, unresolved groups, clipped areas and inadequate detail. | Individual Uncertain markers never block completion. A researcher can record the plate as unreviewable with an optional reason and no final counts. Impose no numerical cutoff. |
| Q06 | Which report layout and interchange format work for the lab? | Review print and import CSV with the usual analysis tool. Check identifiers, notes, dates, zeroes, variable target lists and quoting. | One summary row per plate, annotated PNG, browser print and a replayable JSON record. Preserve the [classified breakdown](data_model.md#classified-exports) when applicable. |
| Q07 | Which performance limits are acceptable? | Developer and user review T11 results or observed delays if slowdowns appear. | Treat the proposed timing values as informal profiling triggers rather than hard gates. |
| Q10 | Which terminology do researchers expect? The languages are settled in D06. | Researchers review the controls, simulation warning and report headings in both languages. | The English and Portuguese texts in `frontend/src/i18n/` are drafts. |

## Separate scope decisions

| ID | Question | Evidence required before expanding scope |
|---|---|---|
| Q11 | Beyond the agreed species, contamination and uncertainty counts, are density, concentration, measurements or other outputs required? | A concrete reporting need and agreed definitions from the researchers. The classified counting decision is recorded below. |
| Q12 | What evidence would justify enabling real fitting or marker proposals? | Agree on error, abstention, coverage, time and resource limits before final testing. Require a versioned interface, independent references, [manual comparison](design/computer_vision_pipeline.md#evaluation-and-release-decision), artifact provenance and offline recovery. Simulations provide no accuracy evidence. |
| Q13 | Would users benefit from polygon editing, bulk tools or a custom renderer? | Repeated outline failures, observed editing bottlenecks or measured rendering cost. Decide each feature independently. |

## How to close an item

Record the question ID, date, decision, responsible person and evidence. Update the affected [requirement](requirements.md), [test case](test_plan.md) and any changed data or deployment contract in the same change. Move closed items to the log below. Implementation decisions without a question use Dxx.

## Decision log

| ID | Date | Decision | Evidence | Affected documents |
|---|---|---|---|---|
| Q00 | 2026-12-23 | Develop on Linux and deliver a local web application to run on Windows 11. | Project platform and audience constraints | [Development](development.md), [Windows release](windows_release.md) |
| Q02, Q08, Q09 | 2026-12-23 | Relax Windows OS constraints: no locked OS/browser configurations, hardware inventory, admin/standard-user split, formal installer, code signing, or enterprise backup/retention policy. Use a simple portable Windows 11 bundle (or local run) with any modern browser and local user-folder storage. | Project is a lightweight/toy project rather than an enterprise deployment. | [Requirements](requirements.md), [Windows release](windows_release.md), [Development](development.md), [Test plan](test_plan.md), [Roadmap](roadmap.md), [Tech stack](tech_stack.md) |
| D01 | 2026-12-23 | Save edits as a number of applied operations to keep plus operations to append. | Undo, redo and branching replay correctly, and repeated requests are recognized, in the service and browser tests. | [Data model](data_model.md), [Tech stack](tech_stack.md) |
| D02 | 2026-12-23 | Draw all markers in one shape instead of one node each. | 1,000 markers stay near 17 ms per frame with GPU rendering. | [Tech stack](tech_stack.md), [Test plan](test_plan.md) |
| D03 | 2026-12-23 | Use Node 24 and Python 3.14, keep TypeScript on 5.x, add openapi-fetch and keep browser tests in `frontend/e2e/`. | Declared package requirements; Playwright resolves its packages from `frontend/`. | [Development](development.md), [Tech stack](tech_stack.md) |
| D04 | 2026-12-24 | Put the PNG caption in a strip below the photograph, in ASCII and without the plate label. | A strip covers no colonies and leaves canonical coordinates unchanged. Pillow's built-in font lacks characters such as é, ñ and ß; the printed report shows the label. | [Data model](data_model.md) |
| D05 | 2026-12-24 | Print the service-rendered PNG inside an HTML report instead of drawing the overlay again in the browser. | The browser test finds the same bytes in the report and the export. | [Data model](data_model.md), [Tech stack](tech_stack.md), [Workflow](workflow.md) |
| D06 | 2026-12-24 | Offer the interface and printed report in English (US) and Brazilian Portuguese, starting in the browser's language. Keep the PNG caption and the service's messages in English; the interface translates problems by their code. | Project request. Pillow's built-in font lacks some Portuguese characters (see D04). Browser tests cover switching, the report and identical images. | [Requirements](requirements.md), [Test plan](test_plan.md), [Workflow](workflow.md), [Data model](data_model.md), [Tech stack](tech_stack.md), [Development](development.md) |
| Q11 (categories) | 2026-12-25 | For future assisted review, count targets by researcher-supplied species name and group all contamination together. Report uncertain markers separately and flag them without blocking completion. The interface milestone is unchanged. | The project owner specified the [lab workflow](design/assisted_colony_review.md). Its 14-marker example yields 12 targets, one contamination instance and one unresolved point. | [FR-19–25](requirements.md#classified-review), [workflow](workflow.md#classified-review), [data and exports](data_model.md#classified-reviews), [T15–T21](test_plan.md#classified-review-cases) |
| D07 | 2026-12-25 | Align the proposed assistance with the lab's two review steps. Confirm a proposed or manually drawn ellipse, then edit numbered centers by adding, moving, removing or reclassifying. Keep masks internal. Preserve declarations and flag discrepancies without changing proposals. | The [lab's correction cases](design/assisted_colony_review.md#correcting-the-overlay) cover adjacent objects, duplicates and incorrect labels with these four operations. Method selection and release remain open under Q12. | [Proposal](design/colony_counting_pipeline.md), [pipeline](design/computer_vision_pipeline.md), [service](tech_stack.md#classified-review-boundary), [roadmap](roadmap.md#after-the-pilot), [Windows](windows_release.md#future-classified-review) |
| D08 | 2026-12-25 | Keep the existing ASCII strip for unclassified PNGs (D04). Plan an English legend with verbatim names and bundled font coverage for classified PNGs. Use a versioned breakdown to distinguish the target total from all active markers. | The lab requires every category to be identifiable on export. D04 records character limitations and D05 requires the report to use the same image. The proposed CSV encoding remains open to review under Q06. | [FR-25](requirements.md#classified-review), [exports](data_model.md#classified-exports), [T20](test_plan.md#classified-review-cases), [packaging](windows_release.md#future-classified-review) |
