---
layout: default
title: 本机与 Slurm 执行
lang: zh
permalink: /zh/slurm/
---

# 在单机工作站与 Slurm 集群之间切换执行

ConnectIO 的命令行工具与 Python 计算函数共用同一套执行调度层：在**集群环境**下默认采用 `slurm` 后端（从登录节点调用时自动生成并提交 `sbatch` 作业，若当前进程已处于分配好的计算节点内则直接就地运行；一旦提交失败会原样返回调度器报错，绝不静默退回登录节点占满资源）；在**单机工作站**上，只需设置环境变量 `export CONNECTIO_EXECUTION_BACKEND=local`，所有计算函数就会在当前 Python 解释器内同步执行并直接返回结果。

你也可以针对单次调用临时切换后端：命令行传入 `--backend local` 或 `--backend slurm`，Python 函数传入 `backend="local"` 或 `backend="slurm"`（旧版脚本中的 `--no-slurm` 与 `slurm=False` 仍保持兼容）。所有提交到集群的作业均可在[作业监控页]({{ "/zh/gui/" | relative_url }})集中跟踪。

## 1. 站点分区、Conda 环境与单次资源覆盖

软件包内置了一套面向常见集群的命令行默认资源模板；首次在你的站点使用前，请通过环境变量或调用参数将其替换为所在集群的真实分区和环境名：

| 资源项 | CPU 任务默认值 | GPU 任务默认值 | 对应的站点环境变量 |
|---|---|---|---|
| 队列分区（`partition`） | `C64M512G` | `GPUA800` | `CONNECTIO_CPU_PARTITION`、`CONNECTIO_GPU_PARTITION` |
| CPU 核心数 | `8` | `7` | 通过 `slurm_options` / `--slurm-options` 覆盖 |
| 主机内存 | `60G` | 随 GPU 分区默认配比 | 通过 `slurm_options` / `--slurm-options` 覆盖 |
| GPU 卡数 | 无 | `1` | 通过 `slurm_options` / `--slurm-options` 覆盖 |
| 默认 Conda 环境 | `data_format_convert` | `lsd_pytorch` | `CONNECTIO_CONVERSION_ENV`、`CONNECTIO_SEGMENTATION_ENV`（兼容后备变量 `CONNECTIO_CPU_ENV`、`CONNECTIO_GPU_ENV`） |
| 作业时限（`time`） | `24:00:00` | `24:00:00` | 通过 `slurm_options` / `--slurm-options` 覆盖 |

如果集群上的 `conda.sh` 不在标准路径，可通过 `CONNECTIO_CONDA_SH` 指定激活脚本位置。在单次任务中调整时限、内存或运行目录时，Python 端传入 `slurm_options` 字典，命令行端传入 `--slurm-options '{"time":"04:00:00","mem":"60G"}'`：

```python
from connectio.conversion import tiff_stack_to_zarr

job = tiff_stack_to_zarr(
    "aligned", "raw.zarr", dataset_name="volumes/raw", resolution=(8, 8, 30),
    backend="slurm", slurm_options={"time": "04:00:00", "mem": "60G"},
)
print(job.job_id, job.directory)
```

`partition`、`account`、`qos`、`time`、`mem`、`gpus` 等字段会直接映射为调度器指令；若你改用 `mem_per_cpu`、`gpus_per_node` 或 `cpus_per_gpu` 等替代计费参数，提交器会自动剔除与之冲突的默认项。此外，还可通过 `job_dir` 自定义作业元数据目录、`cwd` 指定计算工作目录、`conda_env` 或 `python_executable` 锁定解释器——请确保计算节点能读写所有涉及的目录。

*受控对话入口补充*：若通过 `connectio-mcp` 让大模型客户端协助操作，服务端默认仅在本地 CPU 执行；只有管理员显式传入 `--allow-slurm`（GPU 任务还需同时传入 `--allow-gpu`）时才开放集群提交，并使用服务端预设的安全时限与配额（开发者可用 `connectio-run --catalog` 查看当前环境支持的全部入口与依赖版本）。

## 2. 轮询作业结果与排查失败日志

Python 提交函数返回的 `SlurmJob` 对象提供三项常用操作：
- `job.status()`：非阻塞查询当前调度状态字典；
- `job.result(timeout=3600)`：阻塞等待作业结束并返回函数结果（若计算节点抛出异常则在此处重抛；等待超时仅结束本地等待，不会杀死后台作业）；
- `job.cancel()`：调用 `scancel` 终止该作业（无 Python 返回值的转换函数直接把数据写入你指定的目标路径）。

