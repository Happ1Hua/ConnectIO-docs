---
layout: default
title: Neuron segmentation stages
lang: en
permalink: /en/pipeline/
---

# Neuron Segmentation Pipeline Stages

ConnectIO structures large-scale neuron instance segmentation into **independently submittable, checkpointed stages** (`connectio-segmentation-stage`). Instead of rerunning an entire monolithic script from scratch, you enter the pipeline at whichever intermediate product you already have, verify each stage's output before launching the next, and reuse expensive GPU affinity predictions and region-adjacency graphs when comparing multiple merge thresholds.

## 1. Choose Your Entry Stage Based on Existing Data

- **Starting from a Neuroglancer Precomputed source**: Run the `precomputed` stage to ingest a calibrated raw Zarr volume, then spot-check sample blocks and `resolution`/`offset` against the source.
- **Starting from unregistered 2D slices**: Run `alignment` (or walk through [2D TIFF QC, normalization, and alignment]({{ "/en/modules/" | relative_url }})), verify smooth orthogonal reslices, and [convert the aligned stack to Zarr]({{ "/en/formats/" | relative_url }}).
- **Starting from an aligned, calibrated raw Zarr**: Enter at `affinity` to predict 10-channel local shape descriptors (LSD) followed by 3-channel membrane affinities (ACRLSD).
- **Starting from verified 3-channel affinities**: Enter directly at `over-segmentation` to extract blockwise watershed supervoxels (`fragments`) and build the merge graph.
- **Starting from existing supervoxels and a scored graph**: Keep **both the fragment Zarr array and the MongoDB graph database** together whenever moving or archiving an experiment so you can rerun `lut` and `segmentation` at new thresholds immediately.
- **Starting from materialized instance labels**: Overlay them directly onto the raw volume for proofreading; return to `lut` (to adjust merge thresholds) or `affinity` (to swap model weights) only if you observe systematic splits or merges.

## 2. Stage Prerequisites and Verification Checkpoints

By default, the CLI submits each stage as a Slurm job: `affinity` runs both neural networks back to back inside a single GPU allocation, while fragment extraction, graph scoring, lookup-table (`lut`) generation, and label export run on CPU workers (all trackable in the [Job monitor]({{ "/en/gui/" | relative_url }})). **Always inspect a stage's output before submitting the next stage.**

| Pipeline Stage | Required Inputs Before Submission | Output Checkpoints Before Proceeding |
|---|---|---|
| `precomputed` | Precomputed source root, target `resolution`, and output Zarr path | Array shape, dtype, voxel identity on sampled blocks, and recorded `resolution`/`offset`. |
| `alignment` | Ordered 2D slice directory and chosen registration method | Reasonable cumulative drift, bounded invalid borders, and smooth membrane continuity in `XZ`/`YZ`. |
| `affinity` | Calibrated raw Zarr, LSD & ACRLSD configs, and matching checkpoints | 10-channel LSD array and 3-channel affinity array; overlay on raw to confirm polarity, channel order, and seamless block borders. |
| `over-segmentation` | Verified affinities, `db_name`, and persistent MongoDB directory | Watershed fragment IDs whose boundaries follow cell membranes and align spatially with raw. |
| `agglomeration` | Same affinities, fragments, and MongoDB graph containing fragment nodes | Populated edge-score collection (e.g., `edges_hist_quant_75`) with plausible merge scores across sample crops. |
| `lut` | Scored graph from `agglomeration` (`edges_collection` matching the merge function) | Threshold lookup tables (LUTs); generate several candidate thresholds on a pilot crop before choosing one. |
| `segmentation` | Fragment Zarr array and the selected threshold LUT | Materialized 3D instance labels; check for cross-membrane false merges, broken thin neurites, missing foreground, and block seams. |

## 3. Dry-Run and Submit Individual Stages

Copy the stage templates you need from `connectio/segmentation/configs/stages/*.example.json` into your experiment directory (for example `configs/03_over_segmentation.json`) and update the paths—relative paths inside a stage JSON resolve **relative to that JSON file's directory**. Always run `--dry-run` first to inspect resolved paths and execution plans before submitting:

```bash
connectio-segmentation-stage over-segmentation configs/03_over_segmentation.json --dry-run
connectio-segmentation-stage over-segmentation configs/03_over_segmentation.json
```

The first command prints the validated stage plan without scheduling work; the second submits the job. Once finished, check `<run_dir>/<stage>/status.json` and `stderr.log`, overlay the generated fragments onto `volumes/raw`, and only then submit `agglomeration`. Record the config JSON, dataset paths, checkpoint hashes, Slurm job ID, and inspected bounding box alongside your notes so threshold comparisons stay traceable.

Continue to [From affinities to labels]({{ "/en/lsd-guide/" | relative_url }}) for MongoDB worker configuration, Waterz threshold tuning, and quantitative evaluation, or see [LSD training and label export]({{ "/en/segmentation/" | relative_url }}) for training custom weights and exporting multi-threshold WEBKNOSSOS agglomerates.

## Design choice · Keep fragments when comparing thresholds
{: #design-choice}

Changing a Waterz merge threshold does not rerun neural-network inference or re-segment supervoxels—it cuts edges on the already scored region-adjacency graph and remaps fragment IDs through a lightweight lookup table. As long as you preserve **both the supervoxel fragment array and its matching MongoDB graph database**, you can generate LUTs for several thresholds in seconds and compare false splits against false merges on the exact same crop. Conversely, whenever you switch to a new affinity checkpoint, old fragment boundaries and edge scores no longer correspond to the new predictions, so regenerate all downstream artifacts starting from `over-segmentation`.
