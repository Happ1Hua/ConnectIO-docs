---
layout: default
title: Mitochondrial segmentation
lang: en
permalink: /en/mito/
---

# Segment Mitochondria with Mito

`connectio-mito` assigns a globally unique integer ID to each mitochondrion using the bundled joint fine-tuned checkpoint. The workflow runs in four stages—**resample to the model's canonical grid → predict foreground and contour probabilities → extract seeded watershed instances → restore labels back to the native acquisition grid**. While intermediate probabilities and watershed volumes live on the `30 × 8 × 8 nm` (`ZYX`) model grid, always open **`native.zarr/volumes/mitochondria`** when overlaying mitochondrial instances back onto your original EM slices.

## 1. Generate and Inspect the Inference Configuration

In an environment with `.[mito-pytorch]` installed, generate an absolute-path configuration from the bundled `mito-joint` weights and run `inspect` to validate checkpoint integrity and source geometry:

```bash
connectio-models configure --bundle mito-joint \
  --checkpoint-dir connectio/mito_segmentation/models --raw /path/to/raw.zarr \
  --output mito-results --config-dir runs/mito
connectio-mito inspect --config runs/mito/mito.json
```

**Source array requirements**:
- Supply a 3D `uint8` grayscale volume with `8 nm` lateral (`XY`) spacing, stored in either `XYZ` or `ZYX` order;
- Record `resolution` and `offset` in nanometers matching the stored axis order (if an older array lacks an `axes` attribute, add `"axes": "xyz"` or `"axes": "zyx"` explicitly in `mito.json`);
- `inspect` prints both the native input axes and the internal model grid: for example, an `XYZ` volume sampled at `[8, 8, 12] nm` is viewed internally as `[12, 8, 8] nm` in `ZYX`, then resampled along `Z` during `prepare` to match the `30 × 8 × 8 nm` canonical model spacing.

## 2. Predict Instances and Restore Them to the Native Grid

Under the default Slurm backend, each command below submits a separate job—wait for each step to complete before launching the next (pass `--backend local` on a workstation, or use `connectio-mito run` to execute all four steps inside a single resource allocation):

```bash
connectio-mito prepare --config runs/mito/mito.json
connectio-mito predict --config runs/mito/mito.json --device cuda
connectio-mito segment --config runs/mito/mito.json --memory-gib 192
connectio-mito restore --config runs/mito/mito.json
```

**Host RAM planning for `segment`**: While `predict` streams tiles on GPU, `segment` runs a global CPU seeded watershed so instance IDs remain contiguous across block borders, requiring a lower bound of roughly **64 bytes of host RAM per model-grid voxel**. Request an appropriate Slurm memory allocation upfront and pass `--memory-gib` to set the internal pre-allocation guard (failing fast with a clear message rather than triggering an OS OOM kill).

Inspect the four stage outputs as follows:

| Output Dataset | Coordinate Grid & What to Verify |
| --- | --- |
| `prepared.zarr/volumes/raw` | Resampled `30×8×8 nm` `ZYX` grayscale volume on the model grid. |
| `prediction.zarr/volumes/probabilities` | Model-grid `[2, Z, Y, X]` `uint8` probabilities (`0` = foreground, `1` = boundary contour; `255` corresponds to probability `1.0`). |
| `instances.zarr/volumes/mitochondria` | Global `uint32` seeded-watershed instance IDs on the model grid. |
| `native.zarr/volumes/mitochondria` | **Final deliverable**: nearest-neighbor instance labels restored to the exact source axes, shape, `resolution`, and `offset`. |

*Pilot trials & crash recovery*: Run `predict --max-blocks N` to benchmark throughput on a few blocks, then rerun without `--max-blocks` on the unchanged config to resume the remaining blocks; if `prepare` or `segment` was interrupted mid-write, inspect any `.partial.zarr` staging directory before retrying.

## 3. Default Inference and Watershed Parameters

