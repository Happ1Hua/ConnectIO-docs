---
layout: default
title: Vesicle segmentation
lang: en
permalink: /en/vesicle/
---

# Segment Large and Small Vesicles

`connectio-vesicle` performs 3D instance segmentation of **large** and **small** synaptic vesicles on `8 nm` isotropic single-channel `uint8` EM volumes. The two pipelines can run independently or sequentially so large-vesicle predictions automatically veto overlapping small-vesicle candidates. External model weights are verified against the packaged SHA-256 manifest (`connectio/vesicle_segmentation/models/default/sha256.json`) before inference starts.

## 1. Install Dependencies and Verify External Weights

Install the vesicle runtime extra in a Python environment with PyTorch and `zarr<3`:

```bash
python -m pip install -e '.[vesicle-pytorch]'
connectio-vesicle verify --weights-dir /path/to/checkpoints/vesicle --backend local
```

`verify` checks the SHA-256 digests of all six external files (`large.pt`, `hard.pt`, `hard_core.pt`, `direct2.pt`, `step40.pt`, and `ranker.joblib`). Load `ranker.joblib` only from trusted, verified files because scikit-learn joblib archives use Python serialization. You can also set `CONNECTIO_VESICLE_WEIGHTS_DIR=/path/to/checkpoints/vesicle` once per session.

**Source array requirements**:
- Supply a 3D `uint8` grayscale volume sampled at `8 × 8 × 8 nm` isotropic spacing, stored in `XYZ` or `ZYX` order;
- Minimum `ZYX` spatial extent is `9 × 65 × 65` voxels for large vesicles and `64 × 64 × 64` voxels for small or paired (`both`) runs;
- All internal spatial windows, strides, halos, and HDF5 outputs use `ZYX` order; Zarr outputs produced by `run-config` or MCP are restored automatically to the input volume's `axes`, `resolution`, and `offset`.

## 2. Generate Configuration, Inspect, and Run on Zarr Volumes

Use `connectio-models configure --bundle vesicle` to create an absolute-path `vesicle.json`, run read-only preflight with `inspect`, and execute large, small, or paired (`both`) segmentation with `run-config`:

```bash
connectio-models configure --bundle vesicle \
  --checkpoint-dir /path/to/checkpoints/vesicle --raw /path/to/raw.zarr \
  --output vesicle-results --config-dir runs/vesicle
connectio-vesicle inspect --config runs/vesicle/vesicle.json --backend local
connectio-vesicle run-config --config runs/vesicle/vesicle.json --mode both --profile g01 --device cuda
```

Under the default Slurm backend, `run-config`, `run`, and `tile` request a GPU allocation unless `--device cpu` is passed (set `CONNECTIO_VESICLE_ENV` to target a dedicated vesicle Conda environment if different from `CONNECTIO_SEGMENTATION_ENV`).

Use a new `output_dir` for each run. Preflight checks the settings, input geometry, required weights and destination before copying Zarr data. With `mode=small`, set the top-level `large_h5` in `vesicle.json` to a registered `large/final.h5` to exclude overlapping small vesicles. Relative paths in the configuration resolve from its directory. Alternatively, pass `--large previous/large/final.h5` to `run-config --mode small`. Paired runs use their own large labels.

Use the same overrides for preflight and execution.

```bash
connectio-vesicle inspect --config runs/vesicle/vesicle.json --mode small --large-h5 previous/large/final.h5 --backend local
connectio-vesicle run-config --config runs/vesicle/vesicle.json --mode small --large previous/large/final.h5 --zarr-format 3
```

Both commands accept `--large` and `--large-h5`. An explicit `--mode large` or `--mode both` ignores a saved `large_h5`. Set `large.halo` to at least `[8, 64, 64]` in ZYX order. Labels are exported one chunk at a time, including for XYZ inputs. When `--zarr-format` is omitted, `CONNECTIO_ZARR_FORMAT` selects the default.

The large labels must be a ZYX integer `label` stack from the same raw volume. New Zarr runs record the original store and dataset. For older results that only identify a temporary HDF5 input, use that run's original `input_raw.h5` with dataset `raw` and the original axis order. The external large-label plan is independent of the small-label plan. Intermediate files within each run must match their own plan.

### Available Small-Vesicle Profiles

