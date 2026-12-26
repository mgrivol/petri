# State of the Art in Automated Microbial Colony Counting Using Computer Vision

> **Source report A** · Archived input to the methodology. The [lab brief](../design/assisted_colony_review.md) governs classified review. See the [developer pipeline](../design/computer_vision_pipeline.md) for the current experiments.

**Next Action:** Download the **AGAR** dataset (`agar.neurosys.com`) sample subset and run a baseline **YOLOv8n / YOLOv11n** inference test exported to **ONNX Runtime (CPU)** alongside an **OpenCFU / scikit-image watershed** classical baseline on 20–30 representative smartphone photographs of your own Petri dishes.

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Formulation](#2-problem-formulation)
3. [State of the Art and Evolution of the Field](#3-state-of-the-art-and-evolution-of-the-field)
4. [Complete Computer Vision Pipeline](#4-complete-computer-vision-pipeline)
5. [Existing Software, Datasets, and Pretrained Models](#5-existing-software-datasets-and-pretrained-models)
6. [Evaluation Metrics and Validation Methodology](#6-evaluation-metrics-and-validation-methodology)
7. [Recommended Architectures](#7-recommended-architectures)
8. [Recommended Development Roadmap](#8-recommended-development-roadmap)
9. [Final Recommendations](#9-final-recommendations)

---

## 1. Executive Summary

- **Current State of the Art (SOTA):** Fine-tuned single-stage object detectors (**YOLOv8 / YOLOv11**, **RT-DETR**) and instance segmentation models (**Cellpose**, **StarDist**, **YOLOv8-seg**) dominate published benchmarks on diverse agar plate images. Purely classical pipelines remain competitive only under tightly controlled illumination and high-contrast, sparse colony distributions.
- **Most Appropriate Approach for Your Constraints:** A **hybrid, CPU-optimized two-tier pipeline** using **ONNX Runtime** on Windows 11. Start with a lightweight classical fallback for zero-shot immediate testing, and deploy a fine-tuned **YOLO-nano/small** (object detection) or **centroid heatmap** model for robust smartphone photo handling.
- **Components to Build vs. Reuse:** Reuse **OpenCV**, **scikit-image**, **ONNX Runtime**, and pretrained **AGAR/YOLO** weights. Develop in-house: the **FastAPI inference wrapper**, **ROI masking/homography normalization**, **confidence-based uncertainty flagging**, and the **human-in-the-loop (HITL) correction state tracker**.

| Decision | Recommended Approach | Main Justification | Confidence |
|---|---|---|---|
| **Primary CV Paradigm** | Object Detection (YOLO-nano/small) or Point/Centroid Detection | Provides individual `(x, y)` coordinates required for manual correction; faster and lighter than full instance segmentation masks on CPU. | **High** |
| **Inference Runtime** | **ONNX Runtime** (or **OpenVINO**) on CPU | Cross-platform (Linux dev $\rightarrow$ Windows 11 deploy), offline-first, no PyTorch runtime bloat required in production. | **High** |
| **Baseline / Zero-Shot** | Classical pipeline (`scikit-image` adaptive threshold + distance transform + watershed) | Zero annotation cost; establishes an objective performance floor in < 2 person-days. | **High** |
| **Primary Dataset** | **AGAR** (Annotated Germs for Automated Recognition) | Largest public benchmark (18,000+ images, diverse lighting/backgrounds, bounding box annotations). | **High** |

---

## 2. Problem Formulation

For an application requiring **manual inspection and correction**, individual colony localization is mandatory.

| Formulation | Output | Annotation Required | Manual Correction Compatibility | Recommendation |
|---|---|---|---|---|
| **Object Detection** | Bounding boxes `(x, y, w, h)` + class + confidence | Bounding boxes | **High** (Box centers map cleanly to clickable markers) | **Recommended** |
| **Point / Centroid Detection** | Keypoint coordinates `(x, y)` + confidence | Single-click dots | **Highest** (Matches user correction workflow directly) | **Recommended** (if annotating from scratch) |
| **Instance Segmentation** | Pixel masks per colony | Polygons / masks | **High** (More precise for touching colonies, slower on CPU) | **Conditional** |
| **Semantic Segmentation** | Foreground/background mask | Binary masks | **Low** (Requires watershed postprocessing to separate touching colonies) | **Avoid** as sole DL target |
| **Density Map Regression** | Spatial density heatmap $\rightarrow$ integral count | Points | **Poor** (Cannot reliably click/delete individual colonies) | **Conditional** (only for TNTC/lawn plates) |
| **Direct Count Regression** | Single scalar integer | Image-level count | **None** (Zero explainability or localization) | **Avoid** |

---

## 3. State of the Art and Evolution of the Field

1. **Classical Image Processing:** Intensity thresholding (Otsu, Sauvola/adaptive), morphological opening/closing, Laplacian of Gaussian (LoG) / Difference of Gaussian (DoG) blob detection, and marker-controlled watershed segmentation. Fast and interpretable, but brittle under glare, shadows, and heterogeneous colony morphology.
2. **Traditional Machine Learning:** Handcrafted features (LBP, GLCM, HOG, color histograms) fed into Random Forests, SVMs, or pixel classifiers (e.g., Ilastik). Better than pure thresholding on textured agar, but outperformed by CNNs on smartphone photos.
3. **Deep Learning:**
   - **Object Detection:** Faster R-CNN, RetinaNet, and **YOLO (v5–v11)** families. Single-stage YOLO models offer the best accuracy-to-CPU-latency ratio.
   - **Biomedical Instance Segmentation:** **StarDist** (star-convex polygons—excellent for round/convex colonies) and **Cellpose** (generalist vector flow prediction—strong zero-shot generalization, heavier on CPU).
4. **Foundation Models:** **SAM / MobileSAM / FastSAM** enable promptable interactive segmentation for difficult plates or rapid annotation bootstrapping, though running full SAM on CPU for automated full-plate detection is generally impractical.

---

## 4. Complete Computer Vision Pipeline

| Stage | Necessity | Recommended Method | Alternative | Computational Cost (CPU) |
|---|---|---|---|---|
| **1. Ingestion & QA** | **Essential** | EXIF auto-orient, sRGB conversion, Laplacian variance blur check, glare saturation ratio check | Blind processing | Very Low (< 50 ms) |
| **2. Dish ROI Extraction** | **Essential** | User-defined ellipse/circle (from Konva.js) $\rightarrow$ binary mask + optional boundary margin exclusion | Automated Hough Circle / RANSAC ellipse fitting | Very Low (< 20 ms) |
| **3. Preprocessing** | **Conditional** | Minimal normalization (resize/letterbox) for DL; CIELAB $L^*$ channel + rolling-ball / top-hat background subtraction for Classical | CLAHE, Retinex | Low–Medium |
| **4. Candidate Detection** | **Essential** | **ONNX YOLOv8n/11n** (tiled SAHI-style inference if high-res/tiny colonies) | Adaptive threshold + LoG blob detection | Medium (150–1500 ms) |
| **5. Localization** | **Essential** | Extract bounding box centroids + confidence scores | Full instance mask centroid (StarDist) | Low |
| **6. Touching Separation** | **Conditional** | Implicit in DL (learned NMS/DIoU); Distance transform + marker watershed in Classical | Concavity splitting | Low–Medium |
| **7. FP Rejection** | **Essential** | Confidence thresholding + dish-rim exclusion zone + size outlier filtering | Secondary lightweight classifier | Very Low |
| **8. Counting & Uncertainty** | **Essential** | Deduplication (NMS/Soft-NMS) + flag images with high low-confidence count or excessive glare | Fixed threshold only | Very Low |
| **9. HITL Correction** | **Essential** | Interactive add/delete/move markers prioritized by low confidence | Manual recount | UI-driven |
| **10. Export & Audit** | **Essential** | JSON/CSV storing raw automated predictions, final human-corrected count, model version, and parameters | Count-only export | Very Low |

---

## 5. Existing Software, Datasets, and Pretrained Models

### Reusable Software
| Software | Method | Language | Reusability Classification |
|---|---|---|---|
| **OpenCFU** | Classical (multi-threshold + morphological filtering) | C++ | **(4) Reference/baseline** (Legacy GUI, harder to embed cleanly in Python) |
| **ImageJ / Fiji (Analyze Particles)** | Classical thresholding + watershed | Java | **(4) Reference/baseline** (Gold standard for manual validation benchmarking) |
| **Cellpose** | DL (U-Net vector flow instance segmentation) | Python (PyTorch) | **(3) Reuse selected components** (Strong zero-shot baseline / annotation helper) |
| **StarDist** | DL (Star-convex polygon prediction) | Python (TF/PyTorch) | **(3) Reuse selected components** (Excellent for circular/overlapping colonies) |
| **Ultralytics YOLO** | DL (Object detection / segmentation) | Python / ONNX | **(2) Reuse with modifications** (Check AGPL-3.0 licensing constraints vs. commercial/open-source goals) |

### Key Public Datasets
- **AGAR Dataset (NeuroSYS):** ~18,000 high-resolution images across multiple lighting conditions (bright, dark, vague, lower-resolution) with bounding box annotations for 5 microbial species. Primary benchmark for pretraining/transfer learning.
- **Additional benchmarks:** Smaller specialized datasets on Roboflow Universe, Kaggle, and Zenodo cover smartphone acquisition and colony counting, though quality control and train/test leakage (patch splitting from the same dish) must be audited carefully before use.

---

## 6. Evaluation Metrics and Validation Methodology

- **Never rely solely on aggregate count correlation ($R^2$):** Canceling false positives (bubbles/glare) and false negatives (missed/merged colonies) can produce misleadingly high count accuracy.
- **Required Metrics:**
  - **Counting:** MAE, RMSE, MAPE/sMAPE, and **Bland–Altman** bias / limits of agreement.
  - **Localization:** Precision, Recall, F1-score, and $\text{mAP}_{50}$ (or center-distance F1 for point predictions).
  - **Operational:** CPU inference latency per image (seconds), peak RAM (MB), and **number of manual corrections required per plate**.
- **Leakage Prevention:** Always split train/validation/test sets at the **Petri dish / photograph level** (never by random patch or crop).

---

## 7. Recommended Architectures

- **Architecture A — Minimal Viable Baseline (No Training Data):**
  - OpenCV / `scikit-image` preprocessing (CIELAB, rolling-ball background removal, CLAHE) $\rightarrow$ adaptive thresholding $\rightarrow$ distance transform + watershed $\rightarrow$ circularity/area filtering.
  - *Effort:* 3–5 person-days.
- **Architecture B — Advanced Learning-Based Approach:**
  - High-resolution tiled inference (**SAHI**) with **YOLOv8s-seg** or fine-tuned **StarDist / Cellpose** on locally annotated data.
  - *Effort:* 3–4 person-weeks (including annotation).
- **Architecture C — Recommended Production Architecture:**
  - FastAPI backend running an **ONNX Runtime (CPU)** quantized/optimized single-stage detector (**YOLO-nano/small** or **RT-DETR**) fine-tuned on AGAR + your local smartphone photos, paired with deterministic **Architecture A** as an optional fallback mode. Returns `(x, y, confidence)` markers + an image quality warning flag to the React/Konva.js frontend.
  - *Effort:* 2–3 person-weeks.

---

## 8. Recommended Development Roadmap

1. **Phase 1 — Baseline & Dataset Audit (3–5 days):** Collect 30–50 representative local smartphone photos; benchmark ImageJ/OpenCFU and Architecture A (classical) to establish the error floor.
2. **Phase 2 — Annotation & Splitting (4–7 days):** Annotate centroids or bounding boxes on your local dataset (assisted by Cellpose/YOLO zero-shot pre-labels) with strict dish-level train/val/test splits.
3. **Phase 3 — Model Fine-Tuning & CPU Export (5–7 days):** Fine-tune a lightweight detector initialized on AGAR weights; export to **ONNX (FP32 / INT8)** and benchmark latency on target Windows 11 consumer CPUs.
4. **Phase 4 — FastAPI Integration & HITL UX (4–6 days):** Wire the decoupled Python CV service to the Konva.js frontend; implement confidence-based review highlighting and audit logging of manual edits.
5. **Phase 5 — External Validation & Packaging (3–5 days):** Run blind validation against human annotators; report Bland–Altman agreement and average correction time per image.

---

## 9. Final Recommendations

1. **Implement first:** The **Architecture A** classical baseline (`scikit-image` watershed) behind a clean Python interface so the FastAPI $\leftrightarrow$ Konva.js contract can be verified immediately.
2. **Evaluate first:** **Cellpose** (zero-shot) and an **AGAR-pretrained YOLO** model on your own smartphone images to measure real-world domain shift before committing to heavy annotation.
3. **Avoid building from scratch:** Custom neural architectures, image annotation GUIs, or custom watershed/NMS solvers.
4. **Next 2-Minute Action:** Create a folder containing 20 unedited smartphone photos of your typical agar plates (covering best-case, glare, and dense conditions) to serve as your permanent regression test set.