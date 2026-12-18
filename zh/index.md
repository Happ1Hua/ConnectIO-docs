---
layout: default
title: 使用手册
lang: zh
permalink: /zh/
---

# ConnectIO 文档

> **开源计划**　ConnectIO 计划在向预印本平台提交论文后开源项目代码并公开预训练权重。已获访问权限的用户现在即可使用 Hugging Face 上的 LSD/ACRLSD 和 Synful 权重。请参阅[权重获取与版权说明]({{ "/zh/models/" | relative_url }}#copyright)。

用 ConnectIO 可以把电镜切片整理成体数据，在 Neuroglancer 或 WEBKNOSSOS 中查看。对齐后的原图可以交给三个独立模块，分别生成神经元实例标签、线粒体实例标签或突触前后端配对。

在空工作区[运行 MCP 一键演示]({{ "/zh/demo/" | relative_url }})，查看处理结果和指标报告。

## 第一次使用

在工作站上，可先[安装 ConnectIO 并转换四张示例切片]({{ "/zh/getting-started/" | relative_url }})。在集群上，[打开作业监控页]({{ "/zh/gui/" | relative_url }})查看已提交作业。

## 模块

| 模块 | 从哪里开始 | 设计选择 |
| --- | --- | --- |
| 体数据准备 | 先[检查和对齐 TIFF 切片]({{ "/zh/modules/" | relative_url }})，再[转换格式或裁剪区域]({{ "/zh/formats/" | relative_url }})。 | [是否需要 CLAHE]({{ "/zh/modules/" | relative_url }}#design-choice) |
| 神经元分割 · LSD / ACRLSD | [根据已有数据选择起始阶段]({{ "/zh/pipeline/" | relative_url }})。已有亲和图时，可直接[提取片段并比较合并阈值]({{ "/zh/lsd-guide/" | relative_url }})。 | [比较阈值需保留哪些产物]({{ "/zh/pipeline/" | relative_url }}#design-choice) |
| 线粒体分割 · Mito | [使用内置权重预测前景与轮廓]({{ "/zh/mito/" | relative_url }})。与原图叠加时选还原到采集网格的实例标签。 | [在哪个网格复核]({{ "/zh/mito/" | relative_url }}#design-choice) |
| 突触检测 · Synful | [预测突触后位点和配对位移]({{ "/zh/synful/" | relative_url }})。先复核一个区域，再导出配对端点。 | [何时按神经元标签过滤]({{ "/zh/synful/" | relative_url }}#design-choice) |

[digspider 实验记录]({{ "/zh/case-study/" | relative_url }})记录了两次具体的排查：第 461 层附近的切片为何对不齐，以及亲和图训练中的错误怎样影响了后续分割。
