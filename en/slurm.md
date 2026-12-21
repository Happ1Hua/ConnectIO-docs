---
layout: default
title: Local and Slurm execution
lang: en
permalink: /en/slurm/
---

# Workstation and Slurm Cluster Execution

ConnectIO's CLI tools and Python compute APIs share a unified execution layer: on a **cluster**, functions default to `backend="slurm"` (submitting an `sbatch` job when called from a login host, running directly inside an active allocation, and surfacing scheduler errors immediately rather than silently falling back to the login node); on a **workstation**, setting `export CONNECTIO_EXECUTION_BACKEND=local` executes all compute functions synchronously in the current Python interpreter.

You can also override the backend per call via `--backend local` / `--backend slurm` on the CLI or `backend="local"` / `backend="slurm"` in Python (legacy `--no-slurm` and `slurm=False` remain supported). Track submitted cluster jobs in the [Job monitor]({{ "/en/gui/" | relative_url }}).

## 1. Site Partitions, Conda Environments, and Per-Job Overrides

ConnectIO ships with reference CLI resource defaults; override them for your cluster via environment variables or per-call options before submitting jobs:

| Resource Setting | CPU Default | GPU Default | Site Environment Variable |
|---|---|---|---|
| Queue / Partition (`partition`) | `C64M512G` | `GPUA800` | `CONNECTIO_CPU_PARTITION`, `CONNECTIO_GPU_PARTITION` |
| CPU cores | `8` | `7` | Override via `slurm_options` / `--slurm-options` |
| Host RAM | `60G` | Partition default | Override via `slurm_options` / `--slurm-options` |
| GPUs | none | `1` | Override via `slurm_options` / `--slurm-options` |
| Default Conda environment | `data_format_convert` | `lsd_pytorch` | `CONNECTIO_CONVERSION_ENV`, `CONNECTIO_SEGMENTATION_ENV` (fallbacks: `CONNECTIO_CPU_ENV`, `CONNECTIO_GPU_ENV`) |
| Walltime (`time`) | `24:00:00` | `24:00:00` | Override via `slurm_options` / `--slurm-options` |

Set `CONNECTIO_CONDA_SH` if `conda.sh` lives in a non-standard location. To customize walltime, memory, or working paths for an individual job, pass a `slurm_options` dictionary in Python or `--slurm-options '{"time":"04:00:00","mem":"60G"}'` on the CLI:

```python
from connectio.conversion import tiff_stack_to_zarr

job = tiff_stack_to_zarr(
    "aligned", "raw.zarr", dataset_name="volumes/raw", resolution=(8, 8, 30),
    backend="slurm", slurm_options={"time": "04:00:00", "mem": "60G"},
)
print(job.job_id, job.directory)
```

Keys such as `partition`, `account`, `qos`, `time`, `mem`, and `gpus` translate directly into scheduler flags, while alternative resource specs (`mem_per_cpu`, `gpus_per_node`, `cpus_per_gpu`) automatically replace conflicting defaults. Use `job_dir` to relocate job logs, `cwd` to set the execution directory, and `conda_env` or `python_executable` to pin a specific interpreter—ensuring every referenced path is mounted on the compute nodes.

*Constrained MCP note*: When running `connectio-mcp`, jobs default to bounded local CPU execution unless the server administrator explicitly passes `--allow-slurm` (and `--allow-gpu` for CUDA tasks), which submits jobs with fixed safety walltimes and memory budgets; developers can run `connectio-run --catalog` to inspect available interpreters, package versions, and operation schemas.

## 2. Collect Results and Diagnose Job Failures

A submitted Python call returns a `SlurmJob` handle supporting three lifecycle methods:
- `job.status()`: Non-blocking dictionary snapshot of the job's scheduler state;
- `job.result(timeout=3600)`: Blocks until completion and returns the function's return value (or re-raises the remote exception; timing out stops waiting locally without cancelling the Slurm job);
- `job.cancel()`: Cancels the job via `scancel` (converters that return `None` publish data directly to the output path in your call).

To diagnose a failure, open the printed `job.directory` and inspect `stderr.log`, `stdout.log`, and `status.json` (`sbatch` rejections write `submission_error.json`, and neuron segmentation stages additionally record `<run_dir>/<stage>/status.json`). Because arguments and return values are serialized with `pickle` for trusted code paths, always pass large voxel arrays by shared filesystem path rather than in-memory NumPy objects.

## 3. Configure Funke Blockwise Workers and MongoDB

The `over-segmentation` and `agglomeration` stages rely on the Daisy/Funke packages in `requirements-segmentation.txt` plus MongoDB to coordinate blockwise workers across two operating modes:

- **Single-allocation loopback MongoDB (automatic local workers)**: When no external MongoDB URI is configured, the stage runner automatically launches a private loopback `mongod` inside the allocation (discovering `mongod` from `_connectio.mongod`, `CONNECTIO_MONGOD`, or `PATH`) and **defaults `_connectio.worker_backend` to `"local"`**, using `num_workers` to control multiprocessing concurrency within that job.
- **Multi-node distributed Slurm workers**: Spawning separate Slurm worker jobs across nodes requires an authenticated external MongoDB reachable from compute nodes (`_connectio.mongodb_uri` or `CONNECTIO_MONGODB_URI`—keep credentials out of shared JSON files), paired with `queue` and `_connectio.worker_slurm_options` for worker resource sizing. Reuse the same `db_name` and persistent directory across dependent stages; per-worker logs are written under `.extract_fragments_blockwise/` and `.agglomerate_blockwise/`.

## 4. Connect to Interactive Neuroglancer Viewers

On a workstation, launch an interactive Neuroglancer session directly from the installed package without wrapper shell scripts:

```bash
connectio-view --backend local --viewer-type zarr \
  --zarr-path /data/raw.zarr --datasets volumes/raw
```

In Slurm mode (omitting `--backend local` from a login node), `connectio-view` (or Python `launch_neuroglancer`) submits a time-limited viewer job, tails its startup log, and prints ready-to-paste SSH tunnel commands (`--login-host` and `--local-port` customize local forwarding):
1. **Open the local SSH tunnel**: On Linux or macOS copy `LOCAL_TUNNEL_POSIX` (`ssh -F /dev/null -N ...`); on Windows copy `LOCAL_TUNNEL` (`ssh -F NUL -N ...`) so personal `~/.ssh/config` forwarding rules cannot collide, then open `LOCAL_URL` in your browser to stream chunks lazily on demand.
2. **Close the session cleanly**: When finished reviewing, press `Ctrl+C` in your local SSH terminal to close the tunnel, then press `Ctrl+C` in the `connectio-view` terminal to cancel the compute-node job (if Slurm accounting is temporarily unreachable, the launcher prints the job ID so you can `scancel` it later; pass `launch_neuroglancer(..., wait=False)` in Python to manage the `SlurmJob` yourself, or call low-level `view_*` helpers directly for in-process viewers). Additional viewer scripts for HDF5, Precomputed, and synapse CSV overlays are listed in [Prepare a TIFF stack]({{ "/en/modules/" | relative_url }}).

## Reference notes

- [ConnectIO local and Slurm execution reference](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-execution/)
