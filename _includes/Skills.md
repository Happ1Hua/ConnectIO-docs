# Working with ConnectIO

Use the [manual index](https://happ1hua.github.io/ConnectIO-docs/llms.txt) to choose the chapter for the requested task. The English and Chinese manuals describe the same workflows.

## Run a demo in an empty workspace

For a [ConnectIO demo](https://happ1hua.github.io/ConnectIO-docs/en/demo/), use the separate `demo` tool with `preset` set to `basic`, `evaluation`, `mitochondria`, `neurons`, `synapses` or `full`. Default to `basic`. Omit `execute` to check readiness, or pass `execute=true` once when asked to run. Report completion only after `completed` and include the returned report paths. Require a new top-level output folder. Use only configured local weights and identify the evaluation scores as synthetic checks.

## Install and select the backend

1. Identify the installed checkout and available commands with `python -m pip show connectio` and the relevant command's `--help`.
2. On a workstation, use `CONNECTIO_EXECUTION_BACKEND=local` for commands supporting the backend switch. On Slurm, identify the partition, environment and resource request before submission.
3. Follow the [first conversion](https://happ1hua.github.io/ConnectIO-docs/en/getting-started/) to check the installation with four PNG slices.

## Segment a volume

Inspect the input array path, axis order, voxel size and physical offset. Choose the [LSD/ACRLSD stage](https://happ1hua.github.io/ConnectIO-docs/en/pipeline/) matching the available input (raw, affinities or fragments). Use [Mito](https://happ1hua.github.io/ConnectIO-docs/en/mito/) for mitochondrial instances. Record the config and checkpoint. Check a small ROI and its alignment before running the whole volume.

## Detect synapses

Use the [Synful workflow](https://happ1hua.github.io/ConnectIO-docs/en/synful/) to inspect the config and paired checkpoint. Confirm ZYX geometry and the export axis mapping. Keep predictions with their configuration so extraction can be repeated independently.

## Inspect a submitted job

Use the [job monitor](https://happ1hua.github.io/ConnectIO-docs/en/gui/) with the submission workspace. Match the Slurm ID, state, resources and recorded parameters. For a training-loss question, read the training output. Distinguish missing parameters, an unavailable scheduler and a failed job when reporting results.

For a Slurm smoke test, run the [four-slice submission example](https://happ1hua.github.io/ConnectIO-docs/en/gui/#submit-a-four-slice-test-from-python) with the monitor and submission pointed at the same shared workspace. Capture `job.job_id` and the output path. Compare the API response with the matching GUI row, then read back `volumes/raw` and check its shape, dtype and voxel spacing.

For automated monitoring, retain the Slurm ID from the submission tool. Send the startup token as a Bearer header to `GET /api/jobs/{job_id}` over the loopback connection. Poll at 15-second intervals. Read `GET /api/jobs` for discovery and the `scheduler_unavailable` flag. Report missing application parameters as unknown. The monitor exposes read operations only.

## Detector selection and job history

For an MCP synapse preview, inspect `operations(operation="synful")` and use only registered detector IDs. Confirm voxel spacing and label requirements before execution. Never substitute Synful when a requested model is unavailable. See the [detector contract](https://happ1hua.github.io/ConnectIO-docs/en/synful/). The [job monitor](https://happ1hua.github.io/ConnectIO-docs/en/gui/) queries two calendar months by default. Use `--history-days` for a custom interval.
