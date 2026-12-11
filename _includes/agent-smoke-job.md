```python
import sys
from pathlib import Path
from tempfile import mkdtemp

import connectio.gui
from connectio.execution import run_function

workspace = Path.cwd()
slices = Path(connectio.gui.__file__).parent / "examples" / "png-stack"
out = Path(mkdtemp(prefix="connectio-smoke-", dir=workspace)) / "example.zarr"
job = run_function(
    "connectio.conversion.png", "png_stack_to_zarr",
    args=[str(slices), str(out)],
    kwargs={"dataset_name": "volumes/raw", "resolution": [8, 8, 40],
            "max_workers": 1, "zarr_format": 3},
    resource="cpu", backend="slurm",
    slurm_options={"cwd": str(workspace), "python_executable": sys.executable,
                   "job_name": "connectio-agent-png-smoke", "cpus_per_task": 1,
                   "mem": "2G", "time": "00:05:00"},
)
print(job.job_id, out, sep="\n")
```
