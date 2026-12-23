---
layout: default
title: 囊泡分割
lang: zh
permalink: /zh/vesicle/
---

# 大小囊泡三维实例分割

`connectio-vesicle` 面向 `8 nm` 等体素、单通道 `uint8` 电镜体数据，提供**大囊泡**与**小囊泡**两条三维实例分割流程。两条流程既可独立运行，也可串联运行让大囊泡结果自动参与小囊泡的跨类别重叠去重。所有外部权重在推理前都会逐一核对包内固化的 SHA-256 清单（`connectio/vesicle_segmentation/models/default/sha256.json`）。

## 1. 安装依赖并校验外部权重

在安装有 PyTorch 与 `zarr<3` 的环境中安装囊泡模块可选依赖，并校验外部权重目录：

```bash
python -m pip install -e '.[vesicle-pytorch]'
connectio-vesicle verify --weights-dir /path/to/checkpoints/vesicle --backend local
```

`verify` 会逐一核对 6 个外部权重文件（`large.pt`、`hard.pt`、`hard_core.pt`、`direct2.pt`、`step40.pt` 与 `ranker.joblib`）的 SHA-256 摘要。由于 `ranker.joblib` 使用 Python 序列化存储随机森林，请务必只从可信目录加载经校验的文件。也可以在当前会话中设置 `CONNECTIO_VESICLE_WEIGHTS_DIR=/path/to/checkpoints/vesicle`。

**输入体数据要求**：
- 输入为三维 `uint8` 灰度体数据，体素间距须为 `8 × 8 × 8 nm` 等体素，支持 `XYZ` 或 `ZYX` 存储；
- `ZYX` 最小空间尺寸：大囊泡至少为 `9 × 65 × 65` 体素，小囊泡或联合模式（`both`）至少为 `64 × 64 × 64` 体素；
- 算法内部窗口、步长、halo 与原生 HDF5 结果统一采用 `ZYX` 轴序；通过 `run-config` 或 MCP 写出的 Zarr 标签会自动还原为原图的 `axes`、`resolution` 与 `offset`。

## 2. 生成配置、预检并在 Zarr 上运行

使用 `connectio-models configure --bundle vesicle` 生成包含绝对路径的 `vesicle.json`，先用 `inspect` 做只读预检，再用 `run-config` 一键执行大泡、小泡或联合分割：

```bash
connectio-models configure --bundle vesicle \
  --checkpoint-dir /path/to/checkpoints/vesicle --raw /path/to/raw.zarr \
  --output vesicle-results --config-dir runs/vesicle
connectio-vesicle inspect --config runs/vesicle/vesicle.json --backend local
connectio-vesicle run-config --config runs/vesicle/vesicle.json --mode both --profile g01 --device cuda
```

在默认 Slurm 后端下，`run-config`、`run` 与 `tile` 会自动申请 GPU 分区（传入 `--device cpu` 则改用 CPU）；若囊泡依赖安装在独立的 Conda 环境中，可通过环境变量 `CONNECTIO_VESICLE_ENV` 指定该环境名称。

每次运行请使用新的 `output_dir`。复制 Zarr 数据前会检查配置、输入几何信息、所需权重和输出目录。单独运行小囊泡分割时，可在 `vesicle.json` 中设置 `mode` 为 `small`，并将顶层字段 `large_h5` 指向已配准的 `large/final.h5`，用于排除与大囊泡重叠的小囊泡。配置内的相对路径以配置文件所在目录为准。也可在 `run-config --mode small` 后传入 `--large previous/large/final.h5`。联合模式自动使用本次生成的大囊泡标签。

预检和执行可以使用相同的覆盖参数。

```bash
connectio-vesicle inspect --config runs/vesicle/vesicle.json --mode small --large-h5 previous/large/final.h5 --backend local
connectio-vesicle run-config --config runs/vesicle/vesicle.json --mode small --large previous/large/final.h5 --zarr-format 3
```

两个命令均接受 `--large` 和 `--large-h5`。显式指定 `--mode large` 或 `--mode both` 时会忽略配置中的 `large_h5`。`large.halo` 按 ZYX 顺序至少为 `[8, 64, 64]`。标签按块导出，XYZ 输入也无需整卷转置。省略 `--zarr-format` 时可通过 `CONNECTIO_ZARR_FORMAT` 指定默认格式。

大囊泡文件中的 `label` 应为同一原始体积的 ZYX 整数标签。新版 Zarr 流程会记录原始存储路径与数据集。若旧结果只记录了临时 HDF5 输入，请使用原运行目录中的 `input_raw.h5`、数据集 `raw` 和当时的轴序。大小囊泡各自使用独立的计划，同一流程内的所有中间文件都必须与对应计划匹配。

### 小囊泡三种配置（Profile）对比

