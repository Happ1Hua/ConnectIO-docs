---
layout: default
title: Migration notes
lang: en
permalink: /en/audit/
---

# Upgrade Compatibility and Resuming Legacy Runs

Before upgrading ConnectIO or migrating older scripts, preserve your existing **raw volumes, JSON configurations, checkpoints, and output directories**. Recent releases tighten overwrite safeguards and chunk-completeness digests so interrupted or misconfigured runs cannot silently corrupt existing datasets; use the table below to decide whether an existing artifact can be resumed in place or should be rerun into a fresh directory.

## 1. Compatibility Rules for Existing Artifacts and Scripts

| Existing Artifact or Legacy Script Pattern | Current Behavior & Recommended Action |
| --- | --- |
| **Whole-output converter scripts writing to an existing path** (PNG / TIFF / Hyperstack / TXM / HDF5) | Whole-output converters now reject existing destinations by default (`FileExistsError`), and MCP tools always require fresh names. Pass `overwrite=True` only for intentional replacement in trusted Python scripts (leaving disk headroom for staged atomic replacement). |
| **Partial LSD or Mito predictions from before `26.11.02`** | Current resume checks verify both chunk presence and content digests; if an older completion record lacks digests, preserve the old folder and restart prediction in a fresh output directory. |
| **Legacy Funke MongoDB graph databases** | Graph state is now bound to input and configuration identity; create a new `db_name` and output folder if legacy state lacks identity markers (use automatic loopback MongoDB for single-job local workers, or authenticated external MongoDB for cross-node workers). |
| **LUT filenames generated with truncated fractional percentages** | Thresholds and steps must lie on the `0.01` grid; regenerate any LUT whose legacy filename suffered floating-point truncation from the preserved graph database. |
| **Synful training patches near raw volume borders** | The default sampler requires full network context inside raw bounds; set `"training": {"allow_context_padding": true}` explicitly if you need to reproduce legacy zero-padded border sampling, and verify raw and labels share identical physical bounds. |
| **Normalized/CLAHE slice folders or interrupted rotations** | `normalize` and `clahe-apply` require output folders separate from the input stack (publishing slices and QC reports together); if an older in-place rotation was interrupted while installing its result, inspect any preserved `.backup-*` directory before removing it. |

## 2. Recorded Verification Scope

The `26.11.02` audit baseline executed 400 automated tests—including an end-to-end local MongoDB/Daisy/Funke segmentation run, later extended with dual-format Zarr v2/v3 MCP tool checks and streaming Dask rotation/resampling regressions. Fault-injection tests specifically covered:
- Missing or modified prediction chunks detected prior to resume or candidate extraction;
- Interrupted conversions, staged publications, and exports leaving prior outputs intact;
- WEBKNOSSOS NML coordinate references, all six 3D spatial axis permutations, and sparse `uint64` instance IDs.

Note that these automated records validate single-node execution (see the [26.11.02 validation record]({{ "/validation/audit-26.11.02.json" | relative_url }})); multi-node cluster runs and recovery after storage power loss should always be verified against per-stage `status.json` checkpoints and visual slice overlays.

## Reference notes

- [ConnectIO test suite reference](https://happ1hua.github.io/ConnectIO-docs/reference/tests/)
- [Synful real-data end-to-end test procedure](https://happ1hua.github.io/ConnectIO-docs/reference/tests-synful-real/)
- [E1Sp5D3 real-data integration run — 2026-10-03](https://happ1hua.github.io/ConnectIO-docs/reference/tests-synful-real-results/)
