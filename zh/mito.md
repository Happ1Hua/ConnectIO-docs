---
layout: default
title: 线粒体分割
lang: zh
permalink: /zh/mito/
---

# 用 Mito 完成线粒体实例分割

`connectio-mito` 使用包内自带的联合微调模型为每个线粒体分配全局唯一的整数实例 ID。整个流程遵循**“重采样到模型标准网格 → 预测前景与轮廓概率 → 种子分水岭切分实例 → 还原回原始采集网格”**的四步闭环：概率图与分水岭中间结果保存在 `30 × 8 × 8 nm`（`ZYX`）的模型网格上，而最终用来叠回电镜原图校对或统计体积的产物则是自动对齐回原图网格的 **`native.zarr/volumes/mitochondria`**。

## 1. 生成推理配置并预检输入几何

在装好 `.[mito-pytorch]` 的环境中，可以使用 `connectio-models configure` 基于包内自带的 `mito-joint` 权重一键生成含绝对路径的配置文件，并立即用 `inspect` 校验权重完整性与空间标定：

```bash
connectio-models configure --bundle mito-joint \
  --checkpoint-dir connectio/mito_segmentation/models --raw /path/to/raw.zarr \
  --output mito-results --config-dir runs/mito
connectio-mito inspect --config runs/mito/mito.json
```

**原图输入要求**：
- 原图应为三维 `uint8` 数组，横向（`XY`）分辨率为 `8 nm`，磁盘存储既可以是 `XYZ` 也可以是 `ZYX`；
- 数组元数据中的 `resolution` 与 `offset` 必须按该数组实际轴序以纳米（`nm`）为单位填写（若旧数组缺少 `axes` 属性，可在生成的 `mito.json` 中显式补充 `"axes": "xyz"` 或 `"axes": "zyx"`）。
- `inspect` 会清晰打印出原图轴序与模型内部网格的换算关系：例如一份 `XYZ` 间距为 `[8, 8, 12] nm` 的原图，读入内部 `ZYX` 视图后为 `[12, 8, 8] nm`，随后在 `prepare` 阶段会自动沿 `Z` 轴重采样至模型训练所用的 `30 × 8 × 8 nm` 网格。

## 2. 按步执行预测、分水岭与原网格还原

命令行默认将每一步提交为 Slurm 作业（请等上一步完成后再提交下一步；在工作站本地运行可加 `--backend local`，或直接用 `connectio-mito run` 在单次作业配额内连续跑完四步）：

```bash
connectio-mito prepare --config runs/mito/mito.json
connectio-mito predict --config runs/mito/mito.json --device cuda
connectio-mito segment --config runs/mito/mito.json --memory-gib 192
connectio-mito restore --config runs/mito/mito.json
```

**注意 `segment` 阶段的主机内存预算**：`predict` 可使用 GPU 分块并行加速，而 `segment` 执行的是保证跨块 ID 连续的全局 CPU 种子分水岭，主机峰值内存下限按**模型网格每体素约 64 字节**估算。提交 Slurm 作业时请先申请充裕的物理内存，再用 `--memory-gib` 设定程序内部的预检保护阈值（内存不足时会在分配大数组前提前报错，避免被系统 OOM 强杀）。

四步产出的目录结构与核查重点如下：

| 输出数组路径 | 所处网格与核查重点 |
| --- | --- |
| `prepared.zarr/volumes/raw` | 重采样到 `30×8×8 nm` 模型网格上的 `ZYX` 灰度图，检查切片清晰度与对比度。 |
| `prediction.zarr/volumes/probabilities` | 模型网格上的双通道概率图 `[2, Z, Y, X]`（第 0 通道为线粒体前景，第 1 通道为实例边界轮廓，`uint8` 值 `255` 代表概率 `1.0`）。 |
| `instances.zarr/volumes/mitochondria` | 模型网格上经种子分水岭切分出的 `uint32` 实例标签。 |
| `native.zarr/volumes/mitochondria` | **最终交付产物**：通过最近邻插值精确还原回原图轴序、形状、`resolution` 与物理 `offset` 的实例标签，可直接叠回原图。 |

*局部试跑与中断恢复*：若只想先试算少量图块验证耗时，可运行 `predict --max-blocks N`，确认无误后保持配置不变、去掉 `--max-blocks` 重跑即可自动续算剩余图块；若 `prepare` 或 `segment` 中途被外部中断，请先检查输出目录下的 `.partial.zarr` 暂存状态后再重试。

## 3. 默认推理与分水岭核心参数参考

