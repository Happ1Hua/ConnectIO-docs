---
layout: default
title: 神经元分割流程
lang: zh
permalink: /zh/pipeline/
---

# 神经元分割流程总览

ConnectIO 将大体积神经元实例分割拆分为**可独立提交、逐级核验**的阶段化流水线（`connectio-segmentation-stage`）。这样做的好处是：你不必每次都从原始切片重头跑起，而是根据手头已有的中间数据切入对应阶段；同时，耗时最长的 GPU 亲和力推理和分块建图只需跑一次，后续调整合并阈值时可以秒级复用已有结果。

## 1. 根据手头已有的数据选择切入阶段

- **从远程或本地 Neuroglancer Precomputed 开始**：先运行 `precomputed` 阶段导入原图 Zarr，抽样比对体素数值并核实 `resolution` 与 `offset`。
- **从尚未配准的二维切片栈开始**：先运行 `alignment` 阶段完成层间配准（或按[从 TIFF 切片准备原图]({{ "/zh/modules/" | relative_url }})依次做质控、归一化与配准），检查正交切面连续后再[转换为 Zarr]({{ "/zh/formats/" | relative_url }})。
- **已有对齐且标定无误的 Zarr 原图**：直接从 `affinity` 阶段开始，预测局部形状描述子（LSD）与跨膜亲和图（ACRLSD）。
- **已有核验无误的三通道亲和图**：直接跳到 `over-segmentation` 阶段，分块提取分水岭超体素片段（fragments）并构建合并图。
- **已完成超体素与区域邻接图（RAG）构建**：在迁移目录或备份实验时，请**同时保留片段 Zarr 数组与对应的 MongoDB 图数据库**，这样即可随时从 `lut` 和 `segmentation` 阶段导出不同阈值的分割标签。
- **已有最终实例标签**：直接叠回原图复核即可；只有发现明显的系统性过分割或欠分割时，才需退回 `lut`（调阈值）或 `affinity`（换模型权重）。

## 2. 各阶段的前置条件与验收检查点

命令行默认将各阶段作为独立 Slurm 作业提交：`affinity` 阶段默认在单次 GPU 作业内串联运行 LSD 与 ACRLSD 两个网络，而片段提取、邻接图打分、阈值查找表（LUT）生成与标签导出则使用 CPU 节点（所有提交作业均可在[作业监控页]({{ "/zh/gui/" | relative_url }})查看）。**请务必验证完上一阶段产物后，再提交下一阶段。**

| 流水线阶段 | 提交前必须具备的输入 | 阶段完成后应核对的验收项 |
|---|---|---|
| `precomputed` | Precomputed 数据源路径、目标 `resolution` 与输出 Zarr 路径 | 输出数组的形状、数据类型、抽样体素块与源数据一致，`resolution`/`offset` 已写入元数据。 |
| `alignment` | 按层序排好的二维切片目录与所选配准算法 | 对齐后 TIFF 的累计平移量合理、四周黑边可控，且 `XZ`/`YZ` 纵切面膜结构连续无跳变。 |
| `affinity` | 标定好的原图 Zarr、LSD/ACRLSD 推理配置及配套权重 | 生成 10 通道形状描述子与 3 通道亲和图；叠回原图逐通道检查极性是否正确、分块接缝是否平滑。 |
| `over-segmentation` | 已验收的亲和图、`db_name` 以及 MongoDB 状态目录 | 生成超体素片段（fragments）数组；核对片段边界是否紧贴细胞膜，且与原图物理坐标完全重合。 |
| `agglomeration` | 同一份亲和图、超体素片段以及上一步写入节点的图数据库 | MongoDB 中生成对应的边打分集合（如 `edges_hist_quant_75`），抽查局部区域的合并代价分布合理。 |
| `lut` | 凝聚阶段生成的图数据库（`edges_collection` 须与所用合并函数匹配） | 生成对应阈值的查找表（LUT）文件；确定最终参数前，建议在同一小区域生成多组阈值横向比对。 |
| `segmentation` | 超体素片段数组与选定的阈值查找表（LUT） | 写出最终三维实例标签；重点排查跨膜误合并、细突起断裂、前景空洞以及分块边界伪影。 |

## 3. 预检并提交单个阶段

所有阶段配置模板均存放在 `connectio/segmentation/configs/stages/*.example.json`。复制所需模板（例如另存为 `configs/03_over_segmentation.json`）并修改为你自己的数据路径——注意配置内的相对路径均以**该 JSON 文件所在目录**为基准解析。正式提交前，始终先加 `--dry-run` 预检解析后的路径与执行计划：

```bash
connectio-segmentation-stage over-segmentation configs/03_over_segmentation.json --dry-run
connectio-segmentation-stage over-segmentation configs/03_over_segmentation.json
```

第一条命令只输出检查后的阶段计划而不提交任务；确认无误后执行第二条命令提交作业。作业结束后，先检查 `<run_dir>/<stage>/status.json` 与 `stderr.log` 确认无隐藏报错，再将生成的 `fragments` 叠回原图核验，通过后再推进到 `agglomeration`。建议随实验记录一并归档每次使用的 JSON 配置、权重文件名、作业号以及人工抽检过的坐标区间，以便后续公平对比不同参数的效果。

关于 MongoDB worker 配置、合并阈值挑选及量化评估的详细操作，请继续阅读[从亲和图生成标签]({{ "/zh/lsd-guide/" | relative_url }})；如需用自有标注训练网络或向 WEBKNOSSOS 导出多阈值聚合体，请参见[LSD 训练与标签导出]({{ "/zh/segmentation/" | relative_url }})。

## 设计选择 · 比较合并阈值时要留哪些数据
{: #design-choice}

Waterz 调整合并阈值时，并不会重新跑神经网络或重新切分分水岭，而是在已经打好分数的区域邻接图上按新阈值截断边并重映射片段 ID。因此，只要同时保留好**同一份超体素片段（fragments）数组**和**对应的 MongoDB 图数据库（节点与边打分集合）**，你就可以极低成本地为任意多个阈值生成查找表（LUT），并在同一块裁剪区域上直观对比过分割与误合并的平衡点。反过来，一旦你更换了上游的亲和图模型权重，旧的片段边界与边分数就不再适用，必须从 `over-segmentation` 开始重新生成下游产物。
