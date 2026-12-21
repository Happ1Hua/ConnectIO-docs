---
layout: default
title: LSD training and label export
lang: en
permalink: /en/segmentation/
---

# LSD Training and WEBKNOSSOS Label Delivery

If you are running neuron segmentation with existing pre-trained weights, follow [From affinities to labels]({{ "/en/lsd-guide/" | relative_url }}). This chapter covers two advanced workflows: preparing ground-truth annotations to train or fine-tune LSD and ACRLSD networks on a new imaging modality, and exporting completed segmentations to WEBKNOSSOS—either as a fixed-threshold label layer or as dynamically switchable multi-threshold agglomerates.

## 1. Prepare Ground-Truth Volumes and Train LSD / ACRLSD

For reference, the Spider baseline pair was trained on `8 × 8 × 8 nm` isotropic FIB-SEM data (converted checkpoints enable `activate_upsampling=true` to preserve the original transposed-convolution activation behavior):

| Training Stage | Reference Checkpoint | Training Iterations |
|---|---|---:|
| Stage 1: Local Shape Descriptors (LSD) | `lsd_spider_8x8x8nm_fibsem_v1_450000.pt` | 450,000 |
| Stage 2: Autocorrelation Affinities (ACRLSD) | `acrlsd_spider_8x8x8nm_fibsem_v1_230000.pt` | 230,000 |

**Dataset layout and target-construction rules**:
1. **Three co-registered arrays**: Each training sample container provides grayscale EM in `volumes/raw`, integer neuron instance IDs in `volumes/labels/neuron_ids`, and a binary supervision mask in `volumes/labels/labels_mask` (override dataset paths via `datasets` in the training JSON when training directly on WEBKNOSSOS layers such as `color/1` and `segmentation/1`). Confirm that all three arrays share identical voxel spacing, axis order, nanometer units, and physical extent before launching training.
2. **Consistent intensity scaling**: Both training and inference divide `uint8` inputs by `255` and `uint16` inputs by `65535` (floating-point raw arrays must already contain finite values in `[0, 1]`), then map normalized intensities linearly into `[-1, 1]`.
3. **Affinity targets vs. supervision masks**: When computing ground-truth affinity edges between neighboring voxels, an edge is positive (`1`) if and only if both endpoints share the **same non-zero neuron ID**. Crucially, whether that edge participates in the training loss is governed by the endpoints' `labels_mask`—allowing supervised foreground-to-background (`0`) boundary edges to supply essential negative membrane examples. If a newly trained network predicts uniformly bright affinities across cell membranes, inspect your target masks and negative boundary weights first; [the digspider case study]({{ "/en/case-study/" | relative_url }}) documents a real debugging walkthrough of this exact failure mode.

Launch training with `connectio-lsd-train` (or `connectio-train-lsd` / `connectio-train-acrlsd`); see [Memory and recovery]({{ "/en/optimization/" | relative_url }}) for when to initialize from pre-trained weights (`--init-checkpoint`) versus resuming an interrupted run (`--resume`).

## 2. Export Fixed Labels or Switchable WEBKNOSSOS Agglomerates

In the final `06_segmentation` stage configuration, choose between two delivery formats depending on how proofreaders will use the result:

- **Single-threshold materialized volume (`output_type="segmentation"`)**: Writes a static 3D integer label array at one selected `threshold`, ideal for morphometric analysis or downstream Synful synapse filtering.
- **Interactive multi-threshold WEBKNOSSOS agglomerates (`output_type="agglomerate"`)**: Lets proofreaders switch between conservative and aggressive merge thresholds live in WEBKNOSSOS without duplicating dense 3D arrays. Specify a `thresholds` list (or `thresholds_minmax` plus `thresholds_step`) along with `agglomerate_file`, `out_file`, and `out_dataset`, keeping the underlying LUTs and MongoDB graph intact. The exporter writes one dense Zarr3 base-fragment layer (`segmentation/1/`) with contiguous IDs plus lightweight mapping views under `agglomerates/`:

```text
webknossos_dataset/
├── datasource-properties.json
├── zarr.json
└── segmentation/
    ├── zarr.json
    ├── 1/                         # dense base fragments in global voxel coordinates (Zarr3)
    └── agglomerates/
        ├── agglomerate_view_000/  # switchable threshold Equivalence mappings
        ├── agglomerate_view_002/
        └── ...
```

**Publishing to a WEBKNOSSOS datastore**:
- For a brand-new dataset, copy the entire `webknossos_dataset_path` directory into your WEBKNOSSOS datastore;
- When adding segmentation to an existing WEBKNOSSOS dataset that already holds `color/`, copy the generated `segmentation/` folder into that dataset root and append its layer descriptor to `dataLayers` in `datasource-properties.json` (leaving the existing `color` entry and global `scale` untouched), then verify spatial alignment on a recognizable cell body or dendrite.

## 3. Build Multiscale Pyramids for Zoomed-Out Viewing

Without coarser magnification levels, zooming out in WEBKNOSSOS cannot render overview slices of the segmentation layer. Point a copy of `07_webknossos_downsample.example.json` at your published dataset and layer name, then run:

```bash
connectio-segmentation-stage webknossos-downsample \
  connectio/segmentation/configs/stages/07_webknossos_downsample.example.json
```

This stage invokes the official `webknossos` CLI downsampler to populate nearest-neighbor multiscale levels up to the coarsest magnification of your raw layer. If WEBKNOSSOS displays **“Not imported yet”** afterward, verify filesystem permissions from the WEBKNOSSOS service account (it must be able to traverse the dataset folder and read `datasource-properties.json`, `zarr.json`, and chunk files), trigger a datastore disk scan, and inspect the WEBKNOSSOS import log.

## Reference notes

- [ConnectIO segmentation reference](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-segmentation/)
- [Spider pre-trained model assets](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-segmentation-models-spider/)
