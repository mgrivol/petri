# Deep Research prompt — Can petri reuse a trained colony detector?

> **Original research prompt** · Archived input to the methodology. The [lab brief](../design/assisted_colony_review.md) governs classified review. See the [developer pipeline](../design/computer_vision_pipeline.md) for the current experiments.

Act as an independent computer vision researcher reviewing reproducibility and software reuse. Use current public sources to answer one decision for the team developing **petri**.

**Which existing trained model, if any, should we evaluate first on our own smartphone photographs before spending time labeling images for training?**

Recommend at most one first candidate and one fallback. If none qualifies, say so and identify the least costly credible route to a learned comparison. Explain what your findings change about our existing plan. Keep the scope to analysis of existing photographs. Conduct a documentary review only. Do not train models, execute downloaded code, upload photographs, or modify the project.

## Project constraints

- Researchers import existing smartphone photographs of agar Petri dishes. They confirm a circular or rotated elliptical region of interest (ROI), inspect suggested centers, add, move or remove markers, and explicitly approve the count. A scalar total alone cannot support this workflow.
- The Python service runs locally on Windows 11, with development on Linux. Routine use must work offline. The current application uses Python 3.14. A separate research environment is possible. Evaluate CPU feasibility first. GPU availability, acceptable latency and memory limits are unknown.
- A typical session contains about five images. The main outcome is a correct reviewed result obtained with less effort. Separate model inference, full-image processing and time to a verified count.
- The image frame is the full-resolution original with EXIF orientation applied once. Centers on the ROI boundary count. Processing failure and unreviewable images have no final count. Only an explicitly completed review can report zero.
- The current milestone covers manual review and fixed simulations. This research informs a later independent comparison. The team's phone-image distribution, annotated training set, target sizes, densities, acceptable errors and correction budget remain unconfirmed.

## What earlier work established

If available, read [Report A](deep_research_user_a.md), [Report B](deep_research_user_b.md) and the [synthesis](../computer_vision_research_synthesis.md), especially sections 3.6, 7.3–7.4 and 9–10. If you cannot access these files, proceed from the context here and disclose that limitation.

Report A suggested testing an AGAR-pretrained YOLO model immediately. Report B favored adapting a lightweight detector on public smartphone images. The synthesis found several leads but could not verify a ready-to-evaluate checkpoint with clear provenance, access, use terms and an offline inference path. These are open questions. Search beyond the previously cited projects.

The planned controls are manual counting from an empty set and a classical method using adaptive thresholding, connected components and selective marker-controlled watershed. The first learned experiment would compare a whole-ROI crop against overlapping tiles. A point model is attractive if center labels are more practical than boxes. Independent local evaluation labels are needed even if training can be avoided.

## Research tasks in priority order

### 1. Find actual model files and establish what can be reused

Search primary papers, supplementary archives, repository releases and histories, author pages, model hubs and research data repositories. Include box, center-point and instance models if they can yield inspectable locations. Look for independent implementations and corrections to published results. Trace forks back to the same weights.

Recheck the [phone tiling study code](https://github.com/sercankulcu/SAHI-Colony-Counting), [AGAR YOLOv8s project](https://github.com/ayaelkhalil1015/bacterial-colony-detection), [AGAR Mask R-CNN application](https://github.com/dedovskaya/CFUCounter), [rotsl model card](https://huggingface.co/rotsl/cfucount-repo) and [phone-image ONNX example](https://github.com/xieyaozong/Colony-Counting). Treat each as a lead. Look for alternatives outside this list, including implementations with different licensing or runtime dependencies.

For each credible candidate, establish the following.

1. Identify the exact checkpoint filename, stable file or release URL, version or commit, format, published checksum if available, access date and access barriers. Distinguish a model card, a visible file listing, a reachable file and a tested model. Claim only the level actually verified.
2. Trace training data, label definitions, class mapping and preprocessing. Distinguish colony-trained weights from general initialization. Flag missing provenance and potential overlap with evaluation datasets.
3. Link separately to the terms for source code, weights, training data and runtime. Distinguish internal research evaluation from shipping a bundled model. Mark unresolved permissions explicitly. Do not infer weight rights from a repository license or a format conversion.
4. Trace the inference path from pixels to individual locations. Identify required dependencies, resizing, padding, tiling, output coordinates, score filtering, duplicate suppression and detection limits. Identify any required network calls or automatic downloads.
5. Distinguish documented CPU or Windows support from demonstrated whole-image performance. For timing results give the hardware, input dimensions, tile count if known and operations included. State what remains untested.

### 2. Check whether the strongest smartphone evidence can be reproduced

Compare the [Külcü and Balpetek Külcü paper](https://doi.org/10.1038/s41598-026-55724-1) with its released scripts and the [Makrai dataset description](https://doi.org/10.1038/s41597-023-02404-8) and [versioned deposit](https://doi.org/10.6084/m9.figshare.22022540.v3). The paper reports a large gain when training and inference both use tiles. The earlier review could not reconstruct the exact full-plate scoring command.

Trace how images were split, boxes at tile edges were treated, predictions were mapped back and merged, and metrics were computed. **Can the published result be traced to one prediction set per original image, scored against the original annotations?** Cite exact files and lines or functions at a pinned revision where possible. Distinguish a missing reproduction step from evidence of a methodological error.

Check whether model or evaluator limits could truncate dense images, including limits per class, tile and full image. Identify independent evidence separating the effects of training on tiles, tiling only at inference and simply using a larger input. Explain whether the evidence changes which experiment to run first.

### 3. Decide what to test locally

Assess transfer to previously unseen phones and sessions. Prioritize independent whole-image evaluations and studies measuring correction time. Flag shared datasets, annotation conventions, cropped-only evaluations and comparisons lacking a manual control. Detection average precision, count agreement and verified workflow speed answer different questions.

If no checkpoint can be substantiated, compare a reproducible training recipe using [public phone images](https://doi.org/10.6084/m9.figshare.22022540.v3) with the incremental value of the locally available [AGAR dataset](https://neurosys.com/agar). Include a point-supervised alternative only if evidence supports it. Explain when sticking with the classical baseline is the better next step.

## Required response

Return a concise Markdown decision brief in English. Start with the recommended action, the strongest reason and the main uncertainty. Include these five sections.

1. **What changed** — State which earlier assumptions were confirmed, overturned or remain unresolved. Explain what each changes for the team.
2. **Artifact evidence** — Give a compact table of up to five serious leads, with direct links, verification level, reuse terms, offline feasibility and reason to test or exclude. A well-supported negative result is acceptable.
3. **Reproducibility verdict** — Separate what the paper reports, what the public code establishes and what could not be checked. Include the smallest missing evidence that would resolve each material uncertainty.
4. **First local comparison** — Specify controls, minimum inputs, grouped splits by physical dish, independent reference centers and checks for empty or ambiguous plates. Compare one-to-one point precision and recall, count error and bias, corrections, total review time and CPU memory and latency. Identify what result would reverse the recommendation. Leave acceptance thresholds to the researchers.
5. **Sources and search limits** — Provide the search date, key queries, repositories searched and unavailable materials. Cite primary sources beside consequential claims. Report conflicting evidence and avoid ranking results across incompatible protocols.

Keep background to a minimum. Omit laboratory procedures, general architecture surveys and application implementation. If external sources are inaccessible, state that live verification was unavailable. Do not turn an unsuccessful search into a claim that no suitable model exists.
