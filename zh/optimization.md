---
layout: default
title: 内存与续跑
lang: zh
permalink: /zh/optimization/
---

# 内存预算控制与中断后安全续跑

大体积三维电镜任务遇到中途退出时，第一步永远是打开作业目录中的 `stderr.log` 与 `status.json` 确认**停在哪一步、因为什么停**：主机内存溢出（OOM）、GPU 显存不足、临时磁盘写满，或是到达了 Slurm 作业时限，各自对应完全不同的调优旋钮。调参时请保留原配置文件，并在同一块小 ROI 上做前后耗时与结果对比。

## 1. 训练中断恢复（`--resume`）与迁移初始化（`--init-checkpoint`）

在 LSD/ACRLSD、Mito 与 Synful 训练中，命令行严格区分两种加载权重的方式：
- **接续同一次被中断的训练（`--resume`）**：原生训练目录定期保存的 checkpoint 内除了网络参数外，还完整记录了优化器动量、随机数生成器状态、下一个采样步编号、输入数据签名（Synful 还包含混合精度 `GradScaler` 状态）。只要训练期间原图、标签、监督掩膜与训练/验证区划分保持未变，传 `--resume` 即可从断点精确往下跑。
- **用预训练权重开启新实验（`--init-checkpoint`）**：如果你手里是发布的纯推理权重，或是修改了采样规则/数据集划分，请指定**全新的训练输出目录**并用 `--init-checkpoint` 仅加载模型参数、重置优化器状态：

```bash
connectio-lsd-train lsd --config train.json --iterations 100 --init-checkpoint legacy.pt
connectio-synful train --config synful.json --steps 100 --init-checkpoint legacy.pt
```

如需在调试阶段排查数值波动，可在配置中设置 `"deterministic": true` 启用 PyTorch 确定性算子（跨不同型号 GPU、CUDA 驱动或软件版本时仍可能存在细微浮点差异）。

## 2. 控制大体积重采样的主机内存与断电恢复

对数百 GB 的三维数组做重采样时，通过限制分块缓冲区大小、并发线程数与待处理队列长度，可以把主机内存稳稳控制在固定预算内：

```python
from connectio.processing import resample_zarr

job = resample_zarr(
    "volume.zarr", "volumes/raw", scale_factors=(0.5, 0.5, 1.0),
    output_dataset_name="volumes/raw_half", output_block_shape=(64, 64, 32),
    num_workers=2, max_pending=2, memory_mb=256,
)
```

- **内存计算与余量**：`memory_mb`（默认 `256 MiB`）约束重采样核心工作缓冲区，配合 `output_block_shape`、`num_workers` 与 `max_pending` 共同决定同一时刻驻留内存的数据块数量；申请 Slurm 作业内存时，请额外为底层压缩块解码缓存与 Python 进程自身留出余量。
- **标签保真与原子替换日志**：重采样整数分割标签（包括稀疏 `uint64` 大编号）时务必设置 `interpolation="nearest"`。重采样器会先把新数组完整写入暂存路径，全部校验通过后再发布到目标位置；即使在最终发布切换瞬间遭遇进程中断，同目录下留存的 `.resample-journal.json` 恢复日志也会引导下一次调用安全收尾，避免留下半截损坏数组。

## 3. 为超大体积分割评估指定充裕的临时磁盘

在数十亿体素规模上对比预测分割与真值标注时，若在内存中直接维护全量标签共现矩阵极易耗尽 RAM。`connectio-lsd-evaluate` 采用分块流式扫描并将标签对频次溢出暂存到磁盘上的 SQLite 计数表中：

```bash
connectio-lsd-evaluate GT.zarr labels RESULT.zarr segmentation \
  --gt-axes xyz --seg-axes xyz --memory-mb 128 \
  --temporary-dir /scratch/tmp --output evaluation.json
```