当作业失败时，请进入 `job.directory` 打印出的作业目录依次查看 `stderr.log`、`stdout.log` 与 `status.json`（若在 `sbatch` 提交瞬间即被调度器拒绝，原因记录在 `submission_error.json` 中；神经元分割阶段任务还会在 `<run_dir>/<stage>/status.json` 保存阶段级摘要）。注意：Python 参数与返回值通过 `pickle` 在可信进程间传递，切勿将数 GB 的体素数组直接作为内存对象传参，而应始终保存在共享文件系统中按路径传递。

## 3. 配置神经元后处理的 Funke 并行 Worker 与 MongoDB

神经元分割中的超体素提取（`over-segmentation`）与图合并（`agglomeration`）依赖 `requirements-segmentation.txt` 中的 Daisy/Funke 组件及 MongoDB 协调分块状态，支持两种部署模式：

- **单作业内自动回环模式（最省心，默认本地多进程）**：当未指定外部数据库时，阶段脚本会在当前计算节点自动启动一个仅监听回环地址的临时 `mongod`（只要 `mongod` 在 `PATH` 中，或通过环境变量 `CONNECTIO_MONGOD` / 配置项 `_connectio.mongod` 指定二进制路径即可），此时 `_connectio.worker_backend` **自动默认为 `"local"`**，由 `num_workers` 控制该作业配额内的并行进程数。
- **跨节点分布式 Worker 模式**：当体积巨大、需要由主调度进程向 Slurm 额外派生多节点 worker 时，必须提供所有计算节点均可达且启用了密码认证的外部 MongoDB（通过 `_connectio.mongodb_uri` 或环境变量 `CONNECTIO_MONGODB_URI` 传入，切勿在公开配置中硬编码密码），并通过 `queue` 与 `_connectio.worker_slurm_options` 配置子 worker 资源。前后阶段必须沿用同一 `db_name` 与持久化目录；各分块 worker 的独立标准输出与报错日志保存在 `.extract_fragments_blockwise/` 与 `.agglomerate_blockwise/` 下。

## 4. 在本地或计算节点启动 Neuroglancer 在线查看器

在单机工作站或已建立图形转发的节点上，可直接以本地模式打开 Zarr、HDF5、Precomputed 或突触叠加视图，无需依赖源码目录中的旧式 Shell 脚本：

```bash
connectio-view --backend local --viewer-type zarr \
  --zarr-path /data/raw.zarr --datasets volumes/raw
```

在集群登录节点去掉 `--backend local` 运行时，`connectio-view`（或 Python 的 `launch_neuroglancer`）会向计算节点提交限时查看器作业，自动在终端跟随日志并打印访问地址与一键 SSH 端口转发命令（可通过 `--login-host` 与 `--local-port` 定制本机端口）：
1. **建立本机 SSH 隧道**：Linux / macOS 用户直接复制终端打印的 `LOCAL_TUNNEL_POSIX`（`ssh -F /dev/null -N ...`），Windows 用户复制 `LOCAL_TUNNEL`（`ssh -F NUL -N ...`）在个人电脑终端执行（`-F` 参数可避免个人 `~/.ssh/config` 中的额外转发干扰端口），随后在浏览器打开 `LOCAL_URL` 即可按需流式浏览大体积数据。
2. **结束浏览并释放计算节点**：看完数据后，先在个人电脑的隧道终端按 `Ctrl+C` 断开转发，再在登录节点运行 `connectio-view` 的终端按 `Ctrl+C` 自动取消该查看器 Slurm 作业（若调度器查询暂时超时，启动器会打印出作业号方便你稍后手动 `scancel`；Python 脚本中若传入 `launch_neuroglancer(..., wait=False)` 则会立即返回供自行管理的 `SlurmJob`，底层 `view_*` 函数也继续支持在当前进程内直接构造本地 viewer 对象）。更多针对 HDF5、Precomputed 与突触 CSV 叠加的可视化脚本详见[教程脚本速查]({{ "/zh/modules/" | relative_url }})。

## 技术资料

- [ConnectIO local and Slurm execution 模块参考](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-execution/)
