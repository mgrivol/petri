# Product requirements

[petri](../README.md) / `petri/docs/requirements.md`

## Confirmed constraints

| Topic | Constraint |
|---|---|
| Audience | Internal researchers without specialist IT training. All routine actions must be available through the interface. |
| Environment | Linux development; end user runs on Windows 11. Standard personal desktop setup—no locked-down OS configurations, managed-workstation policies, or formal installer/signing constraints. |
| Delivery | Local web application opened in the user's default modern browser (Edge, Chrome, or Firefox). Works locally offline once built or unpacked. |
| Input | Smartphone photographs transferred to the workstation. The physical dishes are circular. |
| Workload | About five plates per sitting. This guides usability testing and imposes no file limit. |
| Outcome | A reviewed marker count in the interface milestone. The lab's [classified review](design/assisted_colony_review.md) calls for a target total by species, separate contamination and an explicit uncertain count. |
| Governance | Preserve the basis of each result. The laboratory has no current requirement for regulatory signatures or formal audit trails. |

## Interface milestone

The following requirements define acceptance for the first milestone. The working assumptions are one photograph per plate, one region of interest (ROI) per review and JPEG/PNG input. [Open decisions](open_questions.md) identify what could change after inspecting real files.

### Open and inspect

| ID | Required behavior |
|---|---|
| FR-01 | Start easily on Windows 11 (e.g., via a shortcut or simple launcher) and open the user's browser when `petri` is ready. Provide a visible exit action and handle repeated launches safely. |
| FR-02 | Create or reopen a local project. Import one or more JPEG or PNG files by picker or drop. Show each filename, review state and active selection. Explain failures per file and retain successful imports. |
| FR-03 | Preserve the original bytes and record their SHA-256 digest. Apply EXIF orientation once, including reflection. Align the preview, saved points, processing input and export. |
| FR-04 | Provide cursor-centered zoom, pan, fit, 1:1 and reset. Label brightness and contrast **Display only**. Changing the view must leave image data and counts unchanged. |
| FR-05 | Use the filename as the initial label. Allow a plate identifier and notes. Assign independent internal IDs even when filenames coincide. |

### Select and start

| ID | Required behavior |
|---|---|
| FR-06 | Move and resize a circle, adjust its axes independently, rotate the resulting ellipse and reset to a circle. Explain why a degenerate or partly out-of-image ROI cannot be confirmed. |
| FR-07 | After ROI confirmation, allow manual counting from an empty set or an explicit simulation request. Manual review must work when processing is unavailable. |
| FR-08 | Show job state, cancellation and retry. Keep the interface responsive. Label simulated results **Simulated** (**Simulado** in Portuguese) in the workspace, history and every output. |
| FR-09 | Bind each run to the image, saved revision, ROI and parameters. A new ROI or replacement run opens a separate review. Preserve prior work and prevent late responses from replacing it. |

### Review

| ID | Required behavior |
|---|---|
| FR-10 | Provide visible tools to add, remove and move a marker. Show the active tool. Keep navigation separate. Accept a marker when its center is inside or on the ROI. |
| FR-11 | Allow persistent and temporary overlay hiding. Disable marker edits while hidden. Offer size and opacity controls and distinguish manual additions from suggestions by shape and color. |
| FR-12 | Preserve the initial marker set separately from corrections. Support multi-step undo and redo within the active review. Commit one edit per completed gesture. Exclude display changes. |
| FR-13 | Show the starting count, net additions, net removals and current total. Require explicit completion before displaying a final result. Preserve earlier completed revisions when making corrections. |
| FR-14 | Distinguish a reviewed zero from an unstarted review, job failure or unreviewable photograph. Allow an optional explanation for an unreviewable image. |

### Save and report

| ID | Required behavior |
|---|---|
| FR-15 | Save completed edits automatically. Show saving, saved and failed states. Retain pending edits for retry after a failed write. On restart restore the last committed state. |
| FR-16 | Print a reviewed plate with the full annotated photograph, identifier, source, final count, revision and review date. Support the browser’s Save as PDF option. |
| FR-17 | Export a full-resolution annotated PNG, one versioned JSON record per saved review and one CSV summary for selected plates. Preserve source, status and revision. Represent missing final counts as blank CSV cells and JSON `null`. |

### Language

| ID | Required behavior |
|---|---|
| FR-18 | Offer the interface and the printed report in English (US) and Brazilian Portuguese. Start in the browser's language, or English if it is neither. Provide a visible switch and remember the choice in that browser. Switching must not change the review, pending edits or view. The caption in the annotated PNG, exported file names and structured fields stay in English. |

