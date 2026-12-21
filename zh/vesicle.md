---
layout: default
title: 囊泡分割
lang: zh
permalink: /zh/vesicle/
---

# 大小囊泡三维实例分割

`connectio-vesicle` 面向 `8 nm` 等体素、单通道 `uint8` 电镜体数据，提供**大囊泡**与**小囊泡**两条三维实例分割流程。两条流程既可独立运行，也可串联运行让大囊泡结果自动参与小囊泡的跨类别重叠去重。所有外部权重在计算前都会逐一核对包内固化的 SHA-256 清单（`connectio/vesicle_segmentation/models/default/sha256.json`）。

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

### 小囊泡三种配置（Profile）对比

| Profile | 使用权重 | 适用场景 |
| --- | --- | --- |
| `g01`（默认） | `step40.pt` + `ranker.joblib` + `direct2.pt` | 优先降低误报并提升召回；借用 `direct2` 的前景与中心连续概率作为联合证据，不对两套二值掩膜直接取交集。 |
| `direct2` | `direct2.pt` | 复现旧全图单网络基线方法，不启用 51 维随机森林重排序。 |
| `s01` | `step40.pt` + `ranker.joblib` | 优先追求召回率（`rf_s01=0.30`），误报高于 `g01`。 |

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

## 设计选择 · 为什么先全局合并预测，再执行实例分割与去重
{: #design-choice}

分块推理时每个块都带有仅用于提供上下文的 halo，但落盘时只保留互不重叠的核心区，并在 `merge` 阶段将核心概率或 logits 拼接回全局坐标。**切勿直接拼接各块独立生成的实例 ID**：跨越分块边界的囊泡会在邻块中被赋予不同 ID，或因残片过小被体积门槛误删。同样，当同时分割大小囊泡时，应先完成大囊泡二次分水岭，再把 `large/final.h5` 传入小囊泡流程，确保先执行整例重叠剔除（交集占比严格大于 `30%`），再做自适应背景灰度修边与最终体积/删除比例筛选。

## 技术资料

- [Vesicle instance segmentation / 囊泡实例分割参考](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-vesicle-segmentation/)
- [权重与推理配置]({{ "/zh/models/" | relative_url }})
