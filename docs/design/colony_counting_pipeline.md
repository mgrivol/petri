# Colony counting pipeline: design proposal

[petri](../../README.md) / `petri/docs/design/colony_counting_pipeline.md`

**Status:** exploratory proposal, 25 December 2026. No pipeline described here has been implemented or run. Statements about how a method will perform are expectations to test.

This document proposes how to get from a photograph to an editable colony segmentation and count. It relaxes some rules of the current specification to explore the design ([see below](#relaxed-assumptions)). It changes no requirement. Enabling a real processing module in the application still depends on Q12 in [open questions](../open_questions.md). Background research is in the [research synthesis](../computer_vision_research_synthesis.md).

## Summary

| Step | Who acts | Proposal |
|---|---|---|
| 1. Load a photograph | User | Apply EXIF rotation once, keep full resolution |
| 2. Propose the dish outline | Backend | Rough circle, then a robust ellipse fit. No training. |
| 3. Correct the outline | User | Drag, resize or rotate the ellipse |
| 4. Segment and count | Backend | Start with a classical method (S1). Then test a small tiled detector followed by a mask step (S3). |
| 5. Correct the segmentation | User | Add, delete, split, merge, or type a count on a clump |

The main measure of success is **edits per plate**: how much work remains for the user after step 4.

```mermaid
flowchart LR
    A["Photograph"] --> B["Fit ellipse"]
    B --> C["User checks outline"]
    C --> D["Find colonies"]
    D --> E["Outline each colony"]
    E --> F["User corrects regions"]
    F --> G["Final count"]
    C -->|Outline changed later| D
```

## Relaxed assumptions

| Current specification | This proposal |
|---|---|
| The researcher places the outline | The backend proposes it and the user corrects it |
| One marker per colony | One region per colony, and a region may carry a count above 1 |
| Total equals the number of markers | Total equals the sum of the region counts |

Letting a region carry a count avoids forcing a split that the image doesn't support: the user can type "3" on a clump. If adopted, this affects the [data model](../data_model.md) and needs an entry in the decision log.

One rule stays: the count is final only after the user has reviewed it.

## What the local images show

These are descriptive measurements on the local datasets, mostly from small samples. "Phone" is the 369-image set in `datasets/ds_solymosi`. AGAR is in `datasets/ds_agar`.

| Observation | Measurement | Consequence |
|---|---|---|
| Colony brightness has no fixed direction | In samples, 95–98% of colonies are darker than the agar in AGAR `bright` and `dark`. 99% are brighter in `lower-resolution`, and 93% on phone images. | Don't hard-code dark-on-light or light-on-dark |
| Colour distance from the agar is more general | 82–96% of sampled colonies differ clearly from the surrounding agar in every dataset. AGAR `vague` is the weakest. | Use distance from the local agar colour as the classical signal |
| Yellowness works only on AGAR | 86–96% of sampled colonies are yellower than the agar in AGAR, against 10% on phone images | Don't tune the method on AGAR alone |
| Colonies often touch | About 38% of AGAR colonies overlap a neighbour, and 56% on plates with 101–300 colonies | Splitting and clump counts matter |
| Colonies grow near the rim | On phone images, about 7% lie in the outer 10% of the dish radius and 1.5% in the outer 4% | A slightly large outline is safer than a small one |
| Phone plates are dense | Median 108 colonies, and 28% of plates have more than 200 | Check every model's limit on objects per image |

<details>
<summary>How these were measured</summary>

- **Brightness and colour:** colony centre compared with the area just outside its box. Samples were about 180–930 colonies per group, from 24–60 plates. Colonies on one plate are not independent.
- **Clear colour difference:** a Lab distance of at least 5. Under a stricter test (three times the local background variation), the range falls to 66–93%. Neither test measures false positives from print, glare or the rim.
- **Overlap:** all countable AGAR plates, treating each box as its inscribed circle. AGAR boxes are mostly square, so this is approximate.
- **Rim position:** all phone labels, taking half the image size as the dish radius. This works because those images are cropped close to the dish.
- The measurement scripts are not kept in the repository.

</details>

## Step 2: propose the dish outline

| Option | Method | Assessment |
|---|---|---|
| **A. Circle, then ellipse** | Shrink the image, find a rough circle with a Hough transform, sample edges outward from its centre, fit an ellipse while ignoring outliers | **Start here.** Needs no training and handles tilted views. Main risk: choosing the wrong ring of the dish. |
| **B. Dish mask, then ellipse** | Segment the dish with a small network, or with SAM prompted at the centre, then fit an ellipse | Fallback if A fails on cluttered backgrounds |
| **C. Circle only** | Hough transform alone | Control. Cannot represent a tilted dish. |

If the fit is poor, show a default circle for the user to adjust. Don't show an unreliable fit as if it were good.

**The local datasets can't validate this step.** They have no ellipse labels, 97% of the phone images are close to square and appear pre-cropped to the dish, and AGAR was photographed in controlled setups. Testing needs uncropped photographs. Adding artificial tilts and backgrounds to existing images can supplement them.

## Step 4: segment and count

| Pipeline | Method | Strengths | Weaknesses |
|---|---|---|---|
| **S1. Classical** | Colour distance from local agar, threshold, blob seeds, then watershed from those seeds | No training, runs on CPU, and errors can be traced to a stage | Glare, handwriting, haemolysis halos, merged growth |
| **S2. Pixel classifier** | The user marks a few colony and agar areas, a random forest labels the pixels, then watershed | Adapts quickly to a new medium | Needs user input for each plate type; still merges neighbours |
| **S3. Detector, then mask** | A one-class detector on overlapping tiles gives a box per colony, then a local threshold or SAM2 draws the mask | Uses the 393,307 boxes already available. Counting and outlining can be improved separately. | Needs training; crowded areas remain hard |
| **S4. Direct instance segmentation** | StarDist, a Cellpose-style model or YOLO-seg | One model for count and outline. StarDist suits round, touching colonies. | Needs whole-plate colony masks, which are not available locally |
| **S5. Pretrained foundation model** | Colony Grounded SAM2, or SAM 3 with a text prompt | No training. May speed up labelling. | Large models with weak published results on dense plates |

A model that predicts only a total or a density map doesn't fit, because step 5 needs regions the user can edit.

**Recommended order:** S1, then S3, then S4 only if touching colonies still cause most of the edits. Masks that users correct along the way can become training data for S4.

**Masks available today.** `datasets/ds_haemolysis` has about 1,900 small colony crops in which the colony is blacked out. These could yield rough masks on blood agar, but not whole-plate segmentations. Its other masks cover merged streaks, not separate colonies.

### Evidence on pretrained models

- **[Colony Grounded SAM2](https://arxiv.org/html/2603.13393v1)** was fine-tuned on AGAR, so AGAR can't be used to judge it independently.
  - It reports 93.1% mAP on the same phone dataset, but accepts a match at a box overlap (IoU) of only 0.2.
  - On a separate haemolysis dataset, its Dice score is 0.60 overall and 0.85 on the colonies it detects.
  - The authors note that many densely packed colonies are missed.
- **[SAM 3](https://github.com/facebookresearch/sam3)** has 848M parameters, requires access approval, and lists CUDA 12.6 or higher as a requirement. Its [paper](https://arxiv.org/html/2511.16719v2) gives a default of 200 object queries, so the 28% of phone plates above 200 colonies would need tiling.

## How the original five-step idea fits

The starting idea was normalization, top-hat text removal with inpainting, Otsu, Hough, then watershed.

| Original step | Role in this proposal |
|---|---|
| Hough transform | Moves first, as the starting guess for the ellipse |
| Normalization | Runs inside the outline, relative to the local agar |
| Top-hat and inpainting | Top-hat only flags likely print. Pixels are never repainted, because print crosses real colonies and its strokes are close in width to the smallest ones. |
| Otsu threshold | Kept as a control on the colour-distance map. Colonies usually cover only 1–4% of the dish, so a threshold based on background noise should be more stable. |
| Watershed | Kept, but started from blob seeds and applied only to regions that look merged |

## Steps 3 and 5: make corrections cheap

| Problem | User action |
|---|---|
| Wrong outline | Adjust the ellipse. Keep existing regions, re-check which are inside, and segment only newly included areas. |
| False colony | Click to delete |
| Missed colony | Click to add. The mask is generated around the click. |
| Merged colonies | Click each centre to split, or type a count |
| One colony split in two | Select both and merge |

User corrections must survive an outline change. A rerun must never silently replace them.

## Evaluation

| Part | Measures |
|---|---|
| Outline | Radius and centre error; share of plates accepted without editing |
| Colonies | Missed and false colonies, with predictions matched one-to-one to labels |
| Count | Average absolute error, and whether the method tends to over- or undercount |
| Masks | Overlap with hand-corrected masks, never with masks derived from boxes |
| Effort | Edits per plate by type, and correction time |

Report AGAR and phone results separately, and break them down by colonies per plate. Score empty plates on their own. AGAR plates marked `-1` are uncountable, not zero.

**Proposed targets, to be agreed before any results are seen:**

- Outline radius error of 2% or less, and at least 90% of outlines accepted without editing.
- S3 replaces S1 only if it needs at least 30% fewer edits on phone images.

## Proof-of-concept checklist

**Prepare**

- [ ] Settle the [open decisions](#open-decisions) and write the rule for what counts as one colony.
- [ ] Create a research environment separate from the application.
- [ ] Check licences for data, code and model weights. AGAR is CC BY-NC 2.0, which matters if a model trained on it is distributed.
- [ ] Collect uncropped phone photographs, including tilted ones.
- [ ] Draw ellipses by hand on about 60 plates.
- [ ] Correct masks by hand on 20–30 plates.
- [ ] Apply EXIF rotation before using the phone labels. It affects 57 of the 369 images.
- [ ] Set aside a test set, keeping photographs of the same dish together.

**Build and compare**

- [ ] Build the scoring tool and test it on perfect, empty and duplicated predictions.
- [ ] Compare outline option A with C.
- [ ] Run S1 end to end, saving the output of every stage.
- [ ] Train the S3 detector, splitting by plate before cutting tiles.
- [ ] Compare the two mask methods for S3: local threshold and SAM2.
- [ ] Try S5 on about 20 phone plates, including dense ones, as a labelling aid.

**Decide**

- [ ] Score the frozen methods once on the test set.
- [ ] Compare correction time with fully manual counting.
- [ ] Record the outcome under Q12.

## Open decisions

| Question | Working assumption | Why it matters |
|---|---|---|
| Are masks only for counting, or also for measuring size and area? | Counting only | Measurement makes mask quality a main criterion and brings S4 forward |
| Does the outline follow the agar edge or the outer dish rim? | Agar edge, including colonies that touch it | Decides which ring the fit targets and which colonies count |
| Will the user's computer have a GPU? | No | Favours S1 and a small S3 detector, and limits SAM-type models to offline labelling |
| May a region hold more than one colony? | Yes, when a split is not reliable | Changes how the total is calculated and stored |
