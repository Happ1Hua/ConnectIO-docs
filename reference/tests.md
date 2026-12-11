---
layout: default
title: 'ConnectIO tests / 测试'
permalink: /reference/tests/
---

# ConnectIO tests / 测试

This is the single home for ConnectIO tests and local test data.
本目录统一存放 ConnectIO 测试代码与本地测试数据。

- `test_*.py`: reusable regression tests / 可复用回归测试。
- `*_smoke.py`: Slurm CPU/GPU smoke tests / Slurm CPU/GPU 冒烟测试。
- `data/`: local fixtures and manually reviewed data; ignored by Git / 本地样本与人工审查数据，Git 忽略。
- `workspaces/`: complete end-to-end runs; ignored by Git / 完整端到端流程工作区，Git 忽略。
- `artifacts/`: generated logs, caches, scheduler state, and archived material; ignored by Git / 日志、缓存、调度状态及历史归档，Git 忽略。

The migrated workflow is at `tests/workspaces/raw_to_seg/`.
迁移后的完整流程位于 `tests/workspaces/raw_to_seg/`。新增测试输出应写入上述三个忽略目录，不应放在仓库根目录。

Run the dependency-light checks with `python tools/check_fast.py` after installing
`pytest`. CI runs the same checks and builds the source package. Slurm and
data-dependent smoke tests remain separate.
安装 `pytest` 后可运行 `python tools/check_fast.py`；CI 执行同一组检查并构建源码包。
依赖 Slurm 和真实数据的冒烟测试单独运行。

The numbered [Synful real-data test scripts](https://happ1hua.github.io/ConnectIO-docs/reference/tests-synful-real/) cover input
inspection, GPU fine-tuning/resume, partial and resumed inference, extraction,
segmentation-filtered CSV/NML export, and held-out validation. They require
existing annotated data and a paired checkpoint; generated evidence stays under
the ignored `tests/workspaces/synful_real/` directory.

按步骤保留的 [Synful 真实数据测试脚本](https://happ1hua.github.io/ConnectIO-docs/reference/tests-synful-real/)需要可访问的标注数据与配对权重；
逐步日志、模型输出及测试报告保存在 Git 忽略的 `tests/workspaces/synful_real/`。

The CPU scientific regression checks in `test_lsd_inference_safety.py` exercise normalization, partial/resumed prediction, changed input/model rejection, output-dataset isolation, MongoDB fallback/locking, upstream LSD identity, and fractional world-coordinate evaluation. Run them in an environment with pytest, NumPy, SciPy, Zarr 2, PyMongo and PyTorch:

```bash
python -m pytest -q tests/test_lsd_inference_safety.py
```

`test_lsd_inference_safety.py` 在微型 CPU 数据上检查归一化、续跑身份、输出隔离、数据库回退/锁和小数坐标评估；GitHub CI 单独执行这组科学回归测试。

The `tests/test_pipeline_optimization.py` CPU suite verifies all six resource/safety changes, including exact interrupted training in LSD, ACRLSD and Synful, worker-independent sampling, resampling seams/failure recovery, uint64 labels, disk counts, input/output mutations, batching and bounded concurrent work. Run it alongside `tests/test_lsd_inference_safety.py`; install `h5py` as well as the scientific dependencies above. CUDA/multi-GPU performance requires measurements on the target allocation and is not inferred from CPU regression results.

## 26.10.28 dual-format regression / 双格式回归

Run `python -m pytest tests -q`. The `dual_zarr` fixture executes the existing LSD safety, model usability and Mito suites against both formats; `test_zarr_io.py`, `test_zarr3_workflows.py` and `test_visualization_zarr.py` cover storage, conversion and coordinates. `CONNECTIO_RUN_FUNKE_SMOKE=1 python -m pytest tests/test_local_postprocess_integration.py -q` runs real MongoDB/Funke for v2 and v3. This requires the manual legacy stack, TensorStore and Dask. `pytest.ini` excludes local data/workspaces. CPU tests do not claim GPU throughput or complete training. See [English](https://happ1hua.github.io/ConnectIO-docs/en/zarr/) / [中文](https://happ1hua.github.io/ConnectIO-docs/zh/zarr/).