当计算节点的默认 `/tmp` 较小（或挂载在内存盘 `tmpfs` 上）时，请务必将 `--temporary-dir` 指向空间充裕的本地高速盘或共享暂存目录。输出的 `evaluation.json` 会一并记录本次实际采用的分块尺寸与内存预算（注意两份非负整数标签须具有一致的轴序、体素间距和对齐的物理网格，VOI 与 Rand 仅在真值非零的前景体素上统计）。

## 4. 调优分块 GPU 推理吞吐量与显存/内存占用

LSD/ACRLSD（写在推理 JSON 顶层）与 Synful（写在 JSON 的 `inference` 字段内）提供了一致的流水线并发与精度控制参数：

```json
{
  "batch_size": 1,
  "read_workers": 2,
  "prefetch_blocks": 2,
  "write_queue": 2,
  "amp": false,
  "amp_dtype": "float16"
}
```

- **主机内存紧张时**：优先下调 `prefetch_blocks`（预读块数）和 `write_queue`（待落盘队列长度），因为它们都按完整三维分块或批次占用主机缓冲区。
- **GPU 显存紧张时**：保持 `"batch_size": 1`，并选用满足网络池化步长约束的较小输入图块。
- **单节点多卡并行**：可在 `devices` 中填入互不重复的设备列表（如 `["cuda:0", "cuda:1"]`），由单个协调进程统一分发图块并串行管理落盘清单，避免多进程抢写同一输出容器。
- **性能剖析与混合精度（AMP）**：可通过 LSD 的 `--profile timing.json` 或 Synful 的 `inference.profile_file` 导出读、算、写各阶段耗时（流水线异步重叠时三项之和会大于总墙钟时间）；启用 `"amp": true`（配合 `"float16"` 或 `"bfloat16"`）提速前，请先在同一测试 ROI 上写入独立输出目录，对比全精度与混合精度对下游分水岭合并或突触提取有无实质影响。

## 5. 部分推理结果的安全续算条件

为了杜绝“换了输入或换了权重却误把新结果拼进旧数组”的静默数据污染，LSD、Mito 与 Synful 在每次写入预测输出时都会记录完整的**输入签名与已完成分块清单**（例如 Synful 会在 `prediction.sqlite` 中同时锁定原图修订标识、权重哈希、配置摘要、空间几何以及每一个已完成概率块与向量块的状态；目录型 Zarr 依据元数据校验修订，单文件 HDF5 还会校验文件大小与修改时间戳）。

因此：
- **继续未跑完的同一次推理**：不要复制、重打包或原地改动源数据，直接用原路径和完全一致的配置文件重新提交，程序会自动跳过已完成分块；
- **发现已完成块缺失或更换了任何参数**：请完整保留旧输出目录以便排查，并为新运行指定一个全新的输出路径（跨版本接续 26.11.02 之前的历史实验目录请先查阅[升级与恢复]({{ "/zh/audit/" | relative_url }})）。

## 限量测试吞吐和恢复

在计算节点的代码仓库根目录运行[裁剪脚本](https://github.com/Happ1Hua/ConnectIO/blob/main/tools/benchmark_crop.py)或 [Synful 脚本](https://github.com/Happ1Hua/ConnectIO/blob/main/tools/benchmark_synful.py)。前者逐体素核验输出，后者比较连续预测与受控停止后新进程恢复的结果。先按数据检查固定的区域和轴序，并使用新输出目录。

```bash
PYTHONPATH=. python tools/benchmark_crop.py INPUT_XYZ.zarr NEW_CROP_DIR
PYTHONPATH=. python tools/benchmark_synful.py INPUT_ZYX.zarr PAIRED.pt NEW_RUN_DIR --device cuda
```

报告区分函数总耗时和流水线耗时。吞吐按不重复的输出体素计算，内存取进程峰值 RSS，显存分别报告 PyTorch 分配与预留峰值。恢复验证检查已提交的块未被改写，并逐一比对同一设备上两种预测场的摘要。
