# Review data and export contracts

[petri](../README.md) / `petri/docs/data_model.md`

This document defines the meaning of a review. The field names, example schema and storage layout are proposed. Keep these rules consistent across the browser, API, database and reports.

## Record identity

| Record | Required information |
|---|---|
| Project | Stable ID, name, storage schema version and timestamps |
| Plate | Stable ID, project ID, label, notes, original filename, managed file reference, SHA-256, recorded EXIF orientation and canonical dimensions |
| Review | Revision ID, parent revision if any, plate ID, save sequence, ROI, source, optional run ID, status, metadata snapshot and timestamps |
| Run | Job ID, image identity, input revision and sequence, ROI snapshot, module name and version, parameters, job state and immutable successful result |
| Marker | ID unique within its review, canonical center and origin derived from membership in the starting set |
| Correction | Stable operation ID, order, action, marker ID and before/after coordinates as appropriate |

A **revision** identifies a review branch. Save an initial ROI snapshot before requesting a simulation. A **save sequence** increases on each committed change within that branch. A **job ID** identifies one processing attempt. A filename, display label or file digest cannot stand in for a plate ID.

## Image coordinates

1. Copy imported bytes into managed storage and hash the unmodified bytes. Preserve the original filename as metadata. Reject failed decodes before registering a usable plate.
2. Read EXIF orientation and apply it once to the working pixels, including mirrored cases. Generate the display preview from that result. Remove the orientation instruction from derived images to avoid a second transform. See [Pillow ImageOps.exif_transpose](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html#PIL.ImageOps.exif_transpose).
3. Use the full-resolution oriented image as the canonical frame. Its top-left edge is `(0, 0)`. The first pixel center is `(0.5, 0.5)`. Positive x points right and positive y points down. Retain floating-point coordinates until rasterization.
4. Map canonical points to CSS pixels with the preview scale, viewport zoom and translation. Invert that same transform for input. Keep the device pixel ratio in the display renderer.

For a 4000 × 3000 image previewed at 1000 × 750, zoomed by 2 and translated by `(40, 20)` CSS pixels, `(1200, 800)` maps to `(640, 420)`. Inverting the transform must recover the canonical point. Test both directions independently.

### Region of interest

The first ROI type is `ellipse`. Store center `(cx, cy)`, positive semi-axes `rx` and `ry` and clockwise angle `angle_deg`. A circle has equal radii. Use a type tag so another geometry can be introduced later. Reject unsupported tags, non-finite values and any ellipse extending outside the image.

For a marker center `(x, y)`, convert the angle to radians and evaluate in the ellipse’s local frame.

```text
dx = x - cx
dy = y - cy
u =  dx * cos(angle) + dy * sin(angle)
v = -dx * sin(angle) + dy * cos(angle)
inside = (u / rx)**2 + (v / ry)**2 <= 1
```

Use the same numerical tolerance for boundary rounding in both implementations. Keep the acceptance tolerance for rendering separate from the inclusion rule. Reject invalid manual edits without moving the point. Keep out-of-ROI suggestions in the raw result, flag them and exclude them from the starting set. Require acknowledgement before completion.

## Review lifecycle

| Status | Meaning | Final count |
|---|---|---|
| `unstarted` | A plate exists without an active count. | `null` |
| `draft` | A manual review or accepted result can be edited. | `null` |
| `reviewed` | The researcher explicitly confirmed a saved result. | Nonnegative integer, including 0 |
| `unreviewable` | The researcher recorded that the image cannot be assessed. | `null` |

Keep job state and save state independent of these statuses. A failed job cannot clear a review. A successfully completed job produces a candidate, which still requires acceptance and review.

- A manual review starts with no markers. A simulated review starts with the eligible markers in the accepted fixture. Reserve `automated` for a future evaluated module. Source may be absent before a count starts.
- Freeze a completed or unreviewable revision, including the plate label and notes used for reporting. To correct it, create a child draft retaining the original starting set, applied corrections and source. A change in display label must leave historical reports unchanged.
- For a changed ROI or replacement run, preserve the previous branch and create a fresh draft with its own input snapshot. Never transfer corrections automatically across distinct inputs.
- A simulation retains its source even if every suggested point is replaced manually. A fresh manual review starts empty and has no run ID.

Confirming an outline saves a revision with status `unstarted`, the ROI snapshot and no source. Starting a manual count turns that revision into a `draft`. A simulation will start from the same point.

## Corrections and totals

Apply ordered operations by stable ID. An addition creates a fresh ID. A move changes only its coordinates. A removal deactivates the referenced point. Undo and redo change which operations apply. Persist the applied sequence so reopening reproduces the same state. Starting a new edit after undo clears the redo branch.

A save sends `keep` and `append`. The service keeps the first `keep` applied operations, appends the new ones, replays the result and rejects the whole save if any operation does not apply. Undo is a smaller `keep` with nothing to append. Redo appends the same operation again under its original ID. Undone operations are not stored, so redo is available only within the session that undid them.

Let `S` be the starting marker IDs and `A` the active IDs after replay. Net additions are the IDs in `A` absent from `S`. Net removals are the IDs in `S` absent from `A`.

```text
current = size(S) + net_added - net_removed = size(A)
final_count = current if status is reviewed, otherwise null
```

Removing a manual addition reduces `net_added`. Moving a suggestion preserves its identity and source. The totals describe corrections and cannot establish detector accuracy.

## Autosave and recovery

1. Commit a completed gesture to a pending queue. Serialize writes for each review. Include an expected sequence and a request ID that remains stable across retries.
2. In one transaction, recognize an identical retry before checking the expected sequence. Return the earlier receipt for an already committed request. Reject reused IDs with different content. Reject stale writes without changing the saved state.
3. Validate operations, write changes and advance the sequence together. Acknowledge only after commit. A late acknowledgement cannot mark a newer pending edit as saved.
4. On conflict, retain the local changes and offer reload or a separate recovered draft. On disk failure, retain pending work and offer retry. After abrupt termination, restore the latest complete commit.
5. Use local SQLite with write-ahead logging. Stage managed files before registering references. Detect missing originals on reopen. Keep workspace migrations and export schema versions independent. See [Windows backup and restore](windows_release.md#backup-and-restore).

## Export rules

Pin the selected revision and sequence before rendering. Check the original digest when resolving the image. Stop and identify the affected record when the source is missing or differs. Never silently switch to a newer draft.

| Output | Content |
|---|---|
| Printable report | Reviewed revisions only. Whole annotated image, label, status, source, count, review time and revision. Use the label and notes frozen with the revision and the same image as the PNG. Headings, status, source and date follow the interface language; the caption inside the image stays in English. Offer browser printing and Save as PDF. |
| PNG | Render the full oriented image at canonical resolution in Python. Draw the ROI and active markers. Show the source, status, revision and any confirmed final count in a strip below the photograph, so the image grows downward and canonical coordinates still apply. Mark drafts explicitly. Refuse an `unstarted` revision. |
| CSV | One row per selected plate with the chosen revision. Use UTF-8, comma separators, proper quoting and blank unavailable values. Preserve zero. |
| JSON | One versioned record per saved review with enough data to reproduce the overlay from the matching original. Use `null` for unavailable final counts. |

For an unstarted plate without a saved review, include its identity and status in the CSV and leave revision, source and count fields blank. JSON requires a saved review. Use UTC timestamps in structured exports. Omit selection handles, display filters, zoom, temporary hiding and local absolute paths. Make **Simulated** visible in printed and image output and use `simulated` in structured fields. An export cannot replace a backup of the original photographs.

### Matching example records

The following fictional data illustrate one completed simulation. The original has EXIF orientation 6. The dimensions shown are canonical and the digest is illustrative. The input snapshot is `r1`. Accepting the result creates `r2`. Two starting markers, one move, one removal and one addition leave two active markers.

```json
{
  "schema_version": 1,
  "app_version": "0.0.0-example",
  "project_id": "demo",
  "plate_id": "p1",
  "label": "Plate 01",
  "notes": "",
  "image": {
    "filename": "sample.jpg",
    "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
    "exif_orientation": 6,
    "width": 800,
    "height": 600
  },
  "revision_id": "r2",
  "parent_revision_id": "r1",
  "save_sequence": 4,
  "status": "reviewed",
  "source": "simulated",
  "reviewed_at": "2026-12-23T12:00:00Z",
  "roi": {"type": "ellipse", "cx": 400, "cy": 300, "rx": 250, "ry": 200, "angle_deg": 0},
  "run": {
    "id": "j1",
    "input_revision_id": "r1",
    "input_sequence": 1,
    "module": "fixture",
    "version": "1",
    "parameters": {"case": "two-points"}
  },
  "starting_markers": [
    {"id": "s1", "x": 300, "y": 300},
    {"id": "s2", "x": 450, "y": 350}
  ],
  "excluded_suggestions": [],
  "corrections": [
    {"id": "e1", "action": "move", "marker_id": "s1", "before": [300, 300], "after": [305, 300]},
    {"id": "e2", "action": "remove", "marker_id": "s2", "before": [450, 350]},
    {"id": "e3", "action": "add", "marker_id": "m1", "after": [500, 280]}
  ],
  "counts": {"start": 2, "net_added": 1, "net_removed": 1, "current": 2, "final_count": 2}
}
```

The first CSV row matches the JSON. The next two rows illustrate a reviewed zero and an unavailable result.

```csv
plate_id,label,revision_id,save_sequence,status,source,start,net_added,net_removed,current,final_count,reviewed_at
p1,Plate 01,r2,4,reviewed,simulated,2,1,1,2,2,2026-12-23T12:00:00Z
p2,Plate 02,r3,2,reviewed,manual,0,0,0,0,0,2026-12-23T12:10:00Z
p3,Plate 03,r4,1,unreviewable,,,,,,,
```

Replay must yield `s1` at `(305, 300)` and `m1` at `(500, 280)`. Compare IDs and positions as well as counts. A check of the total alone would miss the replacement of `s2`.

[Service operations](tech_stack.md#service-operations) · [Acceptance checks](test_plan.md)
