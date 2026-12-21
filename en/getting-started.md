---
layout: default
title: Install and convert a stack
lang: en
permalink: /en/getting-started/
---

# Install and Convert Your First Stack

**Optional WEBKNOSSOS tools.** WKW conversion uses the [MIT-licensed wkw binding](https://github.com/scalableminds/webknossos-wrap/blob/master/LICENSE). For Zarr3 downsampling, install the separate [AGPL-3.0 CLI](https://github.com/scalableminds/webknossos-libs/blob/v2.0.7/webknossos/LICENSE) with `pipx install 'webknossos==2.0.7'` and `pipx inject webknossos 'click<8.2'`. Set `CONNECTIO_WEBKNOSSOS_CLI` to its absolute path or make it available on the worker PATH.

Before processing large experimental datasets, run a quick CPU-only smoke test using the four small PNG slices bundled with the GUI package. This confirms that ConnectIO and its Zarr storage dependencies work cleanly and shows how spatial metadata is stored on disk. When you move to a Slurm cluster, use the [Job monitor]({{ "/en/gui/" | relative_url }}) to track submitted tasks.

## 1. Install the Core Package

Clone the [ConnectIO repository](https://github.com/Happ1Hua/ConnectIO) into a Linux Python environment (Python 3.10+ recommended) and install it in editable mode. The base installation includes 2D TIFF preprocessing, slice alignment, format converters, sample slices, and the read-only job monitor (if you already have an up-to-date checkout, start at `pip install`):

```bash
git clone https://github.com/Happ1Hua/ConnectIO.git
cd ConnectIO
python -m pip install -e .
connectio-gui --help
```

On a Slurm cluster, ensure that compute nodes can access the repository checkout, the Python environment, the input data paths, and the target output directory.

## 2. Convert Four Sample Slices and Verify Array Metadata

Run the Python snippet below on a workstation or inside an interactive CPU allocation (`backend="local"` executes synchronously in the current process). It stacks the four bundled PNG files in filename order into a Zarr v3 container and reads back `volumes/raw` to verify dimensions and axis order:

```python
from pathlib import Path
from tempfile import mkdtemp

import connectio.gui
from connectio import zarr_io
from connectio.conversion import png_stack_to_zarr

slices = Path(connectio.gui.__file__).parent / "examples" / "png-stack"
output = Path(mkdtemp()) / "example.zarr"
png_stack_to_zarr(str(slices), str(output), zarr_format=3, backend="local")

raw = zarr_io.open_group(str(output), mode="r")["volumes/raw"]
print(output, raw.shape, raw.dtype, list(raw.attrs["axes"]))
```

The script prints the fresh temporary directory path followed by `(32, 32, 4)`, `uint8`, and `['x', 'y', 'z']`—where advancing along the last axis (`z`) steps from one PNG slice to the next. When converting your own microscopy stack, replace `output` with a new permanent path and explicitly pass your measured nanometer `resolution` and physical `offset` (whole-output converters reject existing output paths by default to prevent accidental overwrites).

## 3. Install Optional Extras for Your Experiment

Heavy deep-learning dependencies are isolated into optional extras so you can keep lightweight conversion environments separate from GPU model environments:

| Experimental Task | Install in the Target Execution Environment |
| --- | --- |
| Format conversion, 2D TIFF QC/normalization/CLAHE, slice alignment | Base install above (`python -m pip install -e .`) |
| LSD / ACRLSD neuron affinity prediction & training | `python -m pip install -e '.[segmentation]'` |
| Mito mitochondrial instance segmentation | `python -m pip install -e '.[mito-pytorch]'` |
| Large & small 3D vesicle instance segmentation | `python -m pip install -e '.[vesicle-pytorch]'` |
| Synful synapse detection & partner pairing | `python -m pip install -e '.[synful-pytorch]'` |
| Constrained stdio MCP assistant (`connectio-mcp`) | `python -m pip install -e '.[mcp]'` |

**Important environment notes**:
- **GPU & blockwise agglomeration dependencies**: Install a PyTorch build matching your compute nodes' CUDA driver for GPU inference and training. Blockwise neuron fragment extraction and graph agglomeration additionally require the Daisy/Funke packages in `requirements-segmentation.txt` plus MongoDB.
- **Switching between workstation and Slurm execution**: Most conversion and processing APIs default to `backend="slurm"`, submitting an `sbatch` job and returning a job ID when called from a login node. To run directly on a workstation without passing `backend="local"` on every call, set `export CONNECTIO_EXECUTION_BACKEND=local` in your shell. See [Local and Slurm execution]({{ "/en/slurm/" | relative_url }}) for site partitions, environment variables, and worker setup.
