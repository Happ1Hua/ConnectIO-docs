---
layout: default
title: 'Neuroglancer Zarr 可视化'
permalink: /reference/connectio-visualization/
---

# Neuroglancer Zarr 可视化

`view_zarr` 支持本地 Zarr2 数组和 WEBKNOSSOS Zarr3 数据集（包括
`sharding_indexed`、transpose、zstd）。Zarr3 使用现有 TensorStore 依赖读取，
不需要升级项目的 `zarr<3`。

```python
from connectio.visualization import view_zarr

viewer = view_zarr(
    file_paths=["/path/to/dataset"],
    datasets=["color/4", "segmentation/4"],
    load_in_memory=False,
)
```

- 数据集根目录下可选择 `color/1`、`segmentation/4` 等显式倍率路径。
- `color`、`segmentation` 等层名自动选择该层最精细的可用倍率。
- 直接传入数组目录时，`datasets=["."]`；也可使用数组名称或路径后缀。
- 沿用原有教程启动方式时，设置 `ZARR_PATH` 为数据集根目录，
  `DATASETS=color/4,segmentation/4`。本地与 Slurm 启动共用相同读取逻辑。
- 当前每个所选数组创建一个 LocalVolume；不自动拼接磁盘上的多倍率金字塔。
  大体积数据可先选择粗倍率查看，再按需选择精细倍率。

WEBKNOSSOS 的尺度、单位、层类型和包围盒从 `datasource-properties.json`
读取，轴顺序来自数组 `dimension_names` 或倍率 `axisOrder`。显示区域裁到
包围盒，保留全局物理坐标；粗倍率包围盒向外取整到对应体素网格。
Zarr3 在构建 Dask 图前裁剪，避免为全局坐标原点到 ROI 之间的空白建立任务。
分割层使用标签类型及分割下采样，不按 dtype 猜测 WEBKNOSSOS 层类型。

普通 Zarr2 保留 `resolution`（nm）和 `offset`（nm）约定；未声明轴顺序时，
3D 默认 XYZ，4D 默认 CXYZ。声明 `_ARRAY_DIMENSIONS` 或 `axes` 时按声明使用。
单通道轴会去除，多通道保留 `c^`。懒加载为默认行为，内存加载预算按显示 ROI 估算。

## 其他 Neuroglancer 入口

`view_synapses(csv_path, zarr_path, zarr_dataset="color/4")` 使用相同的
Zarr2/Zarr3 数据选择和 ROI 读取方式，支持直接数组路径、层名和显式倍率。
CSV 的 `source_x/y/z`、`target_x/y/z` 是**全局 XYZ 纳米坐标**；ROI 裁剪
不会改变点的位置。底图轴顺序可以不是 XYZ，注释仍按 XYZ 物理坐标对齐。
底图是 WEBKNOSSOS segmentation 时按分割层显示。

`voxel_size` / `VOXEL_SIZE` 现在是元数据缺失时的 XYZ 回退尺度：
WEBKNOSSOS scale 或数组 resolution 优先，无元数据且未指定时仍为 8 nm。
已有突触教程可将 `ZARR_PATH` 改为 WEBKNOSSOS 根目录、
`ZARR_DATASET` 改为 `color/4`；`VOXEL_SIZE` 可留空。

LSD 的 `connectio-lsd-view <dataset-root> color/4 segmentation/4` 和
`connectio-view --viewer-type zarr` 共用 `view_zarr`；本地与 Slurm 均适用。

`connectio-view` 在 Slurm 提交后持续将 stdout/stderr 打印到当前终端，
包括 `LOCAL_URL` 和 SSH 隧道命令，无需再打开 `stdout.log`。
在 Connectio 终端按 Ctrl+C 可取消查看器作业。若 Slurm 状态查询持续失败，
启动器会报告作业号，便于稍后查看或取消。
Python 调用 `launch_neuroglancer(..., wait=False)` 会立即返回 `SlurmJob`。

设置 `--login-host` 和 `--local-port` 后，在自己的电脑建立隧道：
Windows 复制 `LOCAL_TUNNEL`（`ssh -F NUL -N ...`），
Linux/macOS 复制 `LOCAL_TUNNEL_POSIX`（`ssh -F /dev/null -N ...`）。
两种命令均忽略 SSH 配置文件中的转发规则。保持 SSH 终端运行并打开
`LOCAL_URL`；查看结束后，在 SSH 终端按 Ctrl+C 释放本机端口。

`connectio.conversion.zarr_to_precomputed` 也支持上述 Zarr2/Zarr3 选择方式：

```python
from connectio.conversion import zarr_to_precomputed

zarr_to_precomputed(
    dataset_root, output_dir, dataset_path="segmentation/4",
    max_workers=2, backend="local",
)
```

导出按 XYZ 排列、裁取 ROI 并保留尺度和全局 voxel_offset。默认从 WEBKNOSSOS
推断图层类型；普通数组默认 image，仍可用 `layer_type` 显式指定。
`voxel_size` 同样只在缺少元数据时回退。仅支持单通道导出，singleton 通道自动去除。
写入块向上对齐存储块尺寸，避免并行覆盖；并行入口脚本需要放在
`if __name__ == "__main__":` 内（spawn 子进程）。

HDF5 查看器继续接收 HDF5 文件；precomputed HTTP 查看器继续接收导出目录。
需要通过 HTTP 查看 Zarr3 时，先调用以上导出接口，再沿用 precomputed 查看器。
