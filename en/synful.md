---
layout: default
title: Synapse detection
lang: en
permalink: /en/synful/
---

# Detect synaptic partners

Starting from raw EM and paired indicator/vector weights, Synful predicts a postsynaptic site and a displacement to its presynaptic partner. The result you review is a pair of points. A neuron segmentation is optional and can filter the candidates after detection.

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

## Predict a region you can review

Generate `runs/synful/synful.json` with the paired checkpoint and `inspect --inference-only` as described in [weights and inference configs]({{ "/en/models/" | relative_url }}). Plain Zarr and HDF5 raw are 3D **ZYX**. Spacing and physical origin follow the same order in nm. Check these before using raw from an XYZ converter. Relative Synful paths resolve from the working directory. For WEBKNOSSOS input, see [layer coordinates]({{ "/en/zarr/" | relative_url }}).

Replace the example ROI with one inside your volume. Both offset and extent are in **nanometres**, aligned to the voxel grid. The example uses CUDA. The CLI defaults to Slurm outside an allocation. To run on your workstation add `--backend local`.

```bash
connectio-synful predict --config runs/synful/synful.json --device cuda \
  --roi-offset-nm 0 0 0 --roi-shape-nm 512 1024 1024 \
  --output-dir synful-results/roi-check
```

Wait for completion. Open `prediction.zarr` under `synful-results/roi-check`. The array `volumes/pred_syn_indicator` contains postsynaptic probabilities and `volumes/pred_partner_vectors` contains vectors in nm. Both are float32. For a one-block I/O trial, add `--max-blocks 1`. Rerun with the same ROI and output path to finish. A change to the checkpoint, tile or raw requires a fresh output.

## Extract pairs and check their coordinates

Set `export.dataset` to the target WEBKNOSSOS dataset name. Extract from the same output directory used for the ROI:

```bash
connectio-synful extract --config runs/synful/synful.json \
  --output-dir synful-results/roi-check
```

Keep `prediction.sqlite` alongside a Connectio `prediction.zarr`. Extraction checks the manifest and completed chunks before reading the prediction or reusing cached candidates. Presynaptic endpoints now round to the source voxel grid. To recompute older candidates, set `extraction.output_dir` to a fresh directory in the JSON config and keep the command's `--output-dir` pointed at the original prediction directory.

Open `synapses.npz` for the candidate IDs, scores and endpoint positions. Its default directory is `synapses/` for `cc` and `nms`, or `synapses_global_cc/` for `cc-global`, inside the prediction output. The exported `03.synapses.csv` labels its coordinates explicitly (`pre_z_nm` through `post_x_nm`). In `06.synapses.nml` each tree is one pair with two nodes and one edge. Check one point against a landmark in WEBKNOSSOS. NML uses integer **XYZ voxels at magnification 1**. Verify `export.axis_order`, voxel size and `export.origin_nm_xyz` if the overlay appears rotated or shifted. For standalone conversion:

```bash
python -m connectio.synapse_detection.synful_pytorch.io.nml \
  --csv synful-results/roi-check/03.synapses.csv \
  --output synful-results/roi-check/review.nml \
  --dataset YOUR_WEBKNOSSOS_DATASET \
  --voxel-size-xyz 8 8 8 --axis-order xyz
```

| `extraction` setting | Effect |
|---|---|
| `method: "cc"` | Connected components above `threshold`; `score_type` can be `sum`, `mean`, `max`, or `count`. |
| `method: "nms"` | Local maxima above `threshold`; score is a peak probability. |
| `method: "cc-global"` | Finds connected components across the full prediction ROI. Components can cross prediction chunk boundaries. |
| `score_threshold` | Discards detections whose method-specific score is not greater than this value. |
| `context_nm` | Halo around extraction blocks. It must cover the NMS radius; a CC touching the halo edge raises an error instead of being silently truncated. |
| `block_shape` | Extraction core in ZYX voxels. |
| `min_distance_nm` | Minimum accepted pre/post distance. |

For `cc-global`, `global_cc_memory_gib` sets the overall budget (default 96 GiB). A Slurm memory allocation can lower that budget. `global_cc_component_memory_gib` caps a component worker (default 16 GiB), and `global_cc_workers` caps concurrent workers (default 2). The extractor reduces concurrency or worker memory to fit the budget.

