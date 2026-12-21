---
layout: default
title: Vesicle segmentation
lang: en
permalink: /en/vesicle/
---

# Segment Large and Small Vesicles

`connectio-vesicle` performs 3D instance segmentation of **large** and **small** synaptic vesicles on `8 nm` isotropic single-channel `uint8` EM volumes. The two pipelines can run independently or sequentially so large-vesicle predictions automatically veto overlapping small-vesicle candidates. External model weights are verified against the packaged SHA-256 manifest (`connectio/vesicle_segmentation/models/default/sha256.json`) before any computation starts.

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

### Available Small-Vesicle Profiles

| Profile | Weights Used | When to Choose |
| --- | --- | --- |
| `g01` (default) | `step40.pt` + `ranker.joblib` + `direct2.pt` | Lowest false positives while improving recall over `direct2`; uses soft foreground/center evidence from `direct2` without intersecting binary masks. |
| `direct2` | `direct2.pt` | Reproduces the legacy whole-volume single-network baseline without random-forest reranking. |
| `s01` | `step40.pt` + `ranker.joblib` | Prioritizes recall (`rf_s01=0.30`), with higher false positives than `g01`. |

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

## Design choice · Merge predictions before global instance labeling
{: #design-choice}

Each tiled inference pass writes only the non-overlapping core after weighted sliding-window blending inside a padded halo, and `merge` stitches those probability/logit cores into one global volume before any watershed or center voting runs. **Never concatenate per-tile instance IDs**: vesicles straddling tile boundaries would be assigned separate IDs or dropped by minimum-volume filters. Similarly, when running both classes on the same volume, pass the finished large-vesicle labels into the small-vesicle pass so whole-instance overlap veto (`> 30%` intersection) precedes background-adaptive shell trimming and final screening.

## Reference notes

- [Vesicle instance segmentation reference](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-vesicle-segmentation/)
- [Weights and inference configs]({{ "/en/models/" | relative_url }})
