# Implementation roadmap

[petri](../README.md) / `petri/docs/roadmap.md`

The sequence below prioritizes a working manual review on the target workstation. Each milestone ends with an observable result. Dates and staffing remain unassigned.

## M0. Check the main risks

- [ ] Collect a few representative smartphone photographs. Record findings for [Q01, Q03 and Q04](open_questions.md#before-the-first-windows-trial).
- [x] Establish the Linux scaffold and locked dependencies.
- [x] Build a minimal viewer with one asymmetric image, an adjustable ROI and a marker. Verify it runs cleanly on Linux.
- [ ] Smoke-test launching on Windows 11.
- [x] Check basic rendering responsiveness with synthetic markers.

**Exit criterion** · A known landmark stays aligned in the viewer. Record any unsupported routine image formats and the work needed before the pilot.

## M1. Complete a manual review

- [x] Import several photographs, retain their originals and open the active plate.
- [x] Implement ROI confirmation, manual markers, count breakdown, undo and redo.
- [x] Add autosave, recovery, completed revisions, reviewed zero and unreviewable status.
- [x] Render an annotated PNG and print preview from a saved revision.

**Exit criterion** · A researcher can finish a manual count, restart `petri` and reproduce the annotated result without any processing module.

## M2. Verify corrections and reporting

- [ ] Add deterministic simulation fixtures, cancellation, retry and stale-result handling.
- [ ] Preserve original suggestions and record applied edits separately.
- [ ] Complete versioned JSON, multi-plate CSV and simulation labeling across outputs.
- [x] Exercise interrupted writes, duplicate requests, changed ROIs and corrections to completed reviews.

**Exit criterion** · The [example review](data_model.md#matching-example-records) replays to the expected marker IDs and coordinates. The print view, PNG, JSON and CSV agree. An old job cannot alter a newer review.

## M3. Package and try on Windows 11

- [ ] Resolve open usability/reporting questions ([Q05, Q06, Q07, Q10](open_questions.md#before-pilot-sign-off)) or accept working assumptions.
- [ ] Package a portable Windows 11 bundle and complete the [Windows 11 smoke-test checklist](windows_release.md#windows-11-smoke-test-checklist) along with the [acceptance cases](test_plan.md#acceptance-cases).
- [ ] Try a five-image session on Windows 11. Note usability issues, any noticeable lag and export compatibility.
- [ ] Fix blocking defects and recheck on Windows 11.

**Exit criterion** · The end user can launch, review, export, reopen and recover projects locally on Windows 11 without extra setup.

## After the pilot

Review [Q11 through Q13](open_questions.md#separate-scope-decisions) against observed needs. Keep real detection as an independently evaluated project. Preserve the manual route and deterministic interface tests when integrating any future processing module.
