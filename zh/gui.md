---
layout: default
title: 作业监控
lang: zh
permalink: /zh/gui/
---

# 查看已提交的 Slurm 作业

当你在集群上批量提交格式转换、切片配准或模型推理后，`connectio-gui` 提供了一个**纯只读**的网页监控面板与 JSON 接口，用来集中查看作业状态、申请资源与已记录的运行参数。因为监控服务只读取状态而不修改任何实验文件，关闭监控器也不会影响后台正在运行的 Slurm 作业。

## 1. 启动监控服务并在浏览器中访问

在集群登录节点启动监控服务，并将 `--workspace` 指向你提交作业时所在的工作目录：

```bash
connectio-gui --workspace /path/to/project
```

默认从当前时刻回溯两个自然月。遇到短月时，起始日期取该月最后一天。启动时可用 `--history-days 90` 改查最近 90 天。列表接口的 `history_days` 默认为 null，自定义时为指定的正整数。工作区保留的提交记录不受时间窗口影响。集群的记账保留期与作业运行时限仍由调度系统决定。

服务默认只绑定在回环地址 `127.0.0.1:8765`，并在终端打印一条带 `#token=...` 的访问链接。请在个人电脑上建立 SSH 本地端口转发：

```bash
ssh -N -L 8765:127.0.0.1:8765 USER@GUI_HOST
```

随后在本地浏览器打开终端打印的完整链接（务必保留末尾的 `#token=...` 认证片段）。页面每 15 秒自动刷新一次，右上角可切换中英文；你可以按作业号、作业名或运行状态筛选列表，点击任意一行查看该任务的 CPU/GPU/内存请求以及记录下来的输入输出参数。

**数据来源说明**：监控器会合并两部分信息——一是从 Slurm 调度器查询当前账号设定时间范围内的作业状态，二是读取工作区内 `.connectio_slurm/` 下的提交元数据与 GUI 状态目录（若你把作业目录或状态目录放在别处，可分别用 `--job-dir` 和 `--state-dir` 指定）。对于直接手写 `sbatch` 或早期脚本提交的任务，列表中只展示调度层面的资源信息；若需追踪 LSD 或 Synful 训练过程中的损失曲线与权重保存进度，请直接查看对应训练输出目录中的日志。

## 2. 从 Python 提交四张切片的冒烟测试

为了确认“任务提交 → Slurm 调度 → 监控面板展示 → 结果落盘”整条链路畅通，可以在登录节点进入一个计算节点也能读写的共享目录，打开两个终端配合测试：第一个终端运行 `connectio-gui --workspace "$PWD"`，第二个终端在同一目录并激活装好转换依赖的 Python 环境（若集群使用非默认 CPU 分区，先设置 `CONNECTIO_CPU_PARTITION`），运行以下脚本：

{% include agent-smoke-job.md %}

脚本打印的第一行是刚分配的 Slurm 作业号，第二行是输出 Zarr 目录路径。拿到这两项后，按下面两步核对：
1. **核对监控记录**：在浏览器面板（或下方的只读 API）中找到该作业号，待状态变为 `COMPLETED`（短作业通常在几秒内完成）后，确认记录中的资源为 `1` 核 CPU、`2 GiB` 内存，且应用参数包含 `volumes/raw` 与体素间距 `[8, 8, 40]` nm。
2. **核对落盘数组**：用 `connectio.zarr_io` 打开第二行给出的 Zarr 路径，确认 `volumes/raw` 是一个形状为 `32 × 32 × 4`、轴序为 `XYZ`、类型为 `uint8` 的三维数组。

## 3. 通过只读 HTTP API 供脚本或大模型轮询

自动化脚本或大模型智能体可以复用同一个监控端口查询作业进度。为避免把访问凭据写入提示词或命令历史，请先将启动链接 `#token=` 后的令牌存入调用进程的环境变量 `CONNECTIO_MONITOR_TOKEN`，再发送带 Bearer 头部的 `GET` 请求：

```bash
curl -fsS -H "Authorization: Bearer ${CONNECTIO_MONITOR_TOKEN}" http://127.0.0.1:8765/api/jobs
curl -fsS -H "Authorization: Bearer ${CONNECTIO_MONITOR_TOKEN}" "http://127.0.0.1:8765/api/jobs/${JOB_ID}"
```

- **列表接口（`/api/jobs`）**：返回 `jobs` 数组以及布尔字段 `scheduler_unavailable`（当登录节点暂时连不上 Slurm 控制器时为 `true`，此时状态回退为本地已知的最近一次记录）。每条摘要包含字符串格式的 `id`、`name`、`state`、`source` 与提交时间 `submitted`。
- **详情接口（`/api/jobs/{job_id}`）**：将提交返回的作业号填入 `JOB_ID`，即可额外获取申请资源 `resources` 与运行参数 `parameters`。新版 ConnectIO CLI 与 Python 提交器会记录位置参数、命令行选项及显式传入的 JSON 配置；若 `parameters` 为 `null`，说明该作业未记录应用层参数，汇报时应标明“未知”而非报错。
- **轮询与状态码约定**：建议轮询间隔保持在 15 秒左右。返回 `HTTP 401` 表示令牌缺失或监控器重启后令牌已更新；返回 `HTTP 404` 表示当前工作区和设定时间范围内的调度记录中均不存在该作业号。