| Profile | Weights Used | When to Choose |
| --- | --- | --- |
| `g01` (default) | `step40.pt` + `ranker.joblib` + `direct2.pt` | Lowest false positives while improving recall over `direct2`; uses soft foreground/center evidence from `direct2` without intersecting binary masks. |
| `direct2` | `direct2.pt` | Reproduces the legacy whole-volume single-network baseline without random-forest reranking. |
| `s01` | `step40.pt` + `ranker.joblib` | Prioritizes recall (`rf_s01=0.30`), with higher false positives than `g01`. |

### Precision, batching and storage

Use `--large-precision tf32` or `--small-batch 4` on `run-config` for a one-run override. The effective settings are saved in `settings.json` in the output directory. The input configuration stays unchanged. From the ConnectIO source tree, run `python tools/verify_vesicle_parity.py reference_dir candidate_dir` to check global HDF5 arrays and CSV files byte for byte, plus instance counts. The comparison ignores storage layout and plan IDs.

For a reproducible comparison, keep the same device, software versions, cuDNN policy, weights and batch sizes. The model, window stride, four large-vesicle views and instance filters are unchanged. In a generated `vesicle.json`, edit the following fields under `settings`. A standalone HDF5 settings file uses `large` and `small` at the top level.

| Setting | Default | Effect |
| --- | --- | --- |
| `large.precision` | `"inherit"` | Keep the current PyTorch cuDNN policy. `"fp32"` disables TF32 for cuDNN convolutions. `"tf32"` allows TF32 on compatible GPUs. Older settings without this key inherit the existing policy. |
| `large.batch` | `24` | Number of windows per batch. All four views remain enabled by default. |
| `small.batch` | `1` | G01 uses Step40 and Direct2. Try `4` if GPU memory permits. CUDA uses FP16 autocast. Blending and saved small predictions use FP32. |

To test throughput, copy the configuration, choose a fresh `output_dir` and change one setting at a time. Changing precision or batch size can change voxel values, labels and instance counts. Compare `final.h5` labels and CSV decisions against a reference ROI before adopting the changes. Explicit cuDNN overrides apply process-wide while predicting. Use separate processes for concurrent policies.

`run` and `run-config` reuse the networks across tiles. They write each core directly to a temporary HDF5 file and publish `merged.h5` after all cores succeed. No intermediate tile files are retained. For per-tile recovery use the staged commands below. Small float32 predictions use uncompressed chunks (G01 uses 32 bytes per voxel before edge padding and metadata). Large uint8 predictions and labels retain lossless compression.

On a 96 × 192 × 192 (ZYX) E1Sp5D3 crop, the default workflow matched the previous revision (74a20f3) byte for byte on a single A800 with cuDNN TF32 disabled in both runs. G01 batch 4 matched all small-vesicle arrays on this crop. Enabling TF32 changed 212 large-vesicle foreground voxels despite the same instance count. Keep the original precision and batch sizes for exact comparisons.

### Software and checkpoint permissions

