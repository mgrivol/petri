# Computer vision pipeline for assisted colony counting

[petri](../../README.md) / Design proposal

**Recommendation.** Give the researcher two editable results in sequence. First, fit an ellipse to the dish. Once the researcher confirms it, propose a separate region for each visible colony and derive the provisional count from those regions. Evaluate the two stages independently so that a poor outline cannot hide a good segmentation method, or vice versa.

Start with robust ellipse fitting and classical image segmentation. Compare the latter with a detector that proposes bounding boxes followed by a model that estimates each object's outline. Choose the simplest approach that meets agreed accuracy criteria and reduces the time to a verified count.

This proposal explores a future workflow. The [current requirements](../requirements.md) cover manual marker review and simulation. Automatic fitting, colony segmentation and region editing remain experimental. The [research synthesis](../computer_vision_research_synthesis.md) reviews the supporting evidence and alternatives.

## Researcher workflow

| Step | Researcher | Backend |
|---|---|---|
| 1. Load | Open a photograph of one dish. | Preserve the original and apply EXIF orientation once. |
| 2. Locate | Inspect the suggested outline. | Estimate the dish boundary and return an editable ellipse. |
| 3. Confirm | Accept, adjust or draw the region of interest (ROI). | Save the confirmed ellipse in full-resolution image coordinates. |
| 4. Segment | Inspect the overlay and provisional count against the photograph. | Identify individual colonies within the confirmed ROI and return their regions and centers. |
| 5. Review | Correct the instances and explicitly complete the review, or mark the image unreviewable. | Preserve the original suggestions and edits. Record a final count only for a completed review. |

```mermaid
flowchart TD
    A[Load photograph] --> B[Fit ellipse]
    B --> C{Usable fit?}
    C -->|Yes| D[Accept or adjust ellipse]
    C -->|No| E[Draw ellipse manually]
    D --> F[Confirm ROI]
    E --> F
    F --> G[Propose colony instances and count]
    G -->|Success| H[Inspect and correct instances]
    G -->|Processing failure| I[Count manually]
    H --> J{Can the researcher verify the count?}
    I --> J
    J -->|Yes| K[Complete review and save final count]
    J -->|No| L[Record unreviewable status without a count]
```

If the researcher changes the ROI after segmentation, preserve the previous review and start a fresh analysis. A failed run must leave prior work intact. Zero is a valid result only after explicit review.

## 1. Fit the dish ellipse

