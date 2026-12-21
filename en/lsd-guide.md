---
layout: default
title: From affinities to labels
lang: en
permalink: /en/lsd-guide/
---

# From Membrane Affinities to Neuron Instance Labels

This guide walks through the core stages of the [neuron segmentation pipeline]({{ "/en/pipeline/" | relative_url }}): predicting LSD descriptors and 3-channel affinities, extracting blockwise watershed fragments, scoring a region-adjacency graph (RAG) via MongoDB, comparing Waterz merge thresholds, and evaluating labels against ground truth.

Begin with a calibrated raw Zarr volume (`resolution` and `offset` in `nm`) and a compatible LSD/ACRLSD checkpoint pair (such as the `spider` preset trained for `8×8×8 nm` isotropic FIB-SEM; see [Weights and inference configs]({{ "/en/models/" | relative_url }}) to generate `lsd.json`, `acrlsd.json`, and `affinity.json` automatically), or resume directly from an existing calibrated affinity array.

## 1. Predict and Inspect All Three Affinity Channels

Validate your `affinity` stage plan with `--dry-run`, then submit the GPU prediction job:

```bash
connectio-segmentation-stage affinity runs/spider/affinity.json --dry-run
connectio-segmentation-stage affinity runs/spider/affinity.json
```

Inside a single GPU allocation, the stage writes a 10-channel local shape descriptor array followed by a 3-channel affinity array (both stored as channel-first `uint8`).

**Why inspect affinities channel by channel before running watershed?** Downstream supervoxels rely entirely on dark affinity valleys along cell membranes to separate neighboring neurons. Overlay each of the three directional channels onto the raw EM in `XY`, `XZ`, and `YZ`, paying close attention to membranes crossing inference block borders:
- Interior cytoplasm should appear bright (`~255`) while plasma membranes drop sharply dark (`~0`), ruling out inverted polarity;
- No single spatial axis should remain uniformly bright across membranes (a classic sign of mismatched `XYZ` vs. `ZYX` input axes);
- Block boundaries must stitch smoothly without missing black tiles.

Tip: For a quick pipeline test over a handful of blocks, run `connectio-lsd-predict --max-blocks N` into a dedicated scratch output path rather than your production output directory.

## 2. Extract Supervoxels, Score the Merge Graph, and Select a Threshold

Once affinities look clean, the four CPU postprocessing stages share a common coordinate grid and graph database identity. Verify cross-stage consistency using the checklist below:

| Stage Config File | Stage Responsibility | Cross-Stage Consistency Check |
|---|---|---|
| `02_affinity.json` | Sequential LSD + ACRLSD inference in one GPU job | Both underlying inference configs point to the same raw volume grid and paired checkpoints. |
| `03_over_segmentation.json` | Blockwise watershed supervoxels (`fragments`) | `affs_file` and `affs_dataset` reference the verified 3-channel affinity array. |
| `04_agglomeration.json` | Region-adjacency graph edge scoring | Reuses the exact fragment dataset, `db_name`, and `_connectio.mongodb_dir` from step 03. |
| `05_lut.json` | Threshold lookup-table (LUT) generation | `edges_collection` matches the agglomeration merge function (e.g., `hist_quant_75` writes `edges_hist_quant_75`). |
| `06_segmentation.json` | Materialized 3D labels at a chosen threshold | Points to the accepted LUT and writes to a distinct `out_dataset` so multiple thresholds can coexist. |

**MongoDB backends and block unit conventions**:
- **Stage-local vs. external MongoDB**: Within a workstation run or a single Slurm allocation, ConnectIO automatically launches an isolated loopback `mongod` and defaults workers to local multiprocessing. Multi-node distributed Slurm workers require a reachable, authenticated external MongoDB specified via `_connectio.mongodb_uri`, `CONNECTIO_MONGODB_URI`, or `db_host` (never commit plaintext credentials into shared config files; see [Local and Slurm execution]({{ "/en/slurm/" | relative_url }})).
- **Physical nanometers vs. voxel counts**: Funke postprocessing settings (`block_size` and `context`) are specified in **physical nanometers**, whereas PyTorch inference settings (`input_shape` and `output_block_shape`) are specified in **voxels**.

Submit one stage at a time and review its output before moving to the next:

```bash
connectio-segmentation-stage over-segmentation configs/03_over_segmentation.json
connectio-segmentation-stage agglomeration configs/04_agglomeration.json
connectio-segmentation-stage lut configs/05_lut.json
connectio-segmentation-stage segmentation configs/06_segmentation.json
```

When tuning merge strength, first verify that base supervoxels do not bleed across membranes at block seams, then materialize and compare several LUT thresholds on the **exact same pilot crop**. Tally both error modes—single neurites broken into pieces (false splits) versus distinct neurites fused together (false merges)—and record your chosen `threshold` alongside its `edges_collection` name.

*Empty-ROI safeguard*: If a queried ROI contains zero graph nodes, `lut` writes an explicit empty mapping for the requested thresholds; `segmentation` then verifies that the underlying fragment array in that ROI is genuinely all background (`0`) before writing an all-zero segmentation, raising an error if non-zero fragments exist so mismatched ROIs or `db_name` typos are caught immediately.

## 3. Resume Interrupted Runs and Evaluate Against Ground Truth

- **Safe crash recovery**: After an interruption, inspect `<run_dir>/<stage>/status.json` and the worker logs first. Resuming affinity inference automatically verifies checkpoint hashes, volume geometry, input revision metadata, and completed block records—skipping finished blocks when everything matches. If you changed weights, tile sizes, or inputs, write to a fresh output path instead. Pointing a new `run_dir` isolates fresh logs, while resuming graph or LUT work still requires the original MongoDB directory.
- **Quantitative VOI & Rand evaluation**: Compare predicted integer segmentations against proofread ground truth over their shared physical overlap using `connectio-lsd-evaluate` (pass `--gt-axes` and `--seg-axes` explicitly if older arrays lack `axes` attributes):

```bash
connectio-lsd-evaluate GT.zarr volumes/labels/neuron_ids \
  RESULT.zarr volumes/segmentation --gt-axes xyz --seg-axes xyz \
  --output evaluation.json
```

The evaluator intersects both physical bounding boxes via `resolution` and `offset` and computes Variation of Information (VOI split/merge) and Rand scores over non-zero ground-truth voxels. Both volumes must share identical axes, units, and voxel spacing, with physical offsets aligned to the same voxel grid within `1e-6` voxels (a half-voxel mismatch indicates a cell-centered resampling discrepancy that must be fixed first). For multi-gigavoxel evaluations, see [Memory and recovery]({{ "/en/optimization/" | relative_url }}) to configure out-of-core SQLite counting.
