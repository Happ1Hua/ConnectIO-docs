---
layout: default
title: 版本记录
lang: zh
permalink: /zh/changelog/
---

# 版本记录

## GUI 预览分支

`codex/connectio-gui-v1` 提供 TIFF 预处理、体数据操作、格式转换、三类模型和 Neuroglancer 查看。切换界面语言可保留表单内容，完成通知可使用自己配置的发件邮箱。连接与试跑步骤见[图形工作台]({{ "/zh/gui/" | relative_url }})。

11 月 6 日的集群验收中，1000 × 1000 × 500 裁块的 5 亿个体素均与原图对应区域相同。46 项 GUI 操作大多用较小的输入逐项运行。这次验证覆盖数据交接和产物格式，未测量整块推理的吞吐量或模型精度。

### 后处理与恢复更新

- Synful 的监督掩膜沿用 CREMI 训练规则，增强前的覆盖率至少为 50%，增强后若完全失去监督则重新采样。提取会先校验已完成的预测，再复用缓存。突触前端按源体素网格舍入，全局连通域提取受 Slurm 内存配额约束。[Synful 流程]({{ "/zh/synful/" | relative_url }})
- Precomputed 导入先暂存替换数组再发布。Funke 为无节点的图更新空 LUT，确认片段全为背景后才写入全零标签。[格式转换]({{ "/zh/formats/" | relative_url }})、[分割流程]({{ "/zh/lsd-guide/" | relative_url }})
- Slurm 查看器会重试查询作业状态。若状态持续不可用，会报告作业号，便于后续管理。[Slurm 与查看器]({{ "/zh/slurm/" | relative_url }})

## 软件版本

| 版本 | 与实验运行有关的变化 |
| --- | --- |
| 26.11.05 | 七个转换与裁剪教程默认写出 Zarr3，需要 v2 时传 `--zarr-format 2`。 |
| 26.11.02 | 恢复预测会核验已完成的数据块，Funke 图状态与输入和配置绑定。接续旧实验前请看[升级与恢复]({{ "/zh/audit/" | relative_url }})。 |
| 26.10.28 | 转换、模型和查看器支持 Zarr2/Zarr3，读取 WEBKNOSSOS 时保留包围盒、轴序、比例尺和标签 ID。见 [Zarr 格式与坐标]({{ "/zh/zarr/" | relative_url }})。 |
| 26.10.23 | Mito 可读取 XYZ 或 ZYX 存储的原图和标签，并将最终实例还原到原轴序。 |
| 26.10.22 | 新增 `connectio-mito` 和内置的联合训练第 2000 步权重，用于线粒体实例分割。 |
| 26.10.13 | Spider、DigSpider、联合 LSD/ACRLSD 和配对 Synful 可直接由权重生成配置，并在推理前预检。 |
| 26.10.04 | 新增训练采样进度恢复、预测签名、分块重采样、磁盘计数评估、批量推理与可选 CUDA 混合精度。 |
| 26.09.23 | 计算接口默认提交 Slurm。神经元分割各阶段可单独运行，保留产物供人工检查。 |
| 26.07.29 | 交互式 Slurm 查看器提供 SSH 隧道命令，可按需读取大型 Zarr。 |
| 0.1.7 | 修复 HDF5 到 Zarr 转换。 |
| 0.1.6 | 修正按需读取时查看器的生命周期，Precomputed 导入支持有内存上限的流式处理。 |
| 0.1.5 | 支持多线程读取 Precomputed、从 Zarr 导出 Precomputed，以及 PNG 切片转换。 |
| 0.1.4 | 支持 ImageJ 多维 TIFF 及按通道拆分。 |
