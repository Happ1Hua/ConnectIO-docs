---
layout: default
title: 'ConnectIO tutorials'
permalink: /reference/tutorials/
---

# ConnectIO tutorials

Runnable local/Slurm examples for conversion, processing, alignment, inference, and visualization. 修改路径后可在本地或 Slurm 运行。

For a workstation, first set `export CONNECTIO_EXECUTION_BACKEND=local`. Compute examples use `SLURM = None` to inherit this setting; use `True`/`False` only for an explicit override. 本地部署先设置该环境变量；示例中的 `SLURM = None` 会继承设置。Slurm 资源参数在本地模式下不生效，线程和 worker 数量需按本机资源配置。

- [English tutorial index](https://happ1hua.github.io/ConnectIO-docs/en/modules/)
- [中文教程索引](https://happ1hua.github.io/ConnectIO-docs/zh/modules/)
- [Slurm options in English](https://happ1hua.github.io/ConnectIO-docs/en/slurm/) · [Slurm 参数中文说明](https://happ1hua.github.io/ConnectIO-docs/zh/slurm/)

GUI users can run 25 tutorial preprocessing/conversion/volume operations with editable forms and QC report previews. Use the upper-right 中文 / English toggle. See [GUI guide](https://happ1hua.github.io/ConnectIO-docs/en/gui/) / [中文 GUI 指南](https://happ1hua.github.io/ConnectIO-docs/zh/gui/).

GUI 用户可通过表单执行 25 项教程前序操作，查看 QC 报告；右上角支持中英文切换。

## WEBKNOSSOS 数据集

- [Neuroglancer 查看 Zarr2 / WEBKNOSSOS Zarr3](https://happ1hua.github.io/ConnectIO-docs/reference/connectio-visualization/)：支持分片 Zarr3、倍率选择和全局坐标 ROI，沿用现有本地/Slurm 启动入口。
- [Zarr2 → Zarr3](https://github.com/Happ1Hua/ConnectIO/blob/codex/connectio-gui-v1/tutorials/zarr2_to_zarr3.py)：从 raw/segmentation Zarr2 数组新建 WEBKNOSSOS dataset；可选附加 agglomerate mappings，并在转换后为 segmentation 生成粗倍率。
- [为已有 dataset 补倍率](https://github.com/Happ1Hua/ConnectIO/blob/codex/connectio-gui-v1/tutorials/webknossos_downsample.py)：仅对指定的 Zarr3 图层调用 WEBKNOSSOS 官方 CLI，适合已有 WKW raw + Zarr3 segmentation 的数据集；默认经 Slurm 提交。
- [segmentation 阶段配置](https://github.com/Happ1Hua/ConnectIO/blob/codex/connectio-gui-v1/connectio/segmentation/configs/stages/06_webknossos_agglomerate.example.json)：将 `output_type` 设为 `agglomerate` 生成可切换 threshold 的 ID Mapping；固定阈值结果使用 `output_type="segmentation"`。
- [独立降采样阶段配置](https://github.com/Happ1Hua/ConnectIO/blob/codex/connectio-gui-v1/connectio/segmentation/configs/stages/07_webknossos_downsample.example.json)：修改 `dataset_path` 后运行 `connectio-segmentation-stage webknossos-downsample <配置文件>`。

请先修改示例路径。agglomerate mapping 使用的 segmentation 底层必须是对应的 dense fragments，不能直接改用原始稀疏 ID 标签。`datasource-properties.json` 位于 dataset 根目录；发布到 WEBKNOSSOS 时保留完整目录，并确认 datastore 账户有读取权限。详见[中文分割文档](https://happ1hua.github.io/ConnectIO-docs/zh/segmentation/)。

## Zarr2 / Zarr3

转换与裁剪教程默认新输出为 **Zarr3**，可以通过 `--zarr-format 2` 切换为 Zarr2，或显式指定 `--zarr-format 3`。先修改脚本内的示例输入、输出路径，再运行：

```bash
# 本地运行；Slurm 用户可沿用脚本内的 SLURM_OPTIONS。
export CONNECTIO_EXECUTION_BACKEND=local
python tutorials/tiff_to_zarr.py                  # 默认 Zarr3
python tutorials/tiff_to_zarr.py --zarr-format 2  # Zarr2
python tutorials/png_stack_to_zarr.py --zarr-format 3
python tutorials/hdf5_to_zarr.py --help
```

同样适用于 `txm_to_zarr.py`、`wkw_to_zarr.py`、`precomputed_to_zarr.py` 和 `crop_zarr.py`。TIFF 教程中的 hyperstack、3D TIFF 注释示例，以及 precomputed 大体积注释示例，也传递相同格式选项。脚本顶部的 `ZARR_FORMAT = 3` 可用于修改本脚本默认值；命令行选项优先。

Existing output stores must match the selected format; use a new output directory to switch formats. 追加到已有容器时，所选格式必须匹配现有格式；切换格式请使用新的输出目录。

`rotate_zarr.py`、`resample_zarr.py` 在现有容器内写入，继承该容器的格式。`zarr2_to_zarr3.py` 是专用 WEBKNOSSOS Zarr3 导出；`webknossos_downsample.py` 为现有 WK 图层生成倍率，均不提供 Zarr2 输出。HDF5/WKW/precomputed 导出、可视化和非 Zarr 图像处理脚本不使用本选项。

These seven conversion/crop scripts accept `--zarr-format {2,3}` and default to 3. The Python workflow APIs continue to default new stores to Zarr2 unless `zarr_format=3` is supplied. Model configs accept the same top-level field. 详见 [English](https://happ1hua.github.io/ConnectIO-docs/en/zarr/) / [中文](https://happ1hua.github.io/ConnectIO-docs/zh/zarr/)。
