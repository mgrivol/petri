# Computer vision pipeline for developers

[Technical proposal](colony_counting_pipeline.md) · [Lab workflow](assisted_colony_review.md) · [Review contract](../data_model.md#classified-reviews)

**Scope** · Proposed experiments and service boundary for classified review after the [interface pilot](../roadmap.md). The methods below are hypotheses. Use a separate research environment for evaluation. Enabling real processing in routine use depends on [Q12](../open_questions.md#separate-scope-decisions).

## Inputs and outputs

Use two read-only operations. The service resolves opaque image IDs, verifies the original digest and supplies full-resolution pixels after EXIF orientation exactly once. The browser owns the view. Neither processor sees working edits, zoom, filters or filesystem paths from the browser.

| Operation | Frozen input | Candidate output |
|---|---|---|
| Locate dish | Plate and image identity, canonical dimensions, request ID and fit settings | Proposed ellipse, fit diagnostics and method version, or a reason no reliable fit was found |
| Propose markers | Same image identity, saved input revision and sequence, confirmed ROI, ordered target IDs and names, contamination declaration, settings and job ID | Immutable run with individual centers, proposed classes, exclusions, warnings and provenance |

The service records the proposed outline separately from the confirmed ellipse. Acceptance of a marker run opens a new draft. Only the researcher can complete it. [Job lifecycle](../tech_stack.md#classified-review-boundary) and [replay rules](../data_model.md#classified-reviews) also apply to an empty successful result.

## 1. Locate and confirm the dish

1. Reduce an oriented working copy with a recorded uniform scale. Extract edge contours. Fit a circle as the frontal control. Fit ellipse candidates with random sample consensus (RANSAC) to limit the effect of writing, holders and broken edges.
2. Rank by angular coverage of inliers and robust perpendicular residual relative to dish size. Inspect competing concentric rings. A low residual on one short arc is insufficient. Develop rejection limits on independent manual outlines in the development set.
3. Restore the center and semi-axes to canonical pixels and convert the angle to the shared clockwise convention. Validate containment with the [ROI rule](../data_model.md#region-of-interest). With weak coverage, competing fits or an invalid ellipse, explain the failure and offer manual drawing. Never silently shrink a fit to make it valid.
4. Wait for the researcher to accept, move, resize, rotate or draw the outline. Save confirmation before starting analysis. If no defensible ellipse fits, retain the photograph without a count.

**Q03 remains open.** Have readers identify the intended ring on uncropped examples before judging fit quality. Record clipped rims and peripheral centers. The service must use the confirmed ellipse even when it differs from the fit.

## 2. Propose centers inside the confirmed ROI

Work on a rectangular crop enclosing the ellipse with context up to the image edges. Estimate background from the interior. Preserve peripheral evidence and the original pixels under writing or glare. A hard rim cut, a black exterior or inpainting can erase or manufacture candidate evidence.

**Classical baseline.** The [exploratory samples](../computer_vision_research_synthesis.md#exploratory-observations-from-the-earlier-proposal) show both bright and dark objects. Start with the distance in Lab color space from the local median background. Compare a threshold relative to local background variation with global Otsu on the same distance map. Label connected components. Use the interior point farthest from the component boundary as the first center. Where several distinct peaks support neighbors, compare seeded watershed with leaving the component intact. Retain either the resulting centers or the original center. Flag ambiguous groups for inspection without guessing how many objects they contain. Record scales, connectivity, peak spacing and tie rules.

**Learned comparison.** Use box midpoints from one detector without mask refinement. The [reuse study](../research/deep-research_agent-3.md) suggests testing the WFSR detector alone, with NOVA as a CPU fallback. Verify artifact provenance, permitted use, preprocessing and offline resource cost before relying on either. Compare a single resized crop and overlapping tiles with the same weights. Evaluate training on tiles separately if needed. Consider a point model if boxes are too costly to label. Add internal instance masks only for a measured separation problem.

### Restore coordinates and remove duplicates

For each view record its canonical top-left edge `(x0, y0)`, actual resize factors `(sx, sy)` and model padding `(px, py)`. Decode outputs into continuous model pixel-edge coordinates first. Convert any integer pixel indices to centers once.

```text
x = x0 + (x_model - px) / sx
y = y0 + (y_model - py) / sy
```

For example, a view at `(400, 200)` scaled by 0.5 with padding `(8, 16)` maps `(108, 66)` to `(600, 300)`. Restore floating-point centers before clipping boxes or testing membership. The first canonical pixel center is `(0.5, 0.5)`.

- Discard padding artifacts. Retain raw outside-ROI suggestions as exclusions and require their acknowledgment per the review contract. Include boundary centers. An exterior point must never suppress an eligible point.
- Reconcile duplicate observations of the same object across overlapping views before classification. Start with one-to-one pairing in shared areas using box overlap and center distance. Prefer the observation with more image context, then score and stable view order. Prevent chains from merging separate neighbors. Keep view IDs and suppression reasons.
- Record any artifact rejection and its reason before assigning stable IDs to retained centers. Treat ambiguous evidence such as writing over a possible object as a reason to inspect it. Test shifted seams, close pairs, rotated ellipses, border points and dense fixtures exceeding detector and evaluator limits. Record truncation at each stage.

## 3. Propose a class for each center

Separate evidence for **where** a point belongs from evidence for **what** it represents. Every retained center gets exactly one proposed class. This is assignment within the researcher's palette. The system never identifies a new species from a free-text name.

| Available evidence | Proposed class |
|---|---|
| Location only, unsupported target set, conflicting evidence or obscured appearance | `uncertain` |
| Supported model and unambiguous evidence for one explicitly mapped target | `target(target_id)` |
| Supported evidence for a contamination instance | `contamination`, regardless of the declaration |

First establish which assignments readers can make consistently on independent photographs. If a target lacks reliable examples, keep its label available to the researcher and withhold automatic assignments for unsupported palettes. Compare two conditions on identical points.

1. **Manual assignment control.** Start all points as Uncertain. Measure how many labels readers can resolve and how long that takes.
2. **Assisted assignment.** Start with regularized multinomial logistic regression on local color and texture around each center relative to its surroundings. Use independently labeled examples, including contamination. Calibrate scores on separate development groups. Freeze the minimum score and margin over the next class before testing. Record the model's class map and the explicit mapping to this plate's target IDs.

Keep a center Uncertain if the target set lacks support, the best class has no valid mapping or the score or margin fails. Never silently choose the next available name. Even one declared target needs evidence. An unknown appearance is insufficient evidence of contamination. A classifier failure is a failed run, distinct from deliberate abstention.

Compare the declaration with the presence of eligible proposed contamination markers in both directions. Show a mismatch beside the overlay without modifying any prediction. Preserve the original discrepancy and distinguish it from the live one after edits. The separate Uncertain warning follows the live count and never prevents completion.

## 4. Hand off to review

Persist the image and input snapshot, method and model identifiers, artifact digest if applicable, transforms, parameters, class mapping, diagnostics and immutable result. Reject malformed or stale results. Handle cancellation, interruption and retry through the [service lifecycle](../tech_stack.md#simulation-boundary). On failure offer a fresh manual classified draft or retry. Keep earlier revisions accessible.

Show numbered points with a color and text key. Inspect the entire ROI, including areas without suggestions. A missed neighbor needs a point, a duplicate needs removal and a wrong label needs reclassification. Preserve point identity on moves and reclassification. Support undo and redo for all four edits.

Derive counts by [replay](../data_model.md#classified-reviews). Count each eligible active ID once in its current class. Sum named species for the target total and show contamination and uncertainty separately. Only explicit completion freezes the result, including a possible target zero. An unreviewable image has no final count. Export from the saved snapshot without running inference again.

## Evaluation and release decision

**Reference.** Collect representative unmodified transfers and a separate challenge set. Include empty, contamination-only, mixed, dense, tilted, clipped, low-contrast and obscured examples. Two readers independently mark the intended ellipse, centers, labels and reviewability without predictions. Adjudicate disagreements, preserve unresolved areas and specify where an exact reference is unavailable. Keep every view, crop and tile of one physical dish together. Separate development, calibration and untouched test groups before tuning. Check repeated sessions, devices and prior training exposure.

**Evidence limits.** [AGAR and public phone boxes](../computer_vision_research_synthesis.md#73-public-datasets) can test localization and transfer. Box centers are proxies. Public categories cannot establish the lab's assignments. Keep defects separate, check orientation against labels and exclude missing counts such as AGAR `-1` from numerical scoring. Neither fixtures nor corrections to the candidate under test supply independent truth.

| Comparison | Hold fixed | Report |
|---|---|---|
| Circle, ellipse and manual fit | Independent outline and reference centers | Area intersection over union, peripheral exclusions, failures, acceptance without edits and adjustment time |
| Classical, crop and tile centers | Same confirmed ROI and independent points | Precision, recall, matched distances, duplicates, missed neighbors, empty-plate false positives and cap hits |
| Class assignment | Same centers, then full proposed and reviewed overlays separately | Confusion by named target and contamination, abstention rate, wrong assignments among assigned points, missed and extra instances |
| Counts | Same adjudicated support | Per-plate absolute error and signed bias for each target, their sum and contamination. Report uncertain counts, unresolved references, failures and coverage separately |
| End-to-end review | Same tasks, palette and independent references | Time from opening to saved decision, residual errors, gross edits by type, waits, retries, abandoned runs and manual fallback |

Match centers **without using class**. Set a distance tolerance from reader variation on development data. Maximize one-to-one matches within tolerance, then minimize total distance. Score labels on those pairs and report unmatched points by class. A swapped pair can preserve every total. The one-pixel transport check is separate.

For matched points with known reference labels, report the fraction given a definite label and the error rate among those assignments. With no assignments, the error rate is undefined. Count abstentions explicitly. Use exact plate errors only where the reference supports them. Report the fraction of all assigned plates that reach a verified result.

Counterbalance manual and assisted reviews by reader and plate, limiting repeat exposure. Keep failures in the assigned arm. Report paired differences with uncertainty by independent dish and reader, stratified by acquisition, density, rim proximity and artifacts. Time a typical five-image session offline on Windows 11, including cold load, peak memory and cancellation.

Before opening the holdout, agree with the lab on reviewed error limits, acceptable unresolved and failure rates, critical subgroups, useful time saving and workstation limits. Archive the split, reference versions, settings, software versions, per-plate outcomes and recovery checks. Record the decision under Q12. With missing criteria or inconclusive evidence, retain manual review. [Acceptance cases](../test_plan.md#classified-review-cases) · [Detailed evaluation methods](../computer_vision_research_synthesis.md#10-experimental-evaluation-and-validation-plan)
