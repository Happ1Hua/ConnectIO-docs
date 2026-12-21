---
layout: default
title: Conversion, crop and resampling
lang: en
permalink: /en/formats/
---

# Convert, Crop, and Resample 3D Volumes

In ConnectIO, `raw.zarr` is the **container directory** on disk and `volumes/raw` is an **array dataset** stored inside it. Before running any format conversion, record three spatial ground-truth values from your acquisition log: **voxel spacing `resolution` (nm)**, **physical origin `offset` (nm)**, and **spatial `axes` order**. Recording those attributes accurately at ingestion ensures that cropped subvolumes, neuron segmentations, mitochondrial instances, and detected synapses align automatically when overlaid back onto the full raw volume.

## 1. Format Conversion Entry Points

| Storage Format | Direction | Main Python Entry Points |
|---|---|---|
| TIFF | 2D slice stack / 3D TIFF / Hyperstack → Zarr; stack → 3D TIFF | `tiff_stack_to_zarr`, `tiff_3d_to_zarr`, `hyperstack_tiff_to_zarr`, `tiff_stack_to_3d_tiff` |
| PNG | 2D slice stack → Zarr | `png_stack_to_zarr` |
| ZEISS TXM | TXM tomogram → Zarr | `txm_to_zarr` |
| HDF5 | HDF5 ↔ Zarr | `hdf5_to_zarr`, `zarr_raw_to_hdf5_xyz` |
| WEBKNOSSOS | WKW/ZIP ↔ Zarr; Zarr2 → ready-to-open WEBKNOSSOS Zarr3; multiscale pyramid | `wkw_to_zarr`, `zarr_to_wkw`, `zarr2_to_zarr3`, `downsample_webknossos_layer` |
| Neuroglancer | Precomputed ↔ Zarr | `precomputed_to_zarr`, `zarr_to_precomputed` |

**Default overwrite protection**: Whole-output converters (`png_stack_to_zarr`, `tiff_stack_to_zarr`, `tiff_3d_to_zarr`, `tiff_stack_to_3d_tiff`, `hyperstack_tiff_to_zarr`, `txm_to_zarr`, `hdf5_to_zarr`, and `zarr_raw_to_hdf5_xyz`) raise `FileExistsError` if the target path already exists, preventing accidental re-runs from destroying data. Pass `overwrite=True` only when intentionally replacing an output in Python (replacements stage to a sibling temporary path on the same filesystem before atomic publication, so leave disk space for both copies during replacement).

## 2. Convert Aligned TIFF Slices to Zarr

Once your 2D slices are [checked and aligned]({{ "/en/modules/" | relative_url }}), pack the folder into a calibrated Zarr volume (submits a Slurm CPU job by default; pass `backend="local"` on a workstation):

```python
from connectio.conversion import tiff_stack_to_zarr

job = tiff_stack_to_zarr(
    "aligned", "raw.zarr", dataset_name="volumes/raw",
    resolution=(8, 8, 30), offset=(0, 0, 0), zarr_format=3,
)
```

Key checks before and after conversion:
- **Measured calibration & slice numbering**: Replace `(8, 8, 30)` with your true `XYZ` nanometer spacing. While direct Python converters support `.tif`/`.tiff` with natural numeric sorting, always zero-pad slice indices (e.g., `0001.tif`, `0002.tif`) and avoid mixing `.tif` and `.tiff` extensions in the same folder so CLI and MCP preflight checks verify ordering unambiguously.
- **2D `YX` planes become 3D `XYZ` arrays**: Individual 2D images are stored row-major as `(Y, X)`, whereas `tiff_stack_to_zarr` and `png_stack_to_zarr` store 3D volumes in `XYZ` order (`raw[x, y, z]`). Read back a test plane and verify an identifiable anatomical landmark after conversion; when importing HDF5, check attributes on the target dataset itself rather than only on the file root.

## 3. Crop a Subvolume (ROI) for Rapid Pilot Runs

Before committing GPU hours to a multi-gigavoxel volume, crop a representative subvolume to test model checkpoints and postprocessing thresholds:

```python
from connectio.processing import crop_zarr

crop_zarr(
    "raw.zarr", "roi.zarr", dataset_path="volumes/raw",
    crop_bbox_xyz=((0, 1000), (0, 1000), (0, 500)),
    backend="local",
)
```

- **Voxel intervals vs. physical origin**: `crop_bbox_xyz` takes zero-based half-open `[start, stop)` **voxel intervals** along `X`, `Y`, and `Z` (extracting `1000 × 1000 × 500` voxels above), and any optional `offset` argument passed to `crop_zarr` is also expressed in voxel indices.
- **Automatic physical offset propagation**: `crop_zarr` automatically updates the output array's `offset` attribute (in `nm`) by adding `start_voxel * resolution` to the source physical origin. Always verify both `shape` and `attrs["offset"]` on `roi.zarr/volumes/raw`—especially when cropping a sub-ROI out of an already cropped volume—so downstream predictions land at the exact specimen coordinates.

## 4. Blockwise Rotation, Resampling, Precomputed Import, and WEBKNOSSOS Delivery

- **Streaming 90° rotations (`rotate_zarr`)**: Rotates a 3D array by integer quarter-turns around `X`, `Y`, and `Z`, permuting `resolution` to match and recalculating the lower-corner `offset` so the volume's physical center remains fixed when origin metadata is present. `rotate_zarr` streams blockwise over Dask chunks with bounded worker threads rather than loading the entire array into RAM; specify a distinct `output_dataset_name` inside the container to preserve the unrotated source dataset.
- **Resampling (`resample_zarr` / `downsample_zarr` / `upsample_zarr`)**: Supply **either** `target_resolution` **or** `scale_factors` (never both). Use `"linear"` interpolation for grayscale EM intensity, and **always use `interpolation="nearest"` for integer segmentation labels** so adjacent instance IDs are never blended into spurious intermediate IDs.
- **Bounded-memory Precomputed import (`precomputed_to_zarr`)**: For wide Neuroglancer Precomputed volumes, `mode="large"` (the default) tiles the `XY` plane and caps each spatial read batch at ~128 MiB; `mode="small"` reads full `XY` slabs with parallel read-ahead for compact datasets, while `mode=None` lets you tune `max_batch_bytes`, `max_workers`, and `xy_tile` manually. Passing `overwrite=True` stages the replacement array before atomic publication so existing data survives if reading or validation fails.
- **Delivering multi-layer WEBKNOSSOS datasets (`zarr2_to_zarr3`)**: Export grayscale volumes with `category="color"` and instance segmentations with `category="segmentation"`. When adding multiple layers to the same WEBKNOSSOS dataset, **run each layer export sequentially** so the root `datasource-properties.json` registers every layer without concurrent write races, then call `downsample_webknossos_layer` to build coarser viewing magnifications. Continue to [Zarr formats and coordinates]({{ "/en/zarr/" | relative_url }}) for v2/v3 rules and cross-module axis conventions.

## Reference notes

- [ConnectIO tutorials reference](https://happ1hua.github.io/ConnectIO-docs/reference/tutorials/)
- [Neuroglancer Zarr visualization reference](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-visualization/)
