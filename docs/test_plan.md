# Verification and pilot plan

[petri](../README.md) / `petri/docs/test_plan.md`

These cases define how to verify the [requirements](requirements.md). Automated tests cover T14 and the manual parts of T02 to T09 on Linux; simulation, JSON, CSV and the Windows checks are still planned. Simulated results exercise the review workflow and provide no evidence of detection accuracy.

## Acceptance cases

Use synthetic images and fixed marker sets for repeatable checks. Use representative transferred photographs for format, performance and usability checks on the laboratory PC.

| Case | Requirements | Exercise | Pass condition |
|---|---|---|---|
| T01 | FR-01, NFR-01 | Launch `petri` on Windows 11 (and Linux in dev), launch a second time, close the browser tab, relaunch and exit. Repeat with a port collision. | One verified instance opens with all assets available locally. No unrelated service is opened and exit stops the local process cleanly. |
| T02 | FR-02, FR-05 | Import five valid files with two matching filenames. Include a corrupt file and an unsupported file in the same batch. Edit labels and notes, then reopen. | Five independent records survive. Errors identify individual files. A sixth valid image can be added. |
| T03 | FR-03, NFR-02 | Open asymmetric fixtures for all eight EXIF orientations, plus absent orientation. Add markers at known landmarks. Reopen and export. | Original digests match, canonical dimensions are correct and every landmark is within one canonical pixel. |
| T04 | FR-04, FR-06, NFR-02 | Pan, zoom, fit, reset, filter, resize and rotate repeatedly. Test a zero radius, a partly clipped ellipse and points on both sides of its boundary. | Filters affect only the photograph in the viewer. Geometry stays aligned. No accumulated scaling. Boundary points count. Invalid edits preserve prior state. |
| T05 | FR-07, FR-08, FR-09 | Disable processing and finish a manual review. Exercise simulation success, empty result, failure, cancellation and retry. Deliver a response after changing the ROI. | The manual path works. Old work remains available. Late results never replace it. All simulated results retain the label. |
| T06 | FR-10, FR-11, FR-12, FR-13 | Repeat the [12-marker example](workflow.md#reading-the-count), undo and redo, then branch after undo. Hide overlays, pan, enter text and change focus during a shortcut. | Totals follow 12, 10, 13, 13, 12. Each gesture takes one step. Navigation creates no edits. Hidden markers are protected. New edits clear redo. |
| T07 | FR-13, FR-14 | Compare unstarted, empty draft, failed job, reviewed zero and unreviewable. Correct a reviewed result and reopen its parent. | Only the confirmed empty review yields a final zero. The prior reviewed result remains reproducible. |
| T08 | FR-15, NFR-03 | Switch among five plates. Interrupt a write, fill the test disk, lose a save acknowledgement, retry the request and submit a stale sequence. | No partial state, duplicated edits or silent overwrite. Pending work remains available while the client is alive. Restart restores a complete commit. |
| T09 | FR-16, FR-17, NFR-07 | Export the [matching example](data_model.md#matching-example-records) after zooming into a corner and hiding overlays. Replay JSON and compare the PNG, print preview, PDF and CSV. | IDs, statuses, sources and totals agree. Print and PNG show the whole annotated image. Verify both marker centers. Zero and missing values remain distinct. |
| T10 | NFR-04, NFR-05 | Run the pilot task below on light and dark photographs. | The user completes the task unaided. Controls remain legible, keyboard focus visible and markers distinguishable by shape. |
| T11 | NFR-06 | Optional: run the performance experiment below if slowdowns appear. | Record measurements informally and investigate noticeable lag. |
| T12 | FR-15, NFR-03, NFR-07 | Back up, migrate and restore a disposable project. Repeat with a missing or modified original. | Restored reviews reproduce the original results. `petri` identifies the broken reference and prevents a misleading export. |
| T13 | FR-01, FR-02, NFR-01 | Inspect the listener, test rejected foreign origins and invalid workspace IDs, and submit a state change without its session token. | Service binds only to loopback. Invalid requests make no changes and expose no local files. |
| T14 | FR-18 | Start in a browser set to Brazilian Portuguese, switch language and reload. Switch during a review with undone edits, unsaved notes and an error on screen. Print a report and export the image in both languages. Enter an outline value with a decimal comma. | The first language follows the browser and the choice survives a reload. Edits, redo and notes are kept, and visible messages change language. The report is translated and the PNG is identical in both languages. |

## Test layers

- **Vitest and pytest** share point, ellipse, transform, correction and count fixtures. Include a non-circular ROI rotated by 90 degrees to catch swapped axes.
- **pytest and HTTPX** verify job transitions, version conflicts, retries, invalid input, restoration and exports in isolated workspaces.
- **Playwright** exercises the production browser workflow on Linux during development.
- **Manual Windows 11 smoke check** covers launching the portable bundle, printing, offline launch, and persistence on Windows 11. See the [Windows 11 smoke-test checklist](windows_release.md#windows-11-smoke-test-checklist).

## Performance experiment

| Synthetic image | Visible markers | Purpose |
|---|---:|---|
| 4 MP | 150 | Small workload |
| 12 MP | 1,000 | Comparison across builds |
| 24 MP | 3,500 | Stress case |

First measurements, 23 December 2026, Linux, headless Chrome, 1440 × 900 window, 1.2 MP synthetic plate, 95th percentile frame interval while zooming:

| Markers | GPU rendering | Software rendering |
|---:|---:|---:|
| 0 | 17 ms | 22 ms |
| 1,000 | 17 ms | 31 ms |
| 3,500 | 24 ms | 45 ms |

`frontend/e2e/performance.spec.ts` repeats this. It uses a smaller image than the table above, so the 12 MP and 24 MP cases remain to be measured.

Record hardware, Windows build, browser version, device pixel ratio, viewport, image size and application commit. Measure time to first interaction, the 95th percentile of pan and zoom frame intervals, the 95th percentile of click-to-paint latency and memory before and after repeated five-image cycles. Use the same gestures and cycle count across builds.

At the middle load, investigate frame intervals above 22 ms or edit latency above 50 ms. These exploratory values guide profiling. The laboratory workload and release thresholds remain [open](open_questions.md). Check marker drawing, hit testing and retained image buffers separately before changing the renderer.

## Pilot task

Give a first-time researcher five representative images and one known simulation case. Ask them to complete a manual review, correct the simulation, identify the two sources, reopen a saved plate and print its report. Observe without coaching. Record completion time, mistaken edits, uncertainty about save state and any confusion between a zero and an unavailable count.

Treat a mistaken simulation label, a lost review or a mismatched report as a release blocker. Link any failed case to a reproducible issue, fix and rerun it on the candidate build.

## Test record

Copy this table into each test run or release issue.

| Field | Entry |
|---|---|
| Build, commit and artifact checksum | |
| Date, tester and environment | |
| Fixture set and workload | |
| Case IDs and pass, fail or blocked status | |
| Expected and observed result | |
| Measurements and supporting evidence | |
| Issue, owner and retest result | |
| Release decision and unresolved risks | |
