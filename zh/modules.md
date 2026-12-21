---
layout: default
title: 从 TIFF 切片准备原图
lang: zh
permalink: /zh/modules/
---

# 从 TIFF 切片准备原图

电镜连续切片在成像过程中常伴随层间亮度漂移、局部对比度不足以及机械或热漂移造成的层间错位。在把二维切片堆叠成三维 Zarr 之前，建议按**“先体检 → 再拉齐亮度 → 按需增强局部对比度 → 最后逐层配准”**的顺序依次处理，并始终把原始采集文件保留在只读目录（如 `source_tiffs/`）中，每一步都输出到独立的新目录。

下面的命令行工具默认向 Slurm 提交作业（可在[作业监控页]({{ "/zh/gui/" | relative_url }})跟踪进度）；请务必等上一步完成并人工检查质控图后，再决定下一步参数。若在单机工作站运行，请先执行 `export CONNECTIO_EXECUTION_BACKEND=local`。

## 1. 切片质控（QC）：定位亮度跳变与异常切片

第一步不改动任何像素，只扫描整套切片的尺寸、位深与沿 Z 轴的灰度分布，找出空白层、污染层或曝光突变位置：

```bash
connectio-tiff-check --input source_tiffs --output qc
```

任务完成后，先查看 `qc/z_intensity_trends.png` 中的均值与分位数曲线：一旦发现某几层附近出现陡峭跳变，可在 `qc/per_slice_qc.csv` 中查到对应的具体文件名并打开原图核实（局部充电条纹或折叠伪影即使在后续全局拉齐亮度后仍会保留，提前记录有助于解释下游分割误差）。同时请保留 `qc/summary.json`，方便与后续归一化后的统计量做前后对照。

## 2. 沿 Z 轴亮度归一化与局部对比度试验（CLAHE）

如果质控曲线显示不同层之间存在明显的整体明暗起伏，先用沿 Z 轴的滑动窗口将相邻层的灰度分布拉回一致区间：

```bash
connectio-tiff-normalize --input source_tiffs --output normalized \
  --method robust-z-no-clip --z-window 21
```

这里 `--z-window 21` 表示以当前层为中心、综合前后共 21 张切片估计稳健的亮度基准，处理后的切片保存在 `normalized/tiffs/` 中。请抽查高亮与暗部区域的细节是否完整；**如果此时细胞膜与细胞器边界已经清晰可辨，可以直接跳到第 3 步做配准**。

只有在全局拉齐后局部膜结构依然发灰、难以分辨时，才建议引入自适应直方图均衡（CLAHE）。为避免在全栈几千张大图上盲目试错，先用 `pilot` 子命令在少量代表性局部视野上对比几组候选参数（格式为 `裁剪限值:网格大小`）：

```bash
connectio-tiff-clahe pilot --input normalized/tiffs --output clahe_pilot \
  --candidates 1.5:16,2.0:16,2.0:30
```

打开 `clahe_pilot/clahe_parameter_detail_crops.png` 对比不同组合下的膜连续性与背景颗粒感，选定最稳妥的一组后，再对整套切片执行 `apply`（下例选用 `1.5` 与 `16`，请替换为你实际选中的组合）：

```bash
connectio-tiff-clahe apply --input normalized/tiffs --output clahe \
  --clip-limit 1.5 --grid-size 16
```

## 3. 序列切片配准：恢复三维连续性

确定最终采用的二维切片目录（例如跳过 CLAHE 时用 `normalized/tiffs`，启用 CLAHE 时用 `clahe/tiffs`）后，执行相邻层配准：

```bash
connectio-align --input clahe/tiffs --output aligned --method phase
```

- **配准算法选择**：默认的 `phase`（相位相关）用于估计纯刚性平移，速度最快且最不易引入局部拉伸；若切片存在轻微旋转或仿射形变，可尝试 `ecc` 或特征点驱动的 `orb`（默认开启失败时回退到 `phase` 以防单层失锁）。
- **结果复核与交接**：配准后的 TIFF 直接写入 `aligned/`。在转成三维体积前，请先检查 `aligned/alignment_report.json` 中的逐层位移与累计漂移量，并抽查切片四周的黑边裁切范围以及正交切面（`XZ`、`YZ`）上的膜结构是否顺滑连续。确认无误后，即可按[转换、裁剪与重采样]({{ "/zh/formats/" | relative_url }})将 `aligned/` 打包为 Zarr。

## 4. 常用教程脚本速查

[仓库 `tutorials/` 目录](https://github.com/Happ1Hua/ConnectIO/tree/main/tutorials)提供了可直接复制修改的完整示例脚本（运行前请把路径、体素标定和 Slurm 资源改成你的实际环境）：

| 任务类型 | 对应教程脚本 |
|---|---|
| TIFF / PNG / TXM / Hyperstack 导入 | `tiff_to_zarr.py`、`png_stack_to_zarr.py`、`txm_to_zarr.py` |
| HDF5 与 WEBKNOSSOS WKW 互转 | `hdf5_to_zarr.py`、`zarr_to_hdf5.py`、`wkw_to_zarr.py`、`zarr_to_wkw.py` |
| Neuroglancer Precomputed 导入导出 | `precomputed_to_zarr.py`、`neuroglancer_generate_precompute_format.py` |
| 三维裁剪、分块旋转、重采样 | `crop_zarr.py`、`rotate_zarr.py`、`resample_zarr.py` |
| 二维 TIFF 质控、增强与配准 | `tiff_preprocessing.py`、`align_tiffs.py` |
| LSD 亲和力推理与在线浏览 | `lsd_inference.py`、`neuroglancer_view_zarr.py` |
| WEBKNOSSOS 骨架合并 | `merge_nmls.py` |

使用 `neuroglancer_view_*` 系列脚本在线查看 Zarr、HDF5、Precomputed 或叠加突触标记时，请按终端提示在个人电脑上建立 SSH 端口隧道；若查看的是多通道亲和图（如 `3×X×Y×Z`），注意在 Neuroglancer 中按通道方向逐一核对。

## 设计选择 · 是否需要 CLAHE
{: #design-choice}

判断要不要加做 CLAHE，核心看**“提升弱膜对比度”与“放大均匀背景噪声”之间的得失**。在 `clahe_pilot` 输出的对比图里，请同时盯住同一视野中的两处区域：一处是染色偏淡的细小细胞膜，另一处原本灰度均匀的胞质或空背景。只有当某组参数能让暗淡膜边界变得连续清晰，同时又没有把均匀胞质里的颗粒噪声强化成假膜边缘时，才值得对全栈执行 `apply`；如果 `normalize` 之后膜结构本就清楚，直接拿归一化结果去配准往往更干净、更稳健。

## 技术资料

- [ConnectIO alignment 接口参考](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-alignment/)
- [ConnectIO preprocessing 接口参考](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-preprocessing/)