| 参数项 | 默认配置与工程含义 |
| --- | --- |
| `inference.input_shape` | `[17, 257, 257]`（`ZYX` 体素），网络采用等尺寸输入输出架构。 |
| `inference.stride` | `[8, 128, 128]`，滑窗步长（不得大于 `input_shape`，以保证重叠拼接无空洞）。 |
| `inference.block_shape` | `[64, 512, 512]`，每次在内存中高斯融合并落盘的大块尺寸，直接控制推理内存峰值。 |
| `inference.padding` | `[4, 64, 64]`，整个体积外围的反射填充宽度，消除边缘切片伪影。 |
| `inference.batch_size` / `tta` | 默认 `batch_size=1`；`tta=4` 开启 `XY` 平面翻转测试时增强（设为 `1` 则关闭增强提速）。 |
| 灰度标准化与高斯拼接 | 输入按 `(uint8 / 255 - 0.5) / 0.5` 归一化；重叠区按 `sigma=0.2, floor=1e-4` 高斯加权融合后量化为 `uint8`。 |
| 种子分水岭阈值 | `thres1=0.85`、`thres2=0.6`、`thres3=0.8`、最小体积过滤 `thres_small=1024`、种子体积下限 `seed_thres=32`。 |

## 4. 用自有实例标注微调与留出集评估

若需在新物种样本上微调模型，请复制 `connectio/mito_segmentation/configs/training/joint.json`，为每个标注子块分别填写配对的原图与整数实例标签路径（不同标注块内部即使出现相同的正整数 ID 也互不干扰，因此请按子块分开存放）。`train_z` 与 `val_z` 切片区间按重采样后的**模型网格 Z 层号**指定；若标注数组与原图轴序不同，可单独配置 `labels_axes`（两者仍须覆盖同一物理空间范围）：

```bash
connectio-mito prepare-training --config my-training.json
connectio-mito train --config my-training.json --device cuda \
  --init-checkpoint connectio/mito_segmentation/models/joint/spider_fibsem_mito_v1.pt
connectio-mito train --config my-training.json --device cuda \
  --resume /path/to/new-mito-training/train/mito_1000.pt
```

首次基于预训练权重启动新训练时使用 `--init-checkpoint`（仅加载网络权重）；若训练中断后在同一实验内继续，则改用 `--resume` 指向保存了优化器动量与随机数状态的原生 checkpoint。在带有真实物理原点的留出测试块（Holdout ROI）上量化评估平均精度（AP）时，运行：

```bash
connectio-mito evaluate --config runs/mito/mito.json \
  --gt-file /path/to/holdout.zarr --gt-dataset volumes/mito_segmentation \
  --prediction-file /path/to/holdout-output/native.zarr --memory-gib 16
```

## 5. 内置权重的训练来源与校验和溯源

包内随附的 `spider_fibsem_mito_v1.pt`（SHA-256 为 `b153d123e82fbe26346724c1a8cf82046445163c19ea0f5ae39676e042d8ef79`）来自 `digspider` 与 `E1Sp5D3` 两组标注数据的 5,000 步联合微调（每个标注块在模型网格上的 `Z [0, 70)` 用于训练、`Z [86, 107)` 作为隔离验证区），最终依据两组验证区等权平均的 `AP75` 选定第 2,000 步权重：

| 验证集名称 | AP | AP50 | AP75 |
| --- | ---: | ---: | ---: |
| `digspider` | 0.349222 | 0.445545 | 0.445545 |
| `E1Sp5D3` | 0.534018 | 0.745403 | 0.571465 |
| **等权平均** | **0.441620** | **0.595474** | **0.508505** |

完整资产清单与参考网络数值一致性记录位于 `connectio/mito_segmentation/models/joint/`。如果你持有原始训练归档包（`.pth.tar`）并希望复现权重转换过程，可传入预期来源哈希执行确定性转换：

```bash
connectio-mito convert \
  --source-checkpoint /path/to/selected_checkpoint.pth.tar \
  --output-checkpoint /path/to/new/spider_fibsem_mito_v1.pt --bundle mito-joint \
  --expected-sha256 34420077f8b2ce133ef3b477c7f77bf32c2b5071e4c74e321aa99912baf1b7d3
```

## 设计选择 · 在哪个网格上复核分割结果
{: #design-choice}

两个网格在排查问题时分工不同：**当你想弄清线粒体为什么漏检或粘连时，请打开模型网格**（对比 `prediction.zarr` 中的前景/轮廓双通道概率图与 `instances.zarr` 的分水岭结果），一眼就能分清是神经网络本身没认出线粒体（前景概率低）、边界轮廓没封口（导致两个线粒体合二为一），还是分水岭的最小体积阈值过滤掉了小颗粒；**当你需要对照电镜精细超微结构或与神经元、突触图层叠加时，则始终打开原图网格上的 `native.zarr/volumes/mitochondria`**。注意最近邻还原虽然完整保留了实例 ID 且对齐了更细的原始 Z 层间距，但实例在 Z 轴上的真实分辨粒度依然取决于 `30 nm` 的模型推理网格。

## 技术资料

- [Mitochondrial instance segmentation / 线粒体实例分割参考](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-mito-segmentation/)
- [Joint digspider + E1Sp5D3 Mito 权重资产说明](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-mito-segmentation-models-joint/)
