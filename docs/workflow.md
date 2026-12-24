# Researcher workflow

[petri](../README.md) / `petri/docs/workflow.md`

This is the intended review workflow. Control names are proposed. The initial trial should establish whether a new user can complete a review without memorizing shortcuts.

## Workspace

| Area | What stays visible |
|---|---|
| Plate list | Filename or plate label, review status and current selection. Distinguish duplicate names. |
| Viewer | Photograph, region of interest (ROI), marker overlay, selected tool and zoom. |
| Inspector | Current total, count breakdown, result source, save state and actions to complete or export. |

Allow the side panels to collapse. Keep the active plate, count, source, tool and save state visible when they do. Display **Simulated** beside the total for any review based on test data. Show progress separately from the review status.

The **EN | PT** switch in the header and on the project page changes the interface language at any time without affecting the open review. This document uses the English control names.

## Review a plate

1. **Open a project.** Launch `petri` (e.g., from a Windows shortcut or local launcher). Create a project or reopen one. Select photographs or drop them into the plate list. A failed import identifies the file and leaves the others available.
2. **Inspect the photograph.** Select a plate. Check orientation, fit the image and zoom around the pointer. Use **Display only** controls for brightness and contrast. Add an identifier or notes if useful.
3. **Fit the dish.** Move the circle and resize it. If perspective makes the dish appear oval, adjust the two axes and rotate the ellipse. Use **Reset to circle** to restore equal radii. Confirm the outline.
4. **Choose a starting point.** Choose **Count manually** for an empty review. Use **Run simulation** only to test the interface. Review the proposed result before opening it. An empty simulation still requires a review decision.
5. **Correct markers.** Select **Add**, **Move** or **Remove**. Check the overlay against the photograph. A marker counts once when its center falls inside or on the boundary. An invalid move restores the prior position. Undo reverses the last committed correction.
6. **Complete the review.** Check the source and total. Choose **Complete review** and wait for save confirmation. Explicitly confirm an empty review to report zero. If the image cannot be assessed, choose **Mark unreviewable** and optionally record why.
7. **Export.** Check the plate label and revision. Choose **Print report** to print it or save it as PDF, choose **Save annotated image** for a PNG, or select plates for CSV and JSON export. Repeat for the remaining plates. Use **Exit `petri`** to finish.

A researcher may inspect the image or switch plates between steps. `petri` must protect pending work before switching. A changed outline starts a fresh review after confirmation. Explain this consequence before applying the change and keep the previous review accessible.

## Reading the count

For a simulated review starting with 12 markers, the inspector should show the following values. Each row includes all previous edits.

| After action | Start | Added | Removed | Current |
|---|---:|---:|---:|---:|
| Open result | 12 | 0 | 0 | 12 |
| Remove two original markers | 12 | 0 | 2 | 10 |
| Add three markers | 12 | 3 | 2 | 13 |
| Move one marker | 12 | 3 | 2 | 13 |
| Remove one of the additions | 12 | 2 | 2 | 12 |

The final count remains blank until completion. The source stays **Simulated** even when the total returns to 12.

## Interaction conventions

| Action | Visible control | Proposed shortcut |
|---|---|---|
| Pan without editing | Pan | Hold Space and drag |
| Zoom | Zoom in or out | Mouse wheel |
| Temporarily inspect the image alone | Hide overlays | Hold H |
| Remove the selected marker | Remove | Delete |
| Reverse or repeat a correction | Undo or Redo | Ctrl+Z or Ctrl+Y |

Release temporary modes on key release or loss of focus. Restore the previous overlay state. Ignore editing shortcuts while a text field or dialog has focus. Preserve normal keyboard navigation. Distinguish suggestions with hollow circles and manual additions with plus signs. Use a separate selection outline.

## When something goes wrong

| Situation | Expected recovery |
|---|---|
| File fails to open | Show the filename, reason and next action. Keep other plates available. |
| Simulation fails or is cancelled | Retain the active review. Offer retry or manual counting. Never substitute zero. |
| Result arrives after the image or ROI changed | Identify the originating plate and revision. Leave the current review untouched. |
| Save fails | Keep the pending edits visible. Offer **Retry**. Warn before any action that would discard work. |
| Tab closes or the PC restarts | Relaunch and reopen the project. Show the last committed state and flag interrupted jobs. |
| Completed count needs correction | Start a new draft from the saved result. Keep the earlier report available under its original revision. |

[Count and revision rules](data_model.md) · [Pilot checks](test_plan.md)