Choose score thresholds separately for CC and NMS. `postprocessing.segmentation_file`, `segmentation_dataset` and `distance_threshold_nm` enable neuron-label and duplicate filtering. Review `04.filtered_synapses.csv` alongside the original candidates and `export_report.json`. For a full volume, omit both ROI flags and use a new output directory. `connectio-synful run` performs prediction, extraction and export in sequence.

## Train on an annotated crop

Copy `connectio/synapse_detection/configs/synful.example.json` to `my-synful.json`. Supply an HDF5 crop with raw, neuron labels and CREMI `annotations/ids`, `annotations/locations` and `annotations/presynaptic_site/partners`. Set `splits.train` and `splits.validation` in absolute ZYX nm. Inspect the split counts before starting.

For partially annotated data, set `data.mask_dataset` to the supervision mask, for example `volumes/masks/training`. The mask defaults to `data.gt_file`. Set `data.mask_file` if it is stored separately. The mask must share the raw ZYX voxel grid and contain the output crops. Training and sampled validation loss require at least 50% positive mask voxels in the output crop before augmentation. A crop without synapses can still provide background supervision. A crop with zero valid voxels after augmentation is resampled. [CREMI training code](https://doi.org/10.5281/zenodo.4635362)

```bash
connectio-synful inspect --config my-synful.json
```

```bash
connectio-synful train --config my-synful.json --device cuda --steps 100
```

The training directory holds `metrics.jsonl`, `latest.pt` and periodic checkpoints. `--steps` counts additional steps. To start from weights saved before the supervision sampling change, use `--init-checkpoint` in a fresh directory. Exact resume requires the same mask and sampling rules.

```bash
connectio-synful train --config my-synful.json --device cuda \
  --resume synful-results/training/latest.pt --steps 100
```

```bash
connectio-synful validate --config my-synful.json \
  --checkpoint synful-results/training/latest.pt --device cuda
```

The standalone `validate` command reports precision, recall, F1 and endpoint errors across the configured holdout ROI. Use a fully annotated holdout for these metrics because the command evaluates the entire ROI, including any regions outside the training mask. Matching requires both endpoints within the tolerance. In the recorded `tests/synful_real` check, the validation ROI contained five annotated pairs. After two training steps there was one true positive, no false positives and four false negatives. This small run checks the data path and export. The checkpoint may overlap the annotated region. [Test procedure and results](https://github.com/Happ1Hua/ConnectIO/tree/main/tests/synful_real)

## Troubleshoot training, extraction and export

| Message or symptom | Likely cause and action |
|---|---|
| Missing `resolution` or “Expected ZYX volume” | Fix the input dataset key or metadata; the loader requires a 3D volume and valid ZYX voxel size. |
| “Input shape must align with pooling grid” | Use a model-compatible input tile; check `inspect` after editing the shape. |
| “No annotated posts in split” | Move or enlarge the GT ROI to include annotated posts while keeping it inside the label volume. |
| “Cannot sample a supervised patch” | Check that the split contains output crops with at least 50% mask coverage. If positive sampling is enabled, check that supervised postsynaptic annotations lie inside those crops. |
| “Output belongs to a different input/checkpoint/config” | Choose a new prediction or extraction output directory for the changed run. |
| “Prediction is incomplete” | Resume `predict` with the same inputs until all blocks finish, then run `extract`. |
| “Completed prediction manifest is missing” | Restore `prediction.sqlite` from the same prediction run, or predict into a new directory. |
| “Completed prediction chunk is missing/changed” | Recreate the prediction in a new directory before extracting candidates. |
| “CC exceeds extraction halo” | Increase `extraction.context_nm`; use a fresh extraction directory. |
| “Global CC … exceeds the Slurm allocation” | Request more memory for the job or predict and extract a smaller ROI. |
| NML “Off-grid/negative/nonfinite coordinate” | Check raw voxel size, physical origin, axis mapping, and candidate coordinates. |
| NML appears rotated or displaced | Check `export.axis_order`, `export.origin_nm_xyz`, raw `resolution`/`offset`, and the WEBKNOSSOS dataset metadata together. |

## Design choice · When to apply a neuron-label filter
{: #design-choice}

First export unfiltered pairs on a small region. Locate both endpoints on raw and check that their displacement follows the intended axes. Then compare the filtered and unfiltered lists. If a plausible pair disappears, inspect the neuron labels under both endpoints. A merge in the neuron segmentation can make two partners look like a single neuron.

## Reference notes

- [ConnectIO synapse detection / 突触检测](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-synapse-detection/)
- [Synful PyTorch in ConnectIO](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-synapse-detection-synful-pytorch/)
