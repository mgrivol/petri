# Technical proposal for assisted colony review

[Lab brief](assisted_colony_review.md) · [Developer pipeline](computer_vision_pipeline.md) · [Research evidence](../computer_vision_research_synthesis.md)

**Decision to test.** Can researchers verify a photograph faster if they start with an editable dish outline and numbered, classified points? Compare against manual review with the same categories and controls. The result must still be correct at individual locations. A missed target and a false marker can cancel in the total.

This is a proposal for existing smartphone photographs. The [interface milestone](../requirements.md#interface-milestone) covers manual review and fixed simulations. No vision method has been selected for release.

## What the researcher gets

1. **Load one dish.** Confirm the distinct target species names and declare whether contamination is present. These inputs define the palette and consistency checks. They supply no instance labels or quotas.
2. **Locate the dish.** The local service proposes a circle or rotated ellipse.
3. **Confirm the area.** Accept, adjust or draw the ellipse. Only this confirmed region of interest (ROI) determines which centers count.
4. **Inspect the proposals.** Each point has a number, color and label drawn from the named targets, **Contamination** or **Uncertain**. Flag discrepancies with the declaration and preserve the evidence.
5. **Review the entire ROI.** Add, move, remove or reclassify points, with undo and redo. Complete explicitly or record the image as unreviewable. Manual entry remains available if either processing step fails.

The **reviewed target total** is the sum across named species. Show contamination instances and uncertain markers separately. In the [lab example](assisted_colony_review.md#how-counts-change), 14 markers yield 12 targets, one contamination instance and one unresolved point. The warning stays visible through completion and export. A contamination-only plate can have a reviewed target total of zero.

## What to compare first

| Question | First experiment | Reason |
|---|---|---|
| Can the outline save time? | Compare robust ellipse fitting on edge contours with a circle fit and manual placement. | Competing rings can exclude peripheral centers even with a plausible fit. |
| Can we reduce point placement? | Compare local contrast and selective watershed with a box detector, first on one crop and then on overlapping tiles. | This isolates the cost of preserving small details. Internal masks may help separate neighbors. Review needs only centers. |
| Can we reduce labeling work safely? | Compare centers initially marked Uncertain with suggestions from a classifier evaluated for the declared targets and contamination. | Researchers supply the names. A name alone gives no visual evidence for assigning a point. |

## Decision rule

Agree on the physical boundary (Q03), reviewability examples (Q05) and acceptable errors, coverage and time savings (Q12) before final testing. Use independent references and representative transfers. Compare location errors, species assignments, contamination, unresolved cases and total time through saved review, including failures and fallback. Prefer the simplest method that meets those limits offline on Windows 11. Keep manual review if the evidence is inconclusive.

[Evaluation protocol](computer_vision_pipeline.md#evaluation-and-release-decision) · [Open decisions](../open_questions.md)
