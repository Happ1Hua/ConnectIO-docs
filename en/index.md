---
layout: default
title: User manual
lang: en
permalink: /en/
---

# ConnectIO User Manual

> **Release plan**  We plan to open-source ConnectIO and release our pretrained weights after submitting the manuscript to a preprint server. Users with access can already use the LSD/ACRLSD and Synful checkpoints on Hugging Face. See [checkpoint access and copyright]({{ "/en/models/" | relative_url }}#copyright).

ConnectIO converts serial electron microscopy (EM) slice stacks into calibrated 3D Zarr volumes (Zarr v2 or Zarr v3) ready for interactive inspection in Neuroglancer or WEBKNOSSOS. Once an aligned volume is prepared, four independent downstream modules can generate **neuron instance segmentations**, **mitochondrial instance labels**, **large and small vesicle instance labels**, or **paired pre- and post-synaptic detections**—each runnable end to end or resumable from existing intermediate outputs.

[Run a one-click MCP demo]({{ "/en/demo/" | relative_url }}) from an empty workspace and inspect the report.

## Quick Start

- **Verify a workstation installation**: Follow [Install and convert a stack]({{ "/en/getting-started/" | relative_url }}) to convert four bundled PNG slices on CPU and inspect the resulting Zarr array metadata.
- **Monitor jobs on a Slurm cluster**: Launch the read-only [Job monitor]({{ "/en/gui/" | relative_url }}) (`connectio-gui`) or connect a constrained MCP assistant (`connectio-mcp`) to track job states, resource allocations, and recorded parameters.

## Core Workflows and Key Engineering Choices

| Workflow Stage | Where to Start | Key Engineering Decision |
| --- | --- | --- |
| 1. Volume preparation | First [inspect and align a TIFF stack]({{ "/en/modules/" | relative_url }}), then [convert, crop, or resample the 3D volume]({{ "/en/formats/" | relative_url }}). | [When is CLAHE worth applying after normalization?]({{ "/en/modules/" | relative_url }}#design-choice) |
| 2. Neuron segmentation · LSD / ACRLSD | [Select the pipeline stage matching your available inputs]({{ "/en/pipeline/" | relative_url }}); if you already have affinities, go directly to [fragments and Waterz merging]({{ "/en/lsd-guide/" | relative_url }}). | [Which intermediate artifacts must be kept to compare thresholds?]({{ "/en/pipeline/" | relative_url }}#design-choice) |
| 3. Mitochondrial segmentation · Mito | [Predict foreground and contours with the bundled checkpoint]({{ "/en/mito/" | relative_url }}), and overlay the restored native-grid labels onto your raw volume. | [When to inspect on the model grid vs. the acquisition grid?]({{ "/en/mito/" | relative_url }}#design-choice) |
| 4. Vesicle segmentation · Vesicle | [Segment large and small 3D vesicles on 8 nm EM]({{ "/en/vesicle/" | relative_url }}), with cross-class overlap deduplication and adaptive shell trimming. | [Why merge tile predictions globally before instance labeling?]({{ "/en/vesicle/" | relative_url }}#design-choice) |
| 5. Synapse detection · Synful | [Predict postsynaptic sites and partner vectors]({{ "/en/synful/" | relative_url }}), verify detections on a small ROI, and export CSV tables or WEBKNOSSOS NML skeletons. | [When to filter synapse candidates using neuron labels?]({{ "/en/synful/" | relative_url }}#design-choice) |

To see how real data failures are diagnosed in practice, read [the digspider case study]({{ "/en/case-study/" | relative_url }}), which walks through a slice-461 registration scale jump and an affinity-training mask bug that caused cross-membrane false merges.