| Profile | 使用权重 | 适用场景 |
| --- | --- | --- |
| `g01`（默认） | `step40.pt` + `ranker.joblib` + `direct2.pt` | 优先降低误报并提升召回；借用 `direct2` 的前景与中心连续概率作为联合证据，不对两套二值掩膜直接取交集。 |
| `direct2` | `direct2.pt` | 复现旧全图单网络基线方法，不启用 51 维随机森林重排序。 |
| `s01` | `step40.pt` + `ranker.joblib` | 优先追求召回率（`rf_s01=0.30`），误报高于 `g01`。 |

### 精度、批量与存储

可在 `run-config` 上单独加 `--large-precision tf32` 或 `--small-batch 4`，覆盖本次运行的对应设置。实际配置保存在输出目录的 `settings.json`，原配置文件保持不变。在 ConnectIO 源码根目录运行 `python tools/verify_vesicle_parity.py 原版目录 新版目录`，可逐字节核对全局 HDF5 数组和 CSV，并检查实例数。工具忽略存储布局和计划 ID。

复现旧结果时，请保持设备、软件版本、cuDNN 设置、权重和批量一致。模型、滑窗步长、大囊泡四视图和实例筛选策略均保持不变。下表中的字段位于 `vesicle.json` 的 `settings` 内。单独供 HDF5 命令使用的配置文件则以 `large` 和 `small` 为顶层字段。

| 配置项 | 默认值 | 作用 |
| --- | --- | --- |
| `large.precision` | `"inherit"` | 沿用 PyTorch 的 cuDNN 设置。`"fp32"` 禁用 cuDNN 卷积的 TF32，`"tf32"` 允许兼容 GPU 使用 TF32。旧配置缺少该字段时沿用原设置。 |
| `large.batch` | `24` | 每批空间窗口数，默认仍计算四种视图。 |
| `small.batch` | `1` | G01 依次使用 Step40 和 Direct2。显存充足时可测试 `4`。CUDA 采用 FP16 自动混合精度，融合和小囊泡预测场仍用 FP32。 |

测试提速时复制一份配置，指定新的 `output_dir`，每次只改一项。精度或批量变化可能改变体素值、实例标签和数量。先在同一代表性区域逐体素核对 `final.h5` 标签并比较 CSV 判定。显式切换 cuDNN 策略在预测期间影响整个进程，并发使用不同策略时请分进程运行。

`run` 和 `run-config` 在分块间复用模型，将每块核心直接写入临时 HDF5，全部成功后生成 `merged.h5`，不保留单块文件。需要按块恢复时请使用下方分阶段命令。小囊泡预测场使用无压缩 float32 分块，G01 每体素占 32 字节，另需预留边缘填充和元数据空间。大囊泡 uint8 预测和标签继续无损压缩。

在同一张 A800 上，使用 E1Sp5D3 的 96 × 192 × 192（ZYX）区域，新旧版本均关闭 cuDNN TF32 时，默认流程与旧版（74a20f3）的分割结果逐字节一致。该样本中 G01 批量增至 4 后小囊泡数组保持一致。启用 TF32 后大囊泡总数不变，但有 212 个体素的前景归属改变。严格复现时请沿用原精度和批量。

### 软件与模型授权

