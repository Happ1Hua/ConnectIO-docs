---
layout: default
title: 安装与首次转换
lang: zh
permalink: /zh/getting-started/
---

# 安装与首次转换

**可选的 WEBKNOSSOS 工具**　WKW 转换使用 [MIT 许可的 wkw 库](https://github.com/scalableminds/webknossos-wrap/blob/master/LICENSE)。如需对 Zarr3 图层降采样，请用 `pipx install 'webknossos==2.0.7'` 和 `pipx inject webknossos 'click<8.2'` 单独安装 [AGPL-3.0 命令行工具](https://github.com/scalableminds/webknossos-libs/blob/v2.0.7/webknossos/LICENSE)。将 `CONNECTIO_WEBKNOSSOS_CLI` 设为其可执行文件绝对路径，或把该工具加入计算节点的 PATH。

在正式处理实验切片之前，建议先用包内自带的四张小型 PNG 切片在 CPU 上跑通一次本地转换。这样既能确认代码与存储依赖安装无误，也能直观了解 ConnectIO 在磁盘上组织 Zarr 数组与空间元数据的方式。后续若在集群上提交任务，可配合[作业监控页]({{ "/zh/gui/" | relative_url }})跟踪运行状态。

## 1. 安装基础软件包

在 Linux 的 Python 环境（建议 Python 3.10 及以上）中获取 [ConnectIO 仓库](https://github.com/Happ1Hua/ConnectIO)并以可编辑模式安装基础包。基础安装已包含二维切片预处理、层间配准、格式转换、示例数据以及只读作业监控器（若本地已有最新源码，直接从 `pip install` 开始即可）：

```bash
git clone https://github.com/Happ1Hua/ConnectIO.git
cd ConnectIO
python -m pip install -e .
connectio-gui --help
```

如果你在 Slurm 集群上部署，请确保计算节点与登录节点都能访问该代码目录、Python 环境、输入数据路径以及目标输出目录。

## 2. 运行首次转换并核对空间属性

下面的脚本在单机或交互式 CPU 节点上运行（通过 `backend="local"` 指定本地执行），把四张示例 PNG 按文件名顺序叠成三维 Zarr v3 容器，并立即读回 `volumes/raw` 数据集验证尺寸与轴顺序：

```python
from pathlib import Path
from tempfile import mkdtemp

import connectio.gui
from connectio import zarr_io
from connectio.conversion import png_stack_to_zarr

slices = Path(connectio.gui.__file__).parent / "examples" / "png-stack"
output = Path(mkdtemp()) / "example.zarr"
png_stack_to_zarr(str(slices), str(output), zarr_format=3, backend="local")

raw = zarr_io.open_group(str(output), mode="r")["volumes/raw"]
print(output, raw.shape, raw.dtype, list(raw.attrs["axes"]))
```

运行后应打印出临时目录路径、形状 `(32, 32, 4)`、数据类型 `uint8` 以及轴序 `['x', 'y', 'z']`——其中最后一维 `4` 对应四张按序堆叠的二维切片。示例为了方便重复试跑，每次都会写入新建的临时路径；处理真实实验数据时，请把 `output` 换成长期保存的新目录，并根据显微镜采集记录显式传入真实的体素间距 `resolution`（单位 nm）与物理原点 `offset`（整份转换函数默认拒绝覆盖已存在路径，以免误删旧结果）。

## 3. 按实验需求安装可选模块

ConnectIO 将重型深度学习依赖拆分为按需安装的扩展项，你可以把格式转换环境与 GPU 模型环境分开维护：

| 实验任务 | 在对应运行环境中执行的安装命令 |
| --- | --- |
| 格式转换、TIFF 质控/归一化/CLAHE、切片配准 | 上述基础安装（`python -m pip install -e .`） |
| LSD / ACRLSD 神经元亲和力预测与训练 | `python -m pip install -e '.[segmentation]'` |
| Mito 线粒体实例分割 | `python -m pip install -e '.[mito-pytorch]'` |
| 大小囊泡三维实例分割（`connectio-vesicle`） | `python -m pip install -e '.[vesicle-pytorch]'` |
| Synful 突触位点检测与配对 | `python -m pip install -e '.[synful-pytorch]'` |
| 本地大模型对话工具（`connectio-mcp`） | `python -m pip install -e '.[mcp]'` |

**几点环境注意事项**：
- **GPU 与分块凝聚依赖**：GPU 推理与训练需要安装与计算节点驱动匹配的 PyTorch；神经元分割中的分块超体素提取（`fragments`）与区域邻接图合并（`agglomerate`）还依赖 `requirements-segmentation.txt` 中的 Daisy/Funke 组件以及 MongoDB。
- **本机与集群后端切换**：绝大多数转换与处理函数默认采用 `backend="slurm"`，在登录节点调用时会提交作业并返回作业号；如果希望一直在当前工作站直接运行，既可在函数调用中传 `backend="local"`，也可在 Shell 中导出 `CONNECTIO_EXECUTION_BACKEND=local`。多环境探测、队列分区与资源配额详见[本机与 Slurm 执行]({{ "/zh/slurm/" | relative_url }})。
