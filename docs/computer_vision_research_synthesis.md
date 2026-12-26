# Research synthesis for assisted colony review

**Research review · 25 December 2026 · Original implementation snapshot `4ba30c0`**

**Scope** · This is the evidence review behind the [technical proposal](design/colony_counting_pipeline.md). The [lab brief](design/assisted_colony_review.md) governs product decisions and the [developer pipeline](design/computer_vision_pipeline.md) gives the current experiment sequence. The source reports in `research/` document earlier alternatives. Their recommendations do not define acceptance.

[Project constraints](#2-project-requirements-and-their-technical-implications) · [Evidence review](#3-critical-comparison-of-the-research-reports) · [Flowchart](#4-processing-pipeline-overview) · [Methods](#5-detailed-analysis-of-processing-stages) · [Architectures](#6-comparison-of-alternative-pipeline-architectures) · [Resources](#7-reusable-resources-and-existing-solutions) · [Reuse decisions](#8-reuse-versus-in-house-development) · [Strategy](#9-recommended-technical-strategy) · [Validation](#10-experimental-evaluation-and-validation-plan) · [Risks](#11-technical-risks-and-failure-modes) · [Questions](#12-open-questions-and-missing-information) · [Decision matrix](#13-consolidated-decision-matrix) · [References](#14-references)

## 1. Executive Summary

**Compare assisted review with manual classified entry from an empty set.** Evaluate three questions separately. Can a proposed ellipse reduce outline adjustments? Can a classical method or a detector reduce point placement? Can proposed labels save time without introducing assignment errors? The lab requires individually correctable centers, a reviewed target total by named species and separate counts for contamination and Uncertain. A correct number of locations alone cannot establish those results.

The highest-value decision concerns **how much image detail to retain**. A study on 369 phone photographs found substantially higher mean average precision for boxes when training and evaluating on tiles than when shrinking entire photographs. The study changed both training and inference, used 24 classes and measured GPU latency. It justifies a paired resolution experiment. It cannot establish the best model, Windows CPU performance, count accuracy or time saved here. [Külcü and Balpetek Külcü][K] [Makrai et al.][M]

**The limiting evidence is local.** The workspace contains an annotated public dataset, AGAR, and synthetic interface fixtures. No representative collection of the intended users’ transferred phone images, independently annotated local test set or agreed error and effort limits was identified. AGAR has useful artifacts and scale variation, but its two camera setups differ from routine phone use. Its rectangular annotations cannot establish contour quality. The public Makrai phone dataset is a closer transfer candidate, with more restricted viewing angles than the reports imply.

Measure **unassisted detection**, **final reviewed correctness** and **elapsed time to a verified result** separately. A good total can hide missing and spurious markers. An independent comparison found that editing improved agreement while taking longer than manual counting in that setting. A faster detector can still cost researchers time. [Heuser et al.][H]

**Immediate priorities**

1. Complete the planned manual and simulated workflow independently of detector research. Document the existing files, target size in pixels, difficult regions, reviewability rules and manual baseline on the intended workstation.
2. Freeze a plate-grouped evaluation set with independent outlines, centers, assignments, a box subset and explicit ambiguity labels. Retain empty, contamination-only, difficult and failed cases.
3. Evaluate robust ellipse fitting against a circle and manual placement. On the same confirmed ROI compare classical, whole-crop and tiled localization. Measure assignment errors and unresolved points at fixed centers, then check the complete workflow.
4. Advance the simplest method meeting agreed quality, time and recovery criteria. Keep manual counting available. Defer mask refinement and quantization until each addresses a measured problem. Distinguish individual Uncertain markers from an unreviewable photograph.

**No detector is ready for adoption on the available evidence.** The missing decisions with greatest impact are what constitutes one visible target, how to handle ambiguous groups and borders, which phones and image conditions must be supported, and what residual errors and effort researchers will accept. Sections 9–13 specify how to decide.

## 2. Project Requirements and Their Technical Implications

### 2.1. Sources of authority and evaluation criteria

The [requirements][P1] govern scope, the [data model][P2] governs meaning, and the [architecture][P3] and [workflow][P4] define the processing boundary. The [question register][P5], [test plan][P6], [roadmap][P7] and implementation distinguish intended behavior from delivered capabilities. Architecture is documented in the technology stack. No separate architecture file is needed to establish these decisions.

The following criteria are listed in the order used to assess A and B.

1. **Eligibility.** Keep photographs local, produce traceable individual markers, preserve coordinate and review semantics, recover from failures, and support a viable offline Windows path with appropriate reuse permissions.
2. **Scientific validity.** Demonstrate correct inclusion, localization and counting on independent target images, including hard cases. Make uncertainty and failure visible. A strong average cannot excuse a systematic failure on a required subgroup.
3. **Benefit to researchers.** Compare final errors and time against counting manually in the same application. Include verification, corrections, waiting, unsuccessful runs and fallbacks.
4. **Engineering cost.** Among eligible solutions, prefer lower annotation, tuning, memory, packaging and maintenance burden. Throughput beyond a small session has low priority. No numerical weights or acceptance limits are assumed.

### 2.2. Confirmed constraints and current scope

| Requirement or constraint | Technical implication | Impact on method selection |
|---|---|---|
| Internal researchers without specialist IT training, English and Brazilian Portuguese (FR-18, NFR-04/05) | Routine actions and recovery must be understandable through visible controls | Penalize per-image parameter tuning. Any new processing warning needs both languages |
| Transferred smartphone photos of circular dishes, about five plates per sitting | Analyze complete files as received. Five guides a usability trial and imposes no limit | Preserve detail, prioritize per-plate responsiveness and memory over batch throughput |
| JPEG/PNG at this milestone, immutable bytes, SHA-256 and EXIF applied once (FR-02–04) | Use service-owned, oriented full-resolution pixels. Display adjustments stay private to the viewer | Reject methods that consume screenshots, use display filters or silently reorient data |
| One adjustable circle or rotated ellipse within the image, center on boundary included (FR-06, FR-10) | Researcher confirms the authoritative support for counting | Compare an automatic proposal with manual placement under FR-20. A fixed inner exclusion ring changes the target |
| Manual entry always available, explicit job acceptance and completion (FR-07–14) | Produce editable points, preserve their source and the ability to refuse a run | Scalar totals alone cannot satisfy assisted review. No automatic finalization |
| Correctable frozen revisions, ordered edits, reproducible saved outputs (FR-09, FR-12–17, NFR-03/07) | Bind each candidate to the original, saved input, ROI, settings and version | Preserve immutable starting suggestions and separate edits. A rerun opens a fresh branch |
| Known transformed landmarks within one canonical pixel (NFR-02, T03–04) | Test geometry through orientation, crop, resize, tiling, replay and rendering | This tolerance tests coordinate transport. Detection matching needs a separate empirical tolerance |
| Local offline Windows 11 browser application, Linux development (NFR-01/06, Q00) | Python service on loopback owns files and durable state. Browser owns interaction. Test Windows separately | Eliminate required remote inference and runtime downloads. Benchmark CPU first pending hardware evidence |
| Classified outputs after the pilot (FR-19–25, Q11) | One label per marker, named target total and separate contamination and uncertainty counts | Pooling is a localization control only. Evaluate assignments independently and preserve the palette used for each analysis |

**Status.** Manual import, review, recovery, annotated PNG and print work on Linux. Simulation, structured exports, launcher and Windows bundle remain planned. The present milestone covers manual work and fixed simulated results. Real processing requires a separate versioned interface, independent evaluation, agreed criteria and recovery evidence under Q12. Simulation has no evidential value for accuracy. [README][P0] [Development][P8] [Windows release][P9]

**Integration gap.** Python 3.14 is the project baseline. The current dependencies include Pillow and FastAPI. No scientific array or model runtime is selected. The API source literal and initial SQLite check currently admit only `manual` and `simulated`. The specification reserves `automated` for future use. Adding it will require a migration, contract and generated client changes, presentation and export tests, plus durable run records. A detector cannot safely be introduced by returning simulated points with a different label. [Manifest][P10] [API][P11] [Database][P12]

### 2.3. Working assumptions and evidence available

One photograph, one plate and one ROI are working assumptions pending Q01/Q03. HEIC/HEIF support depends on actual transfer formats. Desktop CPU feasibility is a useful conservative test. Neither a dedicated GPU nor a CPU-only restriction is documented. Images may vary in illumination, viewpoint, focus, compression, color and artifacts. Their prevalence, density, size distribution, morphology, visual separability of the named classes and local annotation availability remain unknown. Q04 and Q07 concern workload and responsiveness. Browser stress cases and informal frame-time triggers do not specify detector latency, correction effort or acceptable error.

**Direct inspection.** I inspected six local AGAR photographs at overview scale and checked their dimensions and annotations. These deliberately selected cases illustrate test conditions. They cannot estimate their frequency in the target population. The repository’s [fixture generator][P15] produces asymmetric landmarks and a synthetic plate for geometry tests. The separate local haemolysis material concerns paired imagery and classified segments, with no established equivalence to this task.

| AGAR file | Width × height | Recorded target count | Observation and test implication |
|---|---:|---:|---|
| `1.jpg` | 3660 × 4000 | 0 | Prominent printing and rings on an empty plate challenge false-positive rejection |
| `1000.jpg` | 3632 × 4000 | 4 | Faint circular regions, one near the lower rim, and dark printing challenge polarity and boundary rules |
| `5000.jpg` | 3455 × 4000 | 6 | Dish reaches the right frame edge. Printing crosses the apparent target area. Inspect whether a valid outline covers the intended area |
| `12000.jpg` | 3306 × 4000 | 47 | Small bright and larger faint regions with text and peripheral detail challenge single-scale filters |
| `12994.jpg` | 2048 × 2048 | 42 | Bright points on dark support and visible holder. Annotated widths span 13–24 pixels |
| `17418.jpg` | 2048 × 2048 | Missing (`-1`) | Dense visible regions with an empty target list illustrate why missing references must stay out of numerical scoring |

The notes in Q03 flag rim cases. FR-06 rejects an ellipse that extends beyond the image. Contact with the image edge alone does not invalidate an otherwise contained ellipse. No local detector was trained, timed or scored in this review. Section 7.3 documents a separate metadata audit of the full AGAR annotation file.

## 3. Critical Comparison of the Research Reports

**Review method.** I read [Report A][A] and [Report B][B] in full, assessing each against Section 2 before reconciliation. I checked consequential claims by DOI, primary text, repository or distribution record, then searched specifically for density and point alternatives, usable checkpoints, evaluation defaults and Windows packaging constraints. This is a targeted review. Abstract-only checks, unavailable artifacts and uncertainties are identified below. Linked studies describe their own experiments. Recommendations, effort categories, proposed tests and priorities are my engineering assessment unless attributed to the project.

**A, assessed independently.** A connects point annotation to correction particularly well, proposes classical and learned routes with an offline export plan, and identifies several testable quality signals. It offers no primary bibliography or traceable same-condition comparison for its broad dominance, zero-shot, CPU speed or rapid delivery claims. It assumes an available AGAR detector checkpoint and proposes some work the application already performs. Its practical value is the set of candidate experiments.

**B, assessed independently.** B supplies study-level results, distinguishes domain transfer from in-domain performance and places greater weight on review time. Its headline recommendation depends heavily on a single phone dataset and one training comparison. It overstates how uncontrolled that dataset is, treats CPU use and tolerance for several seconds as settled, and proposes extra editing operations. Embedded search tokens cannot serve as references. I followed identifiable titles, DOIs and repositories and report changes to their status in Section 7.

### 3.1. Agreements

Both favor editable localization, a user-defined ROI, a classical comparator, small learned models, plate-level partitioning and joint measurement of count, localization and human effort. The product contract independently establishes the first two. Both draw on overlapping evidence from AGAR, OpenCFU and adjacent segmentation methods. Two recommendations derived from these resources do not constitute replicated experiments. The 2021 and 2025 AGAR publications, the comparative detector study and an additional density study also share data. [AGAR][G] [Comparison][GC] [Density study][D]

### 3.2. Complementary findings

A’s point-first option reduces dependence on local box labels. B’s public phone boxes provide supervision for a box model and approximate centers for a point comparator. A’s proposed fallback is useful for comparison, while B’s modular design separates the shared geometry and review logic from model-specific operations. The safest operational fallback under FR-07 remains manual review. A second algorithm needs its own evidence and an explicit choice of starting set.

### 3.3. Relevant findings exclusive to each report

| Origin | Distinct contribution | Disposition |
|---|---|---|
| A | Concrete blur and highlight proxies, proposed sRGB conversion, optional homography, and explicit FP32 versus INT8 export comparison | Test quality warnings and color management separately. Avoid an uncalibrated geometric warp. Verify unquantized parity first |
| A | Explicit MobileSAM/FastSAM suggestions and reliance on readily available AGAR YOLO weights | Lightweight prompt models remain exploratory. No specific weight release was cited for these claims. Require a verifiable artifact and measured annotation benefit |
| B | Makrai phone images, associated tiling experiment, app-comparison archives and edited-versus-unedited counter evidence | Directly informs the resolution, transfer and workflow experiments. Grade each source by its actual unit of evaluation |
| B | Component cardinality, feedback watershed, learned center offsets, shared-data risks, repeated-view grouping, and named model access limitations | Retain as conditional approaches or audit requirements. A predicted group size supplies no individual locations |

### 3.4. Contradictions and their resolution

| Topic | Report A | Report B | Independent assessment | Implication for the project |
|---|---|---|---|---|
| Best method | Recent detectors and instance models dominate. Classical methods have narrow utility | No global winner, but favors tiled detection for production | No comparable broad trial establishes either a universal ranking or a necessary model family. Even within AGAR the ranking depends on the metric | Keep the choice open through a paired pilot |
| First public dataset | Start with AGAR and AGAR weights | Start with Makrai phone data | AGAR is already local. Makrai is closer in device type. The sets answer different questions | Audit AGAR now. Test phone transfer first, then measure the added value of AGAR |
| Resolution | Tile if small detail demands it | Commit to native tiles | The phone experiment changes training examples, object scale, context, compute and inference. A same-weight test addresses only one of those effects | Compare matched end-to-end recipes and a separate inference-only ablation |
| Zero-shot reuse | Cellpose and AGAR YOLO as strong immediate baselines | Microscopy transfer uncertain, few colony artifacts available | Public code, general initialization and a usable colony checkpoint are different assets. No traceable validated AGAR nano checkpoint follows from either report | Budget for adaptation. Evaluate documented weights separately from training |
| Rim and separation | Rim exclusion and shape rejection prioritized. NMS described as implicit separation | Optional rim mask and selective splitting | Both can discard valid centers. Suppression removes redundant proposals and cannot split a single prediction. FR-10 governs inclusion | Use boundary flags and independent merge tests. Never silently shrink the ROI |
| Deployment and effort | Optimized CPU runtime and short fixed timings | CPU-first with more detailed staff and sample estimates | Windows offline use is confirmed. Actual hardware, timing, sample sufficiency and acceptable corrections remain open. The estimates use different scopes | Profile complete runs. Use learning curves and precision of study estimates to plan further work |
| Review semantics | Build a correction tracker | Add split, merge, automatic count and low-confidence review | Existing replay handles add, move and remove. Classified review adds reclassification | Preserve the original proposal and explicit completion. Keep masks and group separation internal |

### 3.5. Shared omissions and limitations

Neither report tests the intended phones, accounts fully for the implemented source restrictions, or demonstrates an offline packaged run. Neither establishes how to match points, handle censored labels, identify detection caps, avoid anchoring reviewers to suggestions, or measure work erased by undo. Both understate how a wrong ROI can make a detector look accurate by excluding difficult targets from its denominator. Both suggest pilot sizes without a precision analysis. These omissions change the evaluation design in Section 10.

### 3.6. What the strongest numerical evidence supports

The values below were checked against publications. They are author-reported results, with no independent replication here. Average precision (AP) summarizes a precision–recall curve. Mean AP (mAP) averages AP over classes and, for a range of overlap criteria, over the specified thresholds. A value of 0.969 does not mean that 96.9% of plates have the correct count.

| Evidence and population | Reported result in that protocol | Limit of inference |
|---|---|---|
| [Külcü and Balpetek Külcü][K], Tables 2–3 and 6. Makrai’s 369 phone images, 24 classes. Original-image split approximately 64/16/20% for training, validation and test. Fifty epochs, 640 × 640 whole-frame resize versus 640 × 640 tiles at 20% overlap in training and inference | YOLO11n box mAP at intersection over union (IoU) 0.50 rose from 0.663 to 0.969. Averaging over IoU 0.50–0.95 gave 0.341 and 0.582. Tiled YOLOv8n scored 0.968 and 0.584. Grouped fivefold results for YOLO11n at 0.50 were 0.663 ± 0.009 and 0.967 ± 0.004, reported fold means and standard deviations. Whole-plate inference was 62 and 312 ms for YOLO11n on an RTX 3050 Laptop GPU | The ordering changes with localization strictness. No external phone cohort, CPU claim or reviewed count outcome. Folds reuse the same population. More tiles also change updates per epoch. Verify full-image matching after merging |
| [Majchrowska et al.][GC], Tables 1–2. Reported 6,990 countable bright/dark high-resolution AGAR images, shared split before 512-pixel patching, reconstructed validation plates | YOLOv4 had mAP 0.529 over IoU 0.50–0.95 and mean absolute count error (MAE) 4.18 per plate. Faster R-CNN with XCiT-T12 had 0.491 and 3.53. Cascade R-CNN with ResNet-50 had a slightly lower symmetric percentage error than YOLOv4 | The authors favor YOLOv4 in the 1–50 range. Even here the minimum overall MAE belongs to a different model. Reported speed uses a warmed single patch on a GTX 1080 Ti. The local bright/dark positive metadata total is 6,991. Exact study membership needs its split manifest |
| [Zhang][Z], Fig. 3. Eleven images at 1280 × 720 through 4032 × 3024, four from the OpenCFU collection, compared to point-and-click counts | CFUCounter’s fitted slope was 0.996. The paper reports manual tuning and difficulty at high densities | A slope near one cannot establish small paired errors or correct individual locations. Partial image reuse weakens claims of independent replication |
| [Cao et al.][C], Fig. 5 and Table 1. 390 backlit photographs, two segmentation stages and a component-crop classifier | The reported 97.82% recovery uses count discrepancies for positive classes and recall for empty crops. The edge and foreground F1 values concern segmentation | This is a pipeline-specific recovery measure. It cannot be compared numerically with box mAP, point F1 or the fraction of correct phone counts |
| [Heuser et al.][H], dedicated counter, 640 plates overall, five bacterial groups and a separate yeast group. The timing comparison concerns the bacterial subset on one transparent medium across four count levels (Fig. 5A) | Reported mean times were 70 seconds manually, 30 seconds automatically and 104 seconds with visual correction. Correction improved agreement with manual counts | This evaluation motivates timing verification. Its absolute times and instrument-specific errors cannot forecast the application |

The [phone data descriptor][M] reports deliberate camera alignment parallel to the dish, white or black backgrounds, one expert drawing boxes and another reviewing them. The later experiment describes looser positioning and independent experts. Prefer the original collection protocol when assessing viewpoint coverage and observer independence. Review of existing labels supplies a weaker estimate of reproducibility than two independent first passes. The [study repository][KS] documents evaluation against a tiled data configuration separately from a full-plate inference example. The paper describes merged evaluation. I could not independently reconstruct the exact scoring invocation or replicate the metrics. Require full-plate prediction files in the local study.

**Claims left unverified.** A supplies no matched CPU measurements for its stage timings or evidence that recent YOLO versions optimize the accuracy–latency trade-off on the target hardware. B's secondary reference to large preprocessing gains with YOLOv5 lacks an identifiable protocol in the supplied text. Neither report establishes a universal lead for a recent detector, a guaranteed advantage for a hybrid or a minimum training-set size. These claims carry no weight in the decision matrix.

## 4. Processing Pipeline Overview

A **suggestion** is a proposed center and class before editing. An **eligible marker** passes the confirmed ROI rule. A **reviewed target count** sums only the active named targets after correction and completion. A **reference** is an independent evaluation label. The flow below describes the future classified workflow. The interface pilot uses manual outlines and unclassified points.

```mermaid
flowchart TD
    F["Open one photograph and orient once"] --> I["Confirm target names and contamination declaration"]
    I --> R{"Reliable proposed ellipse?"}
    R -->|Yes| A["Inspect or adjust the ellipse"]
    R -->|No| D["Draw an ellipse manually"]
    A --> G{"Valid confirmed ROI?"}
    D --> G
    G -->|No defensible fit| GAP["Retain photograph without a count"]
    G -->|Yes| S["Save input snapshot"]
    S -->|Manual| M["Empty classified draft"]
    S -->|Assisted| J["Find centers and restore image coordinates"]
    J --> L["Check eligibility and reconcile duplicates"]
    L --> C["Assign a named target, Contamination or Uncertain"]
    C --> O["Show numbered proposals, exclusions and discrepancies"]
    O --> Q{"Current input and explicit acceptance?"}
    Q -->|Yes| H["New draft with eligible starting IDs"]
    Q -->|Stale or declined| X["Preserve prior work and offer retry or manual review"]
    J -->|Failure or cancellation| X
    X --> S
    H --> Y["Inspect entire ROI and add, move, remove or reclassify"]
    M --> Y
    Y -->|New inputs| I
    Y -->|Cannot assess| U["Record unreviewable with no final counts"]
    Y -->|Explicit completion| Z["Freeze target breakdown, contamination and uncertainty"]
    Z --> EX["Export from pinned revision and verified original"]
```

The diagram describes intended behavior. On failure, cancellation or a stale response, retain prior work and recheck input identity before another attempt. The current [inspector][INS] exposes [unreviewable status][FIN] after a revision exists, including before counting starts. There is no equivalent action on the initial outline screen. If no valid ellipse covers the intended support, retain the file without a count and record the problem in the study. Resolve the need for a pre-outline status under Q03/Q05. Simulation remains a distinct test route.

| Stage | Status | Dependency and reason |
|---|---|---|
| Decode, identity, orientation, visual inspection | Required | Every downstream coordinate depends on a single canonical frame |
| Numerical quality checks | Recommended for study, conditional in use | Can warn about information loss. Warning thresholds need observed error and review data |
| Confirmed ROI and inclusive center test | Required | A proposed fit can save work. Only confirmation defines the reviewed region |
| Photometric adjustment, denoising, scale normalization | Conditional | Each transform needs a failure it corrects. A learned branch must match its training input |
| Choice of crop scale or tiling | Required decision for fixed-size models, tiling pending validation | Controls apparent target size and computational load |
| Candidate generation and center extraction | Required for real assistance | Choose one producer per comparison. Classical, box, point and mask producers are alternatives |
| Category assignment and review | Required for classified results | Unsupported evidence yields Uncertain. Keep the warning separate from declaration discrepancies |
| Internal group separation, artifact filters, mask prediction | Conditional | Add only for a demonstrated unresolved failure. Applying all three to every prediction is unnecessary |
| Coordinate restoration, eligibility, duplicate control and diagnostics | Required where applicable | Multiple views require reconciliation. A single nonduplicating point set needs no second suppression pass |
| Human review, save, completion and consistent export | Required | The only route to a reportable number. Manual counting bypasses all detection steps |
| Independent validation and failure recovery | Required before enabling a real module | Q12 applies across methods, including deterministic image processing |

## 5. Detailed Analysis of Processing Stages

The outline step uses a read-only reference to canonical pixels. Marker analysis adds the confirmed ROI, target names and IDs, contamination declaration and versioned settings. The output is a set of proposed centers and classes with diagnostics. Cost comparisons describe expected operations and memory drivers. Only measured target-machine results can establish actual speed.

### 5.1. Image ingestion, orientation and representation

#### Purpose

Keep the photograph seen by the researcher, the pixels interpreted by the algorithm and the exported overlay in one coordinate system while preserving the received file.

#### Necessity

Required for all routes. New codecs, a higher-bit-depth analysis path and explicit profile conversion are conditional.

#### Available techniques

Use the existing Pillow decoder, EXIF transpose including mirrors, full-resolution RGB working pixels and a separately generated preview. Record dimensions before and after orientation, file type and any profile handling. A color-managed alternative uses an embedded ICC profile to transform pixels explicitly to a defined working space.

#### Comparative evaluation

| Representation | Strength | Limitation and cost | Use |
|---|---|---|---|
| Oriented RGB from original | Matches stored geometry and retains color cues | Full decode and memory proportional to pixel count | Default analysis source |
| Display JPEG or resized thumbnail | Cheap repeated viewing | Additional compression or sampling can remove small targets | Viewer only |
| Explicit profile-managed RGB | Can reduce device profile discrepancies | Needs valid profiles and a documented missing-profile policy. Adds a conversion pass | Test if color-dependent errors vary by device |
| Higher precision grayscale path | Could retain weak gradients | New decode contract and more memory | Investigate only if routine originals justify it |

#### Applicability to this project

The [current decoder][P13] restricts formats to JPEG and PNG, composites transparency over white, reduces 16-bit grayscale to 8-bit and retains compatible RGB profile metadata. Preserving a profile does not transform sample values to sRGB. Both the full display derivative and the preview are JPEGs. The latter has a maximum edge of 2048 pixels. Read `open_oriented(original).pixels` or an equivalent canonical service reference. Keep display brightness and contrast out of the processing input.

Canonical coordinates start at the top-left image edge, with positive y downward. An array sample at row $r$, column $c$ has center $(c+0.5,r+0.5)$. A continuous box expressed in pixel-edge coordinates already has a midpoint in that frame. Add the half-pixel shift only to index-based locations. Preserve floats until drawing.

#### Failure modes

Double rotation, reflected EXIF cases, swapping row/column or RGB/BGR, reusing cache derivatives, assuming untagged color values are calibrated and quantizing low-contrast data can each introduce repeatable errors. Unsupported and corrupt files require a per-file failure.

#### Existing implementations

Use the project’s decoder and shared orientation fixtures. Pillow ImageOps and ImageCms cover orientation and optional profile conversion. No second image loader is required.

#### Recommendation

Adopt existing decoding. Log input conventions and make additional conversions explicit, reversible through the preserved original and identical across training and deployment. Revisit HEIC/HEIF only when Q01 establishes a need.

#### Experimental validation

Extend T03 through a mock processing round trip on all eight orientations and missing EXIF. Include asymmetric markers, transparency, grayscale depth, tagged and untagged color, a changed preview scale and re-export. Check source bytes and independent expected coordinates, including after reopen.

#### References

[FR-02–04 and NFR-02][P1] · [Canonical coordinates][P2] · [Pillow ImageOps][PIL] · [ImageCms][CMS]

### 5.2. Image quality assessment and reviewability

#### Purpose

Identify regions where evidence may be missing and distinguish algorithm failure from inability to make a reliable human judgment.

#### Necessity

Visual assessment and an unreviewable route are required. Automated warnings are recommended for research and conditional for the interface. An automatic count cutoff is outside scope.

#### Available techniques

Measure local gradient energy or Laplacian variance at a documented scale, clipped-channel fractions, high-value low-saturation patches, contrast percentiles and coarse background gradients. Compute spatial summaries inside the confirmed ROI. Preserve a separate rim band for analysis. A learned quality classifier requires independently labeled failures.

#### Comparative evaluation

| Approach | Useful signal | Assumption and failure | Cost |
|---|---|---|---|
| Focus or gradient summary | Loss of sharp detail | Blank regions can look blurred. Printing and noise inflate sharpness | One or several image passes |
| Clipping and highlight masks | Potentially lost contrast | Pale targets and white backgrounds also trigger them. A dark shadow can obscure detail without clipping | Linear in pixels |
| Local contrast and coverage maps | Spatially concentrated problems | Uneven target distribution can mimic poor coverage | Several reduced-resolution maps |
| Learned reviewability model | Repeated complex failure patterns | Needs stable label policy, sufficient hard cases and calibration under shift | Separate training and runtime burden |

#### Applicability to this project

A high model score says little about objects hidden beneath reflections. An empty suggestion set provides no distribution of low scores at all. Keep image evidence, model uncertainty and the researcher's reviewability decision separate. No diagnostic should set the final count.

#### Failure modes

A global blur threshold suppresses legitimate sparse plates. A small saturated patch can obscure a critical area while occupying little of the ROI. Quality-based rejection can inflate accuracy by excluding hard photographs.

#### Existing implementations

NumPy reductions, OpenCV derivatives and scikit-image filters and exposure functions suffice. The existing workflow already distinguishes unreviewable status from reviewed zero.

#### Recommendation

Record flags alongside the unmodified photograph. Introduce a visible warning only if it predicts a meaningful problem or helps a researcher find errors. Preserve manual access after model failure. If the photograph cannot support a count, record no numerical result.

#### Experimental validation

Compare warnings with independently adjudicated visibility, missed points and review time. Report missed problematic cases, false alarms, review coverage and outcomes among flagged and unflagged plates. Test whether showing warnings changes time or induces unwarranted rejection.

#### References

[A, §4][A] · [B, uncertainty triggers][B] · [Li et al.][R] · [Scikit-image filters][SF] · [Q05][P5]

### 5.3. Dish localization, ROI and peripheral evidence

#### Purpose

Define which centers are eligible and reduce distraction from the background without erasing targets near the rim.

#### Necessity

The saved outline and shared membership test are mandatory. Classified assistance proposes a fit and offers manual drawing when fitting fails. Polygon editing and multiple dishes require further decisions.

#### Available techniques

Fit a circle manually and adjust the axes and clockwise angle. Optional initializers include a circle Hough accumulator, edge contours followed by a robust ellipse fit using random sample consensus (RANSAC), or a segmentation model trained to locate the dish. A crop is a computational optimization. It does not define membership.

#### Comparative evaluation

| Technique | Strength | Limitation and assumption | Cost and fit |
|---|---|---|---|
| Researcher-adjusted ellipse | Directly specifies evaluated area and handles moderate obliquity | Variation between reviewers and uncertain inner versus outer rim | Small interaction cost, already available |
| Hough circles | Simple initialization for nearly frontal views | Inner and outer rings compete. Sensitive to missing edges and radius search | Accumulator grows with location and scale search |
| Contours plus RANSAC ellipse | Can reject outlier edge points and tolerate tilt | Short visible arcs make the fit unstable. May fit the holder | First ellipse proposal to test |
| Learned support mask | Can learn complex outlines under repeatable conditions | Needs a defined rim label and support masks. A mask requires conversion to current geometry | Highest development burden, defer |

#### Applicability to this project

Use the [shared geometry rule][P14]. With displacement $(d_x,d_y)$ from the ellipse center and clockwise angle $\theta$ in the y-down image, compute $u=d_x\cos\theta+d_y\sin\theta$ and $v=-d_x\sin\theta+d_y\cos\theta$. The test is

$$
q=(u/r_x)^2+(v/r_y)^2\leq 1+\epsilon.
$$

Use the implementation’s rounding allowance. For error analysis, $\sqrt q$ is a dimensionless radial coordinate. Its relationship to physical distance varies with direction for an ellipse. Retain an exterior context margin in a rectangular crop where possible. Ignore exterior pixels when estimating statistical background if they bias it. Apply the authoritative membership test to the restored center. Store out-of-ROI suggestions separately, exclude them from the starting set and require acknowledgment before completion.

#### Failure modes

Blackening the exterior before convolution creates an artificial edge. Clipping a component or box at the ellipse before computing its center can move it inward. Oblique projection changes apparent size across the dish. A fitted ellipse alone does not uniquely determine a physical perspective calibration. An overly small outline can make both suggestions and a reference derived from that outline miss the same targets.

#### Existing implementations

Reuse the existing Python and TypeScript geometry and T04 fixtures. OpenCV contour and ellipse operations and scikit-image robust fitting are suitable for experimental initialization.

#### Recommendation

Compare contour fitting with RANSAC against a circle control, keeping the researcher-confirmed ellipse authoritative. Use a peripheral flag instead of hard rim erosion. Avoid rectification unless its transform is identifiable, invertible in the required domain and improves the complete task.

#### Experimental validation

Use a common locked ROI for algorithm comparisons and independently drawn ROIs for workflow comparisons. Record rim misses, out-of-ROI proposals, changes in eligible reference centers, setup time and impossible fits. Test tangencies, rotations, clipped rims, text crossing the outline and small perturbations of axes and angle.

#### References

[FR-06 and FR-10][P1] · [Exclusion policy][P2] · [OpenCV shape operations][CVS] · [Scikit-image measurement][SM] · [Zhang][Z]

### 5.4. Photometric preprocessing and artifact handling

#### Purpose

Increase separability of targets and background where it improves localization, preserving weak signals and the original evidence for review.

#### Necessity

A defined input type, channel order and intensity range are required. Enhancement, smoothing and artifact suppression are conditional and branch-specific.

#### Available techniques

For classical analysis compare lightness, selected RGB or Lab chromatic channels, and local color contrast. Estimate the slowly varying background with a large-scale filter, rolling ball, morphological opening or closing, or a robust low-order surface. Compare an additive residual $I-B$ with a normalized ratio $I/(B+\epsilon)$ only where the denominator is reliable. White and black top-hats target small bright and dark structures respectively. Contrast-limited adaptive histogram equalization (CLAHE) remaps local histograms. Retinex-type log ratios need a plausible illumination model.

#### Comparative evaluation

| Technique | Strength | Principal assumption or information loss | Cost and suitability |
|---|---|---|---|
| Minimal RGB with documented model normalization | Reproducible, retains color for learning | Can leave lighting variation in a weak training domain | Low, learned control |
| Grayscale, Lab lightness or color difference | Simplifies thresholds or isolates chromatic contrast | Equal lightness can hide colored regions. HSV hue is unstable near gray | Low, compare on development images |
| Rolling ball, top-hat, broad surface fit | Suppresses smooth background gradients | Scale must exceed relevant targets yet follow the background. Dense foreground contaminates the estimate | Radius-dependent, potentially expensive at full size |
| CLAHE or local log ratios | Can expose faint structures | Amplifies compression blocks, labels and halos. May shift a trained model’s input distribution | Moderate, ablate separately |
| Median, Gaussian, bilateral filtering | Can suppress isolated noise or preserve selected edges | Can remove tiny objects, join neighbors or shift local peaks | Kernel-dependent. Bilateral filtering can dominate a CPU pipeline |
| Artifact masks and contextual features | Track suspected reflections, text, scratches, bubbles or holder edges | Hard suppression erases overlapping valid evidence. Inpainting fabricates detail | Prefer diagnostics or contextual classification |

#### Applicability to this project

Use a signed or floating-point residual to avoid unsigned wraparound. Select polarity from development evidence. Where both polarities are needed, reconcile coincident candidates. Scale windows from observed target diameters or relative dish size and record the scale assumption. A filter window chosen in preview pixels has no fixed meaning on the original. Preserve sufficient context across tile borders or compute a common background field to avoid seams.

#### Failure modes

A window comparable to object size flattens the signal. Broad targets can disappear during subtraction. Contrast enhancement can turn a faint ring into multiple peaks. Sequential subtraction, normalization and sharpening may eliminate the evidence each was intended to recover. Saturation and occlusion cannot be undone reliably.

#### Existing implementations

Use scikit-image filters, morphology, exposure and rolling-ball operations, SciPy numerical filters or OpenCV equivalents. CFUCounter and OpenCFU provide examples of adaptive choices. Cao’s correction was evaluated inside a backlit multistage system.

#### Recommendation

Keep a minimal control for each method. Add one correction at a time for a diagnosed error. Fit any color normalization only on development data. Match model training and deployment transforms. Exclude synthesized pixels from counting evidence.

#### Experimental validation

Compare unchanged inputs with each alternative on identical ROIs. Stratify changes in small-target recall, broad-target misses, artifacts per plate, merge rate, time and memory by camera and contrast. Test preprocessing interactions with the detector separately from the classical path.

#### References

[OpenCFU][O] · [CFUCounter][Z] · [Cao et al.][C] · [Rolling ball][RB] · [Exposure functions][SE] · [Filters][SF]

### 5.5. Spatial sampling, tiling and coordinate reconstruction

#### Purpose

Keep enough spatial evidence to distinguish close centers under a practical compute and memory budget.

#### Necessity

Document the sampling policy for every method. Tiling is conditional. Inversion of every applied transformation is required.

#### Available techniques

Use a native-resolution crop, a single aspect-preserving resize with padding, a larger model input, a pyramid or overlapping tiles. Let a crop have width $W$, height $H$ and nominal square network input $T$. For an isotropic fit, $s=\min(T/W,T/H)$ and an original diameter $d$ appears as $sd$ pixels. The relevant quantities include the smallest visible diameter and spacing relative to the feature-map stride.

#### Comparative evaluation

| Policy | Strength | Weakness | Cost driver |
|---|---|---|---|
| One resized ROI | Whole-dish context, no seams | May erase weak peaks and merge neighbors | One inference |
| Larger single input | More detail with global context | Peak activation memory rises with area. Export may fix input size | Approximately proportional to pixel area for many convolutional models |
| Overlapping native tiles | Preserves small structures and bounds working memory when streamed | Duplicate predictions, partial targets and reduced context | Number of tiles, overlap, batch size and merge workload |
| Multiscale or whole-plus-tile fusion | Can cover widely differing sizes | Duplicate and score reconciliation becomes harder | Multiple passes. Reserve for diagnosed scale failures |

#### Applicability to this project

As a geometric illustration, a 13-pixel annotation width in AGAR 12994 becomes about 4.1 pixels when the entire 2048-pixel side is mapped to 640. This says nothing about the proportion of such targets locally. Inspect the projected width and neighbor-spacing distributions before selecting a resolution.

For tile side $T$ and stride $h$, covering a width $W$ takes $1+\lceil\max(0,W-T)/h\rceil$ tiles with a final edge-aligned tile. Multiply by the analogous height count before dropping tiles with no relevant support. As an illustration, 4000 × 3000 at $T=640$, $h=512$ requires up to $8\times6=48$ forward crops. One float32 plane of that full image occupies about 48 MB before additional arrays or activations. Actual latency requires measurement.

Retain the actual crop or tile origin $(x_0,y_0)$, scale after integer rounding $(s_x,s_y)$ and left/top padding $(p_x,p_y)$. For continuous edge coordinates $(x_m,y_m)$ in the model input,

$$
x=x_0+(x_m-p_x)/s_x,\qquad y=y_0+(y_m-p_y)/s_y.
$$

Undo any additional geometric transform in reverse order. Confirm whether the library already returns original coordinates. Transform boxes and points consistently before global comparisons. A point head must also invert output stride and any learned subpixel offset.

#### Failure modes

A clipped target can yield two displaced centers. Overlap can multiply training labels for the same object, and omitting all empty tiles can weaken artifact rejection. Tiling changes apparent prevalence and context. A large object may never fit a tile. Dense inference can hit a per-tile or per-image cap before merging.

#### Existing implementations

The SAHI library provides slicing and merging. The study repository illustrates split and training recipes. Existing project geometry remains authoritative for inclusion.

#### Recommendation

Benchmark the single ROI before committing to tiling. Preserve some negative tiles, group before cutting, specify how truncated training boxes are retained or ignored and stream a bounded batch. Record the policy for last tiles, padding and any additional full-image pass. Use measured sizes and errors to choose overlap.

#### Experimental validation

Compare fixed weights across inference policies and independently train matched whole-frame and tiled versions. Evaluate stitched plates, including border bands, staggered tile origins and targets larger than a tile. Record pixel throughput, actual tile counts, optimization updates, recall by projected size, duplicates and peak memory.

#### References

[Phone experiment][K] · [Study code][KS] · [SAHI][SA] · [AGAR study][G] · [Coordinate contract][P2]

### 5.6. Classical candidates and traditional machine learning

#### Purpose

Produce an interpretable set of centers without requiring a locally trained neural model. Diagnose whether errors arise in candidate generation, separation or classification.

#### Necessity

Prioritize as a research baseline. This branch is an alternative producer. It need not precede a neural detector.

#### Available techniques

Global Otsu thresholding separates histogram classes by between-class variance. Adaptive mean, Gaussian or Sauvola thresholds estimate local support. Multi-threshold methods accumulate stable regions. Connected-component labeling yields regions for measurement. Opening removes small structures and closing fills short gaps. Scale-normalized Laplacian of Gaussian (LoG) or Difference of Gaussians (DoG) extrema propose centers directly. Maximally stable extremal regions (MSER) or edges and contours provide other candidate sources.

Traditional learning can label pixels from intensity, color and multiscale texture, or classify regions using area, eccentricity, solidity, circularity $4\pi A/P^2$, local contrast, local binary patterns, co-occurrence statistics or gradient histograms. Random forests, support vector machines (SVMs) and gradient boosting can combine these features. Unsupervised clustering estimates groups without assigning a reliable target identity by itself.

#### Comparative evaluation

| Technique | Strength | Failure condition | Data and computational cost | Suitability |
|---|---|---|---|---|
| Global threshold plus components | Simple diagnostic and reproducible mask | Unimodal foreground/background mixture, gradients, busy text | No training, a few linear passes | Control for clear images |
| Local or multilevel thresholds | Can tolerate smooth variation | Window and polarity sensitivity, halos and edge fragmentation | Window-dependent or repeated passes | Primary classical candidate |
| LoG/DoG, extrema | Outputs scales and locations without a hard mask | Weak or flat centers, noncompact objects, scale mismatch and multiple responses | Response maps across scales. Stream scales to reduce memory | Independent challenger or source of seeds |
| Edges, contours or MSER | Helpful for stable outlines when interiors vary | Broken boundaries, nested rings and printing | Several passes, candidate-dependent | Conditional |
| Pixel classifier plus components | Exploits texture and nonlinear color cues | Needs representative pixel labels and still merges connected foreground | Feature stack at many pixels can be memory intensive | Investigate when intensity alone fails |
| Candidate classifier or clustering | Interpretable features can reject repeated artifacts cheaply | Cannot recover omitted candidates. Clusters can separate by phone or background | Labeled positive and hard negative regions for supervised methods, low per-candidate cost | Useful middle option if candidate recall is high |

#### Applicability to this project

Use the same confirmed ROI and eligibility rule for all classical tests. Fix neighborhood connectivity, window size, polarity and kernel and size units. Derive population bounds from development photographs. Avoid requiring the reviewer to tune thresholds or choose training examples on every plate. A method that requires tuning must include that time in its result.

#### Failure modes

Closing joins neighbors, opening deletes small targets, and hard circularity limits penalize oblique or irregular instances. Touching regions can dominate component area statistics. Region classifiers trained only on obvious negatives tend to fail on the artifacts admitted by the candidate generator.

#### Existing implementations

Scikit-image and SciPy cover the baseline. Scikit-learn supplies classifiers and pipelines. The OpenCFU implementation accumulates threshold support before watershed. Zhang combines adaptive thresholding, clustering and watershed. AutoCellSeg uses user feedback. Ferrari’s favorable CNN comparison concerns presegmented aggregate crops. It gives limited evidence about proposal recall on full phone images.

#### Recommendation

Begin with an intensity or local-contrast channel, global control and adaptive alternative. Label components, retain diagnostic features and split only supported groups. Compare an extrema producer independently. Add a shallow classifier only when prefilter recall is adequate and recurrent false positives dominate.

#### Experimental validation

Measure proposal recall before filtering, false positives per empty plate, gains and losses after each rule, and sensitivity to scale and window changes. Compare frozen presets with any interactive variant under a timed protocol. Train classifiers on the same proposal distribution they will see at inference, with plate-grouped splits.

#### References

[Geissmann][O] · [Khan et al.][AC] · [Zhang][Z] · [Ferrari et al.][F] · [Blob examples][SB] · [Measurement][SM] · [Scikit-learn][SKL]

### 5.7. Learned detection, segmentation and counting formulations

#### Purpose

Learn appearance and context when fixed signals fail, while retaining the ability to point to each proposed target.

#### Necessity

A learned branch deserves comparison once suitable labels or verified weights exist. Neither training nor mask prediction is a prerequisite for the current application.

#### Available techniques

Box models regress object extent and score. Point models learn peaks or sets of centers. Semantic segmentation estimates foreground membership per pixel. Instance models predict separate masks, radial distances or center-directed flows. A density model preserves mass under integration. An aggregate classifier estimates a discrete group size. A promptable model proposes masks conditional on spatial prompts. These objectives imply different labels, post-processing and types of error.

#### Comparative evaluation

| Family and examples | Evidence returned | Main advantage | Assumptions and failure modes | Relative cost and fit |
|---|---|---|---|---|
| Compact single-stage boxes, e.g. YOLO-like detector or RetinaNet | Boxes and scores | Existing public boxes, scale estimates and simple midpoint conversion | Small targets lost at coarse stride. Suppression may erase true neighbors | Moderate training and inference, tile-dependent. Lead box trial |
| Proposal-based Faster or Cascade R-CNN | Refined boxes and scores | Mature AGAR comparators, explicit proposals | Proposal limits and small-object settings matter. Multiple stages add latency | Useful research reference with more memory and tuning |
| Set prediction, e.g. DETR variants including RT-DETR | Learned query-to-object assignments | Can reduce within-view dependence on heuristic suppression | Finite query budget, training and export complexity. Cross-tile duplicates remain | Investigate if conventional suppression is a measured problem |
| Center heatmap or point sets | Peaks, optional offsets and scale | Direct point supervision, closest to manual annotation | Neighboring peaks collide at coarse stride. Peak width and suppression affect close pairs | Potentially compact. High priority if boxes are expensive |
| U-Net or U²-Net semantic mask | Dense foreground probability | Useful where boundaries or weak diffuse foreground carry the signal | Needs appropriate masks or weak-label validation. Connected areas need a separation rule | Dense outputs and feature memory. Conditional |
| Mask R-CNN or instance head | Per-instance support and location | Can retain irregular shapes and help separate resolvable contacts | Costly masks, occlusion ambiguity, proposal and stitching errors | Conditional on residual errors or a separately approved measurement need |
| StarDist, flow or offset fields such as Cellpose-style models | Radial polygons or pixels grouped by direction to centers | Shape and spatial organization can help in crowded regions | Star-convex assumption fails for deeply concave targets. Flow fields can fragment weak regions. Pretraining differs from dish photos | Mask training and post-processing burden. Experimental |
| Density regression, direct count or group cardinality | Integrated density, scalar or integer per group | Useful comparator when boundaries are weak or only totals exist | Accurate mass or group size need not identify any center. Edge mass can be truncated | Unsuitable as sole assisted result. Density reporting deferred |
| SAM/SAM 2 and lighter promptable variants | Prompt-dependent masks, sometimes many alternatives | Potentially useful to annotate a targeted subset | Prompt placement supplies location information. Neither exhaustive coverage nor target identity follows from a mask | Measure full prompting and correction cost. Defer unattended use |

#### Applicability to this project

Pool visible instances only to compare localization methods. Include contamination locations where independently labeled. Retain original public class metadata and explicit mappings for error analysis. A published 24-class mean average precision (mAP) cannot be converted algebraically to one-class AP or establish accuracy on a researcher's palette.

For a box model use the midpoint as the first marker hypothesis. For a point model train local maxima around annotated points with a documented spatial width, optional subpixel offsets and a peak decoder. Points alone do not supervise physical extent. For a semantic or instance model compare an area centroid with an interior distance maximum when a centroid falls outside a concave component. Compare all models as point sets before comparing any richer labels.

A center heatmap encodes where a peak should occur. Its integral generally has no count meaning. A density target constructed from unit-mass kernels satisfies $\int D(x,y)\,dx\,dy\approx n$. Nearby masses can form a single peak. The [AGAR density study][D] is direct evidence for density modeling on count-labeled examples. It does not validate recovery of invisible objects in photographs labeled uncountable.

#### Failure modes

A pretrained natural-image detector lacks a validated colony class. Transfer can exploit device, printing or background shortcuts. A model trained on crops that always contain foreground can hallucinate objects on empty plates. Point, box and mask heads can all face effective count ceilings. Prompted annotation can anchor reviewers and contaminate an independent test.

#### Existing implementations

TorchVision provides reference pre-trained detectors and instance models. Ultralytics and SAHI provide a direct research comparison if use terms permit. StarDist, Cellpose and SAM 2 have public code and model resources. Naets et al. demonstrate an interactive Mask R-CNN use case in a narrow domain. The center representation is supported methodologically by Zhou et al. Its competitiveness on these photographs is an open hypothesis.

#### Recommendation

Test a verified reusable box detector first. If reuse fails, compare a compact model trained with public phone boxes. Consider a point model when local clicks are reliable and cheaper. Prefer a higher-cost mask or offset model only if the residual error warrants it. Do not place a foreground gate in front of a detector until its missed-target cost has been quantified.

#### Experimental validation

Compare public-only transfer, local-only adaptation and public-to-local adaptation using the same local holdout and label budget. Time annotation. Include learning curves over independent plates and repeated training seeds. Compare learned branches with the classical and manual controls. Evaluate a prompt-based helper separately, recording who supplied each prompt and the time required.

#### References

[Phone detector][K] · [AGAR comparison][GC] · [Objects as Points][PT] · [Cao et al.][C] · [Naets et al.][N] · [SNDM][D] · [StarDist][SD] · [Cellpose][CP] · [SAM 2][SAM] · [TorchVision models][TV]

### 5.8. Adjacent instances and unresolved groups

#### Purpose

Represent distinct visible targets once each, including when two touch. Preserve ambiguity where a unique decomposition cannot be justified.

#### Necessity

Evaluate close pairs for every method. Explicit separation is conditional on evidence of merged foreground or missing instances.

#### Available techniques

On a plausible foreground component compute its Euclidean distance to background. Find stable interior maxima, suppress shallow or implausibly close peaks and use the retained seeds for watershed on the negative distance restricted to the component. Alternatives use intensity extrema, concave contour pairs, learned boundary or offset fields, or an independent point predictor. A group-size classifier can signal disagreement with the number of localized centers.

#### Comparative evaluation

| Technique | Useful conditions | Characteristic failure | Cost and decision |
|---|---|---|---|
| Marker-controlled watershed | Compact touching shapes with distinct cores | Noisy peaks split one target. A small neighbor beside a large target may have no peak | Low to moderate for selected components. Classical reference |
| Contour concavity or shape fit | Clean necks, approximately convex targets | Naturally lobed objects split. Clipped or blurred outlines lack usable concavities | Modest computation, substantial shape assumptions |
| Direct box or point predictions | Distinguishable local structure even without a clean foreground mask | One proposal for two instances, suppressed neighbors or unresolved peaks | No extra pass if already available |
| Learned boundaries, offsets or instance masks | Repeated structured contacts and consistent annotated instances | Ambiguous labels can teach arbitrary divisions | Higher training and memory cost. Escalation path |
| Cardinality check and manual resolution | Group count is suspected but positions are weak | An integer cannot determine where markers belong | Diagnostic only. Include review time |

#### Applicability to this project

First determine whether close-pair errors arise before or after suppression. For a proposed split, keep either the parent or its children, never both. Treat uncertain parent-child relations as diagnostic evidence in the run. A reviewer can move and add a point for a missed neighbor, remove a duplicate or reclassify an existing point. A group has no editable numeric weight.

#### Failure modes

A cropped or thresholded mask changes distances and can shift seeds. More seeds can improve count MAE by compensation while producing false instances. If multiple decompositions are equally consistent with the pixels, exact recovery from the photograph is indeterminate. A public dataset’s density code cannot settle local reviewability.

#### Existing implementations

SciPy supplies exact Euclidean distances. Scikit-image provides local peaks, morphological extrema and seeded watershed. OpenCFU and AutoCellSeg illustrate alternative seed and feedback choices. Use trained instance libraries only with relevant evaluation labels.

#### Recommendation

Use a split rule on classical groups with evidence of multiple centers. For learned detections first inspect unsuppressed proposals. Try a local secondary split only for a recurring failure with reliable reference centers. If even independent readers cannot justify a total, use the agreed unreviewable policy.

#### Experimental validation

Label isolated, touching-but-resolvable and indeterminate groups separately. Record parent merges, excess child splits and adjacent-pair recall versus spacing and relative size. Compare no split, seeded watershed and a point or mask alternative. Keep ambiguous cases visible in coverage reports.

#### References

[Distance transform][EDT] · [Watershed][SW] · [OpenCFU][O] · [AutoCellSeg][AC] · [Aggregate classification][F] · [Validation review][R]

### 5.9. Reconciliation, artifact rejection and uncertainty

#### Purpose

Transform potentially redundant candidate records into a defensible starting set without losing evidence about suppressed objects, exclusion or failure.

#### Necessity

Check coordinates and membership for every suggestion. Reconcile duplicates when a producer can emit multiple views of an instance. Extra classifiers, calibrated probabilities and visible priority cues are conditional.

#### Available techniques

Hard non-maximum suppression (NMS) retains a high-scoring proposal and discards competitors above a box-overlap threshold. Soft-NMS decays scores. Fusion averages matched geometry. Tile ownership accepts centers from a designated core while using surrounding pixels for context. Point proposals can be matched across views by distance with a scale constraint and one-to-one assignments. Appearance, proximity to an artifact, area, solidity and neighborhood contrast are candidate features.

#### Comparative evaluation

| Method | Benefit | Failure mode and cost | Use |
|---|---|---|---|
| Global box NMS | Mature and simple | Can remove two close real objects or miss duplicate partial boxes. Naive pair comparisons are quadratic | Box control after canonical mapping |
| Soft suppression or weighted fusion | Can preserve alternatives or improve jittered boxes | Score decay shifts operating point. Fusion may place a marker between two true neighbors | Conditional, retune and rescore |
| Tile cores plus overlap matching | Limits competition to common support | Small coordinate changes can straddle a core boundary. Partial contexts can miss both copies | Strong alternative when seams dominate |
| Distance-based association | Works with points | A fixed distance can collapse neighboring targets. Transitive clustering can join entire chains | Match across relevant source views and test close pairs |
| Geometric and appearance filters | Cheap removal of recurrent artifacts | Hard size and roundness bands discard rare valid appearances | Use soft evidence until subgroup safety is demonstrated |
| Calibrated scores and plate warnings | Can focus inspection | A reliable score on emitted detections does not certify recall. Calibration can drift | Separate held-out calibration and workload test required |

#### Applicability to this project

Map candidates from all views before merging. Keep raw locations, scores, tile provenance and exclusion reasons in the research record. Apply the canonical eligibility rule before allowing an outside candidate to suppress an inside candidate. Resolve border conflicts explicitly, then recheck any fused center. Use a deterministic tie rule and log counts before and after every cap, threshold and merge. Within-model suppression may already have removed candidates.

Define a confidence event, for example a post-merge marker matching one reference point under the frozen protocol. Study binned observed precision and a proper probability loss such as the Brier score on a separate calibration sample. If needed, fit logistic or isotonic calibration to development predictions and test on independent plates. A classical response strength is not automatically a probability. Plate-level failure prediction requires separate evidence, including plates with no proposals.

#### Failure modes

Confidence ranking misses unproposed objects. A sharp prediction on printing can receive a high score. Appearance filters fitted on one device may suppress real targets on another. Expensive all-pairs merging can dominate high-density sessions. Quality-based abstention can conceal errors if omitted from the denominator.

#### Existing implementations

Use the detector’s documented post-processing, TorchVision NMS, SAHI utilities, SciPy assignment and scikit-learn calibration. Own the small layer encoding review membership, source-view constraints and exclusion reporting.

#### Recommendation

Begin with one transparent merge policy per representation. Inspect boundary conflicts, size outliers, repeated scores near threshold and unusually inconsistent tile predictions. Keep neutral scores internal until calibration and human benefit are shown. Low predicted risk cannot bypass completion.

**Class assignment.** A localization score measures a different event from correct assignment to a named target or contamination. Compare the [proposed classification policy](design/computer_vision_pipeline.md#3-propose-a-class-for-each-center) with an all-Uncertain starting set. Validate the class mapping on independent examples and abstain for unsupported names or ambiguous evidence. The contamination declaration prompts a consistency check. It supplies no labels. Keep the nonblocking Uncertain warning visible even if no confidence scores are shown.

#### Experimental validation

Save pre- and post-merge predictions for the same input. Examine seam duplicates, retained close pairs, false positives on empties, missed targets after each filter, cap hits, calibration by device and workload with and without warnings. Test sensitivity to confidence and overlap thresholds on development data only.

#### References

[SAHI][SA] · [NMS][NMS] · [SciPy assignment][LS] · [Calibration][CAL] · [Prediction settings][UP] · [ROI and revision rules][P2]

### 5.10. Counting, correction and reproducible results

#### Purpose

Reproduce the location and class of each item contributing to a reported count at a specific saved revision.

#### Necessity

Required. Pipeline confidence, a predicted scalar and an empty candidate cannot substitute for a review decision.

#### Available techniques

Use stable IDs and numbers. Replay add, move, remove and reclassify operations over the immutable starting set for classified reviews. Store optional evidence such as a box or score in the run, linked by marker ID. Separate the raw run, eligible starting set, current active set and frozen result.

#### Comparative evaluation

| Representation | Supports verification | Limitation | Fit |
|---|---|---|---|
| Editable scalar | No location audit | Replacement hides compensating errors | Exclude |
| Starting centers plus operations | Reconstructs exactly what changed and allows undo | Requires identity and coordinate discipline | Adopt existing design |
| Centers plus linked candidate evidence | Supports diagnosis, calibration and filtering audits | Storage and schema versioning needed | Recommended for evaluation |
| Full masks or dense maps in every review | Supports future contour analysis | Storage, edit semantics and transformation costs | Defer unless justified |

#### Applicability to this project

The starting set plus net additions minus net removals gives **all active markers**. In unclassified reviews this is the count on completion. For [classified reviews](data_model.md#classified-reviews), `final_count` is the sum of named target counts on completion. Count contamination and Uncertain separately. Reclassification can change the target total without changing the active set. Unstarted, draft and unreviewable records have no final counts. Failed or cancelled jobs cannot change the active review.

Bind a run to image identity and digest, input revision and sequence, proposed and confirmed outlines, target list, contamination declaration, settings, module and version, and job ID. Proposed research metadata adds a weight digest, preprocessing and transform versions, raw and suppressed candidates, runtime configuration, warnings and stage timings. Keep parameters and prompts separate from viewer state. The adapter cannot access working edits. Reject stale results and require explicit acceptance into a distinct review. Preserve source after every correction. Changed inputs start afresh. Corrections to completed results create a child draft preserving the basis of the prior result.

#### Failure modes

A net change of zero can conceal many operations. Reusing an old job after a new outline corrupts attribution. Re-running a nondeterministic model at export can change the report. A missing original or mismatched digest invalidates reproduction. Interrupted work and an explicit zero must remain distinguishable.

#### Existing implementations

The repository already supports geometry, ordered corrections, transactional saves and frozen print/PNG rendering. The planned job adapter and structured exports provide the integration boundary. Record research timing separately because persisted operations omit undone work.

#### Recommendation

Use a read-only processor producing immutable candidates. Keep compute away from the HTTP event loop, support cancellation between bounded units and serialize completion against cancellation. Preserve active work on failure. Generate outputs from the pinned revision and sequence after checking the digest. Keep the PNG caption below the full image, print reviewed records only, preserve missing counts as JSON `null` and blank CSV, and retain permanent simulation labels.

#### Experimental validation

Keep T05–09 and T12 as regression checks. Use [T15–T21](test_plan.md#classified-review-cases) for classified proposals, edits, warnings and output agreement. Compare IDs, positions, labels and counts. Prior reports must reproduce without a model installed.

#### References

[Review data model][P2] · [Job lifecycle][P3] · [Workflow][P4] · [Verification plan][P6] · [Current storage restrictions][P12]

## 6. Comparison of Alternative Pipeline Architectures

The localization comparisons below use the same canonical image and confirmed ellipse. Each producer hands its centers to the same assignment, correction and export steps. Effort is relative to the existing application and includes evaluation, maintenance and deployment. The estimates below are qualitative.

| Architecture | Expected strengths | Main limitations | Data requirements | Hardware requirements | Development effort | Project suitability |
|---|---|---|---|---|---|---|
| Manual points only | Establishes actual human effort with the same palette | Time, fatigue and observer variation | Independent references for evaluation | Existing desktop | Unclassified entry works on Linux. Classified entry is planned | Required control and fallback |
| Classical contrast → components or extrema → selective watershed | Inspectable, easy to trace failure to a stage | Sensitive to scale, polarity, contacts and artifacts | Development examples and independent evaluation, no fitting set required for fixed rules | CPU, multiple full-image arrays | Low to moderate. Tuning can grow | First algorithmic baseline and possible final choice |
| Classical proposals → shallow classifier → local split | Targets a recurring false-positive pattern with modest annotation | Irrecoverable errors upstream and many coupled parameters | Representative proposals with hard negatives | CPU, potentially costly pixel features | Moderate | Use when proposals have good recall |
| Single-crop compact detector → global centers | Short path, contextual discrimination and simple packaging relative to tiled inference | Loses small targets, label and domain dependency | Boxes for fitting, points for evaluation | Training accelerator useful, CPU inference to profile | Moderate | Essential learned control, viable if scale permits |
| Tiled compact detector → global reconciliation → flagged centers | Preserves detail, public phone evidence and reusable boxes | Extra compute, seam errors, contextual loss and score drift | Scale-matched boxes, negative regions and independent phones | Bounded CPU batches possible, GPU training usually advantageous | Moderate to high | Lead learned challenger when small features are lost |
| Center heatmap → peak decoding → close-pair checks | Matches local point annotation and review unit | No direct extent estimate, peak crowding and output-stride limits | Points, optional scale subset | Depends on backbone and map resolution | Moderate | Strong alternative when clicks predominate |
| Semantic mask → split or component classifier | Makes foreground errors inspectable and supports weak boundaries | Errors compound across foreground, split and classification. Cardinality alone is insufficient | Pixel masks plus center or group labels | Dense maps, CPU feasibility unknown | High | Conditional on identifiable foreground failure |
| Instance model → mask association → representative points | Rich evidence for shape and resolvable contacts | Mask cost, ambiguous boundaries, heavier stitching and packaging | Consistent instance labels | More memory for dense outputs, training accelerator useful | High | Conditional on demonstrable correction savings or new outputs |
| External complete counter | Independent implementation can reveal avoidable development | May lack canonical coordinates, immutable outputs or matching ROI and recovery semantics | Same independent photographs and references | Tool-specific desktop runtime | Low to try, potentially high to integrate | External comparator if terms and output permit |

**Interactions that can reverse the choice.** A high-quality foreground mask with merged instances can produce a poor count. An accurate group classifier cannot recover a group excluded by thresholding. Illumination correction can help a threshold and disrupt a detector trained on raw RGB. A model trained on a whole plate may depend on context lost by the same model at tile scale. Aggressive merging can erase the recall gained by tiling. A faster classical method can lose its advantage after parameter tuning. Compare complete paths at fixed operating policies, then isolate individual effects.

Both reports use *hybrid* in several senses. The preferred structure combines deterministic geometry and validation, one replaceable candidate producer and human review. A learned second pass on classical proposals, a detector plus selective watershed and an ensemble of independent producers are separate experiments. Running two complete detectors on every image needs evidence of complementary errors and a validated arbitration rule. No such evidence exists here.

## 7. Reusable Resources and Existing Solutions

Availability describes the primary pages and local artifacts inspected for this review. A visible file listing or model card is weaker evidence than a tested download. I did not install the research tools, run external checkpoints or verify an offline bundle. Maintenance descriptions reflect visible distributions, dependencies or research releases. No continuing support is assumed. Record licenses for the exact revisions, binaries, models and data used. The following is an engineering inventory, with unresolved permissions kept explicit.

### 7.1. Existing software and complete solutions

| Resource | Purpose and availability | License observed | Maintenance and integration limits | Recommended use |
|---|---|---|---|---|
| [OpenCFU][OR] | Public C++ application, repeated thresholds, morphology and watershed | GPL-3.0 | Older desktop stack. The original comparison used 19 plates and seven human readers [O] | Independent baseline on compatible images. Record settings and output type |
| [CFUCounter, Louis Zhang][ZR] | Public Python GUI and analysis source referenced by the paper | No clear license found in inspected repository | Small research snapshot. Availability of source alone is insufficient to plan redistribution | Inspect algorithm and compare permitted runs. Use established primitives for an independent baseline |
| [AutoCellSeg][AR] | Public MATLAB source, installers and feedback segmentation | GitHub now identifies MIT for repository code | Runtime v9.1 instructions, separate runtime terms and interactive choices | Conceptual and external baseline. Include setup and tuning time |
| [ImageJ Colony Counter][IJ] | Java plugin, automatic and manual interaction | GPL per plugin page | Legacy plugin, separate environment | Compare correction interaction or an independently recorded manual tally |
| [CoCo][CO] and [Fiji/Labkit macro][LK] | Public ImageJ macros using maxima and pixel classification respectively | CoCo license unconfirmed. Labkit macro repository displays CC0-1.0 | User thresholds or classifier and Fiji dependencies. Macro terms do not cover every dependency | Optional classical and shallow-learning comparators |
| [Külcü study implementation][KS] | Public splitting, slicing, training, evaluation and inference scripts | MIT now explicit | Research scripts use Ultralytics and SAHI under their own terms. No study checkpoint established | Adapt split and evaluation ideas. Verify the unit of scoring before reuse |
| [dedovskaya CFUCounter][DR] | Distinct AGAR Mask R-CNN desktop project | Repository code marked MIT | Python 3.6.3 instructions and external artifact. Does not fit the current runtime directly | Isolated reference only |
| [Phone-image ONNX example][XO] | Supplemental example with a local inference script | Project states MIT for code | README explicitly excludes models and source data | Inspect preprocessing and packaging assumptions only |

B's earlier uncertainty about AutoCellSeg, dedovskaya and the study scripts is resolved for the **visible code licenses**. Record the commit before copying code. A paper calling its software open source cannot resolve a missing license. A tool that exports only totals can enter a count comparison but cannot receive an inferred object F1 or serve directly as an editable producer.

### 7.2. Libraries and algorithm implementations

| Resource | Function and availability | License and maturity evidence | Integration decision |
|---|---|---|---|
| [Pillow][PL] | Existing decoder, orientation and rendering | MIT-CMU, project dependency | Reuse directly |
| [NumPy][NP], [SciPy][SP] and [scikit-image][SL] | Arrays, distance, assignment, thresholds, blobs, measurement and watershed | BSD-family, predominantly BSD-3-Clause with component notices. Public scientific packages. [Scikit-image 0.26.0][SWIN] lists CPython 3.14 Windows x86-64 wheels | Preferred experimental classical stack. Verify the joint lock, memory and bundle |
| [OpenCV][OCV] | Color transforms, morphology and geometric fitting | Apache-2.0 for 4.5.0 onward, review binary third-party notices | Add selectively for a needed operation or measured speed advantage |
| [Scikit-learn][SKL] | Feature models, clustering and calibration | BSD-3-Clause, documented Python APIs | Conditional on recurring errors and labeled examples |
| [TorchVision][TV] | Reference detectors, mask models and NMS | [BSD-3-Clause code][TVL]. Weights have separate terms. Check the paired PyTorch distribution | Research training and comparison, no assumed production dependency |
| [Ultralytics][UL] | Compact model training, prediction and export | Vendor describes AGPL-3.0 and enterprise options. Check project and weight terms before adoption | Conditional research option. Exporting a file does not establish new distribution rights |
| [SAHI][SA] | Model adapters, slicing and merging | [MIT license][SAL] for core repository, inspect bundled components | Try the library before owning tiling code. Validate defaults and global association |
| [ONNX Runtime][ORT] | Offline execution of exported graphs | MIT. [Version 1.31.1][OWIN] lists a standard CPython 3.14 Windows x86-64 wheel. [Installation notes][OI] identify a Visual C++ runtime prerequisite | First learned CPU deployment trial if export works. A listed wheel establishes no application-level compatibility |
| [OpenVINO][OV] | Alternate local runtime | Apache-2.0 repository. Target-specific packaging untested | Compare on suitable hardware if the first runtime is limiting. Ship one proven path |
| [COCO evaluator][CE] | Standard box and mask metrics | Source declares Simplified BSD. Defaults require review | Research metrics only. Verify caps, area ranges, class handling and coordinate semantics |

### 7.3. Public datasets

| Resource | Scope and labels | Access and license | Domain limitation and recommended use |
|---|---|---|---|
| [Makrai et al.][M] and [Figshare v3][MF] | 369 photographs from LG Nexus 5X, iPhone 6 and Huawei P30 Lite, 24 categories, 56,865 boxes, metadata and COCO, tabular, VOC and YOLO labels | Versioned deposit and download entry verified, CC BY 4.0. Files were not downloaded here | First public phone transfer trial. Limited backgrounds, near-parallel views and small independent image count. Check for repeated dishes and representation of empty plates |
| [AGAR][GA] | 18,000 photographs, two camera systems, four appearance groups, five target categories and separate defect and contamination labels in the local release | Official page offers research signup and specifies CC BY-NC 2.0. Local COCO v1.0 has matching license metadata | Available now for protocol debugging, stress cases and optional pretraining. Evaluate groups separately. Check permitted use before transferring artifacts |
| [Egli and Moucka, Dryad][DY] | 108 plates imaged using two phones and standardized and handheld conditions. Five archives contain original photographs and app screenshots | Public archive listings, [Dryad CC0 policy][DC]. Verify item contents and notices before reuse | Potential shift set. Listing does not establish a machine-readable manual reference for each file. Recover pairing and independent labels first. Screenshots are unsuitable as truth |
| [Ferrari clinical segments][F] | About 28,500 labeled image segments for aggregate size classification | Publication verified, current direct download and dataset terms unresolved | Conceptual basis for a group checker. No complete phone-plate evaluation |
| [Synthetic project fixtures][P15] | Orientation, asymmetric landmarks, outline and replay checks | Local test assets | Geometry and recovery only. Exclude from detector performance claims |

**Independent audit of the available AGAR release.** I aggregated the local `datasets/ds_agar/data/dataset/annotations.json` without modifying it. SHA-256 was `85b356edf9e7e78f258bdca0859bf6d04ed6e3590e9fffcd43215c7b88035b0a`. The findings below describe that copy. The directory is ignored by Git. Recheck the digest before reproducing these totals elsewhere.

| Check | Observed | Implication |
|---|---|---|
| Group `images` by sign of `items_count` | 12,271 positive, 1,218 empty, 4,511 marked −1 | Use the actual metadata. An empty target list can signify either empty or uncountable. Keep −1 outside numeric evaluation |
| Count annotations by `category_id` and `image_id` | 336,442 targets in IDs 0–4, 169 `Defect`, 886 `Contamination`. Target counts agree with nonnegative metadata. Empty image 12531 has a defect annotation | A positive class starts at ID 0. Remap explicitly for frameworks reserving 0 for background. Do not count all 337,497 annotations as colonies |
| Compare each segmentation polygon with its box corners | All 337,497 match rectangles | Box midpoints are proxy points. Rasterizing these polygons cannot supply true boundary supervision or segmentation validation |
| Check positive widths and heights and bounds $0\le x,y$, $x+w\le W$, $y+h\le H$ | 73 annotation boxes fail the combined check, including 70 targets on 57 images. Of those targets, 35 midpoints fall outside recorded dimensions | Inspect overlays before accepting, dropping or clipping. Quarantine unresolved cases and report their effect. Preserve pre-clipping centers for audit |
| Compare filename, individual JSON and COCO association on selected cases | `1000.json` contains `sample_id=1001` but its four boxes agree with COCO image 1000. `1001.json` gives 1002. The local ID-range table also disagrees with aggregate group counts | Join COCO `file_name` to the image and COCO `id` to `image_id`. Validate dimensions and overlays. Never infer a range-wide offset from these examples |
| Compare positive target counts to standard detector evaluation limits | 585 images exceed 100 targets after pooling categories. On 570 images at least one individual target category exceeds 100 | A default COCO cap of 100 can truncate a correct dense prediction set. Audit actual model, post-processing and evaluator limits independently |

**Why the cap matters.** Consider a hypothetical perfect prediction for every recorded target in this release, pooled into a single class, before any ROI or annotation exclusions. With at most 100 predictions retained per image, summing $\min(n_i,100)$ over nonnegative counts gives 305,065 possible matches for 336,442 targets. The ceiling on pooled recall would be **90.67%**, even with perfect locations. This arithmetic bound applies only to that population and cap. The [reference evaluator][CE] applies its limit per image and category when categories are active. Class-specific evaluation and a cropped or filtered test set have different bounds.

These are annotation-file checks and selected visual inspections. They do not verify every image, bounding box, plate identity or count. Derive splits from validated metadata and group repeated views. Use original annotation semantics for published comparisons. In a derived localization task, preserve contamination labels separately from defects. Verify coverage before scoring contamination. A dataset's categories cannot establish the lab's species assignments. Never import AGAR's countability cutoff into Q05. A reviewed project zero remains distinct from any dataset code.

#### Exploratory observations from the earlier proposal

The design notes at `b4b3de5` compared local AGAR files with the 369 public phone photographs in `datasets/ds_solymosi/`. They did not retain measurement scripts. These observations motivate comparisons and need reproduction before quantitative use. The phone photographs are distinct from the lab's intended transfers.

| Reported observation | Limit and implication |
|---|---|
| In sampled groups, 95–98% of AGAR bright/dark centers were darker than nearby background, while 99% of lower-resolution centers and 93% of phone centers were brighter. A yellow shift occurred in 86–96% of sampled AGAR objects and 10% on phones. | About 180–930 locations from 24–60 plates per group were compared with the area outside each box. Test both polarities. Repeated points on one plate are dependent. |
| A Lab color distance of at least 5 separated 82–96% of sampled centers from their surroundings. Requiring three times the local variation yielded 66–93%. | Compare local color residuals against a simple intensity control. Neither figure measures false positives from printing or glare. |
| Estimated neighbor overlap was 38% on countable AGAR plates and 56% for plates with 101–300 colonies. | Inscribed circles approximate bounding boxes. Evaluate close pairs against real point references. |
| About 7% of phone labels lay in the outer 10% of the estimated radius and 1.5% in the outer 4%. The median was 108 labels per plate and 28% exceeded 200. | Half the image size approximated the radius on close crops. Check peripheral inclusion and object caps separately. These files cannot resolve Q03. |

### 7.4. Pretrained models and model weights

The later [reuse brief](research/deep-research_agent-3.md) nominates WFSR detector boxes and NOVA as a fallback. Treat them as candidates for the [localization comparison](design/computer_vision_pipeline.md#2-propose-centers-inside-the-confirmed-roi). The original inventory below predates that brief. No checkpoint has demonstrated the lab's classified workflow or its Windows resource limits.

| Artifact | Access established | What remains unknown | Disposition |
|---|---|---|---|
| [Külcü study][KS] and [AGAR project][GA] | Study scripts refer to a locally produced `best.pt`. The AGAR page documents data access | No verified public, ready-to-run AGAR YOLO nano or study checkpoint identified from these sources | Reproduce a training comparison if justified. Avoid a schedule dependent on those weights |
| [Independent AGAR YOLOv8s project][AY] | README links `best_yolo_small.pt` and a U-Net trained with pseudo-masks | Linked YOLO download could not be verified. Repository statement about code does not establish weight rights, split integrity or target performance | Candidate for further artifact verification only |
| [dedovskaya][DR] | External [archive page][DW] resolves to a named Mask R-CNN ZIP | Archive contents, usable checkpoint, separate rights and modern compatibility unverified | Legacy experimental lead |
| [rotsl CFU card][RF] | Card identifies RF-DETR Small and Roboflow artifacts and displays MIT | File tree, provenance, independent benchmark and underlying weight permissions unverified | No direct integration decision |
| [CarbGeM][CA] | Public model description explicitly describes a private model repository | No public checkpoint verified | Exclude as a dependency |
| [TorchVision][TV] and [Ultralytics][UL] | General detector initialization available through established distributions | Exact checkpoint terms and local adaptation performance | Initialization only. Pin class map, source, license, digest and transform |
| [StarDist registry][SDW] and [Cellpose models][CPW] | Registered nuclei weights including `2D_versatile_fluo`, and documented Cellpose variants including `cpsam` | Applicability to dish photos and redistribution terms per artifact. Both [StarDist][SD] and [Cellpose][CP] repositories show BSD-3-Clause for code | Exploratory annotation or instance baselines. Specify exact generation and checkpoint |
| [SAM 2][SAM] | Official downloads, code and checkpoint terms under Apache-2.0 with separate third-party notices | Prompt burden, coverage and target-workstation speed | Optional annotation study. Smaller SAM alternatives in A were not independently qualified |

Keep a local manifest of the model source, artifact checksum, label map, input tensor layout and type, numerical range, normalization, resize policy, output decoding, score semantics, thresholds, training provenance and notices. Verify it offline before a run. A missing model must leave the manual workflow usable. Do not assume a public model is safe to deserialize or permitted to redistribute merely because its hosting page is public.

### 7.5. Other relevant resources

The [shared fixtures][FX] and [acceptance plan][P6] already define geometry and replay tests. Extend them with synthetic detections at crop and tile boundaries. The data descriptor includes annotation-placement checks, and the [SAHI study repository][KS] illustrates source-level grouping. The [COCO reference implementation][CE] makes its detection limits explicit. These resources reduce evaluation work even if no external detector is adopted.

## 8. Reuse versus In-House Development

Effort describes incremental implementation work. **Low** means direct reuse plus focused tests, **moderate** means adaptation and cross-layer validation, and **high** involves annotation, training or a substantial new contract. These categories are planning judgments.

| Component | Recommended strategy | Justification | Expected effort | Main risks |
|---|---|---|---|---|
| Original storage, EXIF, preview, image identity | Reuse directly | Existing protected coordinate path | Low | Accidental second decoding or color drift |
| Ellipse and corrections | Reuse domain functions and fixtures | UI, service and exports must agree | Low | Boundary rounding or divergent geometry |
| Classical operations | Compose mature scikit-image, NumPy and SciPy primitives | No need for custom filters, labeling or watershed | Moderate | Full-size buffers and scale tuning |
| Local benchmark and provenance | Develop a project-specific manifest, label policy and study harness | Public labels do not encode the project’s review rules | Moderate to high | Leakage, uncertain groups, incomplete coverage |
| Candidate classifier | Adapt library estimators if justified | Useful when proposal recall is sufficient | Moderate | Biased negatives and overfitting |
| Detector or center head | Adapt established training implementations | Public supervision and pretrained backbones reduce custom work | High | Label cost, rights, transfer and export |
| Tile generation and NMS | Reuse primitives, own coordinate and association tests | Geometry and duplicate policy depend on the review unit | Moderate | Border misses and incompatible defaults |
| Score and failure warnings | Own the decision policy, use library calibration | The event and acceptable trade-off are project-specific | Moderate | False reassurance, alert fatigue |
| Jobs and run records | Extend planned adapter, persist identity and candidate history in-house | Existing state ownership and explicit acceptance must survive retries | Moderate | Stale commits, cancellation races, source mislabeling |
| CPU deployment | Reuse an established runtime after equivalence tests | Avoid a custom inference engine | Moderate | DLLs, unsupported operators, offline resource lookup |
| Review, export and research timing | Reuse interaction and replay, add study instrumentation separately | Current net edits omit discarded actions and time | Moderate | Instrumentation changing behavior or saved reviews |
| Automatic dish masks, bespoke networks, mask editing and density output | Postpone | No established unmet need or supporting annotation policy | High if pursued | Scope growth and unsupported precision |

## 9. Recommended Technical Strategy

### 9.1. Initial baseline

Use **two controls**. First, time manual classified entry from an empty set with the same palette as the assisted condition. Second, use a locked classical method with a confirmed ellipse, full-resolution crop and context, a documented channel and polarity, an adaptive threshold, connected components, conservative candidate checks and selective distance watershed. Keep global thresholding and no-split versions as controls. Test LoG independently when foreground masks are fragmented. Use external counters only when inputs, settings and reference definitions can be reconciled.

This choice is justified by existing library support and direct classical colony studies by [Geissmann][O] and [Zhang][Z]. It requires representative evaluation images even though it can start without a fitted model. If marked artifacts dominate and the generator retains targets, test a shallow classifier. If proposals miss whole groups or faint targets, switch to a different generator before refining the filter.

### 9.2. Primary candidate architecture

**Evaluate outline fitting, center proposals and assignment independently.** Compare a robust ellipse fit with the circle and manual controls. For localization, test a reusable box detector before investing in training. Keep the full-resolution ROI, tile plan and transform metadata outside the model. Compare the same weights on one crop and overlapping tiles, then test a compact detector with public phone supervision if reuse fails. Choose a single crop if tiling adds no worthwhile benefit.

Use manual labels on suggested points as a control for any proposed class assignment. Check confidence in the assignment separately from confidence in the point. If size labels are unreliable or point collection is substantially easier, compare a point head. If higher raw recall induces more residual errors after correction, retain manual or classical entry pending a revised workflow trial.

### 9.3. Alternative approaches

| Observation on development data | Next comparison | What would justify switching |
|---|---|---|
| Stable contrast, simple classical errors and low correction effort | Classical versus learned at frozen settings | Comparable reviewed quality and useful time savings with lower maintenance |
| Strong candidate recall, recurrent artifact false positives | Shallow region classifier versus fixed rules | Improved held-out precision without suppressing rare appearances |
| Box placement varies, point placement agrees | Point heatmap versus box midpoint at equal annotation time | Better close-pair recall or less labeling work for comparable verified results |
| Errors concentrate in touching groups despite reliable individual labels | Local watershed, center offsets or masks versus unchanged detector | Fewer merges with acceptable excess splits, improved review time and reproducible labels |
| Excessive tiled latency | Larger single input, adaptive tiling, CPU runtime comparison | Similar subgroup recall and fewer delays on Windows |
| Irrecoverable visibility or unreliable independent references | Manual reviewability policy and unreviewable status | No numerical result unless a defensible reference exists. A new density task requires Q11 |

### 9.4. Incremental development strategy

1. **Protect the pilot.** Finish M2/M3 using deterministic fixtures. Test source labels, recovery, replay and exports. Do not use a real detector to complete simulation tests.
2. **Characterize the task.** Inventory routine transferred files and collect independent annotations on existing photographs. Agree on the decision rule and acceptable errors before opening a final test set. Establish manual timing with the same classified palette.
3. **Build a research harness outside the live review state.** Replay the same image and ROI snapshots through each producer. Save mapped suggestions, exclusions, errors and timing. Verify geometry and dataset adapters before interpreting accuracy.
4. **Compare frozen controls and learned candidates.** Use the experiments in Section 10. Investigate failure-specific alternatives only on development groups. If evidence is inadequate, report uncertainty and preserve the working manual route.
5. **Test the selected deployment path.** Compare source and exported model, then CPU runtimes only as needed. Exercise offline failure modes and the full human study on Windows 11. Keep reference labels hidden from participants.
6. **Decide under Q12.** Present held-out results, disagreements, coverage, operational benefit, artifact terms and a recovery demonstration. Only after acceptance extend the actual source enum, migration, API, translations and report contracts. Retain a way to disable the module without invalidating saved reviews.

### 9.5. Decision points

Adopt now the canonical frame, authoritative ROI, individual starting markers, independent references and reproducible evaluation. Keep the localization method, resolution, internal separation policy, classification model, runtime and abstention thresholds configurable in research. Freeze them before final testing. The first blocking decision is whether readers agree on the same instances. The last is whether assistance improves completed work within agreed quality limits. Neither an impressive public mAP nor a small pilot can close both decisions.

## 10. Experimental Evaluation and Validation Plan

### 10.1. Evaluation questions

| Question | Controlled input and endpoint | Primary comparison |
|---|---|---|
| Does fitting help? | Uncropped photograph, reference ellipse and peripheral centers | Area overlap, excluded points, adjustment time, acceptance and failure |
| Does the processor find the right instances? | Freeze original image, independently confirmed ROI and reference. Score eligible automatic centers before any edits, including results a user might decline | Matched point errors, per-plate count errors, failures and coverage on identical inputs |
| Are the proposed classes useful? | Fixed centers and an independent palette-specific reference, then the original proposed centers | Per-species and contamination confusion, coverage, abstention, residual errors and relabeling effort |
| Does the complete workflow help? | Let researchers outline, accept or reject suggestions, correct, save and complete. Score frozen results against an independent reference | Assisted versus manual reviewed errors, reviewability decisions and total elapsed time |
| Can this implementation ship? | Frozen model and settings, actual offline Windows application, representative sessions and failure injection | Equivalence, resource use, cancellation, recovery and revision integrity |

The product decision should be based on reviewed quality and workload together. Record automation quality separately so the team can identify why a workflow succeeds or fails. A plate without a numerical reference can still test correct routing and inappropriate issuance of a number.

### 10.2. Sampling and independent reference

1. **Inventory unchanged existing files.** Record pseudonymous plate and repeated-view group, session, device family if known, format, dimensions, orientation, transfer or recompression evidence, fraction covered by the dish, obliquity, visible artifacts, apparent contrast, target size and proximity, reference count and reviewability. Record missing metadata explicitly. Keep original photographs under local management.
2. **Sample routine work and difficult cases separately.** Use a consecutive or otherwise representative sample to estimate expected workload. Supplement with glare, edge cases, clipped dishes, empty, contamination-only and mixed plates, close pairs, atypical appearances and high counts for stress tests. Present challenge-set results separately unless population weights are justified. The reports’ suggestions of roughly 20–50 images are exploratory proposals. No fixed number is justified as sufficient for validation.
3. **Create a short annotation guide before fitting.** Define target inclusion, where to place a center for irregular shapes, how to handle a center on the ROI boundary, partial visibility, non-target marks, ambiguous groups and unreviewable images. Mark each visible target and contamination instance, recording its expected class or unresolved assignment independently of localization. Add boxes to a stratified subset for projected widths, size-dependent tolerances and box evaluation. Request true masks only for a defined mask experiment.
4. **Estimate observer uncertainty.** Have two researchers independently draw the outline and label points on an overlapping stratified sample without proposed markers or prior totals. Preserve both raw sets, disagreement counts, matched-center distances, reviewability agreement and time. Adjudicate disagreements with a documented rule or independent third reader. Use a repeat subset to estimate within-reader variation. Keep unresolved regions designated in advance and report their frequency.
5. **Preserve independent references.** Standardize the evaluation ROI independently of candidate output. Where feasible annotate visible targets across the full intended support before applying any experimental outline. Keep an adjudicated ROI as well as the operator ROI. Evaluate how many reference targets a user outline alone excludes. Never treat the corrections to the evaluated system as its own ground truth.
6. **Separate exact and partial evidence.** On plates with unresolved groups, do not force a single exact reference. Score explicitly labeled regions separately with a predefined ignore rule for centers in unknown areas. Report how many predictions and references are excluded. Use exact plate MAE only for fully adjudicated countable or confirmed empty cases. Retain unknown and unreviewable cases in status and coverage analyses.

### 10.3. Partitioning and generalization

Group all views of the same physical dish before splitting. Keep derivatives, augmented variants, repeated captures and tiles in the parent group. Where acquisition sessions or related series create dependence, use the larger grouping unit or conduct a separately blocked sensitivity analysis. Check file digests and near-duplicates across public and local sources. A unique filename or image ID cannot prove independence.

Reserve the local test groups before tuning. Fit preprocessing, candidate models, score calibration and operating thresholds using training and validation groups only. With limited data, use grouped cross-validation for development and separate calibration predictions, reserving later independent files for a final test. When independent groups are too few, label the result exploratory and report uncertainty. An inspected regression suite should remain separate from the final holdout.

Estimate public-to-local transfer on development groups before any local optimization. Preserve that model unchanged and score it alongside the locally adapted model at the single final evaluation. Where supported, hold out devices, sessions or acquisition conditions, report unseen combinations and disclose missing strata. A phone holdout also differing in density or background cannot isolate camera causality. Public scores, internal validation and external validation belong in separate tables.

### 10.4. Matching and counting definitions

**Localization.** Define candidate and reference centers in canonical pixels. On development images estimate a defensible distance tolerance from repeat annotations and target size. Use a fixed tolerance within a calibrated scale stratum or a prespecified fraction of a reference diameter, with sensitivity analysis. Avoid basing the allowed error on a predicted box that can expand to win matches. Keep spatial matching independent of the one-pixel transport requirement.

For a fixed operating point, form permitted point pairs within the tolerance without consulting their labels. Find a **maximum-cardinality one-to-one matching**, minimizing total distance among matchings of equal size. A gated bipartite solver or padded assignment with explicit unmatched costs can implement this. Forbidding impossible edges and prioritizing the number matched avoids a nearest-neighbor collision or a globally cheap but invalid pairing. Test ties, two predictions for one reference, nearby pairs and empty sets. [Assignment routine][LS]

Let $TP$ be matched pairs, $FP$ unmatched predictions and $FN$ unmatched reference points. For all locations on exact, common support,

$$
\hat n-n=FP-FN,\qquad
P=\frac{TP}{TP+FP},\quad R=\frac{TP}{TP+FN},\quad
F_1=\frac{2TP}{2TP+FP+FN}.
$$

A hypothetical plate with 50 references, 45 matches, five extra predictions and five misses has a predicted total of 50, zero absolute count error, ten unmatched locations and point F1 of 0.90. Ten unmatched locations need not imply ten gestures, since moving a marker could fix a pair. A scalar comparison reveals none of this.

Report pooled micro precision, recall and F1 along with distributions of per-plate results. State the denominator for each macro average. Mark undefined ratios explicitly. For example, an empty reference has no defined recall. Track false-positive counts and the fraction of empty plates with any suggestion separately. For nonempty plates with no detections, recall is zero. Report matched-distance quantiles alongside recall to expose selection bias.

**Assignments.** For spatially matched pairs with known references, cross-tabulate each named species and contamination against all predicted classes, including Uncertain. Report unresolved references separately. For each class report unmatched points and assignments into and out of that class. A wrong species is one location match but a miss for the true class and an extra for the predicted class. Record the fraction assigned, error among assigned points and unresolved count before and after review. The location identity above does not give the error in target totals when classes differ.

**Counts.** Apply the following separately to each species, their sum and contamination on the adjudicated support. For $N$ plates with a valid reference and numerical prediction, let $e_i=\hat n_i-n_i$. Report error in colonies per plate.

$$
\mathrm{bias}=\frac{1}{N}\sum_i e_i,\qquad
\mathrm{MAE}=\frac{1}{N}\sum_i |e_i|,\qquad
\mathrm{RMSE}=\sqrt{\frac{1}{N}\sum_i e_i^2}.
$$

Show the full distribution or quantiles of absolute errors, largest discrepancies and signed errors by reference count. Report MAE separately on reviewed results and automatic predictions. Record failures, exclusions and changes in denominator alongside each estimate. Never give a failed analysis a fabricated count. Compare common successful cases and all-assigned workflow results to reveal selective failure.

Percentage metrics are secondary. Mean absolute percentage error is undefined at zero. If reproducing a benchmark, state its exact symmetric formula and zero-zero convention. One option is to average $2|e_i|/(|\hat n_i|+|n_i|)$ with both-zero terms defined as zero and report the result as a percentage. Sparse plates can dominate. Correlation, regression slope and $R^2$ do not measure agreement.

Use a [Bland–Altman][BA] plot of differences against paired means. Approximate limits $\bar e\pm1.96s_e$ need reasonably stable, approximately normal independent differences. Inspect magnitude-dependent spread, skew, repeated plates and discrete zeros. Use stratified empirical quantiles or suitable repeated-measure methods when these assumptions fail. Statistical limits describe observed variability and cannot define acceptable error.

**Boxes and masks.** On real box references report average precision (area summarized under the precision–recall curve) at IoU 0.50 and across 0.50 through 0.95 in steps of 0.05. State class averaging, per-image limits and the evaluator’s score-ordered matching procedure. Use standard AP matching for benchmark reproduction and the fixed operating point with one-to-one center matching above for comparing producers. IoU is intersection area divided by union area. A small displacement can sharply reduce IoU on a tiny object. Where genuine masks exist, add pixel Dice or IoU, one-to-one instance overlap and split/merge counts. A high foreground Dice can coexist with a single fused instance.

**Audit saturation.** The [COCO evaluator][CE] defines default detection limits of 1, 10 and 100. Inspect model queries, top-k candidates, per-view limits, global caps and evaluator truncation separately. Test with a synthetic perfect prediction set exceeding normal limits. Report standard capped metrics for comparability and explicitly named higher-cap metrics with correctly configured summaries for dense evaluation. Always count the actual returned eligible set independently.

### 10.5. Comparative experiments and ablations

Run experiments in a predeclared order on the same source groups, adjusting only the intended factor. Select thresholds separately on development data for each method under the same decision criteria. Preserve a fixed-setting sensitivity run. Measure both accuracy and workload cost.

| Question | Controlled comparison | Diagnostic interpretation |
|---|---|---|
| Which stage loses candidates? | Global versus adaptive threshold, with and without background correction, then components versus extrema | Track proposal recall, text false positives and loss by size before any filtering |
| Is a split beneficial? | No split versus seeded watershed on matched components, then selective learned separation if warranted | Reduced merges should survive a check for excess splits and displaced points |
| Does detail justify tiles? | Cross training policy (whole, tiled) with inference policy (whole, tiled). Include larger whole-ROI input if feasible | Separates inference effects, training scale and interaction. Keep original split, initialization and augmentation policy comparable. Report optimizer updates and compute as well as epochs |
| Is merging the problem? | Use identical pre-merge hypotheses for NMS, ownership and association variants. Shift the tile grid | Compare boundary misses, duplicate rate, displaced centers and close-pair recall |
| Is public pretraining helpful? | General initialization, Makrai, AGAR and combined sources followed by equal local adaptation | Check for negative transfer and subgroup losses. Document training exposure and label mapping |
| Do boxes justify their cost? | Point and box supervision with matched plates, then matched annotation time | Separate modeling differences from the number of independent examples affordable |
| Does additional processing help? | Raw RGB versus each photometric transform, or no classifier versus a trained filter | Measure effects on small and faint targets. Retrain when the input distribution changes |
| Can the model be shipped? | Source runtime, FP32 export, optional INT8 or alternate runtime on identical pixels | Compare final centers, count differences, threshold flips, CPU latency and memory. Use representative development calibration data for static quantization |
| Does assignment help? | Identical centers with all-Uncertain or evidence-based initial classes | Check time, misclassification, residual errors and abstention by class |
| Do optional confidence cues help? | Same suggestions with or without prioritized inspection, retaining required warnings | Test whether warnings reduce time or hide high-confidence errors and unmarked areas |

Group results by device, apparent size and spacing, density, contrast, polarity, artifacts, boundary distance and obliquity. Report samples and uncertainty per stratum. A large collection of tiles from a few dishes supplies few independent experimental units. Use paired differences with confidence intervals obtained by resampling independent plate or session groups. Keep views and compared conditions together. Estimate model training variation separately. For repeated reviewer studies, account for reader and plate effects with a crossed analysis or appropriate clustered resampling. Use pilot variance and stakeholder-relevant differences to plan confirmatory sample size.

### 10.6. Human-assisted evaluation

Compare manual-from-empty, selected classical assistance and the leading learned candidate in a research build with identical viewer tools. Randomize and counterbalance method, order and difficulty across readers. Have different readers assess a plate under different conditions or separate repeated exposures to limit recall. Keep the independent reference hidden. A reviewer cannot be blinded to visible suggestions. Record prior exposure and use independent adjudication to detect automation bias.

| Measure | Capture | Interpretation |
|---|---|---|
| Reviewed correctness | Species, target-total and contamination errors, unresolved assignments, residual misses, extras, center displacement, unreviewable agreement and inappropriate numerical completions | Primary quality outcome after correction |
| Work required | Gross adds, removals, moves, reclassifications, undo/redo, restarts, abandoned assistance and accepted unchanged suggestions | Count gestures separately from net saved changes. Study-only observation or local logs are needed for discarded operations |
| Elapsed time | File selection to saved completion, with import, outlining, processing wait, inspection, correction and save intervals. Time exports separately | Include setup, retries and fallback under the originally assigned condition. Avoid double-counting concurrent intervals |
| Failure and coverage | Fraction returning candidates, explicitly accepted runs, completed counts, unresolved cases, warnings and full manual recounts | Distinguish an accepted starting set from a confirmed result. Report reasons and reference status |
| Observer effects | Errors retained from suggestions, unmarked misses, manual-only disagreement, order and fatigue | Check whether confidence cues bias attention away from missed regions |

Use the same reference-matching rules on both starting and final markers. Include manual edits to a true empty image, a convincing false positive, difficult borders and incorrect initial totals. Preserve reviewed zero as an explicit action. Keep any deliberately simulated cases labeled and outside scientific performance estimates. Report elapsed time for incomplete and failed cases separately as well as for completed cases.

### 10.7. Runtime, reproducibility and acceptance

Measure on the actual Windows 11 workstation with network access unavailable. Record CPU, memory, acceleration if present, operating system, runtime, thread settings, image sizes and tile counts. Capture cold start, model loading, decode, preprocessing, inference, reconciliation, time to editable markers, peak process memory, cancellation latency, responsiveness during a job and recovery. Repeat across a typical five-image session. Profile Linux separately. T11 concerns interface performance. [Windows plan][P9] [T11][P6]

Compare source and exported models first on a fixed diagnostic corpus with stored input tensors, then across the complete evaluation. Verify output order, score conversion, padding, suppression, coordinates and downstream decisions. Test a missing weight file, unsupported operation, absent library, interrupted job and stale result. A quantized model can be slower on some CPUs and can change near-threshold predictions. [Runtime guidance][OQ] Packaging for Windows requires a Windows build if using [PyInstaller][PI].

Archive a run manifest with case IDs and digests, annotation and partition versions, source commit, model checksum and license record, software lock, seeds, transform and threshold settings, matching policy, hardware and per-plate predictions, failures, edits and timings. Do not place private images or study logs in version control. Preserve immutable test references and a separate regression suite. A report must replay from saved state independently of inference reproducibility.

Before final testing, agree on acceptable automatic and reviewed errors, critical subgroup failures, incomplete-case handling, correction burden, useful time benefit and workstation constraints. Report intervals and exceptions, withhold deployment when criteria are absent or evidence inconclusive, and document the outcome under Q12. No numerical acceptance limits are inferred here.

## 11. Technical Risks and Failure Modes

Priority reflects potential for an undetected wrong result or a blocked workflow, followed by the difficulty of detecting and correcting it. It does not estimate prevalence.

| Risk or failure mode | Cause | Consequence | Detection or mitigation | Priority |
|---|---|---|---|---|
| Unjustified assignment | An unsupported name, ambiguous appearance or forced agreement with a declaration | Wrong species or contamination counts despite correct locations | Validate name mapping, use Uncertain, inspect disagreement and measure class errors against independent labels | Critical |
| Input information lost | Saturation, occlusion, severe blur or visually inseparable mass | Multiple totals fit the same pixels | Region inspection, independent review and unreviewable status. Avoid invented detail | Critical |
| Reference excludes visible targets | Incorrect outline, unrepresentative edge convention | Apparently accurate detector on incomplete support | Compare intended support and operator ROI against independent centers | Critical |
| Misalignment | EXIF applied twice, axes exchanged, tile origin or padding error | Correct-looking totals with displaced markers | Asymmetric round trips through overlay and full export, T03–04 | Critical |
| Silent ceiling | Query, post-processing or evaluator cap | Dense undercount or distorted recall | Instrument counts and stress with perfect synthetic proposals | High |
| Contact and seam errors | Bad seeds, clipped context or aggressive suppression | Merges, duplicates or excess splitting | Save intermediate candidates, shift grid and stratify close pairs | High |
| Artifact mimicry | Printed dots, reflections, holder, bubbles or texture | Confident extras, including on empties | Hard negatives, whole-ROI inspection and empty-plate analysis | High |
| Domain shift or unsupported transfer | New phone, different size distribution or image processing | Subgroup failures despite high average AP | Independent device/session tests and a manual fallback | High |
| Reference or partition errors | Repeated dishes, wrong joins, rectangular pseudo-masks, missing labels coded zero | Biased training and invalid validation | Verify overlays, grouping, roles and label semantics before fitting | Critical |
| Reviewer anchoring | Plausible incomplete overlay or score-based attention | Misses survive correction | Independent references, manual arm, inspect unmarked areas, compare warning conditions | High |
| False productivity gain | Timing inference alone or ignoring refused runs | Slower verified workflow | Randomized timed review with failures assigned to original condition | High |
| Wrong revision or source | Late job, stale acceptance, simulated substitution or rerun during export | False report attribution | Saved input checks, separate immutable runs and pinned replay | Critical |
| Failure interpreted as zero | Empty output, cancellation or unreviewable state mishandled | False numerical report | Distinct states and explicit zero confirmation, T05–09 | Critical |
| Memory, packaging or runtime failure | Full-size maps, excess threads, missing DLLs or attempted model download | Frozen interface or unavailable assistance | Bound working set, offline smoke test, cancellation, manual recovery | High |
| Unusable artifact or unclear terms | Inaccessible weights, incompatible software or data rights | Cannot reproduce or distribute chosen model | Resolve provenance early and retain an alternative training path | High |
| Unnecessary tuning burden | Multiple presets, classifiers or review controls | Inconsistent behavior across users | Track interventions, simplify presets and remove unhelpful stages | Moderate |

## 12. Open Questions and Missing Information

Priorities indicate the order in which answers can change the research design. Project question IDs refer to the existing register. Additional research questions here are proposals.

| Priority and question | Decision affected and reason | Evidence and route to resolution |
|---|---|---|
| First — Which instances and assignments can readers agree on? | Q11 fixes the palette and totals. Remaining uncertainty concerns visual evidence, touching objects and supported mappings | Independently label existing cases and measure agreement for centers and assignments separately |
| First — When is a total indefensible? (Q05) | Governs unresolved contacts, clipped rims, obscured regions and denominator for numerical evaluation | Adjudicate example plates and define reviewable, ambiguous-region and unreviewable handling without importing public cutoffs |
| First — Which files actually arrive? (Q01, Q03) | Affects codecs, orientation, ROI feasibility, one-dish assumption, color and scale | Inspect unaltered transfers from represented devices and record dimensions, EXIF, obliquity, clipping and multiple dishes |
| First — What are the actual size, shape, contrast, spacing, illumination and density distributions? (Q04) | Determines useful resolution, polarity, geometric filters, tile and proposal limits | Measure points and a box subset across routine and challenge images, separated by device and session |
| First — Which independent photographs and labels are available? | Controls feasibility of training, subgroup evaluation and a credible external holdout | Inventory existing groups, duplicates, reuse permissions, reader time and point/box agreement. Distinguish public data from local labels |
| Before selecting a method — What errors are tolerable before and after review? (Q12) | Governs operating point, acceptable subgroup risk, sample size and release | Stakeholders compare error examples, weigh misses versus extras and define quality criteria before testing |
| Before selecting a method — How much correction and delay are acceptable? (Q07, Q12) | Determines whether assistance beats manual entry and whether additional compute is worthwhile | Observe timed manual and assisted pilots, including refusal, alert burden, repeated outlines and error recovery |
| Before deployment design — Which CPU, RAM and optional accelerators are available? | Determines tile batching, runtime, training access and packaging | Inspect the intended PC and training resources, then measure representative cold and warm runs. No inventory policy is needed |
| Before distribution — Which dependencies, datasets and checkpoints may be used? | Can disqualify an otherwise strong architecture | Check actual distribution plans, notices and terms with the project owner for each pinned artifact |
| Before integration — What belongs in reports and new controls? (Q06, Q10–13) | Determines whether features beyond the agreed labels and four edits, such as polygons or confidence cues, are justified | Review actual exports and pilot issues, count repeated failures, and approve any change to requirements and tests separately |

## 13. Consolidated Decision Matrix

**Adopt** means supported by current requirements or implementation. **Prioritize** identifies early experiments. **Investigate** identifies promising options with insufficient evidence. **Conditional** requires the stated trigger. **Defer** postpones a plausible later need. **Exclude** indicates incompatibility with the current objective. Confidence concerns the stated decision, including a decision to defer. High indicates a close fit to the contract or strong evidence, moderate indicates uncertainty about transfer, and low indicates limited direct evidence.

| Processing stage | Preferred candidate | Alternative | Recommendation status | Confidence | Required validation |
|---|---|---|---|---|---|
| Image identity and frame | Existing Pillow path and canonical coordinates | New decoder if Q01 requires | Adopt | High | All EXIF, color and round-trip tests |
| Visual QC and status | Explicit reviewability and confirmed zero | Individual Uncertain markers allow completion | Adopt | High | Q05 examples, T07 and T18 |
| Numerical quality flags | Local blur, clipping and contrast | Learned triage | Investigate | Low | Error association and warning burden |
| ROI | Confirmed circle or ellipse, inclusive centers | Assisted initializer | Adopt | High | Q03, rim sensitivity and outlines |
| Automatic outline | Robust contour fit with confirmation | Circle control and manual drawing | Prioritize | Moderate | Intended ring, exclusions, adjustment time and failure recovery |
| Hard rim erosion or hidden target inpainting | Preserve visible evidence | Flag for review | Exclude | High | Conflicts with inclusion or evidence integrity |
| Photometric preparation | Defined minimal control plus tested residual | CLAHE or color transform | Conditional | Moderate | Demonstrated weak-contrast gain by branch |
| Classical localization | Adaptive components and selective watershed | Multiscale extrema | Prioritize | Moderate | Proposal recall, artifacts and timed corrections |
| Traditional ML | Shallow candidate classifier | Pixel classifier | Conditional | Moderate | Good candidate recall, persistent false positives |
| Learned localization | Reusable box detector, then compact model if needed | Center heatmap | Prioritize | Moderate | Transfer, eligibility, correction time and rights |
| Point supervision | Center heatmap with peak decoding | Box midpoint | Investigate | Moderate | Reader agreement, labeling time and close-pair recall |
| Resolution | Paired crop and tile study | Larger single input | Prioritize | Moderate | Separate training and inference effects on local files |
| Contacts | Selective marker watershed or learned centers | Instance masks or offsets | Conditional | Moderate | Merge and split errors on resolvable groups |
| Masks and prompt tools | Targeted annotation experiment | Independent manual outlines | Defer | Low | Demonstrated need, correction quality and prompt cost |
| Scalar or density-only output | Individual markers required | Separate future task under Q11 | Exclude | High | Current workflow requires editable instances |
| Duplicate control | Global mapping and representation-specific reconciliation | Tile ownership with association | Prioritize | Moderate | Seam, rim, cap and adjacent-instance stress tests |
| Classified markers | Named targets, contamination and Uncertain | Manual assignment on proposed centers | Adopt for classified review | High for interaction, untested model performance | T15–T21, classification coverage and residual errors |
| Score-based review order | Calibrated priority hints | Ordinary whole-ROI review | Investigate | Low | Independent calibration and reader-bias study |
| Saving and export | Immutable starts, ordered edits, explicit completion | Manual recovery after failure | Adopt | High | Exercise T05–09, T12 and classified replay T17–T20 |
| Learned deployment | FP32 ONNX Runtime CPU trial | OpenVINO on suitable hardware | Conditional | Moderate | Windows parity, resources, notices and offline smoke test |
| INT8 optimization | Only after a measured bottleneck | Retain FP32 | Defer | Moderate | Hardware-specific timing and threshold stability |
| Evaluation | Independent grouped image and workflow study | Grouped exploratory study pending new files | Adopt | High | Q12 criteria and sufficient independent groups |

The strongest commitments concern reproducible, editable results. Moderate confidence in a detector experiment reflects direct evidence on phones alongside missing local data. Confidence in automated quality warnings and mask assistance remains low because the relevant outcome is benefit to these reviewers. No row authorizes routine automated counts.

## 14. References

### 14.1. Project and secondary inputs

- **A** — [State of the Art in Automated Microbial Colony Counting Using Computer Vision][A]. Supplied Report A, sections 1–9.
- **B** — [State of the Art in Automated Microbial Colony Counting][B]. Supplied Report B, including its research appendix.
- **Later design inputs** — [Lab decisions](design/assisted_colony_review.md), [model reuse question](research/deep_research_prompt_model_reuse.md) and [reuse brief](research/deep-research_agent-3.md).
- **Project scope and status** — [README][P0], [requirements][P1], [workflow][P4], [open questions and decision log][P5], [roadmap][P7].
- **Project contracts and verification** — [data model][P2], [architecture][P3], [test plan][P6], [development][P8], [Windows release][P9].
- **Implementation inspected** — [Python project manifest][P10], [API schemas][P11], [initial migration][P12], [image decoder][P13], [geometry][P14], [inspector][INS], [completion actions][FIN], [fixture generator][P15], [shared fixtures][FX].
- **Local evidence** — Untracked `datasets/ds_agar/README.md`, `AGAR_id_list.md`, the COCO file identified in Section 7.3, selected JPEG/JSON pairs identified in Sections 2 and 7, the local copy of [AGAR 2021][G0], and `datasets/ds_haemolysis/README.md`. These files are local to the reviewed workspace and may be absent in a clean checkout.

### 14.2. Scientific publications

- **K** — Külcü S, Balpetek Külcü D (2026). [Overcoming resolution constraints in automated colony counting via a high-performance deep learning framework using SAHI][K]. *Scientific Reports* 16, 24516. [Full text][KPDF], Tables 2, 3, 5 and 6.
- **M** — Makrai L et al. (2023). [Annotated dataset for deep-learning-based bacterial colony detection][M]. *Scientific Data* 10, 497. [Full text][MPDF], Methods, Data Records and Technical Validation.
- **G** — Majchrowska S et al. (2021, 2025). [AGAR a microbial colony dataset for deep learning detection][G0], arXiv:2108.01234. [Assessing microbial colony counting, a deep learning approach with the AGAR image dataset][G]. *Neurocomputing* 630, 129654. Related descriptions of the same resource.
- **GC** — Majchrowska S et al. (2022). [Deep Neural Networks Approach to Microbial Colony Detection—A Comparative Analysis][GC]. [Open manuscript][GC0], §§3–5 and Tables 1–3.
- **H** — Heuser E, Becker K, Idelevich EA (2023). [Evaluation of an Automated System for the Counting of Microbial Colonies][H]. *Microbiology Spectrum*. [Full text][HPDF], Fig. 5 and discussion.
- **O** — Geissmann Q (2013). [OpenCFU, a New Free and Open-Source Software to Count Cell Colonies and Other Circular Objects][O]. *PLOS ONE* 8, e54072.
- **Z** — Zhang L (2022). [Machine learning for enumeration of cell colony forming units][Z]. *Visual Computing for Industry, Biomedicine, and Art* 5, 26. Figs. 3–5 and limitations.
- **AC** — Khan AUM et al. (2018). [AutoCellSeg][AC]. *Scientific Reports* 8, 7302. Adaptive segmentation, feedback watershed and post-editing. Method and software checks only.
- **F** — Ferrari A, Lombardi S, Signoroni A (2017). [Bacterial colony counting with Convolutional Neural Networks in Digital Microbiology Imaging][F]. *Pattern Recognition* 61, 629–640. Publisher abstract and excerpts for task definition and comparison.
- **C** — Cao L et al. (2024). [U²-Net and ResNet50-Based Automatic Pipeline for Bacterial Colony Counting][C]. *Microorganisms* 12, 201. Segmentation and component recovery, Table 1.
- **N** — Naets T et al. (2021). [A Mask R-CNN approach to counting bacterial colony forming units in pharmaceutical development][N]. arXiv:2103.05337. Preprint abstract, interactive workflow evidence only.
- **D** — Graczyk KM et al. (2022). [Self-normalized density map (SNDM) for counting microbiological objects][D]. *Scientific Reports* 12, 10583. Supplementary search for a direct density comparator.
- **PT** — Zhou X, Wang D, Krähenbühl P (2019). [Objects as Points][PT]. arXiv:1904.07850. General representation reference, with no claim of colony-domain accuracy.
- **R** — Li X et al. (2026). [Artificial Intelligence for Microbial Colony Analysis][R]. *Microorganisms* 14, 2251. Narrative review used for validation limits and task distinctions.
- **BA** — Bland JM, Altman DG (1986). [Statistical methods for assessing agreement between two methods of clinical measurement][BA]. *The Lancet*. Method-comparison reference.

### 14.3. Dataset deposits, applications and model artifacts

- [Solymosi N and Nagy S, annotated bacterial colony dataset, Figshare v3][MF] and [versioned record with license][MF3].
- [AGAR, NeuroSYS data access and license][GA].
- [Egli A and Moucka M, Dataset for quantification of CFUs using AI, Dryad][DY], [file inventory][DYF] and [repository reuse policy][DC].
- [OpenCFU][OR], [Louis Zhang CFUCounter][ZR], [AutoCellSeg][AR], [ImageJ Colony Counter][IJ], [CoCo][CO] and [Fiji/Labkit Colony Counter][LK].
- [SAHI-Colony-Counting study repository][KS] and [separate phone-image ONNX example][XO].
- [dedovskaya CFUCounter][DR] and [linked archive listing][DW]. [AGAR YOLOv8s and pseudo-mask project][AY]. [rotsl model card][RF]. [CarbGeM private-model description][CA]. See access limitations in Section 7.4.
- [StarDist implementation][SD] and [registered models][SDW]. [Cellpose implementation][CP] and [model descriptions][CPW]. [Meta SAM 2 implementation, checkpoints and licenses][SAM].

### 14.4. Technical documentation, reference implementations and distribution checks

- [Pillow license][PL], [ImageOps orientation handling][PIL] and [ImageCms color management][CMS].
- [NumPy license][NP], [SciPy license][SP], [Euclidean distance transform][EDT] and [linear sum assignment][LS].
- [Scikit-image license and component notices][SL], [Windows distribution][SWIN], [filters][SF], [exposure][SE], [measurement][SM], [rolling ball][RB], [blob detection][SB] and [marker watershed][SW].
- [OpenCV licensing][OCV] and [shape functions][CVS]. [Scikit-learn license][SKL] and [calibration guide][CAL].
- [TorchVision model documentation][TV], [license][TVL] and [NMS][NMS]. [Ultralytics terms][UL] and [prediction configuration][UP]. [SAHI library][SA] and [license][SAL].
- [COCO evaluation source and defaults][CE].
- [ONNX Runtime repository][ORT], [installation][OI], [Windows distribution][OWIN] and [quantization guidance][OQ]. [OpenVINO][OV]. [PyInstaller platform documentation][PI].

[A]: research/deep_research_user_a.md
[B]: research/deep_research_user_b.md
[P0]: ../README.md
[P1]: requirements.md
[P2]: data_model.md
[P3]: tech_stack.md
[P4]: workflow.md
[P5]: open_questions.md
[P6]: test_plan.md
[P7]: roadmap.md
[P8]: development.md
[P9]: windows_release.md
[P10]: ../pyproject.toml
[P11]: ../backend/src/petri/api/schemas.py
[P12]: ../backend/src/petri/storage/migrations/0001_initial.sql
[P13]: ../backend/src/petri/imaging/images.py
[P14]: ../backend/src/petri/domain/geometry.py
[P15]: ../tests/fixtures/make_images.py
[INS]: ../frontend/src/features/inspector/Inspector.tsx
[FIN]: ../frontend/src/features/inspector/FinishActions.tsx
[FX]: ../tests/fixtures/
[K]: https://doi.org/10.1038/s41598-026-55724-1
[KPDF]: https://pmc.ncbi.nlm.nih.gov/articles/PMC13451340/
[M]: https://doi.org/10.1038/s41597-023-02404-8
[MPDF]: https://pmc.ncbi.nlm.nih.gov/articles/PMC10382471/
[G0]: https://arxiv.org/abs/2108.01234
[G]: https://doi.org/10.1016/j.neucom.2025.129654
[GC]: https://doi.org/10.1007/978-3-031-11432-8_9
[GC0]: https://arxiv.org/pdf/2108.10103
[H]: https://doi.org/10.1128/spectrum.00673-23
[HPDF]: https://pmc.ncbi.nlm.nih.gov/articles/PMC10433998/
[O]: https://doi.org/10.1371/journal.pone.0054072
[Z]: https://doi.org/10.1186/s42492-022-00122-3
[AC]: https://doi.org/10.1038/s41598-018-24916-9
[F]: https://doi.org/10.1016/j.patcog.2016.07.016
[C]: https://doi.org/10.3390/microorganisms12010201
[N]: https://arxiv.org/abs/2103.05337
[D]: https://doi.org/10.1038/s41598-022-14879-3
[PT]: https://arxiv.org/abs/1904.07850
[R]: https://doi.org/10.3390/microorganisms14102251
[BA]: https://doi.org/10.1016/S0140-6736(86)90837-8
[MF]: https://doi.org/10.6084/m9.figshare.22022540.v3
[MF3]: https://figshare.com/articles/dataset/Annotated_dataset_for_deep-learning-based_bacterial_colony_detection/22022540/3
[GA]: https://neurosys.com/agar
[DY]: https://doi.org/10.5061/dryad.ncjsxksx9
[DYF]: https://datadryad.org/dataset/doi:10.5061/dryad.ncjsxksx9
[DC]: https://blog.datadryad.org/2023/05/30/good-data-practices-removing-barriers-to-data-reuse-with-cc0-licensing/
[OR]: https://github.com/qgeissmann/OpenCFU
[ZR]: https://github.com/louis8765/CFUCounter
[AR]: https://github.com/AngeloTorelli/AutoCellSeg
[IJ]: https://imagej.net/ij/plugins/colony-counter.html
[CO]: https://github.com/jiaxuanleong/coco
[LK]: https://github.com/amelie-andreas/Colony-Counter
[KS]: https://github.com/sercankulcu/SAHI-Colony-Counting
[XO]: https://github.com/xieyaozong/Colony-Counting
[DR]: https://github.com/dedovskaya/CFUCounter
[DW]: https://drive.google.com/file/d/19-mxrjV_EeSQAb7SppIVG_vgjse_pP7u/view?usp=sharing
[AY]: https://github.com/ayaelkhalil1015/bacterial-colony-detection/blob/main/README%20%281%29.md
[RF]: https://huggingface.co/rotsl/cfucount-repo
[CA]: https://huggingface.co/CarbGeM/colony-counter
[SD]: https://github.com/stardist/stardist
[SDW]: https://github.com/stardist/stardist/blob/main/stardist/models/__init__.py
[CP]: https://github.com/MouseLand/cellpose
[CPW]: https://cellpose.readthedocs.io/en/latest/models.html
[SAM]: https://github.com/facebookresearch/sam2
[PL]: https://github.com/python-pillow/Pillow/blob/main/LICENSE
[PIL]: https://pillow.readthedocs.io/en/stable/reference/ImageOps.html#PIL.ImageOps.exif_transpose
[CMS]: https://pillow.readthedocs.io/en/stable/reference/ImageCms.html
[NP]: https://github.com/numpy/numpy/blob/main/LICENSE.txt
[SP]: https://github.com/scipy/scipy/blob/main/LICENSE.txt
[EDT]: https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.distance_transform_edt.html
[LS]: https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linear_sum_assignment.html
[SL]: https://github.com/scikit-image/scikit-image/blob/main/LICENSE.txt
[SWIN]: https://pypi.org/project/scikit-image/0.26.0/
[SF]: https://scikit-image.org/docs/stable/api/skimage.filters.html
[SE]: https://scikit-image.org/docs/stable/api/skimage.exposure.html
[SM]: https://scikit-image.org/docs/stable/api/skimage.measure.html
[RB]: https://scikit-image.org/docs/stable/auto_examples/segmentation/plot_rolling_ball.html
[SB]: https://scikit-image.org/docs/stable/auto_examples/features_detection/plot_blob.html
[SW]: https://scikit-image.org/docs/stable/auto_examples/segmentation/plot_watershed.html
[OCV]: https://opencv.org/license/
[CVS]: https://docs.opencv.org/4.x/d3/dc0/group__imgproc__shape.html
[SKL]: https://github.com/scikit-learn/scikit-learn/blob/main/COPYING
[CAL]: https://scikit-learn.org/stable/modules/calibration.html
[TV]: https://docs.pytorch.org/vision/stable/models.html
[TVL]: https://github.com/pytorch/vision/blob/main/LICENSE
[NMS]: https://docs.pytorch.org/vision/stable/generated/torchvision.ops.nms.html
[UL]: https://www.ultralytics.com/license
[UP]: https://docs.ultralytics.com/modes/predict
[SA]: https://github.com/obss/sahi
[SAL]: https://github.com/obss/sahi/blob/main/LICENSE
[CE]: https://github.com/cocodataset/cocoapi/blob/master/PythonAPI/pycocotools/cocoeval.py
[ORT]: https://github.com/microsoft/onnxruntime
[OI]: https://onnxruntime.ai/docs/install/
[OWIN]: https://pypi.org/project/onnxruntime/1.31.1/
[OQ]: https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html
[OV]: https://github.com/openvinotoolkit/openvino
[PI]: https://pyinstaller.org/en/stable/
