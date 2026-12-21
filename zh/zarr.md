---
layout: default
title: Zarr 格式与坐标
lang: zh
permalink: /zh/zarr/
---

# Zarr 格式与物理坐标约定

ConnectIO 底层通过统一的 `connectio.zarr_io` 门面同时支持读取 **Zarr v2**（基于 `zarr<3`）和 **Zarr v3**（基于 `tensorstore>=0.1.69`），并且从不篡改第三方库的全局 `zarr` 模块。只要容器目录存在，读取函数会自动根据 `.zarray`/`.zgroup` 或 `zarr.json` 识别版本；只有新建输出时才需要留意默认格式。

## 1. 何时生成 Zarr v2，何时生成 Zarr v3

不同调用入口的默认输出版本如下表所示：

| 调用方式 | 新建输出的默认格式 | 如何切换格式 |
| --- | --- | --- |
| 直接调用 Python 转换或裁剪函数 | 默认 **Zarr v2**（兼顾旧脚本兼容性） | 显式传入 `zarr_format=3`，或设置环境变量 `CONNECTIO_ZARR_FORMAT=3` |
| `tutorials/` 教程脚本、GUI 与 MCP 转换工具 | 默认 **Zarr v3** | 命令行传 `--zarr-format 2`，或在参数中指定 `zarr_format=2` |
| 在已有容器内新建数组（旋转、重采样） | 自动继承所在容器的已有格式 | 若需跨版本转换，请输出到全新的顶层 `.zarr` 目录 |
| WEBKNOSSOS 原生数据集导出（`zarr2_to_zarr3`） | 固定 **Zarr v3**（附带 `datasource-properties.json`） | 如需旧版 WKW 格式，改用 `zarr_to_wkw` |

```python
from connectio.conversion import tiff_stack_to_zarr

tiff_stack_to_zarr("aligned", "new.zarr", resolution=(8, 8, 30), zarr_format=3, backend="local")
```

在 LSD、Mito、Synful 或 Funke 后处理的 JSON 配置中，同样可以通过 `"zarr_format": 3` 指定新产物的存储版本。需要注意：**同一个 Zarr 容器内不能混放 v2 与 v3 数组**；向已有容器追加新数据集时，若显式指定了与容器不符的 `zarr_format`，程序会立即报错拦截。此外，Zarr v3 适配器针对定长数值/布尔体素数组以及 `Blosc`、`zstd`、`gzip` 压缩做了专门优化，若包含变长字符串或 Python 对象元数据，请存入数组 `attrs` 属性或独立 JSON 文件中。

## 2. 普通 Zarr 与 WEBKNOSSOS 图层的坐标定位

- **普通 Zarr 数组（如 `volumes/raw`）**：直接从数组自身的 `attrs`（以及 Zarr v3 的 `dimension_names`）读取 `axes`、`resolution`（nm/体素）和 `offset`（nm）。数组逻辑下标 `(0, 0, 0)` 对应当前数据块的起点，而 `offset` 记录了该起点在整个生物样本物理坐标系中的纳米位置。
- **WEBKNOSSOS Zarr3 数据集**：可以用 `color/1`、`segmentation/4` 这类相对路径直接指定图层与降采样倍率；若只传图层名（如 `color`），读取器会自动选用该图层最精细的可用倍率。为了避免读取外围无意义的空白区域，`zarr_io` 会按 `datasource-properties.json` 中记录的包围盒自动裁去全局填充、把比例尺统一换算为纳米，并按 `dimension_names` 或 `axisOrder` 排好轴序（较粗倍率的包围盒会向外对齐到对应体素网格）。

当你在上述任意数组上继续做几何操作时，请记住两条规则：
1. **裁剪按局部体素索引填写**：`crop_zarr` 的区间相对于当前逻辑数组起点计算（除非你显式传入了非零的体素级裁剪偏移 `offset`），裁出的新数组会自动算好新的物理纳米 `offset`。
2. **不要原地覆盖已登记图层**：对已有容器（尤其是 WEBKNOSSOS 数据集）做旋转或重采样时，请为 `output_dataset_name` 指定新的数据集名称；当下游模型要求的体素间距与采集间距不同时，应先显式重采样生成匹配分辨率的新数组，切勿直接手改元数据里的 `resolution`。

## 3. 跨模块（LSD、Mito、Synful）的轴序与导出对齐

不同深度学习模型源自各自的训练约定，ConnectIO 在读写边界上对轴序做了明确校验与自动衔接：

- **LSD / ACRLSD 神经元分割与训练**：Spider 预设推理使用 `XYZ` 轴序（`8×8×8 nm`）。在自定义训练配置中，你可以把 `datasets.raw`、`datasets.labels` 和 `datasets.mask` 直接指向普通 Zarr 路径或 WEBKNOSSOS 的 `color/1`、`segmentation/1` 与掩膜层，开跑前请先确认三者覆盖完全一致的物理空间范围。
- **Mito 线粒体分割**：`connectio-mito` 可直接读取声明了 `XYZ` 或 `ZYX` 纳米标定的 `uint8` 原图，内部自动按模型所需的 `ZYX` 网格推理与分水岭分割，最后在 `restore` 阶段把实例标签精确还原回与输入原图完全一致的轴序、形状和物理 `offset`（位于 `native.zarr/volumes/mitochondria`）。
- **Synful 突触检测与表格/骨架导出**：原生 `connectio-synful` 命令行读取 `ZYX` 纳米标定数组（WEBKNOSSOS 图层也可通过 `zarr_io.as_axes(..., "zyx")` 以只读 `ZYX` 视图接入；MCP 的 `synful` 操作则会自动为 `XYZ` 输入生成 `ZYX` 推理副本）。阅读导出的突触结果时请区分两套坐标系：**CSV 配对表（`03.synapses.csv`）**按列名明确标记了突触前后的物理纳米世界坐标，而 **WEBKNOSSOS NML 骨架（`06.synapses.nml`）**中的节点则使用倍率 `1` 下的 `XYZ` 体素坐标（详细换算公式见[突触检测]({{ "/zh/synful/" | relative_url }})）。

双格式一致性回归测试已对 Zarr v2 与 Zarr v3 下的像素值、分割标签、物理原点传递及断点恢复行为做了逐项比对，详见 [Zarr 双格式验证记录]({{ "/validation/zarr3-26.10.28.json" | relative_url }}) 与 [教程格式验证记录]({{ "/validation/tutorial-formats-26.11.05.json" | relative_url }})。
