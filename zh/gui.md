---
layout: default
title: 作业监控
lang: zh
permalink: /zh/gui/
---

# 查看已提交作业

在登录节点启动监控页，把工作目录指向提交作业时使用的目录。

```bash
connectio-gui --workspace /path/to/project
```

默认从当前时刻回溯两个自然月。遇到短月时，起始日期取该月最后一天。启动时可用 `--history-days 90` 改查最近 90 天。列表接口的 `history_days` 默认为 null，自定义时为指定的正整数。工作区保留的提交记录不受时间窗口影响。集群的记账保留期与作业运行时限仍由调度系统决定。

在自己的电脑上运行 `ssh -N -L 8765:127.0.0.1:8765 USER@GUI_HOST`，打开服务打印的完整链接，保留其中的 token。按作业号、名称或状态筛选，点选作业即可查看状态、申请的资源和已记录的运行参数。页面每 15 秒刷新一次，右上角可切换中英文。

监控页从 Slurm 查询本账号近两个月的作业，还会读取工作区内保留的 `.connectio_slurm` 提交记录与 GUI 运行记录。自定义作业目录用 `--job-dir /path/to/jobs` 指定，自定义 GUI 记录目录用 `--state-dir` 指定。旧版 CLI 与直接通过 sbatch 提交的作业可能只有调度参数。查看 LSD 或 Synful 的训练损失和 checkpoint，请打开对应训练输出目录。

## 从 Python 提交四张切片的测试作业

在登录节点进入一个可写的共享目录。在一个终端运行 `connectio-gui --workspace "$PWD"`，再从第二个终端的同一目录运行下面的示例。Python 环境需装好转换依赖，并能从计算节点访问。如果集群使用其他 CPU 分区，在提交终端设置 `CONNECTIO_CPU_PARTITION`。

{% include agent-smoke-job.md %}

输出第一行是 Slurm 作业号。用它查询下方只读 API，并在浏览器中选中同一个编号。完成后，核对状态 `COMPLETED`、1 个 CPU、2 GiB 内存、数据集 `volumes/raw` 和体素间距 `[8, 8, 40]` nm。第二行给出 Zarr 输出路径；其中应有一个 `32 × 32 × 4` 的 XYZ 数组，类型为 `uint8`。短作业可能在两次查询之间完成。

## 从大模型工具读取作业状态

工具与浏览器使用同一服务地址。将启动链接中 `#token=` 后的值放入调用进程的环境变量 `CONNECTIO_MONITOR_TOKEN`，避免写入提示词或日志。接口接受 GET 请求。

```bash
curl -fsS -H "Authorization: Bearer ${CONNECTIO_MONITOR_TOKEN}" http://127.0.0.1:8765/api/jobs
curl -fsS -H "Authorization: Bearer ${CONNECTIO_MONITOR_TOKEN}" "http://127.0.0.1:8765/api/jobs/${JOB_ID}"
```

将提交工具返回的 Slurm 作业号作为 `JOB_ID`。列表返回 `jobs` 和 `scheduler_unavailable`。每条记录包含字符串作业号 `id`、名称 `name`、状态 `state`、来源 `source` 和提交时间 `submitted`。详情增加资源 `resources` 和运行参数 `parameters`。参数为 `null` 表示没有可读取的应用参数。新版 ConnectIO 命令行记录可以包含位置参数、选项和显式指定的 JSON 配置。

建议每 15 秒查询一次。HTTP 401 表示 token 缺失或已失效，404 表示该作业号超出当前可查询的记录。调度器不可用时，本地记录反映最近一次已知状态。关闭监控器后，作业继续运行。
