---
layout: default
title: 突触检测
lang: zh
permalink: /zh/synful/
---

# 检测突触位点与前后端配对

Synful 直接从电镜灰度原图中联合预测两项物理量：**突触后位点（postsynaptic site）响应概率场**，以及从每个突触后位点指向对应**突触前伙伴（presynaptic partner）的纳米位移向量场**。因此，你最终在三维查看器中复核并导出的不是孤立的体素掩膜，而是一对对有向的“突触前 → 突触后”空间坐标对；手头如果已有神经元实例分割，还可以在提取后进一步剔除落在同一个神经元内部的自连接误检及近距离重复点。

## 在 MCP 预览中替换突触检测器

沿用操作名 `synful`，省略 `detector` 时运行原有的 Synful E1Sp5D3。先调用 `operations(operation="synful")` 查看管理员登记的模型、体素尺寸及标签要求。没有登记替代模型时只能选择 Synful。`demo` 预设和大体积分块命令 `connectio-synful` 继续使用原模型。

以[小鼠视觉皮层 MICrONS 研究](https://doi.org/10.1038/s41586-025-08790-w)为例，其方法分别检测突触间隙和指派前后伙伴。接入时需要将这两个步骤封装为能输出有向配对的模型。单独的间隙掩膜无法确定伙伴。以下 `mouse-pairs` 只是本地适配器的示例名，ConnectIO 未随包提供 MICrONS 权重，也未验证其在小鼠上的准确率。换用模型后应以目标数据的标注区域验证。

### 管理员登记模型

核对授权和模型来源，将经审查的完整 TorchScript 模型 `mouse-pairs.pt` 与 `registry.json` 放到工作区之外的独立可信目录。TorchScript 文件具有执行代码的能力，哈希只能保证加载的是已审查的文件。该目录应对客户端只读，使用 Slurm 时还需在计算节点上可读。

```json
{
  "mouse-pairs": {
    "sha256": "REPLACE_WITH_SHA256",
    "resolution_zyx_nm": [40, 4, 4],
    "requires_labels": true
  }
}
```

用 `sha256sum mouse-pairs.pt` 得到的 64 位小写十六进制摘要替换占位符，按实际模型填写 ZYX 采样间距。标识以小写字母开头，最多 63 个字符，可含小写字母、数字、下划线和连字符。`synful` 为保留名称。变更登记表后重启服务。

```bash
connectio-mcp --workspace /data/preview --synapse-registry /trusted/detectors/registry.json --checkpoints /trusted/checkpoints
```

### 预检、运行和复核

使用已安装 Synful 依赖的环境。确认模型已登记后，将以下参数传给 `process`。核对预检结果，再把 `execute` 改成 `true`。每次执行都使用新的顶层输出目录。客户端不能传入权重路径、导入语句或命令。

```json
{
  "operation": "synful",
  "parameters": {
    "source": "raw.zarr",
    "output": "mouse-review",
    "detector": "mouse-pairs",
    "segmentation": "labels.zarr"
  },
  "execute": false
}
```

- 输入是 `volumes/raw` 中的三维 uint8 数组，最多 2,097,152 个体素。须标明 XYZ 或 ZYX 轴序、纳米单位和正数体素尺寸，偏移默认为零。仅在 `requires_labels=true` 时用 `segmentation` 提供另一 Zarr 路径，其中 `volumes/segmentation` 必须与原图网格一致。
- 模型接口为 `forward(raw)` 或 `forward(raw, labels)`，均接收无批次维的 ZYX 张量。原图保留 uint8 原值，标签为非负 int64。归一化、候选提取和前后伙伴指派由适配器完成。
- 返回单个 `[N,7]` 浮点张量，每行为 `[pre_z, pre_y, pre_x, post_z, post_y, post_x, probability]`。两个端点须为区域内不同的局部整数体素索引，概率在 [0,1] 内。允许空结果、共享同一突触前位点的多条记录，最多 100,000 对。
- 预检核对几何信息、SHA-256 和函数签名。正式运行再次核验模型，校验结果后写入新目录。`03.synapses.csv` 与 `synapses/synapses.npz` 存储全局纳米坐标，`06.synapses.nml` 使用以裁块原点为基准的 XYZ 体素坐标，适合叠加到裁块。`export_report.json` 记录摘要、标定和原点。可将 NPZ 的 `positions` 与同一 ZYX 纳米坐标系的真值传给 `partner_metrics`。原 Synful 流程的稠密场、阈值重提取及断点记录仅适用于原流程。

## 1. 先在可人工复核的小区域（ROI）上运行推理

首先按[权重与推理配置]({{ "/zh/models/" | relative_url }})基于配对权重生成 `runs/synful/synful.json`，并运行 `connectio-synful inspect --config runs/synful/synful.json --inference-only` 预检网络网格与标定。

**输入轴序与物理标定前提**：
- 原生 `connectio-synful` 命令行要求输入的普通 Zarr 或 HDF5 原图按三维 **`ZYX`** 顺序存储，`resolution` 与 `offset` 同样按 `ZYX` 纳米（`nm`）填写（配置文件中的相对路径均相对于运行命令时的当前工作目录解析）。
- 如果你的原图是由 `tiff_stack_to_zarr` 等生成的 `XYZ` 容器，请先核实轴序（WEBKNOSSOS 数据集与跨轴视图规则见 [Zarr 格式与坐标]({{ "/zh/zarr/" | relative_url }})；若通过 `connectio-mcp` 的 `synful` 工具调用小体积预览，适配器会自动把 `XYZ` 原图转为带准确物理原点的 `ZYX` 推理副本）。

正式跑全卷之前，先选一块能与体素网格整除对齐的纳米级 ROI 提交 GPU 推理（登录节点默认提交 Slurm；工作站本地运行请加 `--backend local`）：

```bash
connectio-synful predict --config runs/synful/synful.json --device cuda \
  --roi-offset-nm 0 0 0 --roi-shape-nm 512 1024 1024 \
  --output-dir synful-results/roi-check
```

运行完成后，输出目录下会生成 `prediction.zarr` 与分块完成账本 `prediction.sqlite`：其中 `volumes/pred_syn_indicator` 保存突触后响应场，`volumes/pred_partner_vectors` 保存以纳米为单位的三维指向向量场（均为 `float32`）。若只想先测试读写和显存占用，可追加 `--max-blocks 1` 试算单块，确认正常后保持同一份配置、ROI 和 `--output-dir` 重跑即可续算至全部完成；一旦修改了权重、分块尺寸或原图路径，请务必换用全新的 `--output-dir`。

## 2. 从预测场提取突触对并在 Neuroglancer / WEBKNOSSOS 中复核

推理阶段与候选点提取阶段是完全解耦的——只要保留好 `prediction.zarr` 与同目录下的 `prediction.sqlite`，你就可以反复调整提取方法和阈值而无需重跑 GPU。若需导出 WEBKNOSSOS 骨架，请先把配置中的 `export.dataset` 填为目标 WEBKNOSSOS 数据集名称，然后指向刚才的预测目录执行 `extract`：

```bash
connectio-synful extract --config runs/synful/synful.json \
  --output-dir synful-results/roi-check
```

提取器在读取预测场前会严格核验 `prediction.sqlite` 清单与已完成分块，并将反推得到的突触前坐标按源体素网格对齐舍入（若想对比多套提取参数而不覆盖旧表，只需在 JSON 中把 `extraction.output_dir` 指向新的子目录，命令行的 `--output-dir` 仍指向原预测目录）。

**输出产物与可视化核对方式**：
- **候选归档与纳米配对表**：`synapses.npz` 保存原始候选 ID、得分与两端坐标（`cc`/`nms` 默认位于 `synapses/`，`cc-global` 默认位于 `synapses_global_cc/`）。导出的 **`03.synapses.csv`** 在表头明确标出了两端物理纳米坐标（`pre_z_nm`、`pre_y_nm`、`pre_x_nm` 至 `post_z_nm`、`post_y_nm`、`post_x_nm`），既可直接通过 `connectio-view --viewer-type synapses`（或 Python 的 `view_synapses`）叠加在原图 Zarr 上于 Neuroglancer 中直观检查，也可交给统计脚本处理。
- **WEBKNOSSOS 有向骨架（`06.synapses.nml`）**：文件中每棵独立骨架树（thing）对应一对突触，包含两个节点和一条连接边，节点坐标采用 **WEBKNOSSOS 倍率 1 下的 `XYZ` 整数体素索引**。导入 WEBKNOSSOS 后，请先找一处突触密度清晰的结构对照原图：如果发现整体存在轴向翻转或平移，请联合核对 `export.axis_order`、体素大小与 `export.origin_nm_xyz`。已有的 CSV 配对表也可以随时单独重新导出为 NML：

```bash
python -m connectio.synapse_detection.synful_pytorch.io.nml \
  --csv synful-results/roi-check/03.synapses.csv \
  --output synful-results/roi-check/review.nml \
  --dataset YOUR_WEBKNOSSOS_DATASET \
  --voxel-size-xyz 8 8 8 --axis-order xyz
```

### 提取算法与神经元分割后处理参数

| `extraction` 配置键 | 作用与调参要点 |
|---|---|
| `method: "cc"` | 对高于 `threshold` 的概率体素按分块提取三维连通域；得分 `score_type` 可选 `sum`、`mean`、`max` 或 `count`。 |
| `method: "nms"` | 在高于 `threshold` 的概率场中执行非极大值抑制提取局部峰值，候选得分为峰值概率。 |
| `method: "cc-global"` | 在整个预测 ROI 范围内统一合并连通域，避免大型突触后致密区在分块边界处被一分为二。 |
| `score_threshold` | 滤除得分不高于该阈值的弱候选；注意连通域积分（如 `sum`）与局部峰值（`nms`）量纲完全不同，切换方法后须重新选定阈值。 |
| `context_nm` / `block_shape` | `block_shape` 为提取核心块大小（`ZYX` 体素），`context_nm` 为四周外扩缓冲带（必须覆盖 NMS 半径；若 `cc` 连通域触及外扩边界会主动报错提示增大 `context_nm`）。 |
| `min_distance_nm` | 允许保留的最短突触前/后欧氏距离，用于剔除退化自环向量。 |

*全局连通域（`cc-global`）的内存控制*：`global_cc_memory_gib` 设定总内存上限（默认 `96 GiB`，若在 Slurm 作业内运行还会自动受当前作业内存配额约束），`global_cc_component_memory_gib`（默认 `16 GiB`）与 `global_cc_workers`（默认 `2`）分别限制单进程内存与并发度，提取器会按总预算自动下调并发数以防内存溢出。

当小区域参数调稳后，如需结合神经元分割剔除自突触与同对神经元间的冗余邻近点，只需在 `postprocessing` 中填好 `segmentation_file`、`segmentation_dataset` 与合并距离 `distance_threshold_nm`，并将过滤后的 **`04.filtered_synapses.csv`** 与 `03.synapses.csv`、`export_report.json` 对照审查。最后去掉两个 `--roi-*` 参数、指定全新的输出目录运行 `connectio-synful run`，即可一次性跑完全卷预测、提取与导出。

## 3. 使用带配对标注的区域微调或训练模型

复制 `connectio/synapse_detection/configs/synful.example.json` 为 `my-synful.json`，并准备按 CREMI 规范组织的 HDF5 标注文件（包含原图、神经元标签以及 `annotations/ids`、`annotations/locations` 与 `annotations/presynaptic_site/partners` 配对关系；背景与数据格式参考 [CREMI Synful 训练归档](https://doi.org/10.5281/zenodo.4635362)）。在配置中按绝对 `ZYX` 纳米区间划分互不重叠的 `splits.train` 与 `splits.validation`。

**支持部分标注（监督掩膜）的采样规则**：
如果你的样本只对局部区域做了人工突触标注，可将 `data.mask_dataset` 指向有效监督掩膜（如 `volumes/masks/training`，若存放在独立文件中可另设 `data.mask_file`）。掩膜必须与原图 `ZYX` 体素网格对齐：训练与训练期验证采样时，只接纳“数据增强前网络输出窗口内至少 50% 体素位于有效掩膜内”的裁块（其中不含突触的纯背景有效区同样提供重要的负样本监督；若几何增强后有效监督体素全部落空，采样器会自动重采）。

先用 `inspect` 核实各划分区的标注对数，再启动训练、断点续训与留出区完整验证：

```bash
connectio-synful inspect --config my-synful.json
connectio-synful train --config my-synful.json --device cuda --steps 100
connectio-synful train --config my-synful.json --device cuda \
  --resume synful-results/training/latest.pt --steps 100
connectio-synful validate --config my-synful.json \
  --checkpoint synful-results/training/latest.pt --device cuda
```

- 训练输出目录会自动记录 `metrics.jsonl`、`latest.pt` 及周期性快照；`--steps` 表示**本次调用额外推进的步数**（加载早期旧规则权重开新实验时请用 `--init-checkpoint`，同规则中断续训才用 `--resume`）。
- 单独运行 `validate` 子命令时，程序会对整个验证 ROI 做全块推理与提取，统一计算精确率（Precision）、召回率（Recall）、F1 与前后端定位误差（突触前与突触后两端均落在匹配容差内才计为命中）。由于该全区评估会扫描整个验证框而不仅限于训练掩膜内部，**请务必选用已完成全区域完整标注的留出块作为 `validation` ROI**（仓库 [`tests/synful_real`](https://github.com/Happ1Hua/ConnectIO/tree/main/tests/synful_real) 记录了一次含 5 对真值标注的完整端到端链路测试可供对照）。

## 4. 常见报错与排查速查表

| 报错信息或异常现象 | 根因与解决办法 |
|---|---|
| 缺少 `resolution` 或 `Expected ZYX volume` | 输入数据集缺失纳米标定或轴序不是三维 `ZYX`；核对数据集路径与 `axes`/`resolution` 属性。 |
| `Input shape must align with pooling grid` | 网络输入图块尺寸不能被下采样池化步长整除；调整输入尺寸后重新运行 `inspect` 验证。 |
| `No annotated posts in split` | 所填的训练/验证纳米区间内没有突触后标注点，或超出了体积范围；调整 `splits` 坐标区间。 |
| `Cannot sample a supervised patch` | 划分区域内找不到掩膜覆盖率达 50% 的输出窗口（或开启正样本采样时有效区内无受监督突触后点）；检查掩膜对齐关系。 |
| `Output belongs to a different input/checkpoint/config` | 目标目录中已有其他权重、输入或配置留下的签名；为新实验更换全新的预测或提取输出目录。 |
| `Prediction is incomplete` | 预测尚有分块未算完就运行了 `extract`；用完全一致的参数重跑 `predict` 补齐剩余块后再提取。 |
| `Completed prediction manifest is missing` / `chunk is missing/changed` | `prediction.sqlite` 丢失或磁盘上的预测块被外部改动；在全新的输出目录重新运行 `predict`。 |
| `CC exceeds extraction halo` | 单个高概率连通域延伸到了分块提取缓冲带边缘；增大 `extraction.context_nm`（或改用 `cc-global`）并换新提取目录。 |
| `Global CC … exceeds the Slurm allocation` | `cc-global` 所需内存超出当前 Slurm 作业配额；提高作业申请内存，或缩小单次提取的 ROI 范围。 |
| NML `Off-grid/negative/nonfinite coordinate` 或叠加后翻转偏移 | 导出 NML 时原图 `resolution`/`offset`、`export.axis_order` 或 `export.origin_nm_xyz` 与 WEBKNOSSOS `datasource-properties.json` 不匹配，逐项核对三轴顺序与原点。 |

## 设计选择 · 何时引入神经元标签过滤
{: #design-choice}

排查突触配对质量时，建议始终**分两步走**：第一步先在小区域上导出**不带神经元标签过滤**的原始配对（`03.synapses.csv`），叠回电镜原图确认突触后位点确实落在突触后致密区（PSD）、且指向向量准确跨过突触间隙指向突触前囊泡区——这一步专门用来排除轴序颠倒或向量符号反相等几何问题。第二步再开启 `postprocessing` 神经元分割过滤，并把过滤后的 `04.filtered_synapses.csv` 与原表对比：如果发现一对形态非常典型的真实突触被误删了，请立刻查看它前后端落在了哪个神经元 ID 上——神经元分割里哪怕只有一处跨突触间隙的**误合并（false merge）**，都会让前后两端拥有同一个神经元 ID，从而被当作“自突触”过滤掉。

## 技术资料

- [ConnectIO synapse detection / 突触检测模块参考](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-synapse-detection/)
- [Synful PyTorch 实现参考](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-synapse-detection-synful-pytorch/)
