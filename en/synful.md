---
layout: default
title: Synapse detection
lang: en
permalink: /en/synful/
---

# Detect Synaptic Partners

Given grayscale EM data and a paired indicator/vector checkpoint, Synful jointly predicts a **postsynaptic site probability map** and a **3D nanometer displacement vector field** pointing from each postsynaptic site toward its presynaptic partner. What you review and export is therefore a set of directed `(presynaptic → postsynaptic)` coordinate pairs; when a neuron instance segmentation is also available, postprocessing can optionally remove autaptic self-hits and merge duplicate detections between the same neuron pair.

## Switch detectors in an MCP preview

The operation ID stays `synful` for compatibility. Omit `detector` for Synful E1Sp5D3. Call `operations(operation="synful")` to see approved IDs, voxel sizes and label requirements. An installation with no registry offers only Synful. The `demo` presets and the blockwise `connectio-synful` CLI continue to use Synful.

For example, [MICrONS](https://doi.org/10.1038/s41586-025-08790-w) used separate networks for cleft detection and partner assignment in mouse visual cortex. A compatible adapter must complete both steps and return directed endpoints. A cleft mask alone cannot identify the partners. The example ID below represents a hypothetical local adapter. ConnectIO does not distribute MICrONS weights or certify its accuracy on mouse data. Validate on annotated regions from the target acquisition.

### Server setup

A server operator reviews the model and its license, packages it as a self-contained TorchScript module, and stores `mouse-pairs.pt` alongside `registry.json` in a trusted directory separate from the workspace. Treat TorchScript archives as executable code. A digest pins the reviewed bytes. It cannot establish their safety. Keep the directory read-only to clients and available on compute nodes.

```json
{
  "mouse-pairs": {
    "sha256": "REPLACE_WITH_SHA256",
    "resolution_zyx_nm": [40, 4, 4],
    "requires_labels": true
  }
}
```

Replace the digest with the lowercase 64-character value from `sha256sum mouse-pairs.pt` and use the actual model spacing. IDs start with a lowercase letter and contain up to 63 lowercase letters, digits, underscores or hyphens. The ID `synful` is reserved. Restart the server to refresh the registry.

```bash
connectio-mcp --workspace /data/preview --synapse-registry /trusted/detectors/registry.json --checkpoints /trusted/checkpoints
```

### Preview and outputs

Use a Python environment with the Synful dependencies. Submit the following arguments to `process` after confirming that the example ID is registered. Change `execute` to `true` after checking the plan. Each run needs a new top-level output. The client cannot supply a model path, import string or command.

```json
{
  "operation": "synful",
  "parameters": {
    "source": "raw.zarr",
    "output": "mouse-review",
    "detector": "mouse-pairs",
    "segmentation": "labels.zarr"
  },
  "execute": false
}
```

- The raw input is a 3D `uint8` Zarr array at `volumes/raw`, limited to 2,097,152 voxels. Declare XYZ or ZYX axes, nm units and positive voxel sizes. The offset defaults to zero. A detector with `requires_labels=true` also takes a Zarr path in `segmentation` containing `volumes/segmentation` on the same grid. Otherwise omit this parameter.
- The module receives `forward(raw)` or `forward(raw, labels)` as unbatched ZYX tensors. Raw values remain uint8. Label IDs must fit nonnegative int64. The adapter handles normalization, candidate extraction and pairing.
- Return one floating tensor of shape `[N,7]` with rows `[pre_z, pre_y, pre_x, post_z, post_y, post_x, probability]`. Use distinct, in-bounds integer voxel indices relative to the ROI and probabilities in [0,1]. Zero to 100,000 pairs are allowed. Multiple rows may share a presynaptic site.
- Preflight verifies geometry, SHA-256 and the forward signature. Execution rechecks the archive and validates predictions before publication. The CSV and NPZ use world coordinates in nm. The NML uses XYZ voxel indices relative to the ROI origin for viewing the crop. Check `export_report.json` for the digest, calibration and coordinate origin. The preview writes `03.synapses.csv`, `06.synapses.nml` and `synapses/synapses.npz`. Use the NPZ `positions` array with `partner_metrics` and ground truth in the same ZYX nm frame. Synful-specific dense fields, extraction thresholds and restart ledgers apply only to the original pipeline.

## 1. Run Prediction on a Reviewable Pilot ROI First

Start by generating `runs/synful/synful.json` from a paired checkpoint and running `connectio-synful inspect --config runs/synful/synful.json --inference-only` as shown in [Weights and inference configs]({{ "/en/models/" | relative_url }}).

**Input axis order and calibration rules**:
- Native `connectio-synful` CLI commands expect 3D **`ZYX`** Zarr or HDF5 volumes with `resolution` and `offset` recorded in `ZYX` nanometers (relative paths inside `synful.json` resolve from your current working directory).
- Check axis order carefully before passing an output created by an `XYZ` stack converter (see [Zarr formats and coordinates]({{ "/en/zarr/" | relative_url }}) for WEBKNOSSOS `ZYX` views; note that the MCP `synful` preview tool automatically stages a calibrated `ZYX` copy when given an `XYZ` ROI).

Choose a nanometer-aligned ROI inside your volume for an initial GPU check (submits to Slurm by default outside an allocation; add `--backend local` on a workstation):

```bash
connectio-synful predict --config runs/synful/synful.json --device cuda \
  --roi-offset-nm 0 0 0 --roi-shape-nm 512 1024 1024 \
  --output-dir synful-results/roi-check
```

Once finished, `synful-results/roi-check` contains `prediction.zarr` (`volumes/pred_syn_indicator` for postsynaptic scores and `volumes/pred_partner_vectors` for nanometer partner displacements, both `float32`) alongside its completion ledger `prediction.sqlite`. Pass `--max-blocks 1` if you want a quick single-block I/O test first, then rerun the exact same command to finish the ROI; any change to the checkpoint, tile shape, or raw volume requires a fresh `--output-dir`.

## 2. Extract Synapse Pairs and Verify Coordinates in Neuroglancer or WEBKNOSSOS

Because candidate extraction is decoupled from neural-network inference, keeping `prediction.zarr` and `prediction.sqlite` together lets you tune extraction methods and thresholds repeatedly on CPU without rerunning GPU prediction. Set `export.dataset` in `synful.json` to your target WEBKNOSSOS dataset name and run `extract` against the prediction directory:

```bash
connectio-synful extract --config runs/synful/synful.json \
  --output-dir synful-results/roi-check
```

Before reading predictions or reusing cached candidates, `extract` verifies the `prediction.sqlite` manifest and chunk completeness, rounding inferred presynaptic endpoints onto the source voxel grid (to test alternative extraction settings without overwriting previous tables, point `extraction.output_dir` in the JSON config to a new subfolder while keeping `--output-dir` pointed at the prediction folder).

**Inspecting exported tables and skeletons**:
- **Candidate archive & nanometer CSV (`03.synapses.csv`)**: Raw candidate IDs, scores, and endpoint coordinates are stored in `synapses.npz` (under `synapses/` for `cc`/`nms` or `synapses_global_cc/` for `cc-global`). The exported **`03.synapses.csv`** labels every physical nanometer axis explicitly (`pre_z_nm` through `post_x_nm`) and can be overlaid directly onto your Zarr volume in Neuroglancer via `connectio-view --viewer-type synapses` (or Python `view_synapses`).
- **WEBKNOSSOS directed skeletons (`06.synapses.nml`)**: Each tree represents one synapse pair with two nodes and one connecting edge in **integer `XYZ` voxel coordinates at magnification `1`**. Verify an unmistakable synapse against a landmark in WEBKNOSSOS; if markers appear rotated or shifted, check `export.axis_order`, voxel size, and `export.origin_nm_xyz` together. You can also convert any CSV table to NML standalone:

```bash
python -m connectio.synapse_detection.synful_pytorch.io.nml \
  --csv synful-results/roi-check/03.synapses.csv \
  --output synful-results/roi-check/review.nml \
  --dataset YOUR_WEBKNOSSOS_DATASET \
  --voxel-size-xyz 8 8 8 --axis-order xyz
```

### Extraction Methods and Neuron-Label Filtering

| `extraction` Key | Behavior & Tuning Guidance |
|---|---|
| `method: "cc"` | Extracts 3D connected components above `threshold` per block; `score_type` may be `sum`, `mean`, `max`, or `count`. |
| `method: "nms"` | Finds local probability maxima above `threshold`; candidate score equals peak probability. |
| `method: "cc-global"` | Extracts connected components globally across the entire prediction ROI so large postsynaptic densities are never split across chunk seams. |
| `score_threshold` | Drops detections with scores at or below this cutoff; choose cutoffs separately for `cc` (integrated scores) and `nms` (peak probabilities). |
| `context_nm` / `block_shape` | `block_shape` sets the extraction core in `ZYX` voxels; `context_nm` sets the surrounding halo (must cover the NMS radius; a `cc` component touching the halo edge raises an explicit error rather than silently truncating). |
| `min_distance_nm` | Minimum accepted Euclidean distance between pre- and post-synaptic sites. |

*Memory budgeting for `cc-global`*: `global_cc_memory_gib` caps overall host RAM (default `96 GiB`, automatically clamped to an active Slurm memory allocation), while `global_cc_component_memory_gib` (default `16 GiB`) and `global_cc_workers` (default `2`) bound per-worker memory and concurrency.

To filter autapses and collapse nearby duplicate detections using a neuron segmentation, populate `postprocessing.segmentation_file`, `segmentation_dataset`, and `distance_threshold_nm`, then compare `04.filtered_synapses.csv` against `03.synapses.csv` and `export_report.json`. Once satisfied on the pilot ROI, omit `--roi-offset-nm` and `--roi-shape-nm`, pick a fresh output directory, and run `connectio-synful run` to execute prediction, extraction, and export end to end.

## 3. Train and Validate on Annotated Subvolumes

Copy `connectio/synapse_detection/configs/synful.example.json` to `my-synful.json` and provide a CREMI-formatted HDF5 file containing raw EM, neuron labels, and paired synapse annotations (`annotations/ids`, `annotations/locations`, and `annotations/presynaptic_site/partners`; see the [CREMI Synful reference code](https://doi.org/10.5281/zenodo.4635362)). Define non-overlapping `splits.train` and `splits.validation` bounding boxes in absolute `ZYX` nanometers.

**Partial-annotation supervision masks**:
When only subregions of a volume are annotated, point `data.mask_dataset` at a binary supervision mask aligned to the raw `ZYX` grid (e.g., `volumes/masks/training`, optionally in a separate `data.mask_file`). Following CREMI training rules, sampled crops require at least 50% positive mask voxels inside the network output window prior to augmentation (synapse-free masked regions still provide crucial negative background supervision, while crops left with zero valid voxels after augmentation are resampled automatically).

Verify split annotation counts with `inspect`, then run training, exact resume, and holdout validation:

```bash
connectio-synful inspect --config my-synful.json
connectio-synful train --config my-synful.json --device cuda --steps 100
connectio-synful train --config my-synful.json --device cuda \
  --resume synful-results/training/latest.pt --steps 100
connectio-synful validate --config my-synful.json \
  --checkpoint synful-results/training/latest.pt --device cuda
```

- The training directory records `metrics.jsonl`, `latest.pt`, and periodic checkpoints; `--steps` specifies **additional steps** to run (use `--init-checkpoint` in a fresh directory when starting from older weights saved under different sampling rules, and `--resume` only when continuing under identical mask and sampling settings).
- Standalone `validate` runs full-ROI prediction and extraction to report precision, recall, F1, and endpoint localization errors (requiring both pre- and post-synaptic endpoints within tolerance for a true positive). Because `validate` evaluates the entire validation bounding box—including voxels outside a training mask—**always use a completely annotated holdout ROI for `validation`** (see [`tests/synful_real`](https://github.com/Happ1Hua/ConnectIO/tree/main/tests/synful_real) for a recorded five-synapse end-to-end integration check).

## 4. Troubleshooting Reference

| Error Message or Symptom | Root Cause & Resolution |
|---|---|
| Missing `resolution` or `Expected ZYX volume` | Input dataset lacks nanometer spacing or is not a 3D `ZYX` array; fix the dataset key or array attributes. |
| `Input shape must align with pooling grid` | Network input tile is not divisible by the U-Net pooling factors; adjust tile dimensions and re-check with `inspect`. |
| `No annotated posts in split` | Configured `splits` nanometer box contains zero postsynaptic annotations or falls outside the volume; adjust the split coordinates. |
| `Cannot sample a supervised patch` | Split contains no output windows with >= 50% positive supervision mask coverage (or no supervised postsynaptic sites when positive sampling is enabled). |
| `Output belongs to a different input/checkpoint/config` | Existing directory holds a manifest from another input, weight file, or config; choose a fresh prediction or extraction directory. |
| `Prediction is incomplete` | `extract` ran before all prediction chunks finished; resume `predict` with identical inputs first. |
| `Completed prediction manifest is missing` / `chunk is missing/changed` | `prediction.sqlite` was removed or prediction chunks were altered on disk; rerun `predict` into a fresh directory. |
| `CC exceeds extraction halo` | A connected component touched the outer `context_nm` halo border; increase `extraction.context_nm` (or switch to `cc-global`) in a new extraction folder. |
| `Global CC … exceeds the Slurm allocation` | `cc-global` memory requirements exceed the active Slurm memory limit; request more RAM or extract over smaller ROIs. |
| NML `Off-grid/negative/nonfinite coordinate` or shifted/rotated overlay | Check raw `resolution`/`offset`, `export.axis_order`, `export.origin_nm_xyz`, and WEBKNOSSOS `datasource-properties.json` together. |

## Design choice · When to apply a neuron-label filter
{: #design-choice}

Always validate synapse coordinates **in two separate steps**: first export **unfiltered** pairs (`03.synapses.csv`) on a small crop and inspect both endpoints on the raw EM to verify that postsynaptic sites sit on postsynaptic densities and partner vectors point cleanly across the synaptic cleft into presynaptic boutons—ruling out axis permutations or inverted vector signs. Only then enable `postprocessing` neuron-label filtering and compare `04.filtered_synapses.csv` against the unfiltered table: whenever a clear, anatomically valid synapse disappears after filtering, inspect the neuron IDs under both endpoints—a single cross-cleft **false merge** in the neuron segmentation gives both partners the same neuron ID, causing the filter to discard the pair as a self-synapse.

## Reference notes

- [ConnectIO synapse detection reference](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-synapse-detection/)
- [Synful PyTorch implementation reference](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-synapse-detection-synful-pytorch/)
