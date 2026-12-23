---
layout: default
title: Release notes
lang: en
permalink: /en/changelog/
---

# Release Notes

This page summarizes user-visible changes affecting volume processing, parameter contracts, crash recovery, and Slurm cluster execution in reverse chronological order.

## Recent Updates: Constrained MCP Server, Overwrite Safeguards, and Job Monitoring

- **3D large & small vesicle instance segmentation (`connectio-vesicle` & MCP `vesicle`)**: Integrated the native PyTorch vesicle segmentation module (`connectio.vesicle_segmentation`) supporting large-vesicle hysteresis BCD + secondary watershed and small-vesicle G01/S01/direct2 workflows, cross-class overlap deduplication, adaptive gray-shell trimming, SHA-256 verification of external weights, `connectio-models configure --bundle vesicle`, and MCP execution (`operation="vesicle"`). See [Vesicle segmentation]({{ "/en/vesicle/" | relative_url }}).
- **Constrained stdio MCP server & multi-environment probing (`connectio-mcp` / `connectio-run`)**: Maps all 53 execution manifest entries to validated schemas across five primary MCP tools (`files`, `operations`, `process`, `jobs`, `demo`) plus the `mitochondria` compatibility alias, adding read-only Zarr v2/v3 and WEBKNOSSOS dataset metadata inspection, automatic Python interpreter probing across conversion and deep-learning environments, and opt-in Slurm job submission and polling.
- **Default whole-output overwrite protection & streaming blockwise rotation**: Whole-output PNG, TIFF, Hyperstack, TXM, and HDF5 converters now reject existing destination paths unless `overwrite=True` is passed explicitly in Python (staging replacements atomically on the same filesystem); `rotate_zarr` streams blockwise over Dask chunks with bounded threads rather than loading entire arrays into RAM; stage-local loopback MongoDB runs now default Funke workers to `"local"` multiprocessing automatically.
- **Read-only Slurm job monitor & JSON API (`connectio-gui`)**: Combines seven-day Slurm accounting records with `.connectio_slurm` parameter snapshots in a browser dashboard and Bearer-authenticated `/api/jobs` JSON API; see [Job monitor]({{ "/en/gui/" | relative_url }}). *(In the November 6 cluster acceptance check, a `1000 × 1000 × 500` crop matched all 500 million source voxels and 46 GUI operations passed end-to-end handoff and format checks.)*
- **Postprocessing & crash-recovery hardening**:
  - **Synful**: Enforces CREMI-style supervision mask coverage (>= 50% positive mask voxels before augmentation, resampling crops that lose all supervision), validates completed prediction manifests before candidate extraction, rounds presynaptic coordinates onto the source grid, clamps `cc-global` memory budgets to active Slurm allocations, and supports direct CSV inspection in the Neuroglancer synapse viewer. See [Synapse detection]({{ "/en/synful/" | relative_url }}).
  - **Staged Precomputed replacements & empty-ROI Funke checks**: `precomputed_to_zarr(..., overwrite=True)` stages replacements before atomic publication; Funke writes explicit empty LUTs for node-free ROIs and verifies all-background fragments before writing all-zero segmentations. See [Conversion, crop and resampling]({{ "/en/formats/" | relative_url }}) and [From affinities to labels]({{ "/en/lsd-guide/" | relative_url }}).
  - **Resilient Slurm viewer status polling**: Retries transient scheduler lookup failures and prints the Slurm job ID when accounting remains unreachable so sessions can still be managed cleanly. See [Local and Slurm execution]({{ "/en/slurm/" | relative_url }}).

## Historical Package Releases

| Version | Key Changes Affecting Experimental Runs |
| --- | --- |
| `26.11.05` | Seven conversion and crop tutorial scripts now write Zarr v3 by default; pass `--zarr-format 2` when Zarr v2 output is required. |
| `26.11.02` | Prediction recovery verifies completed chunks and content digests; Funke graph state binds to input and config identity. Review [Migration notes]({{ "/en/audit/" | relative_url }}) before resuming older runs. |
| `26.10.28` | Unified Zarr v2 / Zarr v3 I/O across converters, models, and viewers, including native WEBKNOSSOS bounding boxes, axes, nanometer scales, and label IDs. See [Zarr formats and coordinates]({{ "/en/zarr/" | relative_url }}). |
| `26.10.23` | `connectio-mito` accepts raw volumes and training labels stored in either `XYZ` or `ZYX` and restores final instances back to the original axes and grid. |
| `26.10.22` | Added `connectio-mito` and the bundled joint step-2,000 checkpoint for mitochondrial instance segmentation. |
| `26.10.13` | Added `connectio-models` configuration generation and inference-only preflight (`inspect`) for Spider, DigSpider, multi-dataset LSD/ACRLSD, and paired Synful checkpoints. |
| `26.10.04` | Added indexed training recovery, prediction output signatures, memory-bounded resampling, SQLite-backed out-of-core evaluation, pipelined inference queues, and optional CUDA mixed precision (AMP). |
| `26.09.23` | Compute APIs default to Slurm submission; neuron segmentation stages can be submitted and verified independently (`connectio-segmentation-stage`). |
| `26.07.29` | Interactive Slurm Neuroglancer viewers print ready-to-run SSH tunnel commands and stream large Zarr volumes lazily. |
| `0.1.7` | Fixed HDF5-to-Zarr attribute and dataset path handling. |
| `0.1.6` | Fixed lazy Neuroglancer viewer lifecycle management and added memory-bounded streaming for Precomputed imports. |
| `0.1.5` | Added multithreaded Precomputed reads, Zarr-to-Precomputed export, and PNG stack conversion. |
| `0.1.4` | Added ImageJ hyperstack TIFF ingestion and multi-channel TIFF splitting. |
