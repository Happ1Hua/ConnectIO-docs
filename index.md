---
layout: default
title: ConnectIO documentation
---

# ConnectIO

> **Release plan**  We plan to open-source ConnectIO and release our pretrained weights after submitting the manuscript to a preprint server. Users with access can already use the LSD/ACRLSD and Synful checkpoints on Hugging Face. See [checkpoint access and copyright]({{ "/en/models/" | relative_url }}#copyright).

> **开源计划**　ConnectIO 计划在向预印本平台提交论文后开源项目代码并公开预训练权重。已获访问权限的用户现在即可使用 Hugging Face 上的 LSD/ACRLSD 和 Synful 权重。请参阅[权重获取与版权说明]({{ "/zh/models/" | relative_url }}#copyright)。

ConnectIO provides an end-to-end workflow for electron microscopy (EM) 3D volume preparation, neuron, mitochondrial, and vesicle instance segmentation, synapse partner detection, and visual review on either a local workstation or a Slurm cluster.

ConnectIO 为三维电镜（EM）体数据提供从二维切片质控、对齐与 Zarr 转换，到神经元分割、线粒体分割、大小囊泡实例分割、突触配对检测以及结果复核的完整工具链，支持在单机工作站或 Slurm 集群上运行。

| Entry · 入口 | English | 中文 |
| --- | --- | --- |
| Manual · 使用手册 | [Browse the English manual]({{ '/en/' | relative_url }}) | [浏览中文手册]({{ '/zh/' | relative_url }}) |
| Installation · 首次安装 | [Install and convert a stack]({{ '/en/getting-started/' | relative_url }}) | [安装与首次转换]({{ '/zh/getting-started/' | relative_url }}) |
| Job Monitor · 作业监控 | [Monitor submitted Slurm jobs]({{ '/en/gui/' | relative_url }}) | [查看已提交的 Slurm 作业]({{ '/zh/gui/' | relative_url }}) |
