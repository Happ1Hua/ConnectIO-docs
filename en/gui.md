---
layout: default
title: Job monitor
lang: en
permalink: /en/gui/
---

# Monitor submitted jobs

On the login host, start the monitor in the directory from which you submitted the jobs.

```bash
connectio-gui --workspace /path/to/project
```

By default, the Slurm query starts two calendar months before the current time. For shorter months the start day is clamped to the last valid date. Use `--history-days 90` to set a rolling 90-day window. The overview API reports `history_days` as null for the default or the configured positive integer. Retained local submissions remain visible regardless of age. Accounting retention and job time limits depend on the cluster.

On your computer, run `ssh -N -L 8765:127.0.0.1:8765 USER@GUI_HOST` and open the full URL printed by ConnectIO, including its token. Select a job to see its ID, state, requested resources and recorded parameters. Search by job ID, name or state. The view refreshes every 15 seconds.

The monitor queries your Slurm account for the past two calendar months and reads retained submissions from `.connectio_slurm` and the GUI registry. Pass `--job-dir /path/to/jobs` for a custom submission root or `--state-dir` for a different GUI registry. Older CLI jobs and jobs submitted directly with sbatch may have only scheduler parameters. For LSD and Synful training losses or checkpoints, open the training output directory.

## Submit a four-slice test from Python

On the login node, change to a writable directory on shared storage. Start `connectio-gui --workspace "$PWD"` in one terminal, then run the example below from the same directory in a second terminal. Use a Python environment with the conversion dependencies installed and accessible on the compute node. Set `CONNECTIO_CPU_PARTITION` in the submitting terminal if your cluster uses a different CPU partition.

{% include agent-smoke-job.md %}

The first printed line is the Slurm ID. Pass it to the read-only API below and select the same ID in the browser. Check for `COMPLETED`, one CPU, 2 GiB, `volumes/raw` and the requested resolution of `[8, 8, 40]` nm. At the output path on the second line, the four PNGs produce a `32 × 32 × 4` XYZ array of type `uint8`. Short jobs can finish between polls.

## Read job status from an agent

Use the same loopback address and token as the browser. Set `CONNECTIO_MONITOR_TOKEN` in the calling process to the value after `#token=` in the startup URL. Keep it out of prompts and logs. The API accepts GET requests.

```bash
curl -fsS -H "Authorization: Bearer ${CONNECTIO_MONITOR_TOKEN}" http://127.0.0.1:8765/api/jobs
curl -fsS -H "Authorization: Bearer ${CONNECTIO_MONITOR_TOKEN}" "http://127.0.0.1:8765/api/jobs/${JOB_ID}"
```

Use the Slurm ID returned by the submission tool as `JOB_ID`. The first response includes `jobs` and `scheduler_unavailable`. Each row has an `id` (string), `name`, `state`, `source` and `submitted` timestamp. The detail response also contains `resources` and `parameters`. A null parameter snapshot means the job has no readable application parameters. New ConnectIO CLI records can include positional arguments, options and an explicit JSON configuration.

Poll every 15 seconds. HTTP 401 means the session token is missing or expired. HTTP 404 means the ID is outside the available records. If accounting is unavailable, treat local states as the last known observation. Closing the monitor leaves the job running.
