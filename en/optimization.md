---
layout: default
title: Memory and recovery
lang: en
permalink: /en/optimization/
---

# Memory Budgeting and Crash Recovery

When a large-volume job stops early, inspect `stderr.log` and `status.json` first to pinpoint **which step stopped and why**: host RAM exhaustion, GPU VRAM limits, full temporary scratch disks, and Slurm walltime expirations each have distinct remedies. Keep your original configuration and logs intact so you can benchmark any parameter change on the exact same pilot ROI.

## 1. Resume Interrupted Training (`--resume`) vs. Weights Initialization (`--init-checkpoint`)

LSD/ACRLSD, Mito, and Synful training commands distinguish strictly between continuing an interrupted run and starting a new experiment:
- **Exact continuation (`--resume`)**: Native periodic training saves capture optimizer momentum, RNG states, the next sample index, input/config signatures, and (for Synful) the mixed-precision `GradScaler`. Pass `--resume` against the unchanged raw volume, labels, masks, and split bounds to continue seamlessly from the saved step.
- **Weights-only initialization (`--init-checkpoint`)**: When starting from distributed inference weights—or after modifying datasets, masks, or sampling rules—choose a **fresh output directory** and pass `--init-checkpoint` to load network parameters with fresh optimizer state:

```bash
connectio-lsd-train lsd --config train.json --iterations 100 --init-checkpoint legacy.pt
connectio-synful train --config synful.json --steps 100 --init-checkpoint legacy.pt
```

Setting `"deterministic": true` requests deterministic PyTorch kernels for debugging, though hardware, driver, or library changes can still introduce minor floating-point variations.

## 2. Keep Multi-Gigavoxel Resampling Within Host RAM

Bound host memory during large-volume resampling by constraining the working buffer budget, output chunk geometry, and in-flight worker queue:

```python
from connectio.processing import resample_zarr

job = resample_zarr(
    "volume.zarr", "volumes/raw", scale_factors=(0.5, 0.5, 1.0),
    output_dataset_name="volumes/raw_half", output_block_shape=(64, 64, 32),
    num_workers=2, max_pending=2, memory_mb=256,
)
```

- **Buffer sizing & headroom**: `memory_mb` bounds estimated resampling working buffers (default `256 MiB`), working together with `output_block_shape`, `num_workers`, and `max_pending` to cap blocks in flight; leave extra Slurm RAM headroom for codec decompression caches and the Python runtime.
- **Integer label fidelity & journaled publication**: Always set `interpolation="nearest"` when resampling segmentation labels (preserving exact integer IDs including sparse `uint64`). Replacement datasets are staged completely before atomic publication; if an interruption occurs mid-publication, `.resample-journal.json` guides safe recovery on the next invocation.

## 3. Provide Scratch Disk Space for Large-Volume Evaluation

Evaluating VOI and Rand across billions of voxels can exhaust RAM if label-pair contingency tables stay purely in memory. `connectio-lsd-evaluate` streams blocks within `--memory-mb` and spills label-pair counts into an on-disk SQLite database:

```bash
connectio-lsd-evaluate GT.zarr labels RESULT.zarr segmentation \
  --gt-axes xyz --seg-axes xyz --memory-mb 128 \
  --temporary-dir /scratch/tmp --output evaluation.json
```

Whenever `/tmp` on a compute node is small or backed by RAM (`tmpfs`), point `--temporary-dir` to a spacious scratch filesystem. The resulting `evaluation.json` records the effective block shape and memory budget alongside VOI and Rand metrics (computed over non-zero ground-truth voxels on co-aligned non-negative integer grids).

## 4. Tune Blockwise GPU Inference Queues and Mixed Precision

Set these pipeline keys at the top level of LSD/ACRLSD inference JSON files, or inside Synful's `inference` block:

```json
{
  "batch_size": 1,
  "read_workers": 2,
  "prefetch_blocks": 2,
  "write_queue": 2,
  "amp": false,
  "amp_dtype": "float16"
}
```

- **Host RAM pressure**: Lower `prefetch_blocks` and `write_queue` first—each slot holds a full 3D block or batch in host memory.
- **GPU VRAM pressure**: Keep `"batch_size": 1` and choose a smaller valid network input tile.
- **Single-node multi-GPU inference**: Supply distinct visible devices in `devices` (e.g., `["cuda:0", "cuda:1"]`); a single coordinator process owns output writing so chunks never race.
- **Profiling & CUDA AMP**: Enable timing reports (`--profile timing.json` in LSD or `inference.profile_file` in Synful; note that asynchronous read/compute/write durations overlap) and benchmark `"amp": true` (`"float16"` or `"bfloat16"`) into a separate output directory on the same ROI to verify that downstream merges and synapse extractions match full precision.

## 5. Safe Resume Conditions for Partial Predictions

To prevent silently mixing chunks from incompatible runs, LSD, Mito, and Synful bind every output directory to an **input revision signature, checkpoint hash, configuration digest, volume geometry, and completed-chunk manifest** (for example, Synful records probability and vector chunks in `prediction.sqlite`, tracking file metadata for directory Zarrs and size plus timestamps for HDF5 files).

- **To resume an unfinished run**: Re-issue the command against the untouched original input path with identical configuration; completed chunks are skipped automatically.
- **If inputs were copied/edited or a chunk is corrupted**: Keep the old directory for inspection and launch the modified run into a brand-new output directory (see [Migration notes]({{ "/en/audit/" | relative_url }}) before resuming experiments created prior to `26.11.02`).

## Measure a bounded run

From the code repository, run the scripts inside a compute allocation with `PYTHONPATH=.`. The [crop benchmark](https://github.com/Happ1Hua/ConnectIO/blob/main/tools/benchmark_crop.py) checks every output voxel. The [Synful benchmark](https://github.com/Happ1Hua/ConnectIO/blob/main/tools/benchmark_synful.py) compares continuous predictions with a controlled stop and a fresh process. Review the fixed ROI and axis conventions before using your own data. Use fresh output directories.

```bash
PYTHONPATH=. python tools/benchmark_crop.py INPUT_XYZ.zarr NEW_CROP_DIR
PYTHONPATH=. python tools/benchmark_synful.py INPUT_ZYX.zarr PAIRED.pt NEW_RUN_DIR --device cuda
```

The reports distinguish wall time from pipeline time. Throughput counts unique output voxels. Peak RSS covers the process, and PyTorch reports peak allocated and reserved GPU memory. A successful restart preserves committed chunks and matches both prediction arrays on the same device.
