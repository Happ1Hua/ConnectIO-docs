---
layout: default
title: 转换、裁剪与重采样
lang: zh
permalink: /zh/formats/
---

# 转换、裁剪与重采样

在 ConnectIO 中，`raw.zarr` 是磁盘上的**容器目录**，而 `volumes/raw` 则是存放在该容器内的**三维图像数组**。无论从哪种格式导入，开始转换前都请先从采集记录中确认三项空间基准——**体素间距 `resolution`（nm）**、**物理原点 `offset`（nm）**以及**轴顺序 `axes`**。只要这三项元数据在源头上记录准确，后续把裁剪子块的神经元标签、线粒体实例或突触坐标叠回全卷原图时，就能自动严丝合缝地对齐。

## 1. 支持的格式转换入口总览

| 数据格式 | 转换方向 | 主要 Python 函数入口 |
|---|---|---|
| TIFF | 二维切片栈 / 3D TIFF / Hyperstack → Zarr；切片栈 → 3D TIFF | `tiff_stack_to_zarr`、`tiff_3d_to_zarr`、`hyperstack_tiff_to_zarr`、`tiff_stack_to_3d_tiff` |
| PNG | 二维切片栈 → Zarr | `png_stack_to_zarr` |
| ZEISS TXM | TXM 断层扫描文件 → Zarr | `txm_to_zarr` |
| HDF5 | HDF5 ↔ Zarr | `hdf5_to_zarr`、`zarr_raw_to_hdf5_xyz` |
| WEBKNOSSOS | WKW/ZIP ↔ Zarr；Zarr2 → 原生 WEBKNOSSOS Zarr3；多倍率下采样 | `wkw_to_zarr`、`zarr_to_wkw`、`zarr2_to_zarr3`、`downsample_webknossos_layer` |
| Neuroglancer | Precomputed ↔ Zarr | `precomputed_to_zarr`、`zarr_to_precomputed` |

**默认防覆盖保护**：整份输出转换函数（包括 `png_stack_to_zarr`、`tiff_stack_to_zarr`、`tiff_3d_to_zarr`、`tiff_stack_to_3d_tiff`、`hyperstack_tiff_to_zarr`、`txm_to_zarr`、`hdf5_to_zarr` 与 `zarr_raw_to_hdf5_xyz`）默认拒绝覆盖已存在的目标路径，防止重跑脚本时误删已有数据。若确需原地替换，必须显式传入 `overwrite=True`（写入会先在同文件系统的暂存位置完成，成功后再替换目标，因此替换期间磁盘需留有容纳新旧两份数据的空间）。

## 2. 将对齐后的 TIFF 切片栈转为 Zarr

完成[二维切片质控与配准]({{ "/zh/modules/" | relative_url }})后，使用 `tiff_stack_to_zarr` 把切片目录打包为三维 Zarr 数组（默认提交 Slurm CPU 作业；在工作站本地运行请加 `backend="local"`）：

```python
from connectio.conversion import tiff_stack_to_zarr

job = tiff_stack_to_zarr(
    "aligned", "raw.zarr", dataset_name="volumes/raw",
    resolution=(8, 8, 30), offset=(0, 0, 0), zarr_format=3,
)
```

执行前后的核对要点：
- **实测标定与文件编号**：请将示例中的 `(8, 8, 30)` 替换为真实的 `XYZ` 纳米间距。Python 转换器支持 `.tif`/`.tiff` 并按自然数字顺序排列切片，但仍强烈建议将文件名统一为零填充编号（如 `0001.tif`、`0002.tif`，且同一目录内不要混用 `.tif` 与 `.tiff`），以确保各类命令行与 MCP 预检工具读取顺序完全一致。
- **内存轴序变化**：单张二维切片在图像文件中按 `(Y, X)` 行列存储，而 `tiff_stack_to_zarr` 与 `png_stack_to_zarr` 写出的数据集统一采用 `XYZ` 空间轴序（即按 `raw[x, y, z]` 寻址）。转换完成后，建议读回单张切面并对照原图中的标志性结构核对方向；从 HDF5 导入时也请一并检查源数据集自带的轴属性。

