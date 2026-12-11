---
layout: default
title: 'ConnectIO local and Slurm execution'
permalink: /reference/connectio-execution/
---

# ConnectIO local and Slurm execution

Set `CONNECTIO_EXECUTION_BACKEND=local` for a workstation, or select `--backend local/slurm` per command. Python APIs use `backend="local"` / `backend="slurm"`; `slurm=False/True` remains supported. Local calls run synchronously; Slurm calls return a job handle. Without a selection, Slurm remains the default.

工作站设置 `CONNECTIO_EXECUTION_BACKEND=local`，或逐次使用 `--backend local/slurm`。Python 的 `backend` 参数与原有 `slurm=False/True` 均可使用。本地调用同步返回结果；Slurm 返回作业对象。不指定时保留 Slurm 默认行为。

`run_function(module, function, args=(), kwargs=None, backend=..., resource="cpu")` also covers undecorated Python functions. The equivalent generic CLI is `connectio-run module:function --args '[]' --kwargs '{}' --backend local` (or `python -m connectio.execution`).

- [English documentation](https://happ1hua.github.io/ConnectIO-docs/en/slurm/)
- [中文文档](https://happ1hua.github.io/ConnectIO-docs/zh/slurm/)
- [Covered entry points](https://github.com/Happ1Hua/ConnectIO/blob/codex/connectio-gui-v1/connectio/execution/coverage.json)
