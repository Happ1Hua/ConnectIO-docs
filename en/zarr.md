---
layout: default
title: Zarr formats and coordinates
lang: en
permalink: /en/zarr/
---

# Zarr Formats and Physical Coordinate Conventions

ConnectIO reads and writes both **Zarr v2** (via native `zarr<3`) and **Zarr v3** (via `tensorstore>=0.1.69`) through its internal `connectio.zarr_io` facade without monkey-patching third-party `zarr` imports. Existing directory stores are auto-detected on read from `.zarray`/`.zgroup` or `zarr.json`; you only choose a format when creating a new store.

## 1. Default Zarr Format by Entry Point

| Entry Point | Default Format for New Outputs | How to Override |
| --- | --- | --- |
| Direct Python conversion or `crop_zarr` calls | **Zarr v2** (preserves backward compatibility) | Pass `zarr_format=3` or set `CONNECTIO_ZARR_FORMAT=3` |
| `tutorials/` CLI scripts, GUI tasks, and MCP converters | **Zarr v3** | Pass `--zarr-format 2` on the CLI or `zarr_format=2` in parameters |
| In-container rotation or resampling | Inherits the enclosing container's format | Write to a new top-level `.zarr` directory if changing formats |
| WEBKNOSSOS dataset export (`zarr2_to_zarr3`) | **Zarr v3** (with `datasource-properties.json`) | Use `zarr_to_wkw` when legacy WKW format is required |

```python
from connectio.conversion import tiff_stack_to_zarr

tiff_stack_to_zarr("aligned", "new.zarr", resolution=(8, 8, 30), zarr_format=3, backend="local")
```

Model and Funke stage JSON files also accept `"zarr_format": 3`. Note that **v2 and v3 arrays cannot be mixed inside the same Zarr root container**: passing an explicit `zarr_format` that disagrees with an existing container raises an immediate error. The Zarr v3 writer supports fixed-width numeric and boolean voxel arrays with `Blosc`, `zstd`, or `gzip` compression; store variable-length strings or structured metadata in array `attrs` or companion JSON files.

## 2. Locating Layers, Bounding Boxes, and Physical Origins

- **Standard Zarr arrays (e.g., `volumes/raw`)**: Spatial `axes`, `resolution` (`nm/voxel`), and physical `offset` (`nm`) live directly in the array's attributes (and `dimension_names` in Zarr v3). Array index `(0, 0, 0)` marks the corner of the stored subvolume, and `offset` records where that corner sits in specimen nanometer coordinates.
- **WEBKNOSSOS Zarr3 datasets**: Address a specific layer and magnification as `color/1` or `segmentation/4`, or pass a bare layer name (`color`) to open its finest available magnification automatically. `zarr_io` uses the bounding box in `datasource-properties.json` to trim global zero-padding, converts scale metadata to nanometers, and orders dimensions according to `dimension_names` or `axisOrder` (rounding coarser magnification bounds outward to the voxel grid).

Keep two rules in mind when chaining operations on any dataset:
1. **Crop bounds are local voxel indices**: `crop_bbox_xyz` indexes relative to index zero of the opened array (unless you explicitly pass a voxel-level crop `offset`), and writes the updated specimen nanometer `offset` onto the cropped output.
2. **Never overwrite a registered layer in place**: Always provide a fresh `output_dataset_name` when rotating or resampling inside an existing store; when a deep-learning checkpoint requires a different nanometer spacing than your acquisition grid, resample deliberately into a new array rather than editing `attrs["resolution"]`.

## 3. Aligning Coordinates Across LSD, Mito, and Synful

Because ConnectIO integrates models trained under different axis conventions, it enforces explicit geometry checks at module boundaries:

- **LSD / ACRLSD neuron segmentation & training**: Spider inference presets expect `XYZ` volumes at `8×8×8 nm`. During custom training, `datasets.raw`, `datasets.labels`, and `datasets.mask` can point either to plain Zarr paths or directly to WEBKNOSSOS layers such as `color/1` and `segmentation/1`—verify beforehand that all three arrays cover the exact same physical region.
- **Mitochondrial instance segmentation (`connectio-mito`)**: Reads `uint8` inputs declared as either `XYZ` or `ZYX` in nanometers, resamples and segments internally on the `ZYX` model grid, and restores final instance IDs back to the exact native input axes, shape, `resolution`, and `offset` at `native.zarr/volumes/mitochondria`.
- **Synful synapse detection & CSV/NML exports**: Native `connectio-synful` CLI commands expect `ZYX` arrays calibrated in nanometers (WEBKNOSSOS volumes can be exposed via `zarr_io.as_axes(..., "zyx")`, and the MCP `synful` adapter stages a calibrated `ZYX` copy automatically when given an `XYZ` input). When reading exported detections, note the coordinate convention of each format: **CSV tables (`03.synapses.csv`)** name each physical nanometer axis explicitly (`pre_z_nm` … `post_x_nm`), whereas **WEBKNOSSOS NML skeletons (`06.synapses.nml`)** store integer `XYZ` voxel coordinates at magnification `1` (see [Synapse detection]({{ "/en/synful/" | relative_url }}) for origin and axis mapping).

Dual-format regression suites verify pixel identity, label preservation, physical origin propagation, and crash recovery across Zarr v2 and Zarr v3; see the [Zarr dual-format test record]({{ "/validation/zarr3-26.10.28.json" | relative_url }}) and [Tutorial format verification]({{ "/validation/tutorial-formats-26.11.05.json" | relative_url }}).
