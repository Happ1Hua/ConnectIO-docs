---
layout: default
title: 突触检测
lang: zh
permalink: /zh/synful/
---

# 检测突触前后端配对

Synful 根据电镜原图预测突触后位点和指向突触前端的位移。最终要复核的是一对位置。需要按神经元 ID 过滤候选时，再提供已有的神经元分割。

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

## 先预测一块能人工复核的区域

按[权重与推理配置]({{ "/zh/models/" | relative_url }})用配对权重生成 `runs/synful/synful.json`，并执行 `inspect --inference-only`。普通 Zarr 或 HDF5 原图按三维 **ZYX** 排列，体素间距和物理原点也按 ZYX 填写，单位为 nm。使用 XYZ 转换器的输出时，先核对真实轴序。Synful 的相对路径从运行命令的工作目录解析。WEBKNOSSOS 数据的图层坐标见 [Zarr 格式与坐标]({{ "/zh/zarr/" | relative_url }})。

把示例中的 ROI 换成原图内的区域。起点和范围均按**纳米**填写，并与体素网格对齐。示例使用 CUDA，从登录节点运行时默认提交 Slurm。在工作站上加 `--backend local`。

```bash
connectio-synful predict --config runs/synful/synful.json --device cuda \
  --roi-offset-nm 0 0 0 --roi-shape-nm 512 1024 1024 \
  --output-dir synful-results/roi-check
```

完成后，打开 `synful-results/roi-check` 下的 `prediction.zarr`。`volumes/pred_syn_indicator` 为突触后位点概率场，`volumes/pred_partner_vectors` 为以 nm 表示的位移场，二者均为 float32。只想验证读写时，可加 `--max-blocks 1` 试一块；之后用同一 ROI、同一输出目录继续至完整预测。变更权重、分块或原图时请用新输出目录。

## 提取配对并核对位置

将 `export.dataset` 填为目标 WEBKNOSSOS 数据集名。提取时沿用刚才 ROI 的输出目录：

```bash
connectio-synful extract --config runs/synful/synful.json \
  --output-dir synful-results/roi-check
```

保留 Connectio 的 `prediction.zarr` 和同目录下的 `prediction.sqlite`。读取预测或复用候选缓存前，提取程序会校验清单和已完成的块。突触前端现在按源体素网格舍入。若需重新提取旧结果，在 JSON 配置中将 `extraction.output_dir` 设为新目录，命令的 `--output-dir` 仍指向原预测目录。

`synapses.npz` 保存候选 ID、分数和两端位置。`cc` 和 `nms` 默认写入预测输出下的 `synapses/`，`cc-global` 默认写入 `synapses_global_cc/`。导出的 `03.synapses.csv` 在列名中标明坐标（`pre_z_nm` 至 `post_x_nm`）。`06.synapses.nml` 中一棵树代表一对端点，有两个节点和一条边。先找一个容易辨认的位置，在 WEBKNOSSOS 里对照原图。NML 使用**倍率 1 的 XYZ 整数体素坐标**。若叠加后有旋转或平移，逐项核对 `export.axis_order`、体素大小和 `export.origin_nm_xyz`。已有 CSV 也可单独转换：

```bash
python -m connectio.synapse_detection.synful_pytorch.io.nml \
  --csv synful-results/roi-check/03.synapses.csv \
  --output synful-results/roi-check/review.nml \
  --dataset YOUR_WEBKNOSSOS_DATASET \
  --voxel-size-xyz 8 8 8 --axis-order xyz
```

| `extraction` 参数 | 行为 |
|---|---|
| `method: "cc"` | 对高于 `threshold` 的体素做连通域提取；`score_type` 可为 `sum`、`mean`、`max` 或 `count`。 |
| `method: "nms"` | 在高于 `threshold` 的概率场中取局部峰值；score 是峰值概率。 |
| `method: "cc-global"` | 在整个预测 ROI 内寻找连通域，连通域可跨越预测分块边界。 |
| `score_threshold` | 丢弃不高于阈值的候选；数值含义取决于所选方法。 |
| `context_nm` | 分块提取时的 halo；必须覆盖 NMS 半径。CC 延伸到 halo 边界时会报错。 |
| `block_shape` | 提取核心区域大小，单位为 ZYX 体素。 |
| `min_distance_nm` | 允许的最短 pre/post 距离。 |

`cc-global` 的 `global_cc_memory_gib` 设置总内存预算，默认 96 GiB。Slurm 的作业内存配额可进一步限制该预算。`global_cc_component_memory_gib` 是单个 worker 的内存上限，默认 16 GiB，`global_cc_workers` 是并发 worker 数量上限，默认 2。提取程序按预算降低并发数或单个 worker 的内存上限。

