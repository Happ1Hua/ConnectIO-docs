---
layout: default
title: One-click MCP demos
lang: en
permalink: /en/demo/
---

# Run a ConnectIO demo from chat

Start with **basic**. In a client connected to the ConnectIO MCP server, ask

> Run the basic ConnectIO demo in a new folder named first-run. Tell me where to find the report and whether quality control passed.

One request is enough. The tool prepares four bundled 32 × 32 grayscale slices even in an empty workspace. All presets run on the local CPU. They submit no Slurm jobs and download no weights. They read bundled data unless you specify `source`.

## Choose a preset

| Preset | What runs | Weights |
| --- | --- | --- |
| `basic` | PNG to Zarr, crop, HDF5 export, rotation, TIFF quality control and registration of a known shift | None |
| `evaluation` | Checks of neuron, synapse and mitochondrial metrics on synthetic data with known answers | None |
| `mitochondria` | Prediction, watershed segmentation and restoration to native coordinates | Bundled |
| `neurons` | LSD and ACRLSD inference, affinities and a connected-component preview | Two Spider files |
| `synapses` | Synful partner detection and CSV and NML export | E1Sp5D3 paired checkpoint |
| `full` | Basic processing, synthetic evaluation and all three model previews in sequence | Bundled and all three external files |

To check the formulas, ask the client to run the evaluation demo and compare the results with the expected values. The full demo checks the required environments and checkpoint paths before creating any output. Missing checkpoints are listed in the error. The models load and validate the actual weights during execution.

## Call the tool and inspect the report

Use the separate `demo` tool. The 53 operations available through `process` are unchanged. Passing `{}` checks readiness for `basic`. A `ready` response leaves the workspace unchanged. To run it, pass

```json
{"preset":"basic","output":"first-run","execute":true}
```

The default output is `demo-<preset>`. Choose a fresh top-level folder for each run. After `completed`, open `first-run/report.md` for a preview, timings, metrics and links to artifacts. Read `report.json` for automated checks. If the client times out, check the folder and the `.connectio-running` marker before retrying.

- **Basic** produces a 32 × 32 × 4 XYZ volume and a 20 × 12 × 3 crop. The synthetic registration check recovers a correction of +5 pixels in X and −3 in Y. See `qc/` for plots.
- **Evaluation** expects VOI split of 1 bit, VOI merge of 0, Rand split of 1/3 and Rand merge of 1. The directed pairs give F1 of 0.5 at a 400 nm tolerance per endpoint. A mitochondrial instance at IoU 0.75 gives AP50 and AP75 of 1 and mAP50:95 of 0.6. These synthetic checks establish that the metrics work. They say nothing about pretrained model accuracy.
- **Full** creates separate illustrative grids in `raw-30.zarr` (XYZ 8 × 8 × 30 nm) and `raw-8.zarr` (isotropic 8 nm). Use acquisition metadata for real data. A tiny sample can yield zero instances or an empty synapse table. Connected components are preliminary segments.

## Preview your own mitochondria volume

ConnectIO provides five primary MCP tools (`files`, `operations`, `process`, `jobs` and `demo`). Pass `{"preset":"mitochondria","source":"sample.zarr","output":"preview"}` to `demo` to check a workspace volume. Only this preset accepts `source`. Use an XYZ `uint8` dataset at `volumes/raw` with 8 × 8 × 30 nm spacing, up to 128 × 128 × 8 voxels. Choose a new top-level output directory.

Add `"execute":true` to run on the CPU. The response includes the aligned label path and instance count. The report files described above apply to bundled data only. The legacy `mitochondria` alias still accepts `source` and `output`. For GPU inference, use `process` with `mito-run` on a server configured for Slurm and GPU jobs.

## Configure a client

Use Python 3.10 or newer from a ConnectIO source checkout. Choose the first command for basic processing and evaluation or the second for all model previews.

```bash
python -m pip install -e '.[mcp]'
python -m pip install -e '.[mcp,segmentation,mito-pytorch,synful-pytorch]'
```

Create a dedicated data folder. Replace both absolute paths in this example, save the client settings and restart the stdio server.

```json
{
  "mcpServers": {
    "connectio": {
      "command": "/path/to/env/bin/connectio-mcp",
      "args": ["--workspace", "/path/to/demo-workspace"]
    }
  }
}
```

For a separate model environment, append `"--python", "/path/to/model-env/bin/python"` to `args`. Allow several minutes for a full CPU run. Follow the [checkpoint access instructions]({{ "/en/models/" | relative_url }}#copyright) to obtain authorized weights. Append `"--checkpoints", "/path/to/checkpoints/upload"` to `args` and arrange the files under that root as follows.

```text
lsd/spider/lsd_450000.pt
lsd/spider/acrlsd_230000.pt
synful/e1sp5d3/paired_600000.pt
```
