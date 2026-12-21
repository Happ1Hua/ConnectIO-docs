---
layout: default
title: LSD 训练与标签导出
lang: zh
permalink: /zh/segmentation/
---

# LSD 模型训练与 WEBKNOSSOS 标签交付

如果你直接使用现有预训练权重做神经元分割，按上一章[从亲和图生成标签]({{ "/zh/lsd-guide/" | relative_url }})执行即可。本章面向两类进阶需求：一是当新样本的染色或分辨率与现有模型差异较大、需要用自有神经元标注微调或重训 LSD / ACRLSD 网络时如何准备训练数据；二是完成凝聚后，如何把结果交付到 WEBKNOSSOS 供实验人员在线切换合并阈值或缩放浏览。

## 1. 准备神经元真值并训练 LSD / ACRLSD

作为参考，Spider 基线权重在 `8 × 8 × 8 nm` 各向同性 FIB-SEM 数据上训练而成（从原始权重转换时开启了 `activate_upsampling=true`，以忠实保留转置卷积上采样后的激活层行为）：

| 训练阶段 | 配套权重文件名 | 训练迭代步数 |
|---|---|---:|
| 第一阶段：局部形状描述子（LSD） | `lsd_spider_8x8x8nm_fibsem_v1_450000.pt` | 450,000 |
| 第二阶段：自上下文亲和图（ACRLSD） | `acrlsd_spider_8x8x8nm_fibsem_v1_230000.pt` | 230,000 |

**训练样本的数据集与数值要求**：
1. **三组对齐数组**：每个训练样本容器内默认需包含三维灰度原图 `volumes/raw`、整数神经元实例标注 `volumes/labels/neuron_ids` 以及有效监督掩膜 `volumes/labels/labels_mask`（若采用其他路径如 WEBKNOSSOS 的 `color/1`、`segmentation/1`，可在训练 JSON 的 `datasets` 字段中显式映射）。开跑前务必确认三者的轴序、单位（nm）、体素间距及物理覆盖范围完全一致。
2. **原图灰度标准化**：训练与推理采用完全一致的输入映射——`uint8` 自动除以 `255`、`uint16` 自动除以 `65535`，浮点原图则要求本身位于 `[0, 1]` 闭区间且不含 `NaN/Inf`，随后统一线性缩放到 `[-1, 1]`。
3. **亲和图真值与掩膜边界语义**：在动态生成三方向亲和力真值时，只有相邻两个体素属于**同一个非零神经元 ID** 时才记为正边（`1`）；而某条边是否参与损失计算由两端体素的 `labels_mask` 决定，因此已标注实例与背景（`0`）交界处的跨膜边也能提供关键的负样本监督。如果你发现训出的亲和图把大片不同细胞连成一片，请优先检查训练数据中背景区域是否被误填成了同一个非零标签，或掩膜配置是否把边界负样本排除了——[digspider 实验记录]({{ "/zh/case-study/" | relative_url }})详细复盘过一次典型的此类事故。

准备好配置后，通过 `connectio-lsd-train`（或分阶段入口 `connectio-train-lsd` / `connectio-train-acrlsd`）启动训练；使用已有权重做迁移初始化与中断后精确恢复优化器状态的差别，请参见[内存与续跑]({{ "/zh/optimization/" | relative_url }})。

## 2. 导出单阈值标签或 WEBKNOSSOS 多阈值聚合体

在 `06_segmentation` 最终导出阶段，你可以根据下游校对方式在两种输出模式间选择：

- **固定单一阈值的扁平标签（`output_type="segmentation"`）**：选定一个最终 `threshold`，直接写出静态的三维整数标签数组，适合定量统计或与突触结果做空间关联。
- **可在 WEBKNOSSOS 中实时切换阈值的动态聚合视图（`output_type="agglomerate"`）**：当人工校对人员希望在浏览器里随时调高或调低合并强度时，可在配置中通过 `thresholds` 列表（或 `thresholds_minmax` + `thresholds_step`）一次指定多组阈值，并填好 `agglomerate_file`、`out_file` 与 `out_dataset`（请同时保留底层的 LUT 与 MongoDB 图数据库）。导出器会生成一份连续编号的基础超体素层（`segmentation/1/`），以及多份只记录超体素合并关系的轻量级聚合视图（`agglomerates/`）：

```text
webknossos_dataset/
├── datasource-properties.json
├── zarr.json
└── segmentation/
    ├── zarr.json
    ├── 1/                         # 倍率 1 下的稠密基础片段层（Zarr3）
    └── agglomerates/
        ├── agglomerate_view_000/  # 对应不同合并阈值的动态映射表
        ├── agglomerate_view_002/
        └── ...
```

**接入 WEBKNOSSOS 数据仓库的两种方式**：
- 如果是全新数据集，直接把 `webknossos_dataset_path` 生成的整个目录放入 WEBKNOSSOS datastore 即可；
- 如果 WEBKNOSSOS 中已经有对应的原图（`color`）数据集，只需将生成的 `segmentation/` 目录拷入该数据集根目录，并把 `segmentation` 图层描述条目追加到原有的 `datasource-properties.json` 的 `dataLayers` 数组中（切勿改动原有的 `color` 图层和全局 `scale`），最后在界面中挑一处特征明显的胞体或树突核对两层是否精确重合。

## 3. 生成多分辨率金字塔以便大视野缩放浏览

仅导出倍率 `1` 的标签层时，在 WEBKNOSSOS 中缩小视野（Zoom out）将无法加载低倍率概览。请复制 `07_webknossos_downsample.example.json`，把其中的数据集路径和图层名改成实际值后运行降采样阶段：

```bash
connectio-segmentation-stage webknossos-downsample \
  connectio/segmentation/configs/stages/07_webknossos_downsample.example.json
```

该阶段会调用运行环境中的官方 `webknossos` CLI 为标签层补齐多级最近邻降采样金字塔（最粗倍率建议设为与原图 `color` 层一致）。如果导入后 WEBKNOSSOS 网页提示 **“Not imported yet”**，通常不是数组损坏，而是挂载权限或目录扫描未触发：请先到运行 WEBKNOSSOS 容器/服务的账号下确认其对数据集目录、`datasource-properties.json`、`zarr.json` 及各倍率子块均具备读取与进入目录权限，随后在管理后台触发一次磁盘扫描并查看导入日志。

## 技术资料

- [ConnectIO segmentation 模块参考](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-segmentation/)
- [Spider 预训练模型资产说明](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-segmentation-models-spider/)
