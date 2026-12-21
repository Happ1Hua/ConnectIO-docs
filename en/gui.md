---
layout: default
title: Job monitor
lang: en
permalink: /en/gui/
---

# Monitor Submitted Slurm Jobs

When running conversions, alignments, or deep-learning tasks on a cluster, `connectio-gui` provides a **strictly read-only** web dashboard and JSON API for inspecting job states, requested resources, and recorded run parameters. Because the monitor never mutates workspace files or controls job lifecycles, stopping `connectio-gui` leaves all running Slurm jobs untouched.

## 1. Start the Monitor and Connect via SSH Tunnel

On the cluster login host, start `connectio-gui` and point `--workspace` at the project directory from which you submit jobs:

```bash
connectio-gui --workspace /path/to/project
```

By default, the Slurm query starts two calendar months before the current time. For shorter months the start day is clamped to the last valid date. Use `--history-days 90` to set a rolling 90-day window. The overview API reports `history_days` as null for the default or the configured positive integer. Retained local submissions remain visible regardless of age. Accounting retention and job time limits depend on the cluster.

The server binds to loopback (`127.0.0.1:8765`) and prints a full startup URL ending with `#token=...`. Forward the port from your local computer:

```bash
ssh -N -L 8765:127.0.0.1:8765 USER@GUI_HOST
```

Open the complete printed URL (keeping the `#token=...` fragment) in your browser. The dashboard refreshes automatically every 15 seconds and includes an English/Chinese language toggle in the top-right corner; filter by job ID, job name, or state, and click any row to inspect its CPU/GPU/memory allocation and recorded parameters.

**Where job records come from**: The monitor merges two calendar months of Slurm accounting records for your user account with workspace submission metadata stored under `.connectio_slurm/` and the GUI state directory (customizable via `--job-dir` and `--state-dir`). Raw `sbatch` jobs or older CLI runs that lack application snapshots still appear with their scheduler metadata; to inspect live LSD or Synful training loss curves and saved checkpoints, open the corresponding training output directory directly.

## Submit a four-slice test from Python

To verify end-to-end Slurm submission, job tracking, and file publication, move into a writable shared directory visible to both the login host and compute nodes. Start `connectio-gui --workspace "$PWD"` in one terminal, activate a Python environment containing the conversion dependencies in a second terminal in that same directory (setting `CONNECTIO_CPU_PARTITION` first if your cluster uses a non-default CPU partition), and run:

{% include agent-smoke-job.md %}

The script prints the assigned Slurm job ID on the first line and the target Zarr path on the second line:
1. **Verify the monitor record**: Locate that job ID in the browser table (or query the read-only API below). Once the state reaches `COMPLETED` (short jobs often finish between 15-second polls), confirm that the record shows `1` CPU, `2 GiB` memory, dataset `volumes/raw`, and resolution `[8, 8, 40]` nm.
2. **Verify the written array**: Open the Zarr path printed on the second line with `connectio.zarr_io` and confirm that `volumes/raw` is a `32 × 32 × 4` `XYZ` array of dtype `uint8`.

## 2. Query Job Status Programmatically from Scripts or Agents

Automation scripts and LLM agents share the same loopback HTTP server and session token as the browser. Store the substring after `#token=` in an environment variable (`CONNECTIO_MONITOR_TOKEN`) inside the calling process—keeping it out of prompts and logs—and send authenticated `GET` requests:

```bash
curl -fsS -H "Authorization: Bearer ${CONNECTIO_MONITOR_TOKEN}" http://127.0.0.1:8765/api/jobs
curl -fsS -H "Authorization: Bearer ${CONNECTIO_MONITOR_TOKEN}" "http://127.0.0.1:8765/api/jobs/${JOB_ID}"
```

- **Discovery endpoint (`/api/jobs`)**: Returns `jobs` and a boolean `scheduler_unavailable` flag (set to `true` when Slurm accounting cannot be reached, in which case local states reflect the last recorded observation). Each summary entry contains string `id`, `name`, `state`, `source`, and `submitted` timestamp.
- **Detail endpoint (`/api/jobs/{job_id}`)**: Substitute the Slurm ID returned at submission for `JOB_ID` to retrieve `resources` and `parameters`. Current ConnectIO CLI and Python wrappers record positional arguments, flags, and explicit JSON configs; when `parameters` is `null`, report application parameters as unrecorded (`unknown`) rather than treating it as an error.
- **Polling & HTTP status codes**: Poll at roughly 15-second intervals. `HTTP 401` indicates a missing or rotated session token; `HTTP 404` indicates that the requested job ID is outside the workspace records and the configured Slurm window.