First agree on which boundary defines the counting area. The outer plastic rim, inner dish edge and visible surface can produce different ellipses. A small difference can exclude real colonies near the edge. [Q03](../open_questions.md#before-the-first-windows-trial) records examples of peripheral colonies and a clipped rim in AGAR.

For the first proof of concept, extract candidate edge contours on a reduced-resolution image. Fit ellipses and use random sample consensus (RANSAC) to reduce the influence of unrelated edges. Rank candidates by fit error and how much of the perimeter has supporting evidence. Map the selected ellipse back to the original image for review.

| Approach | What to test | Main failure to inspect |
|---|---|---|
| Circular Hough transform | Simple baseline for nearly frontal views | Competing rings or an oblique view |
| Direct ellipse fit to contours | Whether clean contours suffice | Broken edges or a visible holder |
| Robust ellipse fit with RANSAC | Whether rejecting outliers improves the proposal | A short arc that supports several plausible ellipses |
| Learned dish segmentation followed by ellipse fitting | Whether a learned boundary reduces repeated manual adjustments | Limited coverage of cameras and backgrounds in the training labels |

Keep a margin around the ellipse when processing the image. Avoid erasing a fixed rim band or clipping a region before estimating its center. Apply the [existing membership rule](../data_model.md#region-of-interest) to the center in original-image coordinates, including points on the boundary. If no valid ellipse covers the intended area, record an outline failure and leave the count absent.

## 2. Segment individual colonies

Three touching colonies can form one connected foreground region. **Instance segmentation** aims to give each colony its own identity and editable outline. A binary foreground mask alone leaves the separation problem unsolved. A direct count estimate gives the reviewer no individual objects to correct.

### Classical baseline

| Stage | First comparison | What to inspect |
|---|---|---|
| Image representation | Compare a fixed lightness channel with and without background correction. | Loss of faint or broad objects under uneven lighting |
| Writing and reflections | Flag suspected artifacts for review. Evaluate top-hat filtering as a way to highlight small bright or dark structures. | False detections on writing and real colonies overlapping marks |
| Foreground extraction | Compare global Otsu thresholding with local adaptive thresholding on the same ROI. | Missed objects, fragmented regions and shadows classified as foreground |
| Separation | Label connected components. Compare leaving them intact with applying marker-controlled watershed to likely groups. | Merged neighbors and isolated objects split into several pieces |
| Validation | Examine shape, local contrast and surrounding context before accepting or flagging a candidate. | Valid irregular objects rejected by rigid filters |

Top-hat filtering responds to size and contrast. It cannot establish that a feature is text. Keep original pixels available for review and exclude inpainted content from counting evidence. When the photograph cannot support a unique split, flag the group for inspection.

### Alternative pipelines

| Candidate | How it produces instances | When to test it |
|---|---|---|
| Multiscale blob detection | Use Laplacian or Difference of Gaussians to propose centers, then estimate each region locally. | Foreground masks fragment but centers remain distinguishable. |
| Semantic segmentation plus separation | Use a U-Net or U²-Net foreground map, then separate connected groups. | Lighting and appearance defeat classical thresholds, and foreground labels are available. |
| Object detection plus mask refinement | Predict boxes, then use each box to prompt a segmentation model such as [Segment Anything](https://github.com/facebookresearch/segment-anything). | First learned comparison using AGAR's box annotations. Inspect missed detections and poor contours separately. |
| Direct instance segmentation | Predict one mask per object with a model such as Mask R-CNN. | Independent instance outlines are available and touching objects remain a major source of corrections. |

A [U²-Net study](https://www.mdpi.com/2076-2607/12/1/201) evaluated separate models for the dish and colony foreground. A [Mask R-CNN study](https://arxiv.org/abs/2103.05337) paired individual predictions with interactive verification. Both provide precedents for the design. Performance on the intended smartphone photographs remains an open question.

## 3. Edit instances and derive the count

Give each instance a stable ID, a representative center and a mask or polygon when available. Preserve its origin and the initial prediction. Let researchers add a missing colony with a point and refine the contour only when useful. Keep point-only additions identifiable so they cannot be mistaken for measured boundaries.

| Correction | Change in provisional count |
|---|---:|
| Add a missing instance | +1 |
| Delete a false detection | −1 |
| Split one instance into two | +1 |
| Merge two instances into one | −1 |
| Move an eligible center within the ROI or refine a contour | 0 |
| Undo or redo | Restore the corresponding set of active instances |

Count each active, eligible ID once. A split replaces the parent with its children. A merge replaces the selected instances with one new instance. Treat each operation as one undoable edit.

For example, a review starts with 28 proposals. Splitting one merged pair raises the count to 29. Removing a reflection brings it back to 28. The unchanged total conceals two errors, which is why evaluation must compare locations as well as counts.

## 4. Use AGAR and smartphone photographs for different questions

The [local AGAR dataset](../../datasets/ds_agar/README.md) provides 18,000 photographs across four acquisition conditions. Use it to compare localization and counting methods. The [annotation audit](../computer_vision_research_synthesis.md#73-public-datasets) found that the supplied segmentation polygons follow the bounding boxes. Box centers can serve as approximate locations. Assess contour accuracy only against independently traced outlines.

| Reference data | Suitable evaluation |
|---|---|
| AGAR target boxes and counts | Compare predicted centers and counts on the same evaluated area. Exclude `Defect` and `Contamination` from target totals. |
| AGAR empty images | Measure false detections and the fraction of empty images with any suggestion. |
| AGAR images labeled `-1` | Examine failure handling separately. These images have no exact reference count. |
| Independently annotated smartphone photographs | Evaluate dish fitting, transfer to routine conditions, instance boundaries and the complete review workflow. |

## 5. Proof-of-concept checklist

### Define the reference before tuning

- [ ] Agree on the dish boundary, individual target definition, touching groups, partial visibility and unreviewable cases.
- [ ] Have two researchers independently annotate a shared sample without seeing predictions. Resolve disagreements and record unresolved regions.
- [ ] Collect reference ellipses and centers, plus individual contours on a subset covering difficult cases.
- [ ] Keep all views, crops and tiles from one physical dish in the same partition. Reserve independent smartphone test cases before tuning.
- [ ] Agree on acceptable reviewed errors, useful time savings and failure handling before examining final results.

### Compare the methods

- [ ] Compare automatic ellipse proposals using intersection over union (IoU), excluded reference centers, adjustment frequency and correction time.
- [ ] Hold the confirmed ROI fixed across segmentation methods. Start with Otsu and connected components, then change one stage at a time.
- [ ] Compare the best classical approach with box detection plus mask refinement. Test whole-image crops against overlapping tiles if small objects disappear during resizing.
- [ ] Match predicted and reference centers one-to-one using a tolerance informed by reader disagreement. Report precision, recall, splits, merges, mean absolute count error and signed bias.
- [ ] Report mask IoU on independently outlined instances alongside missed and extra instances. Break results down by acquisition condition, density and proximity to the rim.

### Evaluate the complete review

- [ ] Compare manual and assisted reviews with the order balanced across researchers. Include outline adjustments, processing waits, corrections, retries and manual fallback in elapsed time.
- [ ] Measure initial and reviewed errors separately. Record failed and unreviewable cases alongside successful counts.
- [ ] Check latency, peak memory and recovery on the intended offline Windows workstation.
- [ ] Record data partitions, reference versions, settings, model versions and per-image outcomes so the comparison can be repeated.

Use the results to answer [Q12](../open_questions.md#separate-scope-decisions). Advance a method only when independent evaluation shows that researchers can reach a verified result with acceptable error and less effort. Retain manual review whenever the evidence is inconclusive.