连通域和峰值检测的分数含义不同，应分别选阈值。若需按神经元标签过滤、去除邻近重复点，填写 `postprocessing.segmentation_file`、`segmentation_dataset` 和 `distance_threshold_nm`。将 `04.filtered_synapses.csv` 与原候选及 `export_report.json` 一起看。扩大到整个体积时，去掉两个 ROI 参数并另选输出目录。`connectio-synful run` 会依次完成预测、提取和导出。

## 用带标注的区域训练

复制 `connectio/synapse_detection/configs/synful.example.json` 为 `my-synful.json`。准备含原图、神经元标签和 CREMI 配对标注的 HDF5。标注项为 `annotations/ids`、`annotations/locations` 和 `annotations/presynaptic_site/partners`。按绝对 ZYX 纳米坐标设置 `splits.train` 和 `splits.validation`，先查看各区域内的标注数，再开始训练。

使用部分标注的数据时，将 `data.mask_dataset` 设为监督掩膜，例如 `volumes/masks/training`。掩膜默认从 `data.gt_file` 读取，单独存放时填写 `data.mask_file`。掩膜须与原图的 ZYX 体素网格对齐，并覆盖采样的输出区域。训练和训练期间的验证损失只接收增强前输出区域内至少 50% 体素为正的掩膜裁块。无突触裁块仍可提供背景监督。增强后若有效监督体素全空，则重新采样。[CREMI 训练代码](https://doi.org/10.5281/zenodo.4635362)

```bash
connectio-synful inspect --config my-synful.json
```

```bash
connectio-synful train --config my-synful.json --device cuda --steps 100
```

训练目录包含 `metrics.jsonl`、`latest.pt` 和定期保存的 checkpoint。`--steps` 是本次额外运行的步数。使用监督采样规则更新前的权重时，在新目录用 `--init-checkpoint` 初始化训练。精确续训要求使用相同的掩膜和采样规则。

```bash
connectio-synful train --config my-synful.json --device cuda \
  --resume synful-results/training/latest.pt --steps 100
```

```bash
connectio-synful validate --config my-synful.json \
  --checkpoint synful-results/training/latest.pt --device cuda
```

单独运行 `validate` 时，会对留出 ROI 整体计算精确率、召回率、F1 和端点误差。评估范围包含训练掩膜以外的区域，请使用完整标注的留出区计算这些指标。前后两端都在容差内才算匹配。在 `tests/synful_real` 的一次流程测试中，验证块内有 5 对标注。两步训练后命中 1 对，误检 0 对，漏检 4 对。这组数据用于检查输入到导出的链路，历史权重可能与标注区域有重叠。[测试步骤与记录](https://github.com/Happ1Hua/ConnectIO/tree/main/tests/synful_real)

## 训练、提取或导出报错时

| 报错或现象 | 处理方式 |
|---|---|
| 缺少 `resolution` 或 “Expected ZYX volume” | 检查数据集键和元数据；要求三维体积及有效 ZYX 体素大小。 |
| “Input shape must align with pooling grid” | 调整网络输入 tile，使其符合池化网格；修改后运行 `inspect`。 |
| “No annotated posts in split” | 将 GT ROI 调到有 post 标注且仍在标签体积内的位置。 |
| “Cannot sample a supervised patch” | 检查划分区域内是否有掩膜覆盖率达到 50% 的输出裁块。启用正样本采样时，确认这些裁块内有受监督的突触后位点。 |
| “Output belongs to a different input/checkpoint/config” | 新运行使用新的预测或提取输出目录。 |
| “Prediction is incomplete” | 以相同输入继续 `predict`，所有块完成后再 `extract`。 |
| “Completed prediction manifest is missing” | 恢复同一次预测的 `prediction.sqlite`，或在新目录重新预测。 |
| “Completed prediction chunk is missing/changed” | 在新目录重新预测后再提取候选。 |
| “CC exceeds extraction halo” | 增大 `extraction.context_nm`，并改用新的提取目录。 |
| “Global CC … exceeds the Slurm allocation” | 增加作业内存配额，或在更小的 ROI 上预测和提取。 |
| NML “Off-grid/negative/nonfinite coordinate” | 核对 raw 体素大小、原点、轴映射及候选坐标。 |
| NML 在查看器中旋转或偏移 | 同时核对 `export.axis_order`、`export.origin_nm_xyz`、raw 的 `resolution`/`offset` 和 WEBKNOSSOS 数据集元数据。 |

## 设计选择 · 何时引入神经元标签过滤
{: #design-choice}

先在一个小区域导出未过滤的配对，把前后端分别叠回原图，核对位移方向与轴序。再用神经元标签过滤并对照两份候选表。如果一对看起来合理的端点被删掉，查看两端落在哪些神经元 ID 上。分割中的一次误合并，就可能让两个端点被当成属于同一个神经元。

## 技术资料

- [ConnectIO synapse detection / 突触检测](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-synapse-detection/)
- [Synful PyTorch in ConnectIO](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-synapse-detection-synful-pytorch/)