## 3. 裁剪小体积子块（ROI）用于快速试跑

在跑全卷深度学习推理或调参前，通常先从原图裁出一块包含典型结构的小区域试跑：

```python
from connectio.processing import crop_zarr

crop_zarr(
    "raw.zarr", "roi.zarr", dataset_path="volumes/raw",
    crop_bbox_xyz=((0, 1000), (0, 1000), (0, 500)),
    backend="local",
)
```

- **区间与偏移单位**：`crop_bbox_xyz` 采用从 `0` 开始的左闭右开 `XYZ` **体素区间** `[start, stop)`（上例从起点裁出 `1000 × 1000 × 500` 个体素）；若额外传入裁剪参数 `offset`，其单位也是体素索引而非纳米。
- **自动更新物理原点**：裁剪完成后，`roi.zarr/volumes/raw` 属性中的 `offset`（单位 nm）会自动加上起始体素乘以体素间距的位移量。请务必核对输出数组的 `shape` 与新 `offset`——正是这个更新后的纳米原点，保证了你在 `roi.zarr` 上跑出的分割标签和突触点仍能准确叠回 `raw.zarr` 的对应位置（对子块做二次裁剪时同样会自动累加）。

## 4. 分块旋转、重采样、Precomputed 导入与 WEBKNOSSOS 交付

- **90° 整数倍分块旋转（`rotate_zarr`）**：按 90° 的整数倍绕 `X`、`Y`、`Z` 轴旋转三维数组，并随轴置换自动更新 `resolution`。当源数组带有物理 `offset` 时，函数会重新换算旋转后的下角原点，使体积在物理空间中的几何中心保持不变。底层通过 Dask 分块流式读写并限制工作线程数，无需将整个大体积一次性载入内存；建议通过 `output_dataset_name` 写入同一容器内的新数组路径以保留原图。
- **空间重采样（`resample_zarr` / `downsample_zarr` / `upsample_zarr`）**：调用时在目标间距 `target_resolution` 与缩放倍率 `scale_factors` 中**二选一**填写。连续灰度原图可选线性插值（`"linear"`），而**整数分割标签必须使用最近邻插值（`interpolation="nearest"`）**，否则会在相邻实例边界处插值出错误的伪标签 ID。
- **大体积 Precomputed 导入（`precomputed_to_zarr`）**：导入横截面很宽的 Neuroglancer Precomputed 数据时，默认 `mode="large"` 会在 `XY` 平面自动分瓦片流式读取（单批空间读取上限约 128 MiB），避免撑爆内存；体积较小时可选 `mode="small"` 整层预取；若需手动精细调节 `max_batch_bytes`、`max_workers` 或 `xy_tile`，可将 `mode` 设为 `None`。
- **向 WEBKNOSSOS 交付多层数据（`zarr2_to_zarr3`）**：将 Zarr 数据集导出为 WEBKNOSSOS 原生可读的 Zarr3 目录时，灰度原图传 `category="color"`，实例分割标签传 `category="segmentation"`。向同一个 WEBKNOSSOS 数据集添加多个图层时，**请按顺序逐个作业串行写入**，确保根目录下的 `datasource-properties.json` 能完整登记每一层元数据而不会发生并发改写冲突；写完基础层后，可用 `downsample_webknossos_layer` 生成多级低分辨率金字塔。关于 Zarr v2/v3 选择与跨模块坐标系的更多细节，请继续阅读 [Zarr 格式与坐标]({{ "/zh/zarr/" | relative_url }})。

## 技术资料

- [ConnectIO tutorials 脚本参考](https://happ1hua.github.io/ConnectIO-docs/reference/tutorials/)
- [Neuroglancer Zarr 可视化参考](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-visualization/)
