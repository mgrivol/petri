# Start by benchmarking a tiled lightweight object detector against a strong classical watershed baseline on your own smartphone photographs before committing to instance segmentation — State of the Art in Automated Microbial Colony Counting

> **Source report B** · Archived input to the methodology. The [lab brief](../design/assisted_colony_review.md) governs classified review. See the [developer pipeline](../design/computer_vision_pipeline.md) for the current experiments.

## Executive Summary

**Principal conclusion.** For this project, the best first production-oriented approach is **object detection with native-resolution tiling, explicit dish ROI handling, and human correction**, not a monolithic segmentation pipeline. The strongest directly relevant recent evidence shows that resolution-preserving tiled detection can matter more than detector architecture: on a public 24-species smartphone dataset, YOLOv11n with 640×640 tiled training and Slicing Aided Hyper Inference (SAHI) reached 96.9% mAP@0.5 and 58.2% mAP@0.5:0.95, versus 66.3% mAP@0.5 when the whole high-resolution image was resized to 640×640; however, those results were GPU-measured and remain unvalidated on your target photographs. citeturn619769search0turn619769search2

There is **no defensible global SOTA winner** for microbial colony counting. Published results use different organisms, cameras, density ranges, image resolutions, definitions of “countable,” annotations, train/test protocols, and metrics. A 2026 field review explicitly concludes that evidence for reliable quantitative CFU enumeration across laboratories remains limited and that models should be validated in the intended plate format and imaging workflow. citeturn961431search7turn429061search4

The best-performing published detector that I found under a realistic public smartphone dataset is currently the 2026 **YOLOv11n + tiled training + SAHI** study, but the best method for your constraints is not automatically that implementation. The project requires CPU-first Windows deployment, offline operation, robust localization for manual correction, maintainability, and likely heterogeneous smartphone images. Those requirements favor a **modular hybrid architecture**: manual or assisted dish ROI; lightweight detector operating on overlapping native-resolution tiles; explicit deduplication and boundary handling; optional classical candidate/quality modules; calibrated uncertainty; and a correction layer that records every accepted, added, deleted, merged, or split detection. citeturn619769search0turn236829search3

Classical image processing should **not** be discarded. OpenCFU, AutoCellSeg, CFUCounter, ImageJ/Fiji pipelines, adaptive thresholding, morphology, distance transforms, and marker-controlled watershed remain useful baselines and may be competitive when plate appearance is homogeneous and imaging is controlled. Their major failure modes—illumination drift, low contrast, plate rims, debris, overlapping colonies, and sensitivity to hand-tuned thresholds—are well documented. citeturn186660search5turn961431search5turn407174search1turn429061search6

Full instance masks are **not required for your primary workflow**. A colony center plus bounding box is sufficient for enumeration, review, deletion, addition, and confidence visualization. Instance masks become worth their annotation and inference cost if morphology measurements, precise colony area, boundary-based classification, or systematic merged-colony correction becomes an explicit requirement. This distinction is important because object-detection datasets are substantially easier to annotate and several directly relevant public datasets already provide boxes rather than masks. citeturn139493search0turn542439view2

The highest-value first experiment is therefore:

1. Collect **30–50 representative existing smartphone images** spanning easy, moderate, and difficult cases.
2. Obtain point/box annotations and verified counts, with at least a subset independently counted by two researchers.
3. Run three baselines on the identical image-level split: a classical threshold/watershed method, a pretrained or fine-tuned tiled lightweight detector, and a detector without tiling.
4. Measure colony-level F1/AP, count MAE/bias, CPU latency, and—most importantly—**number of manual corrections and time to verified count**.
5. Stop increasing model complexity unless the error analysis shows a specific failure class that the additional complexity can plausibly solve.

This experiment directly tests the two most important uncertainties: whether local images are close enough to available public domains for transfer learning, and whether preserving native resolution provides the same benefit observed in recent colony-detection work. citeturn619769search0turn139493search0

| Decision | Recommended approach | Main justification | Confidence |
|---|---|---|---|
| Primary formulation | **Single-class object detection with tiled inference** | Localizes each colony for correction; boxes are cheap to annotate; strong recent evidence on realistic smartphone plates. citeturn619769search0turn139493search0 | Moderate |
| Production strategy | **Hybrid modular pipeline** | Isolates ROI, QA, inference, deduplication, uncertainty, and manual correction instead of coupling all behavior to a network. Evidence from commercial-system evaluations shows manual review remains materially valuable. citeturn236829search3 | High |
| Resolution handling | **Preserve native detail using tiling** | Downsampling small colonies caused major accuracy losses in the 2026 controlled comparison. citeturn619769search0 | Moderate–High |
| Full instance segmentation | **Conditional, not default** | More annotation/inference cost than boxes; justified mainly by morphology or severe overlap requirements. Adjacent-domain methods such as StarDist/HoVer-Net show the value of explicit instance separation but have not established colony-domain superiority. citeturn572186search19turn572186search20 | Moderate |
| Classical preprocessing | **Use selectively, not indiscriminately** | Classical illumination correction and watershed help some domains but can introduce parameter sensitivity; recent DL systems can learn much of the appearance variation. citeturn407174search1turn429061search4 | High |
| Reusable baseline software | **Evaluate CFUCounter/OpenCFU/AutoCellSeg, but do not build production around them** | Valuable references; architecture, dependencies, licensing, or age make direct integration unattractive. citeturn916880search0turn916880search1turn407174search1 | High |
| First public dataset | **Annotated smartphone dataset by Makrai/Solymosi/Nagy et al.; AGAR second** | The 369-image dataset directly includes three smartphones and routine laboratory variability; AGAR is far larger but its license is non-commercial and imaging is more structured. citeturn139493search0turn542439view0 | High |
| CPU deployment | **Export final learned model to ONNX Runtime; benchmark OpenVINO on Intel CPUs** | Both provide local cross-platform CPU inference; ONNX Runtime is MIT and OpenVINO Apache-2.0. citeturn211576search3turn211576search1 | High |

**Table of contents**

