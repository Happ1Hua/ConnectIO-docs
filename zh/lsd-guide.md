---
layout: default
title: 从亲和图生成标签
lang: zh
permalink: /zh/lsd-guide/
---

# 从亲和图生成神经元实例标签

本页沿着[神经元分割流程]({{ "/zh/pipeline/" | relative_url }})的核心主干，一步步说明如何从三维原图（或现成的亲和图）出发，依次完成亲和力预测、超体素片段提取、区域邻接图（RAG）凝聚、多阈值对比以及分割质量量化评估。

开始前请准备好带物理标定（`resolution` 与 `offset`）的原图 Zarr 以及配套的 LSD、ACRLSD 权重（例如 Spider 预设权重适用于 `8×8×8 nm` 各向同性 FIB-SEM 数据；如何由权重模板一键生成 `lsd.json`、`acrlsd.json` 与阶段配置，详见[权重与推理配置]({{ "/zh/models/" | relative_url }})）。

## 1. 预测并按通道复核亲和图

准备好 `affinity` 阶段配置后，先用 `--dry-run` 核对输入输出路径，再正式提交 GPU 推理：

```bash
connectio-segmentation-stage affinity runs/spider/affinity.json --dry-run
connectio-segmentation-stage affinity runs/spider/affinity.json
```

该阶段会在同一份 GPU 作业内先后跑完两个模型：第一步生成 10 通道局部形状描述子（LSD），第二步结合原图与 LSD 生成 3 通道跨膜亲和图（两者均为通道维在前的 `uint8` 数组）。

**为什么必须先逐通道检查亲和图再往下跑？** 因为下游分水岭完全依赖这三个方向的边界暗谷来切开不同神经元。请把三个亲和通道逐一叠到原图上重点查看：
- 细胞内部是否高亮、细胞膜处是否清晰变暗（排除前景/背景极性颠倒）；
- 某一个轴向是否在膜两侧异常发亮（通常意味着输入轴序 `XYZ`/`ZYX` 与模型训练约定不一致）；
- 细胞膜跨过推理分块边界时是否平滑衔接、有无漏算黑块。

提示：若只想在局部快速试跑几块验证管线，可调用 `connectio-lsd-predict --max-blocks N`，但请务必指定独立的测试输出路径，不要混入正式全卷输出目录。

## 2. 提取超体素片段、构建合并图并挑选阈值

确认亲和图质量过关后，后续四个 CPU 阶段共享同一套空间网格与图数据库标识，提交前请按下表逐项核对配置间的一致性：

| 阶段配置文件 | 该阶段完成的任务 | 跨阶段一致性核对项 |
|---|---|---|
| `02_affinity.json` | 单次 GPU 作业串联运行 LSD 与 ACRLSD | 两份底层推理配置必须指向同一原图网格与配套的同源权重。 |
| `03_over_segmentation.json` | 分块分水岭提取超体素片段（fragments） | `affs_file` 与 `affs_dataset` 指向刚刚人工核验通过的亲和图。 |
| `04_agglomeration.json` | 构建区域邻接图并为跨块邻接边打分 | 沿用上一步生成的片段数组、完全一致的 `db_name` 与 `_connectio.mongodb_dir`。 |
| `05_lut.json` | 按指定阈值从边集合生成 ID 查找表（LUT） | `edges_collection` 必须对应凝聚阶段所用的打分函数（如 `hist_quant_75` 对应 `edges_hist_quant_75`）。 |
| `06_segmentation.json` | 将片段 ID 按选定 LUT 映射为最终实例标签 | 引用验收通过的 LUT，并写入独立的 `out_dataset` 以便对比多组阈值。 |

**MongoDB 与分块单位注意事项**：
- **单节点与跨节点 MongoDB**：在单机或单个 Slurm 作业内部并行时，阶段脚本会自动拉起仅监听本地回环的临时 MongoDB，并默认使用本地多进程 worker；只有当多个跨节点 Slurm worker 需要共享同一个图数据库时，才需通过 `_connectio.mongodb_uri`、环境变量 `CONNECTIO_MONGODB_URI` 或 `db_host` 指向计算节点可达且启用了身份认证的外部服务（切勿将明文密码写进共享版本库的 JSON 文件中，详见[本机与 Slurm 执行]({{ "/zh/slurm/" | relative_url }})）。
- **切勿混淆物理长度与体素数**：Funke 后处理配置中的 `block_size` 与 `context` 以**纳米（物理长度）**为单位，而 PyTorch 推理配置中的 `input_shape` 与 `output_block_shape` 则以**体素个数**为单位。

按顺序逐条提交并在每步完成后检查日志与产物：

```bash
connectio-segmentation-stage over-segmentation configs/03_over_segmentation.json
connectio-segmentation-stage agglomeration configs/04_agglomeration.json
connectio-segmentation-stage lut configs/05_lut.json
connectio-segmentation-stage segmentation configs/06_segmentation.json
```

挑选最终阈值时，先确认 `over-segmentation` 的超体素本身没有跨膜粘连，然后在**同一块代表性子区域**上对比几组不同阈值的 LUT 导出结果，分别统计“单根树突/轴突被断成几截（误切分）”与“相邻两条突起被粘成同一 ID（误合并）”，归档最终选定的 `threshold` 与对应的边集合名称。

*空区域保护机制*：如果所查询的 ROI 内没有任何图节点，`lut` 阶段会安全写入空映射表；随后 `segmentation` 阶段会先校验对应片段区域是否确实全为背景（全 `0`），若是则写出全零标签，若发现实际存在非零片段却拿到空 LUT，则会主动报错提醒你检查 ROI 范围、片段路径与 `db_name` 是否错位。

## 3. 中断后续跑与真值量化评估（VOI / Rand）

- **安全断点续跑**：如果长作业中途因超时中断，先查看 `<run_dir>/<stage>/status.json` 与 worker 日志定位原因。重新提交亲和力推理时，程序会自动校验权重哈希、输入形状、空间标定及已完成分块清单——只要这些前提未变，就会直接跳过已完成分块继续往下算；若你更换了模型权重或裁剪范围，请务必改用新的输出目录。对于后处理阶段，更换 `run_dir` 可以隔离新日志，但续跑凝聚或生成新 LUT 仍须指向原有的 MongoDB 数据目录。
- **与人工真值对比评估**：手头若有校对好的真值标注（Ground Truth），可用 `connectio-lsd-evaluate` 在物理空间交集区域内计算变异信息（VOI split/merge）与 Rand 指数（旧数组若缺少 `axes` 属性，可通过 `--gt-axes` 和 `--seg-axes` 显式声明）：

```bash
connectio-lsd-evaluate GT.zarr volumes/labels/neuron_ids \
  RESULT.zarr volumes/segmentation --gt-axes xyz --seg-axes xyz \
  --output evaluation.json
```

评估器会根据两者的 `resolution` 与 `offset` 自动截取物理重叠区，并仅在真值非零的前景体素上统计指标。请注意两个输入体积的轴单位与体素间距必须一致，且物理原点之差必须落在整网格点上（容差 `1e-6` 体素）；若提示偏移了半个体素，需先排查重采样或裁剪时的中心对齐方式。超大体积评估的内存控制方法见[内存与续跑]({{ "/zh/optimization/" | relative_url }})。