### Quality requirements

| ID | Acceptance condition |
|---|---|
| NFR-01 | Complete import through print preview locally without requiring an internet connection on Windows 11 (and Linux during development). Bundle interface assets and keep images local. |
| NFR-02 | Known points stay within one canonical pixel of their expected location after transformations, reopen and export. |
| NFR-03 | An interrupted save leaves a complete committed state. A retry must never duplicate an edit. Unacknowledged work can be lost after abrupt termination. |
| NFR-04 | A first-time researcher can complete the pilot task using visible controls without developer assistance. Record time and errors. |
| NFR-05 | Provide keyboard navigation, visible focus, labeled controls and distinct marker shapes. Keep controls legible on light and dark images across typical desktop display scaling settings. |
| NFR-06 | Keep pan, zoom and marker editing responsive on typical desktop hardware; measure load time, edit latency and memory informally if slowdowns appear. |
| NFR-07 | Retain image identity, software version, ROI, source, timestamps, original markers and corrections. Include processing version and parameters when applicable. Reproduce each report from a saved state. |

## Classified review

These requirements describe future behavior agreed in the [lab brief](design/assisted_colony_review.md). They extend FR-01–18 and NFR-01–07 for classified reviews only. They add no detector, automatic outline or required field to the interface milestone. A manual classified review uses the same palette and completion rules as an assisted one.

| ID | Required behavior |
|---|---|
| FR-19 | Before analysis, confirm distinct target species names by entry or explicit selection. Derive the species count from those names. Record contamination present separately as yes or no. Preserve both inputs per analysis. A suggested name has no effect until selected. |
| FR-20 | Propose a dish ellipse, allow acceptance, adjustment or manual drawing after a failed fit, and preserve both proposal and confirmed ROI. Require a valid confirmed ROI before proposing markers. |
| FR-21 | Return individual centers with one proposed class each. Show a numbered overlay and palette with text and live counts for each named target, one **Contamination** class and **Uncertain**. For classified markers, use color and a text key for class and shape for origin. Flag discrepancies with the declaration without changing suggestions. |
| FR-22 | Inspect the whole ROI. Select a class and click once to add. Move, remove or reclassify by ID. Preserve number and position on reclassification. Support undo and redo for all four edits. No contour editing, group weights or dedicated split and merge actions are needed. |
| FR-23 | Count each eligible active center once. Sum named species for the target total. Report contamination and uncertainty separately. Recompute on every change and show a nonblocking warning with the uncertain count while positive. Require explicit completion even for zero targets. |
| FR-24 | Bind proposals to saved inputs, settings and versions. Preserve original centers and labels. Changing the ROI, plate declarations or run starts a separate review. Protect older revisions from late results. Offer manual entry after a failure or cancellation. |
| FR-25 | Reproduce numbered markers and labels on reopen, in PNG and print, and through JSON replay. Keep source, category counts, target total and warning consistent across [classified exports](data_model.md#classified-exports), including the CSV summary. Preserve original inputs and ordered corrections. Keep older unclassified reviews interpretable. |
| NFR-08 | Before enabling real assistance, compare manual and assisted review against independent local references under [Q12](open_questions.md#separate-scope-decisions). Require agreed reviewed accuracy, coverage, time savings and offline recovery. Include failed attempts and fallback. |

See [T15–T21](test_plan.md#classified-review-cases) and the [proposed evaluation](design/computer_vision_pipeline.md#evaluation-and-release-decision). Measurements, error limits and the particular algorithms remain subject to evidence.

## Priorities after the baseline

| Priority | Scope and condition |
|---|---|
| Should | Add HEIC/HEIF if routine transfers require it. Promote this to a pilot prerequisite if researchers would otherwise need repeated manual conversion. |
| Should | Evaluate a polygon tool if ellipses routinely fail. Consider previous/next shortcuts, an inspection grid and remembered display preferences after observing users. |
| Could | Bulk selection, confidence highlighting, additional image formats and unattended PDF generation require a demonstrated use case. |
| Deferred | Density, concentration, count cutoffs, sector estimates, categories beyond FR-21, calibrated measurements and multiple dishes per photograph require separate requirements. |
| Outside this milestone | Detector development and validation, high-volume queues, shared servers, user accounts, regulatory workflows and a plugin system. |

See the [test plan](test_plan.md) for acceptance cases and the [review workflow](workflow.md) for user interactions.
