---
layout: default
title: The digspider experiment
lang: en
permalink: /en/case-study/
---

# The digspider Case Study: Isolating a Scale Jump and an Affinity Mask Bug

Looking only at final 3D renderings or decreasing training loss curves can hide upstream failures in an EM reconstruction pipeline. During the `digspider` experiment, two separate defects surfaced at different stages—**a section scale jump near slice 461** that broke pure-translation alignment, and **a boundary-supervision bug** that taught an affinity network to bridge across plasma membranes. Both were isolated quickly because intermediate outputs were preserved and inspected at every stage handoff.

## 1. Slice 461: Diagnosing a Mid-Stack Magnification Jump

The raw acquisition comprised `1,006` `uint8` TIFF slices of `3072 × 2048` pixels (`6,329,204,736` voxels in `XYZ` Zarr, matching the source slices voxel for voxel; although TIFF headers recorded `7.8125 nm` in `XY`, operator-confirmed `8 × 8 × 8 nm` isotropic spacing was used directly without resampling the raw volume).

During preprocessing, the stack underwent sliding-window brightness normalization and CLAHE (`clip_limit=1.5`, `grid_size=16`), with pre-existing charging bright spots and vertical stripes logged during initial QC. When pairwise phase correlation (`phase`) was run across the stack and reviewed in orthogonal `XZ`/`YZ` reslices, **a sharp discontinuity appeared near slice 461**: a slight magnification change between adjacent sections meant pure translation could no longer register the pair.

**Resolution**: Applying geometrically constrained `ORB + RANSAC` affine estimation across scale discontinuities—while accumulating pairwise transforms back to slice `0` so every raw image was interpolated **only once**—aligned all `1,006` sections cleanly without progressive blurring.

## 2. Why Training Loss Decreased While Affinities Bridged Across Membranes

Starting from the Spider baseline checkpoints, LSD was fine-tuned for `20,000` steps and ACRLSD for `5,000` steps on local `digspider` annotations. Although training loss decreased steadily, overlaying the predicted 3-channel affinities onto raw EM showed **bright `XY` affinities bridging right across cell membranes**, causing downstream watershed fragments to fuse neighboring neurons.

**Root cause in target construction**:
An earlier target builder used `label != 0` as the condition for *valid supervision*, inadvertently excluding zero-valued boundary voxels from the loss! Because cross-membrane edges stepping from a labeled neuron into a zero background boundary were masked out rather than penalized as negative examples (`0`), the network could minimize loss simply by predicting high connectivity everywhere.

**Fix and Gunpowder parity verification**:
1. Supervision validity was decoupled from positive/negative edge polarity: **endpoint `labels_mask` values** determine whether an edge enters the loss, while **equal, non-zero neuron IDs** define a positive target (`1`);
2. Neighbor context halos and cross-channel class-balancing weights were restored;
3. After verifying exact voxel-level parity for targets, masks, and loss weights against a reference Gunpowder pipeline on the annotated region, both LSD and ACRLSD were retrained cleanly from the Spider baseline.

## 3. Step-by-Step Verification After Retraining

Rather than jumping straight to final segmentations, reviewers checked each downstream artifact in order:
1. Overlaid the retrained affinity crop onto raw EM in Neuroglancer to confirm crisp dark membrane valleys and exact spatial registration;
2. Reviewed `over-segmentation` watershed fragments (flipping watershed polarity had helped localize the fault during debugging, whereas production runs used standard watershed on the retrained affinities);
3. Compared region-adjacency merge scores, multi-threshold LUTs, and materialized labels to confirm cross-membrane bleeding was eliminated.

*(The raw `digspider` images, manual annotations, and internal cluster logs are not distributed with the public manual; apply the [2D TIFF QC workflow]({{ "/en/modules/" | relative_url }}) and [channel-by-channel affinity review]({{ "/en/lsd-guide/" | relative_url }}) with your own specimen calibration and checkpoints.)*
