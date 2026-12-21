---
layout: default
title: 使用手册
lang: zh
permalink: /zh/
---

# ConnectIO 中文手册

> **开源计划**　ConnectIO 计划在向预印本平台提交论文后开源项目代码并公开预训练权重。已获访问权限的用户现在即可使用 Hugging Face 上的 LSD/ACRLSD 和 Synful 权重。请参阅[权重获取与版权说明]({{ "/zh/models/" | relative_url }}#copyright)。

ConnectIO 用于把原始电镜切片整理为带物理标定的三维体数据（Zarr v2 / Zarr v3），以便在 Neuroglancer 或 WEBKNOSSOS 中直接浏览与校对。完成切片质控、对齐和格式转换后，你可以把同一份三维原图分别交给四个相互独立的下游模块，生成**神经元实例分割**、**线粒体实例分割**、**大小囊泡实例分割**或**突触前后位点配对**；每个模块既可完整跑通，也可从已有的中间产物单独接续。

在空工作区[运行 MCP 一键演示]({{ "/zh/demo/" | relative_url }})，查看处理结果和指标报告。

## 快速起步

- **在单机工作站上验证环境**：先按[安装与首次转换]({{ "/zh/getting-started/" | relative_url }})把包内自带的四张示例 PNG 转成 Zarr，确认读写与轴序正常。
- **在 Slurm 集群上跟踪任务**：提交作业后，启动[作业监控页]({{ "/zh/gui/" | relative_url }})（`connectio-gui`）或使用受控对话服务（`connectio-mcp`）查看作业状态、资源配额与运行参数。

## 核心工作流与关键决策

| 工作流阶段 | 推荐起点 | 关键工程判断 |
| --- | --- | --- |
| 1. 体数据准备 | 先按[从 TIFF 切片准备原图]({{ "/zh/modules/" | relative_url }})完成质控、亮度拉齐与层间配准，再进入[转换、裁剪与重采样]({{ "/zh/formats/" | relative_url }})建立三维容器。 | [归一化之后是否还需要 CLAHE？]({{ "/zh/modules/" | relative_url }}#design-choice) |
| 2. 神经元分割 · LSD / ACRLSD | 在[神经元分割流程]({{ "/zh/pipeline/" | relative_url }})中按手头已有的数据选择起始阶段；若已有亲和图，可直接从[从亲和图生成标签]({{ "/zh/lsd-guide/" | relative_url }})提取超体素并对比合并阈值。 | [对比多组阈值时需要保留哪些中间产物？]({{ "/zh/pipeline/" | relative_url }}#design-choice) |
| 3. 线粒体分割 · Mito | 按[线粒体分割]({{ "/zh/mito/" | relative_url }})调用内置权重完成前景与边界预测；与原图叠加复核时，使用自动还原回采集网格的实例标签。 | [应在模型网格还是采集网格上复核结果？]({{ "/zh/mito/" | relative_url }}#design-choice) |
| 4. 囊泡分割 · Vesicle | 按[囊泡分割]({{ "/zh/vesicle/" | relative_url }})在 8 nm 等体素电镜上分割大、小两类囊泡，支持跨类去重与自适应灰度修边。 | [为什么先全局合并预测再执行实例分割？]({{ "/zh/vesicle/" | relative_url }}#design-choice) |
| 5. 突触检测 · Synful | 按[突触检测]({{ "/zh/synful/" | relative_url }})预测突触后位点与配对位移向量；建议先在小区域复核检出效果，再导出全量配对表或骨架。 | [何时需要结合神经元分割标签过滤突触对？]({{ "/zh/synful/" | relative_url }}#design-choice) |

如果你想了解真实样本出现异常时如何一步步定位问题，可以阅读 [digspider 实验记录]({{ "/zh/case-study/" | relative_url }})：其中完整复盘了第 461 层附近的切片配准为何失锁，以及亲和图训练阶段的一处配置偏差如何传导到最终的分割片段中。