| Configuration Key | Default Value & Role |
| --- | --- |
| `inference.input_shape` | `[17, 257, 257]` (`ZYX` voxels); same-padded network architecture. |
| `inference.stride` | `[8, 128, 128]`; sliding-window step (must not exceed `input_shape` so tiles overlap everywhere). |
| `inference.block_shape` | `[64, 512, 512]`; accumulation chunk size controlling peak host stitching RAM. |
| `inference.padding` | `[4, 64, 64]`; reflection padding applied at outer volume boundaries. |
| `inference.batch_size` / `tta` | `batch_size=1`; `tta=4` averages `XY` flip augmentations (set `1` to disable TTA). |
| Scaling & tile blending | Intensities normalized via `(uint8 / 255 - 0.5) / 0.5`; tiles blended with Gaussian weights (`sigma=0.2, floor=1e-4`) into quantized `uint8`. |
| Seeded watershed thresholds | `thres1=0.85`, `thres2=0.6`, `thres3=0.8`, minimum size `thres_small=1024`, minimum seed size `seed_thres=32`. |

## 4. Fine-Tune and Evaluate on Annotated Subvolumes

To fine-tune on new mitochondrial instance annotations, copy `connectio/mito_segmentation/configs/training/joint.json` and list the paired raw and integer label paths for each annotated crop separately (keeping crops separate avoids ID collisions when two volumes reuse integer `1` for different mitochondria). Specify `train_z` and `val_z` slice ranges in **resampled model-grid Z indices**; ensure each ground-truth volume covers the same physical extent as its raw partner, setting `labels_axes` if their stored axis orders differ:

```bash
connectio-mito prepare-training --config my-training.json
connectio-mito train --config my-training.json --device cuda \
  --init-checkpoint connectio/mito_segmentation/models/joint/spider_fibsem_mito_v1.pt
connectio-mito train --config my-training.json --device cuda \
  --resume /path/to/new-mito-training/train/mito_1000.pt
```

Pass `--init-checkpoint` when starting a new experiment from pre-trained weights; pass `--resume` only on native training saves that include optimizer and RNG states. Evaluate Average Precision (AP) on a held-out crop preserving its true physical `offset`:

```bash
connectio-mito evaluate --config runs/mito/mito.json \
  --gt-file /path/to/holdout.zarr --gt-dataset volumes/mito_segmentation \
  --prediction-file /path/to/holdout-output/native.zarr --memory-gib 16
```

## 5. Provenance of the Bundled Checkpoint

ConnectIO ships with `spider_fibsem_mito_v1.pt` (SHA-256 `b153d123e82fbe26346724c1a8cf82046445163c19ea0f5ae39676e042d8ef79`), selected at step 2,000 of a 5,000-step joint fine-tune across `digspider` and `E1Sp5D3` crops (using model-grid `Z [0, 70)` for training and `Z [86, 107)` as a spatially separated holdout) by maximizing equal-weight mean `AP75`:

| Validation Holdout | AP | AP50 | AP75 |
| --- | ---: | ---: | ---: |
| `digspider` | 0.349222 | 0.445545 | 0.445545 |
| `E1Sp5D3` | 0.534018 | 0.745403 | 0.571465 |
| **Equal-weight mean** | **0.441620** | **0.595474** | **0.508505** |

Full manifest and parity verification records (comparing reference logits, TTA blending, and watershed outputs on CPU) reside in `connectio/mito_segmentation/models/joint/`. To reproduce the checkpoint conversion from the original training archive (`.pth.tar`), supply the archive separately with its expected source SHA-256:

```bash
connectio-mito convert \
  --source-checkpoint /path/to/selected_checkpoint.pth.tar \
  --output-checkpoint /path/to/new/spider_fibsem_mito_v1.pt --bundle mito-joint \
  --expected-sha256 34420077f8b2ce133ef3b477c7f77bf32c2b5071e4c74e321aa99912baf1b7d3
```

## Design choice · Choose the grid for review
{: #design-choice}

Use each coordinate grid for what it reveals best: **inspect the `30×8×8 nm` model grid when diagnosing segmentation errors**—comparing the foreground and contour channels in `prediction.zarr` against `instances.zarr` tells you immediately whether a missed or fused mitochondrion stemmed from weak network probabilities, an incomplete boundary contour, or watershed size filtering. **Open `native.zarr/volumes/mitochondria` on the acquisition grid whenever comparing instances against fine EM cristae or overlaying neuron and synapse layers.** Nearest-neighbor restoration preserves integer IDs and aligns exactly with finer native Z spacing, though effective Z boundary resolution remains governed by the `30 nm` model grid.

## Reference notes

- [Mitochondrial instance segmentation reference](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-mito-segmentation/)
- [Joint digspider + E1Sp5D3 Mito checkpoint assets](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-mito-segmentation-models-joint/)
