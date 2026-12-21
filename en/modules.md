---
layout: default
title: Prepare a TIFF stack
lang: en
permalink: /en/modules/
---

# Prepare a 2D TIFF Stack Before 3D Conversion

Serial section EM stacks frequently exhibit slice-to-slice brightness drift, low local membrane contrast, and lateral drift across sections. Before packing 2D TIFFs into a 3D Zarr volume, process them in four deliberate stages—**quality check → sliding-window brightness normalization → optional CLAHE contrast tuning → pairwise registration**—keeping your raw acquired slices untouched in `source_tiffs/` and writing each stage to a fresh directory.

All commands below default to Slurm submission (trackable in the [Job monitor]({{ "/en/gui/" | relative_url }})); wait for each job to finish and review its diagnostic plots before launching the next step. On a workstation, run `export CONNECTIO_EXECUTION_BACKEND=local` first.

## 1. Run Slice Quality Control (QC) to Spot Intensity Jumps

Start with a non-destructive scan of image dimensions, bit depth, and per-slice intensity percentiles along Z:

```bash
connectio-tiff-check --input source_tiffs --output qc
```

Open `qc/z_intensity_trends.png` first. Whenever the mean or quantile curves jump abruptly at a specific Z index, look up the filename in `qc/per_slice_qc.csv` and inspect the raw image for missing sections, folds, or charging artifacts (localized stripes confined to part of a field will remain visible even after global brightness matching, so noting them early helps interpret downstream segmentation errors). Keep `qc/summary.json` as your baseline reference.

## 2. Normalize Slice Brightness, Then Pilot Local Contrast (CLAHE)

When `z_intensity_trends.png` shows gradual or abrupt exposure drift across sections, match slice intensity distributions using a sliding Z window:

```bash
connectio-tiff-normalize --input source_tiffs --output normalized \
  --method robust-z-no-clip --z-window 21
```

Here `--z-window 21` estimates robust intensity statistics across a 21-slice neighborhood and writes the adjusted images to `normalized/tiffs/`. Compare bright and dark structures against the raw slices to confirm highlight detail is preserved. **If cell membranes are already crisp after normalization, skip CLAHE and proceed directly to alignment in Step 3.**

If membranes still appear washed out, test Contrast Limited Adaptive Histogram Equalization (CLAHE) on a few representative crops *before* processing thousands of full-resolution slices (`clip_limit:grid_size` pairs):

```bash
connectio-tiff-clahe pilot --input normalized/tiffs --output clahe_pilot \
  --candidates 1.5:16,2.0:16,2.0:30
```

Review `clahe_pilot/clahe_parameter_detail_crops.png` to balance membrane sharpness against background grain amplification, then apply your chosen parameter pair across the full stack (replace `1.5` and `16` below with the pair you selected):

```bash
connectio-tiff-clahe apply --input normalized/tiffs --output clahe \
  --clip-limit 1.5 --grid-size 16
```

## 3. Register Slices Pairwise Before Converting to Zarr

Pass the accepted slice directory (`normalized/tiffs` if you skipped CLAHE, or `clahe/tiffs` if you applied it) to `connectio-align`:

```bash
connectio-align --input clahe/tiffs --output aligned --method phase
```

- **Choosing a registration method**: `phase` (phase correlation) estimates pure rigid translation—it is fast and cannot introduce artificial shear; for sections with rotation or mild affine distortion, try `ecc` or feature-based `orb` (with automatic fallback to `phase` enabled by default).
- **Verification & handoff**: Review `aligned/alignment_report.json` for cumulative drift, check border padding margins, and verify smooth membrane continuity in orthogonal `XZ` and `YZ` reslices. Once verified, pass `aligned/` directly to [TIFF-to-Zarr conversion]({{ "/en/formats/" | relative_url }}).

## 4. Editable Tutorial Scripts in the Repository

The [`tutorials/` directory](https://github.com/Happ1Hua/ConnectIO/tree/main/tutorials) provides standalone Python templates you can copy and adapt to your paths, voxel calibration, and cluster resources:

| Workflow Task | Tutorial Script(s) |
|---|---|
| TIFF / PNG / TXM / Hyperstack ingestion | `tiff_to_zarr.py`, `png_stack_to_zarr.py`, `txm_to_zarr.py` |
| HDF5 and WEBKNOSSOS WKW interchange | `hdf5_to_zarr.py`, `zarr_to_hdf5.py`, `wkw_to_zarr.py`, `zarr_to_wkw.py` |
| Neuroglancer Precomputed import & export | `precomputed_to_zarr.py`, `neuroglancer_generate_precompute_format.py` |
| 3D cropping, blockwise rotation, resampling | `crop_zarr.py`, `rotate_zarr.py`, `resample_zarr.py` |
| 2D TIFF QC, normalization, CLAHE & alignment | `tiff_preprocessing.py`, `align_tiffs.py` |
| LSD affinity inference & interactive viewing | `lsd_inference.py`, `neuroglancer_view_zarr.py` |
| WEBKNOSSOS NML skeleton merging | `merge_nmls.py` |

When opening Zarr, HDF5, Precomputed, or synapse overlays with the `neuroglancer_view_*` scripts on a remote host, follow the printed SSH port-forwarding instructions on your local machine; for multi-channel affinity volumes (`3 × X × Y × Z`), inspect each directional channel individually.

## Design choice · When to apply CLAHE
{: #design-choice}

Deciding whether to apply CLAHE comes down to the trade-off between **recovering faint membrane boundaries** and **amplifying noise inside uniform cytoplasm**. In the `clahe_pilot` comparison crops, inspect a dim, obliquely cut membrane alongside a smooth patch of cytoplasm or resin in the same field of view. Apply CLAHE to the full stack only if a candidate setting makes the faint membrane traceable end to end without turning cytoplasmic texture into false membrane edges; when `connectio-tiff-normalize` already yields clear membranes, passing the normalized stack straight to alignment produces cleaner downstream affinities.

## Reference notes

- [ConnectIO alignment reference](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-alignment/)
- [ConnectIO preprocessing reference](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-preprocessing/)
