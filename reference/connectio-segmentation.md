---
layout: default
title: 'ConnectIO segmentation'
permalink: /reference/connectio-segmentation/
---

# ConnectIO segmentation

PyTorch LSD/ACRLSD neuron segmentation. Post-processing has independent watershed, agglomeration, LUT, and relabel stages. PyTorch Synful synapse detection lives in [`synapse_detection`](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-synapse-detection/).

PyTorch LSD/ACRLSD 神经元分割；后处理分为独立的 watershed、agglomeration、LUT 和 relabel 阶段。Synful 突触检测独立位于 [`synapse_detection`](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-synapse-detection/)。

- [English documentation](https://happ1hua.github.io/ConnectIO-docs/en/segmentation/)
- [中文文档](https://happ1hua.github.io/ConnectIO-docs/zh/segmentation/)
- [Stage configuration examples](https://github.com/Happ1Hua/ConnectIO/tree/codex/connectio-gui-v1/connectio/segmentation/configs/stages)

For WEBKNOSSOS review, choose `output_type="agglomerate"` in the segmentation stage for selectable threshold ID mappings, or keep the default `output_type="segmentation"` for one fixed threshold. If coarse zoom levels cannot render a mapping, run the independent `webknossos-downsample` stage on the Zarr3 segmentation layer; the WKW raw layer need not change. See the [runnable tutorials](https://happ1hua.github.io/ConnectIO-docs/reference/tutorials/) and [stage configuration](https://github.com/Happ1Hua/ConnectIO/blob/codex/connectio-gui-v1/connectio/segmentation/configs/stages/07_webknossos_downsample.example.json).

WEBKNOSSOS 审查可选 `output_type="agglomerate"`（可切换阈值）或默认的 `output_type="segmentation"`（固定阈值）。若粗倍率下无法显示 ID Mapping，对 Zarr3 segmentation 运行独立的 `webknossos-downsample` 阶段即可；WKW raw 无需更改。

LSD inference uses dtype-aware raw normalization and signed per-dataset resume. Evaluation preserves fractional geometry and requires declared axes. See the operator guides: [English](https://happ1hua.github.io/ConnectIO-docs/en/lsd-guide/) · [中文](https://happ1hua.github.io/ConnectIO-docs/zh/lsd-guide/).

LSD 推理按 dtype 归一化，按 dataset 和签名校验续跑；评估保留小数几何并要求声明轴。无签名旧输出须使用新路径继续实验。

The Funke fragment/agglomeration workers use a local Funlib 0.1 MongoDB provider
that accepts both legacy Daisy `roi.dims()` and Funlib `roi.dims`. Block ROI
construction accepts both forms too; installed dependency files need no edits.

Funke 过分割和凝聚 worker 的 MongoDB 图查询兼容旧 Daisy 的 `roi.dims()`
与 Funlib 的 `roi.dims`，分块 ROI 的构造也兼容两种写法，无需修改已安装的依赖文件。

Training recovery and resource controls: [English](https://happ1hua.github.io/ConnectIO-docs/en/optimization/) · [训练恢复与资源控制](https://happ1hua.github.io/ConnectIO-docs/zh/optimization/).