The module adapts [VesiclePy](https://github.com/PytorchConnectomics/VesiclePy) and [PyTorch Connectomics](https://github.com/PytorchConnectomics/pytorch_connectomics/tree/8f242a5a363c797e7dc63c07215518c1f01182fc). Keep the [MIT notices](https://github.com/Happ1Hua/ConnectIO/blob/main/connectio/vesicle_segmentation/vesicle_pytorch/LICENSE) with redistributed code. See the [VesiclePy paper](https://doi.org/10.1371/journal.pcbi.1013499) for the upstream method. Obtain the six model files under their own terms. Checksums verify identity only.

## 3. Stage-by-Stage HDF5 & Slurm Array Execution for Large Volumes

For large volumes, run tiled GPU inference per tile and merge cores into a global volume before instance segmentation so vesicles crossing tile borders are never split or double-counted:

```bash
# Large vesicles
connectio-vesicle plan large input.h5 runs/L --key raw --axis zyx --weights-dir /path/to/checkpoints/vesicle
connectio-vesicle count runs/L
connectio-vesicle tile runs/L 0 --device cuda   # Repeat for indices 0 .. count-1
connectio-vesicle finish runs/L --device cpu    # Runs merge -> primary -> secondary

# Small vesicles with cross-class deduplication against large results
connectio-vesicle plan small input.h5 runs/S --key raw --axis zyx \
  --large runs/L/final.h5 --weights-dir /path/to/checkpoints/vesicle
connectio-vesicle tile runs/S 0 --device cuda   # Repeat for indices 0 .. count-1
connectio-vesicle finish runs/S --device cpu    # Runs merge -> decode -> classify -> overlap -> trim -> screen
```

Individual post-processing stages (`merge`, `primary`, `secondary`, `decode`, `classify`, `overlap`, `trim`, `screen`) can also be invoked independently for resumable cluster workflows.

## 4. Outputs and Verification

| Deliverable | Description |
| --- | --- |
| `prediction.zarr/volumes/vesicles_large` | Calibrated `uint32` large-vesicle labels restored to source `axes`, `resolution`, and `offset` (`run-config` / MCP). |
| `prediction.zarr/volumes/vesicles_small` | Calibrated `uint32` small-vesicle labels restored to source `axes`, `resolution`, and `offset` (`run-config` / MCP). |
| `large/final.h5` & `large/secondary.csv` | Global `ZYX` `uint32` large-vesicle labels (read root attribute `count`, not `max(label)`), plus per-instance secondary watershed split/keep/delete decisions. |
| `small/final.h5`, `small/quality.csv`, `small/instances.csv` | Global `ZYX` `uint32` small-vesicle labels (read root attribute `count`), linked across candidate quality, overlap veto (`> 0.30`), two-shell gray trimming, and final screening via `seed_id`. |

## 5. Run via the Constrained MCP Server (`connectio-mcp`)

When `connectio-mcp` is launched with `--checkpoints /path/to/checkpoints/upload` (containing `vesicle/`), the `vesicle` operation is available through `process`:

```json
{
  "operation": "vesicle",
  "parameters": {
    "source": "raw_8nm.zarr",
    "output": "vesicle-preview",
    "mode": "both",
    "profile": "g01"
  },
  "execute": false
}
```

Preflight (`execute=false`) checks `8 × 8 × 8 nm` calibration, `uint8` dtype, the `2,097,152`-voxel preview cap, minimum window dimensions, and SHA-256 digests of the required weight files before writing any output.

## 6. Quantitative evaluation

Use independent, fully annotated ground truth for **one class per report**. Evaluate both classes from a paired run with two calls. Evaluation reads existing labels on CPU and needs no weights. Each output directory must be new.

```bash
connectio-vesicle evaluate --kind large --gt gt-large.h5 \
  --prediction results/large/final.h5 --output eval-large --backend local
connectio-vesicle evaluate --kind small --gt gt-small.h5 \
  --prediction results/small/final.h5 --output eval-small --backend local
```

Use 3D integer labels on the same fully annotated 8 nm grid. Each positive ID represents one object. Zero is background. ID values need not match between inputs.

- HDF5 defaults to `label`, ZYX, 8 nm and zero offset. The label dataset's `axis_order` describes its axes.
- For Zarr, pass `--gt gt.zarr --prediction results/prediction.zarr`. The default key is `volumes/vesicles_large` or `volumes/vesicles_small` according to `--kind`. Zarr requires `resolution=[8,8,8]` in nm and declared axes or an explicit axis order. Missing offsets default to zero.
- Override keys with `--gt-dataset` and `--seg-dataset` or specify `--gt-axes` and `--seg-axes` (`xyz` or `zyx`). Shapes and offsets must agree after conversion to ZYX.

Each `metrics.json` reports foreground **Dice and IoU**, including false positives on background, and instance **precision, recall, F1, TP, FP and FN**. Matching maximizes the number of one-to-one pairs with IoU ≥ 0.5. Use `--iou-threshold` to change the cutoff within (0, 1]. Undefined ratios are JSON `null`.

For MCP, call `process` on CPU with workspace-relative paths. Each input can contain up to 2,097,152 voxels. Use `source` for ground truth and `mode` for the class. Set `execute=true` after preflight to write the report.

```json
{
  "operation": "vesicle",
  "parameters": {
    "action": "evaluate",
    "mode": "small",
    "source": "gt-small.h5",
    "prediction": "results/small/final.h5",
    "output": "eval-small-mcp",
    "iou_threshold": 0.5
  },
  "execute": false
}
```

## Design choice · Merge predictions before global instance labeling
{: #design-choice}

Each tiled inference pass writes only the non-overlapping core after weighted sliding-window blending inside a padded halo, and the staged `merge` command stitches those probability/logit cores into one global volume before any watershed or center voting runs. **Never concatenate per-tile instance IDs**: vesicles straddling tile boundaries would be assigned separate IDs or dropped by minimum-volume filters. Similarly, when running both classes on the same volume, pass the finished large-vesicle labels into the small-vesicle pass so whole-instance overlap veto (`> 30%` intersection) precedes background-adaptive shell trimming and final screening.

## Reference notes

- [Vesicle instance segmentation reference](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-vesicle-segmentation/)
- [Weights and inference configs]({{ "/en/models/" | relative_url }})
