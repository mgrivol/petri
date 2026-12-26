# Assisted colony counting by species

[petri](../../README.md) / Product design decisions · 25 December 2026

The lab wants to spend less time counting colonies by hand. The primary result is a **reviewed total of target colonies, broken down by species**. Researchers also need a **separate count of contamination instances**. They must be able to locate and correct every item contributing to either result.

This document records the intended workflow. The [current milestone](../requirements.md#interface-milestone) still covers manual review and simulation. The computer vision methods and their accuracy remain open.

## Five-step workflow

| Step | What happens |
|---|---|
| 1. Load the photograph | The researcher opens a photograph of one dish, supplies the names of the target species and indicates whether contamination is present. |
| 2. Locate the dish | The local service proposes an ellipse for the circular dish. A frontal view may give a circle. |
| 3. Confirm the counting area | The researcher accepts, moves, resizes or rotates the outline. If fitting fails, they can draw it manually. The confirmed ellipse defines the region of interest (ROI). |
| 4. Propose a count | The service uses the photograph, confirmed ROI and plate information to propose individual centers and classifications. The interface shows numbered, color-coded markers and provisional counts. |
| 5. Review and complete | The researcher checks the entire ROI, corrects markers and explicitly confirms the result. They can leave individual markers flagged as **Uncertain**. If the photograph cannot support a count, they can mark it unreviewable. |

## What the researcher knows in advance

The species count is the number of distinct **target species** the researcher names for the plate. Record **contamination present** separately. All contamination shares one label, regardless of how many species it represents. No contaminant names are needed. Retain the target names and contamination declaration used for each analysis.

The researcher confirms each target name by entering it or selecting it from previously used names. A dropdown or autocomplete can speed up entry. Suggestions have no effect until selected. The names record the researcher's identification of the targets. Assigning a marker to one of those names is a separate review decision.

Use this information to prepare the classification palette and flag discrepancies for review. For example, if the researcher reports contamination and the service proposes no contamination markers, show that discrepancy alongside the overlay. Keep the proposed markers intact. Never invent, remove or relabel instances just to make the totals agree with the declaration.

## Correcting the overlay

Each marker has one stable ID, one center and one current classification. Its visible number lets the researcher refer to it on the photograph. The palette shows each named target species, **Contamination** and **Uncertain**, each with a color, text label and live count.

Use **Uncertain** when the researcher cannot tell what a marker represents. For example, writing on the dish might obscure a possible colony. The researcher can reclassify the marker, remove it if it clearly marks only writing, or leave it unresolved. Show a warning with the number of uncertain markers while any remain. The warning clears when the last one is resolved and never blocks completion.

The researcher selects a color and clicks once at the center to add a marker. They can move, remove or reclassify an existing marker. Reclassification preserves its identity and position. All four operations support undo and redo.

| What the researcher sees | Correction |
|---|---|
| One marker covers two target colonies | Move it to one center if needed and add a marker at the other. |
| Two markers identify the same colony | Remove the duplicate. |
| A target colony is marked as contamination | Reclassify the existing marker with the correct species. |
| One target marker covers a colony and adjacent contamination | Keep the target marker on the colony and add a contamination marker at the other center. |

These actions cover the initial review needs. The [colony counting proposal](colony_counting_pipeline.md) and [computer vision proposal](computer_vision_pipeline.md) also explore editable regions. The chosen interaction requires no pixel painting, contour editing, dedicated split or merge tools, or numeric overrides for a group. A backend may still use masks internally.

## How counts change

Count each active marker whose center lies inside or on the confirmed ellipse once in its current category. Sum the named target species counts for the primary total. Report contamination and uncertain markers separately. An uncertain marker contributes to neither the target total nor the contamination count. Recompute counts and the warning after every edit, undo or redo.

In this example A and B stand for two researcher-supplied names. Each row includes the preceding edits.

| Review state | A | B | Target total | Contamination | Uncertain | All markers |
|---|---:|---:|---:|---:|---:|---:|
| Proposed result | 8 | 4 | 12 | 1 | 0 | 13 |
| Reclassify one A as B | 7 | 5 | 12 | 1 | 0 | 13 |
| Add the missed contamination marker | 7 | 5 | 12 | 2 | 0 | 14 |
| Reclassify the original contamination marker as A | 8 | 5 | 13 | 1 | 0 | 14 |
| Mark one B obscured by writing as Uncertain | 8 | 4 | 12 | 1 | 1 | 14 |
| Complete with the warning visible | 8 | 4 | 12 | 1 | 1 | 14 |

The completed review has 14 active markers, of which 12 are confirmed targets. When classified review is introduced, the [current counting rule](../data_model.md#corrections-and-totals) must distinguish these totals.

## Review integrity and acceptance

- Preserve the proposed outline, confirmed ROI, original marker locations and classifications, and ordered corrections. Reopening or exporting a saved review must reproduce the same locations, labels and counts.
- Verify that the completed example above retains its warning and uncertain count on reopening and in reports and exports. In a child draft, reclassifying the uncertain marker as B must clear the warning and restore the target total to 13. Undo must restore the warning and the total of 12.
- Keep manual counting available if analysis fails. A changed ROI or replacement run starts a fresh review and preserves the earlier one. Late results cannot overwrite edits.
- Only explicit completion makes counts final. A plate with contamination alone can have a reviewed target count of zero. Failure, cancellation and an unreviewable image never imply zero.
- Compare assisted and manual review on representative photographs. Check locations, species assignments, contamination counts and target totals against independent references. Measure time to a verified result, including outline adjustments, waiting, corrections and fallback.

## Scope and remaining decisions

This resolves the category and counting portion of [Q11](../open_questions.md#separate-scope-decisions). The physical boundary to fit (Q03), reviewability policy (Q05) and evidence needed to enable real processing (Q12) remain open. Carry these decisions into the requirements, data and export contracts, workflow and acceptance tests together when scheduling classified review.
