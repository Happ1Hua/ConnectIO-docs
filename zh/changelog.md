---
layout: default
title: 版本记录
lang: zh
permalink: /zh/changelog/
---

# 版本记录

本页按时间倒序汇总直接影响实验数据处理、参数兼容与集群调度的关键更新。

## 近期更新：受控 MCP 服务、防覆盖保护与只读作业监控

- **大小囊泡三维实例分割（`connectio-vesicle` 与 MCP `vesicle`）**：集成原生 PyTorch 大小囊泡分割模块（`connectio.vesicle_segmentation`），支持大泡双阈值 BCD + 二次分水岭与小泡 `g01`/`direct2`/`s01` 流程、跨类重叠去重、自适应灰度修边、外部权重 SHA-256 校验、`connectio-models configure --bundle vesicle` 配置生成及 MCP `vesicle` 预览执行。详见[囊泡分割]({{ "/zh/vesicle/" | relative_url }})。
- **本地 stdio MCP 服务与环境自动探测（`connectio-mcp` / `connectio-run`）**：将执行清单中的全部 53 个入口映射为受控参数契约（通过 `files`、`operations`、`process`、`jobs`、`demo` 五个主要工具提供，保留 `mitochondria` 兼容别名），支持只读读取 Zarr v2/v3 与 WEBKNOSSOS 容器空间标定、跨转换/分割 Conda 环境自动预检，以及可选的受控 Slurm 作业提交与状态轮询。
- **整份转换默认防覆盖与流式分块加固**：PNG、TIFF、Hyperstack、TXM 与 HDF5 整份转换函数默认拒绝覆盖已有目标路径（Python 脚本确需替换时须显式传 `overwrite=True`，通过同盘暂存后原子发布）；`rotate_zarr` 改为基于 Dask 的有界线程分块流式旋转，避免大体积旋转占满整机内存；单作业自动启动本地 MongoDB 时 Funke 后处理默认采用本地多进程 worker。
- **只读作业监控面板与 HTTP API（`connectio-gui`）**：提供浏览器作业看板与 Bearer 认证的只读 `/api/jobs` JSON 接口，合并展示近 7 天 Slurm 调度状态与 `.connectio_slurm` 记录的应用层参数，详见[作业监控]({{ "/zh/gui/" | relative_url }})。（在 11 月 6 日的集群交付验收中，`1000 × 1000 × 500` 裁块的 5 亿个体素与原图对应区域逐体素完全一致，46 项 GUI 注册操作均通过端到端交接与格式核验。）
- **后处理与断点恢复增强**：
  - **Synful**：监督掩膜严格遵循 CREMI 训练采样规则（增强前输出窗口掩膜覆盖率至少达到 50%，几何增强后若失去有效监督则自动重采）；`extract` 提取前强制校验已完成预测清单，突触前坐标按源体素网格对齐舍入，`cc-global` 内存预算自动受当前 Slurm 作业配额约束，且导出的 CSV 可直接用于 Neuroglancer 突触查看器。详见[突触检测]({{ "/zh/synful/" | relative_url }})。
  - **Precomputed 与 Funke 空区域保护**：`precomputed_to_zarr(..., overwrite=True)` 先写暂存数组再原子发布；Funke 在无图节点的空 ROI 上安全生成空 LUT，并在 `segmentation` 阶段确认片段确实全为背景后才写出全零标签。详见[转换、裁剪与重采样]({{ "/zh/formats/" | relative_url }})与[从亲和图生成标签]({{ "/zh/lsd-guide/" | relative_url }})。
  - **Slurm 在线查看器容错**：启动器在调度器短暂繁忙时会自动重试状态查询；若调度状态持续不可用，会明确输出作业号以便稍后查询或手动取消。详见[本机与 Slurm 执行]({{ "/zh/slurm/" | relative_url }})。

## 历史版本里程碑

| 版本号 | 与实验运行直接相关的功能变化 |
| --- | --- |
| `26.11.05` | 7 个格式转换与裁剪教程脚本默认输出 Zarr v3；如需生成 Zarr v2 可传入 `--zarr-format 2`。 |
| `26.11.02` | 断点恢复推理新增已完成数据块与摘要校验；Funke 图数据库状态与输入及配置签名绑定。接续此前实验请先阅读[升级与恢复]({{ "/zh/audit/" | relative_url }})。 |
| `26.10.28` | 格式转换、模型推理与在线查看器全面支持 Zarr v2 与 Zarr v3；直接读取 WEBKNOSSOS 数据集时自动保留有效包围盒、轴序、纳米比例尺与标签 ID。详见 [Zarr 格式与坐标]({{ "/zh/zarr/" | relative_url }})。 |
| `26.10.23` | `connectio-mito` 支持直接读取 `XYZ` 或 `ZYX` 存储的原图与训练标签，并将最终实例分割结果自动还原回原图轴序与网格。 |
| `26.10.22` | 新增 `connectio-mito` 命令行与包内自带的联合微调第 2,000 步权重，提供开箱即用的线粒体实例分割流程。 |
| `26.10.13` | 新增 `connectio-models`，支持为 Spider、DigSpider、多数据集联合 LSD/ACRLSD 及配对 Synful 权重一键生成配置并做推理前预检（`inspect`）。 |
| `26.10.04` | 新增训练采样进度精确恢复、预测输出签名保护、有内存上限的分块重采样、基于磁盘 SQLite 计数的大体积评估、批量推理流水线与可选 CUDA 混合精度（AMP）。 |
| `26.09.23` | 计算接口默认向 Slurm 提交作业；神经元分割拆分为可独立运行和逐步核验的阶段化命令（`connectio-segmentation-stage`）。 |
| `26.07.29` | 交互式 Slurm Neuroglancer 查看器支持自动打印本机 SSH 隧道命令，并按需流式读取超大 Zarr 数组。 |
| `0.1.7` | 修复 HDF5 到 Zarr 转换中的属性与路径处理问题。 |
| `0.1.6` | 修复按需读取模式下 Neuroglancer 查看器的生命周期管理；`precomputed_to_zarr` 支持带内存上限的分块流式导入。 |
| `0.1.5` | 支持多线程读取 Neuroglancer Precomputed、从 Zarr 导出 Precomputed，以及 PNG 切片栈转 Zarr。 |
| `0.1.4` | 支持 ImageJ 多维 Hyperstack TIFF 导入及多通道 TIFF 拆分。 |