模块改编自 [VesiclePy](https://github.com/PytorchConnectomics/VesiclePy) 和 [PyTorch Connectomics](https://github.com/PytorchConnectomics/pytorch_connectomics/tree/8f242a5a363c797e7dc63c07215518c1f01182fc)。再分发代码时请保留[模块内的 MIT 版权和许可声明](https://github.com/Happ1Hua/ConnectIO/blob/main/connectio/vesicle_segmentation/vesicle_pytorch/LICENSE)。上游方法见 [VesiclePy 论文](https://doi.org/10.1371/journal.pcbi.1013499)。六个外部模型文件须按各自条款取得授权，校验值仅用于核对文件身份。

## 3. 大体积分块 HDF5 与 Slurm 分阶段执行

处理整图或大体积数据时，先按块在 GPU 上完成滑窗推理，再将核心区物理拼接为全局概率/logits 体积并执行全局实例分割，避免跨块囊泡被重复编号或截断：

```bash
# 大囊泡分阶段流程
connectio-vesicle plan large input.h5 runs/L --key raw --axis zyx --weights-dir /path/to/checkpoints/vesicle
connectio-vesicle count runs/L
connectio-vesicle tile runs/L 0 --device cuda   # 依次运行 0 至 count-1（可用 Slurm 阵列并行）
connectio-vesicle finish runs/L --device cpu    # 依次执行 merge -> primary -> secondary

# 小囊泡分阶段流程（带大囊泡跨类别重叠去重）
connectio-vesicle plan small input.h5 runs/S --key raw --axis zyx \
  --large runs/L/final.h5 --weights-dir /path/to/checkpoints/vesicle
connectio-vesicle tile runs/S 0 --device cuda   # 依次运行 0 至 count-1
connectio-vesicle finish runs/S --device cpu    # 依次执行 merge -> decode -> classify -> overlap -> trim -> screen
```

后处理各阶段（`merge`、`primary`、`secondary`、`decode`、`classify`、`overlap`、`trim`、`screen`）也均支持单独按步调用，便于断点续跑。

## 4. 输出产物与核查方式

| 输出文件 / 数据集 | 说明 |
| --- | --- |
| `prediction.zarr/volumes/vesicles_large` | 对齐回原图 `axes`、`resolution` 与 `offset` 的 `uint32` 大囊泡实例标签（`run-config` 与 MCP 生成）。 |
| `prediction.zarr/volumes/vesicles_small` | 对齐回原图 `axes`、`resolution` 与 `offset` 的 `uint32` 小囊泡实例标签（`run-config` 与 MCP 生成）。 |
| `large/final.h5` 与 `large/secondary.csv` | 全局 `ZYX` `uint32` 大泡标签（实例总数请读根属性 `count`，不要把最大 ID 当作总数）及二次分水岭逐例拆分/保留/删除记录。 |
| `small/final.h5`、`small/quality.csv`、`small/instances.csv` | 全局 `ZYX` `uint32` 小泡标签（读根属性 `count`），通过 `seed_id` 关联候选质量、跨类重叠剔除（`> 0.30`）、两层灰度修边与最终筛选结果。 |

## 5. 通过受控 MCP 服务（`connectio-mcp`）调用

当 `connectio-mcp` 使用 `--checkpoints /path/to/checkpoints/upload`（其下包含 `vesicle/`）启动时，可通过 `process` 工具调用 `vesicle` 操作：

```json
{
  "operation": "vesicle",
  "parameters": {
    "source": "raw_8nm.zarr",
    "output": "vesicle-preview",
    "mode": "both",
    "profile": "g01"
  },
  "execute": false
}
```

预检（`execute=false`）会在写入任何文件前核验 `8 × 8 × 8 nm` 标定、`uint8` 数据类型、`2,097,152` 体素上限、最小窗口尺寸以及所需权重文件的 SHA-256 摘要。

## 6. 分别定量评估大囊泡与小囊泡

每份报告只评估一类囊泡。对联合分割结果执行两次评估，分别提供同类囊泡的完整人工实例标注。评估在 CPU 上只读访问已有标签，无需权重，每次写入新的输出目录。

```bash
connectio-vesicle evaluate --kind large --gt gt-large.h5 \
  --prediction results/large/final.h5 --output eval-large --backend local
connectio-vesicle evaluate --kind small --gt gt-small.h5 \
  --prediction results/small/final.h5 --output eval-small --backend local
```

两份三维整数标签应覆盖同一块完整标注的 8 nm 区域。0 表示背景，每个正整数代表一个实例，两份标签的 ID 无需相同。

- HDF5 默认读取 `label`，缺失元数据时按 ZYX、8 nm 和零偏移处理。轴序读取标签数据集的 `axis_order`。
- 使用 Zarr 时传入 `--gt gt.zarr --prediction results/prediction.zarr`。根据 `--kind` 默认读取 `volumes/vesicles_large` 或 `volumes/vesicles_small`。Zarr 要求 `resolution=[8,8,8]`，单位为 nm，且需声明或指定轴序。缺少偏移时按零处理。
- 可以通过 `--gt-dataset`、`--seg-dataset` 指定数据集，通过 `--gt-axes`、`--seg-axes` 指定轴序（`xyz` 或 `zyx`）。统一到 ZYX 后形状和偏移必须一致。

每份 `metrics.json` 报告前景 **Dice、IoU** 和实例级**精确率、召回率、F1、TP、FP、FN**。前景指标计入背景上的误检。实例评估在 IoU ≥ 0.5 的候选中最大化一对一匹配数量。可用 `--iou-threshold` 修改阈值，取值范围为 (0, 1]。分母为零的指标写为 JSON `null`。

使用 MCP 时，通过 `process` 在 CPU 上评估。路径相对于工作区，每份输入最多 2,097,152 个体素。`source` 指向人工标注，`mode` 指定类别。预检通过后设置 `execute=true` 写入报告。

```json
{
  "operation": "vesicle",
  "parameters": {
    "action": "evaluate",
    "mode": "small",
    "source": "gt-small.h5",
    "prediction": "results/small/final.h5",
    "output": "eval-small-mcp",
    "iou_threshold": 0.5
  },
  "execute": false
}
```

## 设计选择 · 为什么先全局合并预测，再执行实例分割与去重
{: #design-choice}

分块推理时每个块都带有仅用于提供上下文的 halo，但落盘时只保留互不重叠的核心区。分阶段执行时在 `merge` 阶段将核心概率或 logits 拼接回全局坐标。**切勿直接拼接各块独立生成的实例 ID**：跨越分块边界的囊泡会在邻块中被赋予不同 ID，或因残片过小被体积门槛误删。同样，当同时分割大小囊泡时，应先完成大囊泡二次分水岭，再把 `large/final.h5` 传入小囊泡流程，确保先执行整例重叠剔除（交集占比严格大于 `30%`），再做自适应背景灰度修边与最终体积/删除比例筛选。

## 技术资料

- [Vesicle instance segmentation / 囊泡实例分割参考](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-vesicle-segmentation/)
- [权重与推理配置]({{ "/zh/models/" | relative_url }})