1. [Problem Formulation and Evolution of the Field](#problem-formulation-and-evolution-of-the-field)  
2. [Complete Computer Vision Pipeline](#complete-computer-vision-pipeline)  
3. [Published Evidence, Existing Software, Datasets, and Models](#published-evidence-existing-software-datasets-and-models)  
4. [Evaluation, Failure Modes, and Classical-vs-Learned Methods](#evaluation-failure-modes-and-classical-vs-learned-methods)  
5. [Build-versus-Reuse and Recommended Architectures](#build-versus-reuse-and-recommended-architectures)  
6. [Development Roadmap, Research Gaps, and Final Recommendations](#development-roadmap-research-gaps-and-final-recommendations)  
7. [References and Research Appendix](#references-and-research-appendix)

## Problem Formulation and Evolution of the Field

**Problem addressed.** The core design choice is not “which network?” but what the algorithm should predict. Because your application requires individual colonies to be visually verified and corrected, formulations that return only a scalar count are structurally disadvantaged even when their numerical error is low.

**Principal conclusion — Recommended:** treat **localization as a first-class requirement** and counting as `number of accepted localized instances`. Semantic segmentation, density estimation, and direct regression are useful secondary strategies but should not be the primary production representation unless requirements change.

### Formulations

| Formulation | Prediction | Annotation requirement | Count extraction | Principal advantage | Principal limitation for this project | Manual-correction fit |
|---|---|---|---|---|---|---|
| Binary semantic segmentation | Colony/background probability per pixel | Pixel masks | Connected components or post-separation | Fine foreground support | Touching colonies merge; count depends on postprocessing | Moderate |
| Multiclass semantic segmentation | Species/type per pixel | Class masks | Components per class | Simultaneous phenotype regions | Same instance ambiguity; expensive labels | Moderate |
| Object detection | Box + confidence + optional class per colony | Boxes | Number of accepted boxes | Direct localization, cheap annotation, mature tooling | Small/dense colonies require careful resolution handling | **Excellent** |
| Instance segmentation | Per-instance mask + confidence | Instance masks | Number of masks | Explicit boundaries and overlapping-instance handling | Highest labeling/inference complexity | **Excellent** |
| Point/centroid detection | Point or heatmap per colony | Points | Number of peaks/points | Very cheap annotation; naturally matches count | Does not encode size/boundary and may struggle with closely spaced peaks | **Excellent** |
| Density-map regression | Continuous density whose integral approximates count | Points or counts depending method | Integral of map | Handles extreme crowding where individual boundaries disappear | Individual localization is approximate | Weak–Moderate |
| Direct count regression | Scalar | Plate count only | Network output | Cheapest labels | Can hide compensating FP/FN; not correctable instance-by-instance | **Poor** |
| Hybrid/multitask | Boxes/points/masks + count/quality/class | Mixed | Instance count plus auxiliary heads | Can exploit complementary supervision | More training and validation complexity | Excellent |

The colony literature already spans detector-based approaches, cardinality classification for colony aggregates, semantic segmentation followed by component counting, and classical segmentation/watershed approaches. Ferrari et al. treated connected colony aggregates as a cardinality-classification problem and found CNN features superior to handcrafted SVM features and watershed on their clinical dataset. citeturn429061search2 AGAR instead framed the task as object localization/classification with bounding boxes, enabling direct per-colony counting. citeturn542439view2turn186660academia7

### Why numerical count alone is insufficient

A plate prediction with `FP=10` and `FN=10` can have **zero count error while twenty colony-level decisions are wrong**. This matters operationally because the GUI must show which objects were detected and allow a researcher to remove false positives or add misses. Detection/localization metrics therefore cannot be replaced by MAE alone.

Direct count regression and density estimation remain useful for **TNTC/crowded regimes**, where individual objects cease to be visually separable. The 2026 review cautions that confluent or swarming growth should not be presented as an exactly recoverable colony count; triage or density categorization is a more defensible formulation in such cases. citeturn429061search4

### Evolution of methods

**Classical image processing.** Older systems follow essentially the same decomposition still relevant today: detect the plate, isolate colony candidates, separate aggregates, and enumerate objects. Zhang et al. explicitly used dish detection, colony identification, aggregate separation, and counting; later classical systems combined Otsu/adaptive thresholding, morphology, distance transforms, contour features, and watershed. citeturn429061search3turn429061search6 OpenCFU introduced recursive search over gray-level thresholds plus particle filters and custom watershed, while retaining explicit parameter control. citeturn186660search5

**Traditional machine learning.** Classical segmentation was augmented with handcrafted color, shape, and texture descriptors followed by SVM, clustering, or other classifiers. Ferrari et al. compared a morphometric/radiometric SVM against a CNN on the same colony-aggregate task; the CNN performed better, especially as morphology became more heterogeneous. citeturn429061search2 CFUCounter later combined adaptive thresholding, watershed, contour statistics, and unsupervised clustering, retaining strong plate-specific adaptability without a supervised neural model. citeturn407174search1

**Deep learning.** The field moved toward detector-centric workflows because the output naturally provides colony positions. AGAR benchmarked Faster R-CNN and Cascade R-CNN and later compared two-stage, one-stage, and transformer detectors including YOLOv4, EfficientDet, Deformable DETR, Libra R-CNN, CBNetV2, and XCiT. The authors found that difficult *P. aeruginosa* aggregates and low-contrast colonies remained problematic; YOLOv4 gave particularly favorable counting behavior in the low-to-moderate count range in that benchmark. citeturn542439view2turn136599search2

A 2024 U²-Net/ResNet50 system instead used learned plate-edge segmentation, learned colony-region segmentation, then connected-component analysis and classification of single versus adhesive-colony crops. It reported F1=99.5% for plate-edge segmentation, F1=96.5% for colony-region segmentation, and 97.82% overall count recovery, but its 390 images came from an LED-backlit acquisition platform, so the result does not establish robustness to uncontrolled smartphone photographs. citeturn186660search2

The strongest recent resolution-specific evidence is the 2026 SAHI study: preserving full-image resolution through overlapping tiles raised nano-YOLO mAP@0.5 from 44.9–66.3% under whole-image resizing to 95.4–96.9%; cross-validation for YOLOv11n yielded 0.967±0.004 mAP@0.5 with tiling versus 0.663±0.009 without it. This does **not** prove YOLOv11n is universally superior; it demonstrates that input-resolution policy can dominate architecture choice for small colonies. citeturn619769search0

### Foundation and adjacent-domain methods

**SAM/SAM 2 — Conditional.** Segment Anything Model 2 is a promptable segmentation foundation model with released pretrained weights and code, and Meta reports stronger and faster image segmentation than the original SAM. citeturn572186search1turn572186search13 Its most credible role here is **annotation assistance and interactive correction**, not unattended colony counting: prompting an already suspected colony is much easier than automatically deciding which of thousands of masks are colonies.

**StarDist — potentially useful if masks become necessary.** StarDist predicts star-convex polygon distances and object probabilities and resolves candidate instances with non-maximum suppression. Its geometry is attractive for approximately compact colonies and crowded objects, but available pretrained models are primarily nuclei-domain models, not colony models. citeturn572186search19turn572186search65

**Cellpose — annotation/prototyping candidate, not zero-shot production assumption.** Cellpose was trained as a generalist cellular segmenter on highly varied cell imagery and includes interactive/manual correction tooling, but agar colonies differ strongly from microscopy cells in imaging geometry, background statistics, scale, and artifacts. citeturn572186search0turn572186search3

**HoVer-Net — methodological transfer only.** HoVer-Net predicts horizontal/vertical offsets to nuclear centers to separate touching nuclei. That center/distance representation is conceptually relevant to merged colonies, but the published evidence is histopathology, not agar plates. citeturn572186search7turn572186search20

**Foundation-model conclusion:** use foundation models to reduce labeling cost or provide interactive segmentation. Do not assume zero-shot SAM/Cellpose/StarDist performance constitutes a colony-counting SOTA without local evaluation.

## Complete Computer Vision Pipeline

**Problem addressed.** The pipeline must transform uncontrolled RGB smartphone photographs into localized, auditable detections without assuming standardized illumination. The most important architectural simplification is that stages 3–7 do not need to be independent in a learned pipeline: a detector can learn foreground discrimination, some artifact rejection, and some touching-object separation simultaneously.

**Principal conclusion — Recommended:** retain explicit stages for ingestion/QA, ROI, tile generation, deduplication, uncertainty, correction, and provenance; allow the detection model to absorb most routine preprocessing and candidate filtering. Use classical preprocessing only when an ablation proves it improves target-domain performance.

### Consolidated pipeline decision table

| Stage | Necessity | Available methods | Recommended method | Alternative | Cost | Justification |
|---|---|---|---|---|---|---|
| Image ingestion & QA | **Essential** | EXIF normalization, resolution checks, Laplacian blur, histogram/exposure checks, glare-area estimation | Deterministic orientation/color normalization plus lightweight QA flags | Learned quality classifier later | Very low | Prevents silent geometry/color errors and supports abstention |
| Dish ROI & geometry | **Essential** | Manual ellipse; Hough circle; contours; ellipse fit; RANSAC; segmentation | User-adjustable ellipse/polygon as authoritative ROI; optional automatic initialization | Learned dish mask | Low | Manual ROI is already in workflow and removes an unnecessary source of model failure |
| Preprocessing/artifacts | **Conditional** | LAB/HSV, CLAHE, rolling-ball/top-hat, Retinex, denoise, glare masks | Minimal normalization only by default; test illumination correction as an ablation | Classical adaptive correction | Low–moderate | Aggressive preprocessing can erase low-contrast colonies; DL can learn photometric variation |
| Candidate detection | **Critical** | Blobs, threshold/components, RF/SVM, YOLO/Faster R-CNN/DETR, point heatmaps | Tiled lightweight detector | Classical adaptive threshold+blobs | Moderate | Best compatibility with localization and correction |
| Segmentation/localization | **Critical** | Boxes, centroids, masks | Box + centroid + confidence; optional mask field | Instance segmentation | Moderate | Full masks add little for counting alone |
| Touching colonies | **Critical/Conditional** | Distance transform, watershed, concavity, count classifier, center/distance heads, instance model | Let detector resolve separable instances; trigger specialized split logic for merged detections | Marker watershed / learned center head | Moderate | Avoids watershed oversegmentation on ordinary isolated colonies |
| FP rejection | **Critical** | Size/circularity/color/context rules; classifier; detector confidence | Detector score + ROI geometry + optional lightweight artifact classifier | Handcrafted rules | Low | Rim/glare/text artifacts are often context-dependent |
| Count/postprocess/uncertainty | **Essential** | NMS, weighted box fusion, calibration, edge policy | Tile deduplication + calibrated threshold + review flags | Raw NMS | Low | Tiling creates duplicates and confidence is not automatically calibrated |
| Human correction | **Essential** | Add/delete/move/split/merge; priority review | Instance-level editable detections and audit trail | Final-number-only correction | UI-dominated | External studies show automated counts can improve substantially after visual editing. citeturn236829search3 |
| Output/provenance | **Essential** | JSON/CSV, image overlays, version hashes | Persist automated output separately from user edits | Annotated image only | Very low | Required for reproducibility and retrospective model evaluation |

### Classical pipeline

```mermaid
flowchart LR
    A[RGB photograph] --> B[Orientation and QA]
    B --> C[Dish ROI]
    C --> D[Illumination/background correction]
    D --> E[Threshold / blob detection]
    E --> F[Morphology]
    F --> G[Connected components]
    G --> H{Touching objects?}
    H -- yes --> I[Distance transform + watershed]
    H -- no --> J[Object candidates]
    I --> J
    J --> K[Shape/color artifact filters]
    K --> L[Count + overlay]
    L --> M[Manual correction]
```

This structure is consistent with historical automated counters and current classical open-source tools. citeturn429061search3turn407174search1

### Learned detection pipeline

```mermaid
flowchart LR
    A[RGB photograph] --> B[Orientation / ROI]
    B --> C[Overlapping native-resolution tiles]
    C --> D[Detector]
    D --> E[Boxes + scores + optional classes]
    E --> F[Map boxes to plate coordinates]
    F --> G[NMS / tile deduplication]
    G --> H[Confidence + QA review flags]
    H --> I[Manual correction]
    I --> J[Verified count + audit record]
```

Here, thresholding, morphology, candidate classification, and much artifact rejection are **merged into the detector**. The 2026 SAHI work provides direct evidence that this architecture can preserve small-colony detail better than whole-image resizing. citeturn619769search0

### Recommended production pipeline

```mermaid
flowchart LR
    A[Photo] --> B[EXIF + image QA]
    B --> C[User-adjusted dish ROI]
    C --> D[Mask rim / optional glare regions]
    D --> E[Native-resolution tiler]
    E --> F[Lightweight colony detector]
    F --> G[Global coordinate reconstruction]
    G --> H[Cross-tile deduplication]
    H --> I[Context + confidence validation]
    I --> J{Reliable?}
    J -- yes --> K[Editable colony objects]
    J -- no --> L[Prioritized manual review]
    L --> K
    K --> M[User add/delete/merge/split]
    M --> N[Final count + auto count + audit log]
```

### Critical stage: preprocessing and artifact handling

**Purpose.** Reduce nuisance variation without suppressing colonies.

**Input/output.** ROI RGB image → usually unchanged or lightly normalized RGB image plus optional artifact masks.

**Algorithms.** Classical choices include HSV/CIELAB transforms, CLAHE, rolling-ball or morphological top-hat background estimation, local polynomial fitting, Retinex-style illumination correction, bilateral filtering, median filtering, and glare detection based on high value/low saturation regions. Classical colony systems repeatedly use background subtraction, local/adaptive thresholds, contrast enhancement, or illumination normalization. citeturn429061search0turn916880search11turn407174search1

**Evidence.** The U²-Net/ResNet50 study explicitly used a light-intensity correction stage and found a high-performing downstream segmentation/counting pipeline, but the images were acquired on a purpose-built LED backlight. citeturn186660search2 A recent YOLOv5 study also reported large gains after preprocessing, but its dataset/protocol is less well established than AGAR or the 369-image smartphone benchmark, so that result should be treated as supportive rather than definitive. citeturn236829search6

**Trade-off.** Strong contrast enhancement can improve classical thresholding while damaging learned models if deployment preprocessing differs from training. Glare “suppression” is particularly dangerous: inpainting or clipping can generate texture that resembles colonies.

**Recommendation — Requires validation:** train/evaluate the learned baseline on minimally normalized RGB. Then test illumination correction, CLAHE, and glare masking individually. Retain only preprocessing that improves held-out local data with no subgroup regression.

**Libraries:** OpenCV and scikit-image already implement the needed transforms and morphology; OpenCV ≥4.5 is Apache-2.0 and scikit-image is BSD-3-Clause. citeturn211576search0turn211576search9

### Critical stage: colony candidate detection

**Classical path.** Candidate generation can use adaptive/Otsu thresholding, connected components, LoG/DoG blobs, local extrema, contours, MSER, or edge maps. These methods are cheap and transparent but rely on a stable colony/background appearance. Classical literature documents degradation from overlap, residue, uneven background, low contrast, and rim structures. citeturn429061search4turn429061search6

**Traditional ML path.** Candidate regions can be classified using area, circularity, eccentricity, HSV/LAB statistics, GLCM/LBP texture, HOG, or learned shallow features with SVM/RF/gradient boosting. Ferrari et al. demonstrated that handcrafted morphometric/radiometric features are viable but inferior to their CNN aggregate classifier on a challenging clinical dataset. citeturn429061search2

**DL path — Recommended.** Use a one-class small-object detector unless colony identity becomes a requirement. A one-class detector avoids forcing the network to learn species labels that may not be visually identifiable across media. For 4K/6K source images, tile rather than downscale aggressively; the 2026 study provides unusually clean evidence for this decision. citeturn619769search0

**CPU issue.** The published 312 ms whole-plate YOLOv11n number was measured on an RTX 3050 Laptop GPU, so it cannot be used as your CPU estimate. citeturn619769search0 Your throughput is only ~five images/session, making a several-second CPU latency acceptable if it materially reduces correction effort.

### Critical stage: segmentation and localization

**Recommended representation:** store each prediction as:

`{id, centroid_xy, bbox_xyxy, confidence, class?, mask?, source="auto", tile_ids[], review_flags[]}`

The count is the number of non-deleted accepted instances.

Bounding boxes already match both major public colony datasets: AGAR contains colony bounding boxes and class identities, while the 369-image smartphone dataset contains 56,865 manually annotated boxes. citeturn542439view2turn139493search0

**When masks become justified:** morphology quantification; area/perimeter export; strongly irregular colonies; learned touching-object separation; or user demand for exact visual contours. If those requirements emerge, StarDist-like shape prediction or a light instance segmentation model is more targeted than adding masks preemptively. citeturn572186search19

### Critical stage: touching and overlapping colonies

Touching colonies are one of the best-documented failure modes across classical and learned methods. Watershed remains the standard classical tool; variants use distance-transform peaks or other markers to prevent uncontrolled oversegmentation. citeturn429061search6turn407174search1

A detector does not literally “segment” touching colonies; it learns to place separate boxes when visual evidence permits. This is often sufficient for counting. When colonies form confluent regions with no visually recoverable boundary, no postprocessing algorithm can guarantee the true colony number from a single image. The correct behavior is to flag the region/plate as unreliable rather than fabricate precision. citeturn429061search4

**Recommended hierarchy:**

1. Let the detector handle ordinary touching colonies.
2. Flag unusually large/low-confidence detections as possible merges.
3. For flagged regions, optionally run local distance-transform/marker watershed or a learned center/instance head.
4. If output remains ambiguous, prioritize that region for manual split/counting.
5. Treat fully confluent/TNTC plates as a different task.

### Critical stage: false-positive rejection

Common false positives include plate rims, labels, glare, bubbles, scratches, condensation, agar texture, and markings. Independent commercial-counter evaluation found substantial automatic over- and under-counting attributable to such structures, and manual image editing materially improved agreement. citeturn236829search3

**Recommended:** do not build a large rule engine initially. Apply the authoritative dish mask, optional rim exclusion, detector confidence, cross-tile consistency, and simple geometric sanity checks. Log false-positive categories during pilot use; add a secondary artifact classifier only if one or two recurring categories dominate.

## Published Evidence, Existing Software, Datasets, and Models

**Problem addressed.** Reuse is attractive only if the evidence, licensing, domain, and deployment assumptions fit this application.

**Principal conclusion:** there is enough open research software and data to avoid starting from zero, but there is no complete existing solution that simultaneously satisfies uncontrolled smartphone photographs, Python integration, modern Windows deployment, CPU-first inference, permissive licensing, per-instance correction, and long-term maintainability.

### Comparative evidence

| Study | Method and data | Main reported result | Important limitation | Relevance |
|---|---|---|---|---|
| Geissmann 2013, OpenCFU | Recursive threshold search, particle filters, custom watershed; digital colony images | Robust/fast relative to compared contemporary tools | Classical rules; old implementation; circular-object assumptions | Strong classical baseline. DOI `10.1371/journal.pone.0054072`. citeturn186660search4turn186660search5 |
| Ferrari et al. 2017 | CNN vs handcrafted SVM vs watershed; 28.5k labeled colony/aggregate crops from clinical plates | CNN substantially outperformed handcrafted and watershed approaches | Primarily aggregate-cardinality patches rather than unconstrained smartphone whole plates | Important evidence that learned representation helps complex aggregates. DOI `10.1016/j.patcog.2016.07.016`. citeturn429061search2 |
| Khan et al. 2018 AutoCellSeg | Multi-thresholding + feedback watershed + supervised user feature selection | Reported better accuracy than OpenCFU/CellProfiler on its benchmark | MATLAB runtime; classical parameterization; target imagery not representative of arbitrary smartphone plates | Strong classical/hybrid reference. citeturn961431search5turn916880search1 |
| Naets et al. 2021 | Mask R-CNN, pharmaceutical bacterial colonies | mAP@0.5 ≈94%; interactive verification UI | Preprint; narrow bacterial/domain setting; generalization unestablished | Closely matches desired human-in-loop workflow. citeturn961431academia11 |
| Majchrowska et al. 2021/2025 AGAR | Faster/Cascade R-CNN; 18k images, 336,442 colonies, 5 organisms | Demonstrated detector-based counting/classification; large benchmark | Two acquisition environments; license is CC BY-NC 2.0; difficult dense/low-contrast cases persist | Core colony-detection benchmark. citeturn186660search0turn542439view0 |
| Majchrowska et al. 2022 comparative benchmark | Faster/Cascade/Libra/CBNetV2, YOLOv4, EfficientDet, Deformable DETR, XCiT on 6,990 AGAR high-res images | YOLOv4 gave especially favorable counting results; difficulty with small, blurred, overlapping colonies | GPU benchmark; patching; older detector generations; same-domain validation | Shows architecture differences are secondary to image/task characteristics. DOI `10.1007/978-3-031-11432-8_9`. citeturn542439view2 |
| Zhang 2022 CFUCounter | Adaptive thresholding + unsupervised clustering + local-minima watershed | Slope 0.996 vs point-click count; robust color grouping | Manual threshold tuning; reported inability above ~2,000 CFU/plate | Best modern non-DL reference found. DOI `10.1186/s42492-022-00122-3`. citeturn407174search1turn407174search8 |
| Makrai/Solymosi/Nagy et al. 2023 dataset | 369 uncontrolled smartphone plate photos; 24 species; 56,865 boxes | Dataset paper, not an algorithmic SOTA claim | Only 369 source plates; veterinary-domain species/media | **Most relevant public transfer dataset for your acquisition conditions.** DOI `10.1038/s41597-023-02404-8`. citeturn139493search0turn139493search1 |
| U²-Net + ResNet50 2024 | Learned plate edge + colony segmentation + component cardinality | 97.82% overall count recovery | 390 photos acquired with LED backlighting; component classifier makes architecture complex | Useful hybrid reference, weak evidence for uncontrolled photographs. citeturn186660search2 |
| Külcü & Külcü 2026 | YOLOv5n/v8n/v11n + tiled training + SAHI; public 24-species smartphone data | Best: 96.9% mAP@0.5, 58.2% mAP@.5:.95; 5-fold 0.967±0.004 | No independent external dataset; timing on RTX 3050; species classification adds task complexity | **Strongest direct current evidence for architecture C.** DOI `10.1038/s41598-026-55724-1`. citeturn619769search0turn619769search2 |
| 2026 independent review | Review of AI-enabled colony analysis | Concludes target-workflow validation remains essential; cross-lab quantitative evidence limited | Review, not benchmark | Supports conservative deployment and explicit human review. citeturn961431search7 |

A genuine consensus exists only at a broad level: **controlled imaging and sparse, well-separated colonies are easier; crowding, low contrast, artifacts, and domain shift remain unresolved; local validation is necessary.** There is no consensus that detectors, instance segmentation, semantic segmentation, or density estimation are universally best. citeturn961431search7turn429061search4

### Methodological weaknesses to watch

The most common comparison problem is incompatible data. AGAR, clinical automated-imaging data, smartphone veterinary plates, LED-backlit plates, and pharmaceutical plates are not interchangeable. citeturn429061search2turn186660search2turn139493search0

Patch/tile leakage is particularly dangerous: tiles derived from one source image must never be split across train/test partitions. The 2026 SAHI study explicitly split at the original-image level and its cross-validation grouped tiles by original plate, which is the correct design. citeturn619769search0

Several older studies emphasize correlation or regression slope against manual count. High correlation does not demonstrate absence of systematic bias or colony-level detection errors; modern validation should include agreement and instance-level metrics.

### Existing software and reusable implementations

| Software | Method | Language | License | Maintenance/status | Python integration | Offline | Reusability |
|---|---|---|---|---|---|---|---|
| **OpenCFU** | Recursive thresholds, OpenCV morphology/watershed | C++ | GPL-3.0 | Mature but legacy | Poor; would need wrapper/subprocess | Yes | **4 — reference/baseline**. citeturn916880search0 |
| **AutoCellSeg** | Adaptive multi-thresholding + feedback watershed + user editing | MATLAB | License not clearly established in retrieved repo metadata; verify before reuse | Legacy MATLAB Runtime v9.1 packaging | Poor | Yes | **4 — reference/baseline**. citeturn916880search1turn961431search5 |
| **Louis Zhang CFUCounter** | Adaptive thresholding, clustering, watershed | Python/open source repository published with paper | Repository must be license-audited before redistribution | 2022 research implementation | Good | Yes | **2/3 — adapt or reuse algorithmic components**. citeturn407174search1 |
| **dedovskaya CFUCounter** | Mask R-CNN trained on AGAR | Python/Keras-era stack | License not established in retrieved metadata | Updated at least through Dec. 2023; requires Python 3.6.3 and external `.h5` weights | Native Python | Yes | **4 — baseline only** because dependency stack is obsolete. citeturn916880search2turn916880search4 |
| **ImageJ Colony Counter** | Threshold/particle-style automatic counting plus manual add/delete | Java/ImageJ | GPL | Old but functional | Indirect | Yes | **3/4 — interaction/baseline reference**. citeturn476382search0 |
| **Fiji/Labkit Colony Counter macro** | Labkit pixel classification + Fiji measurement | ImageJ macro/Java | Repository-specific license should be checked | Public recent project | Indirect | Yes | **3 — useful ML-assisted classical baseline**. citeturn476382search1 |
| **CoCo ImageJ macro** | Background subtraction, contrast, Find Maxima | ImageJ macro | Verify repository license | Public | Indirect | Yes | **4 — baseline**. citeturn476382search2 |
| **SAHI-Colony-Counting** | YOLOv5n/8n/11n + tiled inference | Python | **No license visible in retrieved repository; do not assume reuse rights** | 2026, 4 commits at retrieval | Excellent | Yes after dependencies/models installed | **3/4 — reproduce methodology, not production code unless licensed**. citeturn211936view0turn916880search6 |
| **CarbGeM Colony Counter model card** | Object detection | Private model; public card | Model weights private; dataset CC BY 4.0 | Current 2026 | Not reusable as model weights | Application-dependent | **5 for direct reuse; useful evidence only**. citeturn631847view0 |

OpenCFU remains worth running because its failure pattern will tell you whether the task is actually difficult enough to require learning. AutoCellSeg is also worth examining because its feedback watershed and manual post-editing design embodies a useful human-in-the-loop architecture. citeturn186660search5turn961431search5 Neither is a good production dependency for a Python/FastAPI Windows application.

### Public datasets

| Dataset | Images / objects | Acquisition | Labels | License / access | Relevance and limitation |
|---|---:|---|---|---|---|
| **AGAR** | 18,000 photos; 336,442 annotated colonies; 5 organisms | Two camera/acquisition environments; high- and lower-resolution groups; varying lighting | Boxes + species; plate category countable/uncountable/empty | Academic research under **CC BY-NC 2.0**; full-access registration currently presented on official site | Largest colony-specific set; excellent pretraining/benchmark resource, but non-commercial clause may constrain future deployment and its domain is narrower than arbitrary smartphone photography. citeturn542439view0turn186660search0 |
| **Annotated bacterial colony smartphone dataset** | 369 photos; 56,865 boxes; 24 bacterial species | LG Nexus 5X, iPhone 6, Huawei P30 Lite; routine lab conditions; white/black backgrounds | Boxes in several formats + metadata | Figshare DOI `10.6084/m9.figshare.22022540`, CC BY 4.0 | **Best first public dataset** for target acquisition mode; small source-image count, veterinary-domain bias. citeturn139493search0turn139493search2 |
| **Moucka/Egli smartphone-app benchmark** | 108 agar plates, images from iPhone and Samsung | Standardized apparatus and freestyle acquisition; multiple agar types, *E. coli* isolates | Manual/app counts and screenshots rather than exhaustive boxes | Dryad DOI `10.5061/dryad.ncjsxksx9` | Useful external **count-level** validation set; unsuitable for training localization without reannotation. citeturn236829search1turn236829search0 |
| **Ferrari DMI dataset** | ~28.5k labeled colony/aggregate image segments | Routine clinical digital microbiology imaging | Aggregate cardinality labels | Paper reports public release; present download status should be independently verified before planning around it | Important historical training resource for aggregate counting, but not a direct smartphone whole-plate benchmark. citeturn429061search2 |

**Download verification status:** the AGAR official page and its sample/access mechanism were accessible during this research, but I did not execute a full dataset download; its site currently requires a registration workflow for the full data. citeturn542439view0 The 369-image dataset is explicitly archived on Figshare with DOI and is cited as downloadable by both its Scientific Data paper and the 2026 SAHI study. citeturn139493search0turn619769search0 The Dryad smartphone-app dataset page exposes five downloadable archive groups. citeturn236829search1

### Pretrained models

**Colony-specific.** Publicly documented colony-specific weights are sparse. The older dedovskaya Mask R-CNN repository provides a Google Drive `.h5` link, but its Python 3.6/Keras-era dependency stack is a deployment liability. citeturn916880search2 The CarbGeM Hugging Face page is a model card for a **private** model rather than downloadable weights. citeturn631847view0

**Biomedical.** StarDist and Cellpose have public pretrained models, but their default pretrained domains are microscopy cells/nuclei, so zero-shot performance on smartphone agar photographs is an empirical question, not a safe assumption. citeturn572186search19turn572186search3

**General-purpose.** COCO/ImageNet-pretrained object detectors are appropriate initialization. AGAR experiments and the recent YOLO/SAHI work both rely on transfer learning rather than training vision backbones from scratch. citeturn542439view2turn619769search0

**Domain-shift judgment:** the largest risk is not whether a model understands “round objects”; it is whether it has seen your combination of agar colors, camera optics, colony scale, glare, plate markings, background, and density. The first local dataset therefore has more information value than further architecture search.

## Evaluation, Failure Modes, and Classical-vs-Learned Methods

**Problem addressed.** An algorithm can appear accurate by plate-level counts while still requiring excessive manual repair. Evaluation must therefore measure both colony-level correctness and the time required to obtain a trusted final result.

**Principal conclusion — Strong evidence:** do not optimize solely for MAE, correlation, or mAP. Optimize the **verified-count workflow**.

### Recommended metrics

For plate \(i\), prediction \(\hat{n}_i\), reference \(n_i\):

\[
MAE = \frac{1}{N}\sum_i |\hat n_i-n_i|,\qquad
RMSE = \sqrt{\frac{1}{N}\sum_i(\hat n_i-n_i)^2}.
\]

Use **MAE** as the primary count error because it is interpretable as colonies/plate. Add RMSE when large mistakes should be penalized more heavily.

MAPE is unstable near zero and undefined at zero; sMAPE is better behaved but still gives disproportionate influence to sparse plates. AGAR benchmark work used both MAE and sMAPE, which is useful for comparability but not sufficient for product validation. citeturn542439view2

For localization, report precision, recall, F1, and AP at a lenient IoU such as 0.5 plus AP over multiple IoUs. For tiny colonies, centroid-distance matching should also be considered because a small spatial displacement can produce low IoU despite an operationally correct localization.

For masks, use Dice/IoU and instance metrics such as Panoptic Quality only if masks become part of the intended output.

For agreement, report mean bias and Bland–Altman limits of agreement; if repeatability is important, add ICC or concordance correlation. **Do not treat Pearson \(r\) as agreement.** A predictor can be nearly perfectly correlated with ground truth while being systematically scaled or shifted.

### Human reference and leakage

A subset of plates should be independently annotated by two trained researchers. Disagreements should be adjudicated and inter-annotator dispersion reported. This is especially important in merged and edge-touching colonies, where “ground truth” may itself be ambiguous.

Split **at source-photograph level**, never tile or crop level. The recent SAHI paper explicitly used original-image grouping for the test split and fivefold validation; this is a strong design to emulate. citeturn619769search0

If multiple photographs show the same plate, culture, or experimental series, group them into the same split where possible to avoid near-duplicate leakage.

### Product-level metrics

The minimum deployment dashboard should include:

| Metric | Why it matters |
|---|---|
| Automatic count MAE and bias | Numerical reliability before correction |
| Colony-level recall / precision / F1 | Separates misses from false positives |
| Catastrophic failure rate | Percentage of plates requiring near-complete recount |
| CPU wall time and peak RAM | Deployment feasibility |
| **Manual corrections per plate** | Direct measure of review burden |
| **Time to verified count** | Best end-to-end productivity measure |
| Percentage auto-accepted vs flagged | Practical uncertainty quality |
| Corrected count vs automatic count | Separates model quality from GUI-assisted final quality |

Commercial-counter validation reinforces this distinction: a study of 640 plates found large discrepancies for unedited automatic output, while visual editing substantially improved agreement with manual counts. citeturn236829search3

### Failure modes

| Failure mode | Cause | Most affected | Documented mitigation | Residual limitation |
|---|---|---|---|---|
| Small colonies disappear | Whole-image downsampling | Detectors/segmenters with fixed low input size | Native-resolution tiling | Higher compute; cross-tile duplicates. citeturn619769search0 |
| Touching/overlapping colonies | Connected foreground | Threshold/component methods | Distance transform, marker watershed, learned detection/instance separation | Truly confluent regions remain ambiguous. citeturn429061search6turn429061search4 |
| Low colony/agar contrast | Similar intensity/color | Thresholding; low-resolution DL | Local normalization, transfer learning, higher native resolution | Domain-dependent. citeturn542439view2 |
| Illumination/shadows | Spatially varying background | Global thresholding | Adaptive threshold, background modeling, augmentation | Severe cast shadows may mimic colonies. citeturn407174search1 |
| Glare/reflections | Specular highlight | All methods | Glare QA/masking; diverse augmentation | Information under saturated highlight is irrecoverable |
| Plate rim | Strong circular edge/textures | Edge/blob/threshold systems | Explicit dish mask and rim policy | Colonies at boundary may be excluded |
| Markings/grid/text | High contrast artifacts | Classical and detectors | Context training, artifact negatives, ROI | Handwriting diversity remains difficult |
| Condensation/bubbles | Colony-like circular texture | All | Negative training examples, focus/context cues | Can be visually indistinguishable locally |
| Camera/domain shift | Color response, sharpening, resolution | Learned models | Multi-camera data, photometric augmentation, external validation | Unseen device pipelines remain a risk. citeturn139493search0 |
| Dense/TNTC growth | No separable visual instances | All localization methods | Density/triage output; manual review | Exact count may be ill-posed. citeturn429061search4 |
| Tile-border duplicates | Overlapping tiling | Tiled detection | NMS/cross-tile merging | Threshold can merge nearby true colonies. citeturn619769search0 |

### Uncertainty / manual-review triggers

Flag a plate or region when at least one of the following occurs:

1. A large fraction of detections lie near the confidence threshold.
2. Multiple overlapping boxes survive deduplication in the same local region.
3. A predicted object is far larger than the learned single-colony size distribution.
4. QA detects blur, clipping, excessive glare, or unusually low usable ROI area.
5. Colony count/density is outside the validated range.

This is engineering judgment, but it follows directly from the documented error modes of overlapping, low-contrast, and dense colonies. citeturn136599search6turn429061search4

### Classical CV versus deep learning versus hybrid

| Criterion | Classical | Deep detector | Hybrid |
|---|---|---|---|
| Sparse, high-contrast colonies | Very good | Very good | Very good |
| Heterogeneous appearance | Weak–moderate | Stronger with representative data | **Strong** |
| Touching colonies | Watershed-sensitive | Learned separation if visually resolvable | **Strongest practical flexibility** |
| Local annotations needed | None | Boxes/points | Small–moderate |
| CPU inference | Excellent | Moderate | Moderate |
| Memory | Low | Moderate | Moderate |
| Parameter sensitivity | High | Lower at inference, high during training | Moderate |
| Interpretability | High | Lower | Moderate |
| Cross-domain robustness | Often poor unless rules generalize | Data-dependent | Data-dependent but explicit fallbacks help |
| Python integration | Excellent | Excellent | **Excellent** |
| Manual correction compatibility | Good if components are retained | **Excellent** | **Excellent** |
| Maintenance | Low algorithmic complexity, potentially high tuning burden | Model lifecycle required | Moderate |
| Reproducibility | High if parameters fixed | High with versioned weights/data | High if provenance tracked |

**Is deep learning necessary?** No. Classical methods remain viable when colony/background contrast is stable, colonies are mostly isolated, acquisition is controlled, and error tolerance is moderate. OpenCFU, AutoCellSeg, and CFUCounter demonstrate this. citeturn186660search5turn961431search5turn407174search1

**Does the evidence justify DL for your application?** Probably, because your stated input distribution explicitly includes illumination, camera, background, color, artifact, and overlap variability—the conditions under which handcrafted pipelines are known to require substantial tuning. citeturn429061search4 Confidence is **Moderate**, because your local photographs have not yet been characterized.

**Is hybrid preferable?** Yes. The recommended hybrid is not “threshold first, neural network second.” It is an explicit engineering separation between deterministic image/ROI handling, learned colony detection, deterministic cross-tile reconciliation, and human correction.

## Build-versus-Reuse and Recommended Architectures

**Problem addressed.** The application should reuse mature low-level libraries and only develop code that encodes colony-specific decisions or workflow requirements.

**Principal conclusion — Recommended:** build a modular processing service around OpenCV/scikit-image plus a detector runtime; do not fork a complete colony-counter application.

### Build-versus-reuse matrix

| Component | Existing solution | License | Reuse directly | Adapt | Develop in-house | Justification |
|---|---|---|---:|---:|---:|---|
| Image I/O/orientation/color | Pillow/OpenCV | permissive / OpenCV Apache-2.0 | ✓ |  |  | Commodity function. citeturn211576search0 |
| Geometry/ellipse/homography | OpenCV | Apache-2.0 | ✓ |  |  | Mature and optimized. citeturn211576search5 |
| Threshold/morphology/watershed | OpenCV/scikit-image/SciPy | Apache/BSD | ✓ | ✓ parameters |  | No reason to reimplement. citeturn211576search9turn228531search3 |
| Classical feature classifier | scikit-learn | BSD-3-Clause | ✓ | ✓ |  | Production-stable package. citeturn228531search7 |
| Research DL training | PyTorch/Torchvision | current distribution includes multiple permissive component licenses; audit packaged dependencies | ✓ |  |  | Standard training ecosystem. citeturn228531search16 |
| CPU inference | ONNX Runtime | MIT | ✓ |  |  | Cross-platform local inference. citeturn211576search3 |
| Intel optimization | OpenVINO | Apache-2.0 | ✓ |  |  | x86 CPU and Intel GPU/NPU support. citeturn211576search1 |
| Tiling | SAHI concept/library or small internal tiler | dependency-license audit required | ✓/✓ | ✓ | Possibly | Algorithm is simple enough to own if dependency burden is undesirable |
| Cross-tile reconciliation | NMS/geometry utilities | library primitives |  | ✓ | **✓ thin module** | Product-specific boundary/rim semantics |
| QA/abstention | OpenCV + learned model later | mixed | ✓ primitives | ✓ | **✓ policy** | Thresholds depend on target photographs |
| Review-object schema | None | — |  |  | **✓** | Central domain/API contract |
| Provenance/audit log | None colony-specific | — |  |  | **✓** | Product requirement |

### Architecture A — Minimal viable baseline

**Recommended purpose:** establish how difficult the local data really are before collecting training annotations.

```mermaid
flowchart LR
A[Photo] --> B[Manual dish ROI]
B --> C[LAB/grayscale candidate channels]
C --> D[Adaptive/Otsu thresholds]
D --> E[Morphology]
E --> F[Distance transform + watershed]
F --> G[Area/circularity/color filtering]
G --> H[Editable objects]
```

**Components:** OpenCV, scikit-image, NumPy, SciPy; optional scikit-learn clustering.

**I/O:** RGB image + ROI → list of centroid/contour/bounding-box objects.

**Hardware/data:** CPU only; no training set.

**Strengths:** transparent, rapid to implement, extremely lightweight, useful error-analysis baseline.

**Weaknesses:** parameter sensitivity; poor robustness to heterogeneous backgrounds, glare, markings, and low-contrast colonies is well documented. citeturn429061search4turn407174search1

**Estimated engineering effort:** **16–32 person-hours** for a reproducible command-line/service baseline assuming one experienced CV engineer, excluding GUI integration. Add 8–16 hours for evaluation scripts. This is an engineering estimate.

**Go/no-go:** if it achieves acceptable correction burden across local images, do not add DL merely for novelty.

### Architecture B — Advanced learning-based approach

**Purpose:** maximize localization/instance quality when sufficient local annotation becomes available.

```mermaid
flowchart LR
A[Photo + ROI] --> B[Native-resolution tiling]
B --> C[Instance / center-aware network]
C --> D[Boxes + masks + centers]
D --> E[Cross-tile fusion]
E --> F[Calibration + uncertainty]
F --> G[Editable instances]
```

Candidate models include Mask R-CNN, StarDist-like representations, or a modern instance-segmentation detector. Mask R-CNN has already been demonstrated for colony counting with interactive technician verification, while StarDist/HoVer-Net provide adjacent-domain evidence for center/shape representations in crowded objects. citeturn961431academia11turn572186search19turn572186search20

**Data requirement:** realistically **500–2,000 locally annotated plates or many thousands of localized colonies** for robust deployment across meaningful subgroups, though active learning can reduce annotation waste. This range is engineering judgment, not a literature-derived minimum.

**Hardware:** training GPU strongly preferred; inference should be exported/quantized for CPU.

**Strengths:** precise masks; good touching-object modeling; morphology extensibility.

**Weaknesses:** expensive mask annotation, increased deployment complexity, harder debugging.

**Estimated engineering effort:** **15–35 person-days** after data availability for dataset tooling, training, export, performance optimization, evaluation, and integration; annotation effort is additional.

### Architecture C — Recommended production architecture

```mermaid
flowchart LR
A[RGB photo] --> B[QA + orientation]
B --> C[User ROI]
C --> D[Optional artifact masks]
D --> E[Overlapping native-res tiles]
E --> F[One-class lightweight detector]
F --> G[Coordinate reconstruction + NMS]
G --> H[Uncertainty / merge / boundary flags]
H --> I[Editable detections]
I --> J[Audit + final export]
```

**Recommended detector family:** a compact YOLO-like or equivalent small-object detector, but keep the model interface generic. The architectural commitment should be to **tiled object detection**, not to a specific commercial/open-source YOLO implementation.

**Why:** direct colony evidence supports detectors; recent evidence strongly supports tiling; box annotations fit your correction workflow; CPU latency can be optimized through ONNX Runtime/OpenVINO; and the data requirement is substantially lower than full-mask instance segmentation. citeturn542439view2turn619769search0turn211576search1

**Training:** initialize from general pretrained weights, first fine-tune on the public smartphone dataset, then fine-tune or calibrate on local images.

**Runtime:** export to ONNX; benchmark ONNX Runtime CPU first and OpenVINO second. ONNX Runtime is MIT-licensed and cross-platform; OpenVINO supports x86 CPU and provides Python APIs under Apache-2.0. citeturn211576search3turn211576search32

**I/O contract:**

```text
process(image, roi, options)
 -> {
      image_quality,
      automatic_count,
      detections: [{id, bbox, centroid, score, flags}],
      processing_metadata
    }
```

Manual modifications become a separate immutable edit layer.

**Estimated effort:** **8–18 person-days** for a research-quality prototype after data preparation; **20–40 person-days** for hardened Windows packaging, CPU optimization, validation, audit/provenance, failure handling, and model-version management. Assumptions: one experienced Python/CV engineer, existing FastAPI/backend skeleton, GUI excluded.

**Validation requirement:** external/local holdout by camera/condition plus explicit “difficult plate” subgroup analysis.

## Development Roadmap, Research Gaps, and Final Recommendations

**Problem addressed.** The main risk is spending weeks optimizing a sophisticated model before knowing whether local photographs are difficult, whether public-domain transfer works, or whether classical methods are already adequate.

**Principal conclusion:** maximize information gain early. Architecture should be chosen from local error evidence, not publication leaderboards.

### Five-phase roadmap

| Phase | Objective | Deliverables | Effort estimate | Evaluation | Go/no-go |
|---|---|---|---|---|---|
| **Existing software & baseline** | Establish error floor without training | OpenCFU/CFUCounter reference results; internal classical baseline; evaluation harness | **3–5 person-days** | MAE, F1 where boxes available, correction count/time | Proceed to learning if failure is systematic or correction load unacceptable |
| **Local dataset assessment** | Quantify target domain | 30–50 pilot images first; then ≥150–300 representative plates if learning is justified; annotation guideline | **3–8 days** for pilot annotation/tooling; larger collection separate | Inter-annotator disagreement, difficulty strata, camera/background coverage | Stop if requirements/data cannot support defensible validation |
| **Comparative algorithm evaluation** | Compare formulations fairly | classical vs tiled detector vs non-tiled detector; optional mask model | **5–10 days** after data ready | Source-level split; AP/F1, MAE/bias, CPU latency | Select simplest method meeting acceptance criteria |
| **Human-in-loop integration** | Optimize verified result, not raw metric | correction API/schema; review-priority rules; edit audit | **5–10 days** backend/CV portion | time to verified count, corrections/plate, failure rate | Reject methods whose high AP does not reduce review effort |
| **Independent validation & deployment** | Test generalization and packaging | frozen model; Windows build; external holdout; reproducibility record | **8–15 days** | per-camera/per-condition metrics; regression tests; offline CPU benchmark | Deploy only if predefined error/failure bounds are met |

These are engineering estimates for one experienced CV engineer, excluding GUI development and delays for biological annotation.

### Highest-information-value experiments

1. **Tiling ablation — 4–8 hours once annotations exist.** Compare identical detector weights/training recipe with full-image resize versus native-resolution tiles. This directly tests the 2026 result that resolution policy dominates detector generation. citeturn619769search0
2. **Classical-vs-detector pilot — 1–2 person-days.** Determine whether DL materially reduces corrections on your actual photographs.
3. **Public-to-local transfer — 1–2 person-days.** Evaluate a model trained/fine-tuned on the 369-image smartphone dataset before adding local labels.
4. **Boxes-vs-points annotation pilot — 4–6 hours.** Measure annotation time and whether points suffice for your correction UI.
5. **CPU runtime benchmark — 2–4 hours.** Run exported model with ONNX Runtime and OpenVINO on representative Windows hardware.

### Research gaps

**Generalization across uncontrolled acquisition is still insufficiently measured.** Public datasets include multiple cameras, but most published evaluations remain within one dataset rather than testing on independently collected institutions/cameras. The 2026 review identifies external validation as a major unresolved requirement. citeturn961431search7

**Counting benchmarks conflate different tasks.** Some papers evaluate colony-level detection, others aggregate-cardinality classification, segmentation overlap, plate counts, species classification, or triage. Results cannot be ranked as a single leaderboard. citeturn429061search2turn542439view2turn186660search2

**Human-effort-aware metrics are underused.** Your application creates an opportunity to report “manual corrections per verified plate” and “time to verified count” alongside detection/count metrics. Independent evaluations of existing systems already show that human correction can change accuracy materially. citeturn236829search3

### Potential publication opportunities

**Research gap A — cross-domain small-object generalization.** Benchmark colony detectors across AGAR, the 24-species smartphone dataset, and a newly collected independent smartphone set, with camera/background/agar subgroup analysis and source-level splits. A rigorous external-validation benchmark would address a real gap rather than simply introducing another YOLO variant. citeturn542439view0turn139493search0turn961431search7

**Research gap B — human-in-the-loop colony counting.** Compare uncertainty prioritization strategies using total verified-count time and correction operations rather than model AP alone.

**Research gap C — localization representation under crowding.** Compare boxes, point heatmaps, density maps, and center/distance instance representations on the same plates across density strata. Adjacent-domain StarDist/HoVer-Net work provides a strong methodological basis, but colony-specific evidence is sparse. citeturn572186search19turn572186search20

### Requirements that should be clarified before freezing architecture

1. **Target count range and TNTC policy.** Exact enumeration and density estimation are different tasks.
2. **Whether phenotype/species classification is required.** Single-class localization is materially easier.
3. **Whether morphology measurements are required.** This determines whether masks are useful.
4. **Acceptable automated error and acceptable verified error.** These should be separate.
5. **Expected local image diversity.** Cameras, agar types, backgrounds, markings, and acquisition angles determine required data coverage.

### Final recommendations

**First approach to implement — Rank 1, High confidence:** build **Architecture A** immediately as an internal benchmark, while designing the API/data representation around **Architecture C**. Do not make the classical algorithm the long-term architecture until it has passed heterogeneous local tests.

**First learning approach — Rank 2, Moderate–High confidence:** fine-tune/evaluate a **one-class lightweight detector with tiled native-resolution inference**. Use boxes/centroids as the production object representation. The strongest current directly relevant controlled comparison supports this formulation, but local CPU and domain-generalization performance remain unknown. citeturn619769search0

**Existing implementation to evaluate first:** Louis Zhang's CFUCounter for a strong modern classical baseline, followed by OpenCFU for historical comparability. CFUCounter is more relevant methodologically because it combines adaptive thresholding, clustering, and watershed and explicitly documents dense-plate limitations. citeturn407174search1

**Public dataset to investigate first:** the **369-image / 56,865-colony / 24-species smartphone dataset**, not AGAR. It more closely approximates your image-acquisition assumption and is CC BY 4.0. AGAR should be investigated next because of its scale and benchmark value, while taking its CC BY-NC 2.0 license into account. citeturn139493search0turn542439view0

**Components not to develop from scratch:** image decoding, geometry, morphology, watershed, connected components, standard model backbones, NMS, ONNX execution, or Intel CPU acceleration. Mature permissively licensed libraries already cover these. citeturn211576search0turn211576search9turn211576search3turn211576search1

**Move to instance segmentation only if:** a box detector meets count accuracy but fails predominantly because touching colonies cannot be separated, or users require precise morphology. Otherwise masks add annotation, compute, and maintenance cost without solving the primary requirement.

**Move to density estimation only if:** a meaningful fraction of target plates are so crowded that individual localization is visually ill-posed and users accept approximate counts/density categories.

**Move to a larger detector only if:** native-resolution tiling, representative training data, and calibration have been exhausted and the residual error analysis identifies capacity rather than resolution/domain shift as the limiting factor. The 2026 comparison indicates that simply increasing architectural recency/capacity can matter much less than preserving local detail. citeturn619769search0

**What would change this recommendation:** a local pilot showing that a classical pipeline reaches the required verified-count time with negligible correction; a requirement for precise morphology; a target distribution dominated by TNTC plates; or CPU benchmarking showing tiled learned inference is operationally unacceptable.

**Concrete next action (<2 minutes): create a directory named `pilot_colony_benchmark/` and place the first 30 representative raw photographs into it without preprocessing or manual curation.**

## References and Research Appendix

### Search methodology and limitations

**Search cutoff:** **25 December 2026**.

I searched the accessible public web indexes exposed to this research environment and directly retrieved material from PubMed/PubMed Central, Nature/Scientific Reports/Scientific Data pages and mirrors, ScienceDirect, SpringerLink, IEEE-indexed pages, PLOS, arXiv, GitHub, Hugging Face, Dryad, Figshare references, project websites, and related repositories. Search strings included combinations of *microbial colony counting*, *bacterial colony detection*, *Petri dish computer vision*, *agar plate segmentation*, *smartphone colony counter*, *YOLO colony detection*, *Mask R-CNN colony*, *AGAR dataset*, *watershed colony separation*, *SAHI colony counting*, *instance segmentation*, *point supervision*, and *density estimation*.

I did **not** claim direct systematic-query access to subscription-only Scopus, Web of Science, or all full-text records in ACM/IEEE/ScienceDirect. Search-engine indexing may expose records from those databases, but that is not equivalent to executing a reproducible database-native systematic search.

Backward/forward discovery was performed from AGAR, OpenCFU, the 2026 review, the 2021 microorganism-counting review, the 2023 public smartphone dataset, and the recent SAHI study. citeturn429061search6turn961431search7turn619769search0

Inclusion prioritized whole-plate or colony-localization work, realistic imaging, public data/code, comparisons with established baselines, and external/independent evaluations. Cell/nuclei methods were included only when their representation is technically transferable and are explicitly labeled as adjacent-domain evidence.

A repository being publicly visible was **not** treated as sufficient evidence of an open-source license. GitHub's own documentation notes that without a license, default copyright applies beyond the platform's viewing/forking permissions. citeturn916880search6

### Ranked reading list

1. **Külcü & Külcü, 2026 — “Overcoming resolution constraints in automated colony counting via a high-performance deep learning framework using SAHI.”** Read first because it directly tests the architectural question most relevant to smartphone imagery: preserving native resolution versus resizing, with image-level splitting and cross-validation. DOI `10.1038/s41598-026-55724-1`. citeturn619769search0turn619769search2

2. **Majchrowska et al., 2025 — “Assessing microbial colony counting: A deep learning approach with the AGAR image dataset.”** Core large-scale benchmark/data paper: 18,000 images and 336,442 annotated colonies. DOI `10.1016/j.neucom.2025.129654`. citeturn186660search0

3. **Makrai/Solymosi/Nagy et al., 2023 — “Annotated dataset for deep-learning-based bacterial colony detection.”** Most relevant public data source for uncontrolled smartphone acquisition: 369 images, 24 species, three phone models, 56,865 boxes. DOI `10.1038/s41597-023-02404-8`. citeturn139493search0turn139493search1

4. **Majchrowska et al., 2022 — “Deep Neural Networks Approach to Microbial Colony Detection—A Comparative Analysis.”** Useful controlled comparison of two-stage, one-stage, and transformer detectors on a common AGAR subset. DOI `10.1007/978-3-031-11432-8_9`. citeturn542439view2

5. **Zhang, 2022 — “Machine learning for enumeration of cell colony forming units.”** Strong modern classical/hybrid baseline with explicit adaptive thresholding, clustering, watershed, color handling, and dense-plate failure analysis. DOI `10.1186/s42492-022-00122-3`. citeturn407174search1turn407174search8

6. **Ferrari, Lombardi & Signoroni, 2017 — “Bacterial colony counting with Convolutional Neural Networks in Digital Microbiology Imaging.”** Seminal evidence comparing CNN, handcrafted features, and watershed under a realistic clinical colony-aggregate task. DOI `10.1016/j.patcog.2016.07.016`. citeturn429061search2

7. **Geissmann, 2013 — “OpenCFU, a New Free and Open-Source Software to Count Cell Colonies and Other Circular Objects.”** Essential classical baseline and a good source for understanding the parameterized threshold/watershed design space. DOI `10.1371/journal.pone.0054072`. citeturn186660search4turn186660search5

8. **“Artificial Intelligence for Microbial Colony Analysis: Plate-Reading Challenges, Method Selection, and Validation,” 2026.** Read as the current synthesis of deployment limitations, especially external validation, crowding, and the absence of reliable cross-laboratory quantitative consensus. DOI `10.3390/microorganisms14102251`. citeturn961431search7

### Core bibliography

Geissmann Q. **OpenCFU, a New Free and Open-Source Software to Count Cell Colonies and Other Circular Objects.** *PLoS ONE*. 2013;8:e54072. DOI `10.1371/journal.pone.0054072`. citeturn186660search4

Choudhry P. **High-Throughput Method for Automated Colony and Cell Counting by Digital Image Analysis Based on Edge Detection.** *PLoS ONE*. 2016;11:e0148469. DOI `10.1371/journal.pone.0148469`. citeturn429061search0

Ferrari A, Lombardi S, Signoroni A. **Bacterial colony counting with Convolutional Neural Networks in Digital Microbiology Imaging.** *Pattern Recognition*. 2017;61:629–640. DOI `10.1016/j.patcog.2016.07.016`. citeturn429061search2

Khan et al. **AutoCellSeg: robust automatic colony forming unit (CFU)/cell analysis using adaptive image segmentation and easy-to-use post-editing techniques.** *Scientific Reports*. 2018. citeturn961431search5

Naets T, Huijsmans M, Smyth P, Sorber L, de Lannoy G. **A Mask R-CNN approach to counting bacterial colony forming units in pharmaceutical development.** arXiv:2103.05337, 2021. citeturn961431academia11

Majchrowska S, Pawłowski J, et al. **AGAR a microbial colony dataset for deep learning detection.** arXiv:2108.01234, 2021; subsequently expanded/published as the Neurocomputing dataset study. citeturn186660academia7turn186660search0

Majchrowska S, Pawłowski J, Czerep N, Górecki A, Kuciński J, Golan T. **Deep Neural Networks Approach to Microbial Colony Detection—A Comparative Analysis.** *Lecture Notes in Networks and Systems*. 2022. DOI `10.1007/978-3-031-11432-8_9`. citeturn542439view2

Majchrowska S et al. **Generation of microbial colonies dataset with deep learning style transfer.** *Scientific Reports*. 2022. citeturn136599search7

Zhang L. **Machine learning for enumeration of cell colony forming units.** *Visual Computing for Industry, Biomedicine, and Art*. 2022;5:26. DOI `10.1186/s42492-022-00122-3`. citeturn407174search1

Moucka M et al. **Performance of four bacterial cell counting apps for smartphones.** *Journal of Microbiological Methods*. 2022;199:106508. DOI `10.1016/j.mimet.2022.106508`. citeturn236829search0

Makrai/Solymosi/Nagy et al. **Annotated dataset for deep-learning-based bacterial colony detection.** *Scientific Data*. 2023. DOI `10.1038/s41597-023-02404-8`. Dataset DOI `10.6084/m9.figshare.22022540`. citeturn139493search0turn139493search1

**U2-Net and ResNet50-Based Automatic Pipeline for Bacterial Colony Counting.** 2024. Dataset: 390 agar-plate photographs / eight microorganisms. citeturn186660search2

Majchrowska S et al. **Assessing microbial colony counting: A deep learning approach with the AGAR image dataset.** *Neurocomputing*. 2025;630:129654. DOI `10.1016/j.neucom.2025.129654`. citeturn186660search0

Külcü S, Külcü DB. **Overcoming resolution constraints in automated colony counting via a high-performance deep learning framework using SAHI.** *Scientific Reports*. 2026;16:24516. DOI `10.1038/s41598-026-55724-1`. citeturn619769search0turn619769search2

**Artificial Intelligence for Microbial Colony Analysis: Plate-Reading Challenges, Method Selection, and Validation.** *Microorganisms*. 2026;14(10):2251. DOI `10.3390/microorganisms14102251`. citeturn961431search7

### Adjacent-domain methodological references

Schmidt U, Weigert M, Broaddus C, Myers G. **Cell Detection with Star-convex Polygons.** MICCAI 2018. DOI `10.1007/978-3-030-00934-2_30`. StarDist predicts star-convex object geometry and is directly relevant to crowded compact instances, but its pretrained models are not colony models. citeturn572186search10turn572186search19

Graham S et al. **HoVer-Net: Simultaneous segmentation and classification of nuclei in multi-tissue histology images.** *Medical Image Analysis*. 2019/2020. HoVer-Net uses horizontal/vertical center-distance fields to separate clustered nuclei. citeturn572186search7turn572186search20

Stringer C et al. **Cellpose: a generalist algorithm for cellular segmentation.** *Nature Methods*. 2021. DOI `10.1038/s41592-020-01018-x`. citeturn572186search3

Kirillov A et al. **Segment Anything.** arXiv:2304.02643, 2023. citeturn572186academia60

Ravi N et al. **SAM 2: Segment Anything in Images and Videos.** ICLR 2025 / arXiv:2408.00714. citeturn572186search61turn572186search1

### Verified repositories, datasets, and model resources

**OpenCFU:** repository publicly accessible; GPL-3.0. citeturn916880search0

**AutoCellSeg:** public MATLAB repository; installers target MATLAB Runtime v9.1 across Windows/Linux/macOS. citeturn916880search1

**Louis Zhang CFUCounter:** repository identified by the peer-reviewed publication as `github.com/louis8765/CFUCounter`; some evaluation data derive from OpenCFU samples. citeturn407174search1

**dedovskaya CFUCounter:** public Python/Mask-R-CNN repository with externally hosted `.h5` weights; old Python 3.6.3 environment. citeturn916880search2

**SAHI-Colony-Counting:** public 2026 Python repository containing split, tiling, YOLO training, SAHI inference, and source-image-grouped cross-validation scripts; no license was visible in the retrieved repository view, so reuse rights should not be assumed. citeturn211936view0turn916880search6

**AGAR:** official project page states 18,000 photos, 336,442 colonies, five organisms, and CC BY-NC 2.0 for academic research. citeturn542439view0

**24-species smartphone dataset:** Figshare DOI `10.6084/m9.figshare.22022540`; 369 photos and 56,865 bounding boxes, three smartphone models. citeturn139493search0

**Moucka/Egli app-comparison data:** Dryad DOI `10.5061/dryad.ncjsxksx9`; raw iPhone/Samsung images and app-result screenshots are described as downloadable archives. citeturn236829search1

**StarDist:** public Python repository with training code and pretrained microscopy models. citeturn572186search19

**SAM 2:** Meta provides public code and pretrained checkpoints. citeturn572186search13

**CarbGeM Colony Counter:** Hugging Face page is a public model card but states that the actual model repository is private; therefore it is not currently a reusable pretrained model. citeturn631847view0

**OpenCV:** Apache-2.0 from 4.5.0 onward. citeturn211576search0  
**scikit-image:** BSD-3-Clause. citeturn211576search9  
**scikit-learn:** BSD-3-Clause. citeturn228531search7  
**SciPy:** BSD-family license with bundled dependency notices. citeturn228531search3turn228531search6  
**ONNX Runtime:** MIT. citeturn211576search3  
**OpenVINO:** Apache-2.0; CPU, Intel GPU, and NPU execution with Python APIs. citeturn211576search1turn211576search32