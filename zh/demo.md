---
layout: default
title: MCP 一键演示
lang: zh
permalink: /zh/demo/
---

# 用一句话运行 ConnectIO 演示

首次使用建议选 **basic**。在已接入 ConnectIO 的 MCP 客户端中输入

> 请用 ConnectIO 的 demo 工具运行 basic 演示，把结果保存在“首次演示”新目录，完成后给我报告路径和质检结果。

只需发出这一次请求。即使工作区为空，工具也会自动准备四张随软件提供的 32 × 32 灰度切片。演示只使用本地 CPU，不提交 Slurm 作业或联网下载权重。省略 `source` 时只使用内置数据。

## 选择演示

| preset | 运行内容 | 需要的权重 |
| --- | --- | --- |
| `basic` | PNG 转 Zarr，裁剪、HDF5 导出、旋转、TIFF 质检，用已知平移量验证配准 | 无 |
| `evaluation` | 用已知答案的合成数据检验神经元、突触和线粒体三类指标 | 无 |
| `mitochondria` | 线粒体预测、分水岭分割、还原到原图坐标 | 随包提供 |
| `neurons` | LSD 和 ACRLSD 推理，生成亲和力和连通分量预览 | Spider 两个文件 |
| `synapses` | Synful 配对预测，导出 CSV 和 NML | E1Sp5D3 配对权重 |
| `full` | 基础处理、合成评估、三个模型依次执行 | 随包权重和上述三个外部文件 |

例如，想检查评价公式，可以说“运行 evaluation 演示，列出三个任务的数值和预期值”。运行 `full` 前会检查全部依赖环境与所需权重文件是否存在。缺少权重时会提示文件名，在创建输出目录前停止。文件内容和模型兼容性在实际运行时验证。

## 调用与结果

`demo` 是独立的 MCP 工具。原有 `process` 的 53 个操作保持不变。直接调用工具时可先传入 `{}`，默认只预检 `basic`，返回 `ready` 时工作区不会新增结果。实际运行的参数示例为

```json
{"preset":"basic","output":"首次演示","execute":true}
```

省略 `output` 时使用 `demo-<preset>`。只允许工作区顶层的新目录，重跑请换名。返回 `completed` 后打开 `首次演示/report.md`，可查看切片预览、各阶段用时、指标和文件链接。程序可读取同目录下的 `report.json`。客户端等待超时时，先检查输出目录及运行标记 `.connectio-running`，避免重复执行。

- `basic` 生成的体积为 XYZ 32 × 32 × 4，裁剪为 20 × 12 × 3。合成配准样本的校正量为 X 方向 +5、Y 方向 −3 像素。质检图位于 `qc/`。
- `evaluation` 的预期结果包括 VOI split 为 1 bit、VOI merge 为 0、Rand split 为 1/3、Rand merge 为 1，突触双端容限为 400 nm 时 F1 为 0.5，以及线粒体 IoU 为 0.75 时 AP50 和 AP75 均为 1、mAP50:95 为 0.6。它们用于验证算法实现，不能用于评判预训练模型的精度。
- `full` 分别构造 `raw-30.zarr`（XYZ 8 × 8 × 30 nm）和 `raw-8.zarr`（8 nm 等距）。这两种假定标定只用于演示。真实数据请使用采集记录。四张小图可能产生空分割或空配对表，神经元连通分量数也不能视为已确认的神经元数。

## 预览自己的线粒体数据

ConnectIO 提供 `files`、`operations`、`process`、`jobs`、`demo` 五个主要 MCP 工具。向 `demo` 传入 `{"preset":"mitochondria","source":"sample.zarr","output":"preview"}` 即可预检工作区内的样本。只有这个预设接受 `source`。数据集 `volumes/raw` 应为 XYZ 轴序、`uint8` 类型，体素间距为 8 × 8 × 30 nm，尺寸不超过 128 × 128 × 8 体素。输出目录须为工作区顶层的新目录。

加入 `"execute":true` 即可在 CPU 上运行，返回与原图对齐的标签路径和实例数。上文的报告文件仅适用于内置数据。旧版 `mitochondria` 别名仍接受 `source` 和 `output`。如需 GPU 推理，请在已启用 Slurm 和 GPU 的服务上通过 `process` 调用 `mito-run`。

## 管理员接入

使用 Python 3.10 或更高版本，在 ConnectIO 源码目录安装。基础处理和合成评估只需第一条命令。要演示三个模型，可改用第二条命令。

```bash
python -m pip install -e '.[mcp]'
python -m pip install -e '.[mcp,segmentation,mito-pytorch,synful-pytorch]'
```

创建专用数据目录，把下方配置中的两个绝对路径替换为实际路径，保存到客户端设置后重启 MCP 服务。客户端通过标准输入输出启动服务。

```json
{
  "mcpServers": {
    "connectio": {
      "command": "/path/to/env/bin/connectio-mcp",
      "args": ["--workspace", "/path/to/demo-workspace"]
    }
  }
}
```

若模型环境单独安装，可在 `args` 中追加 `"--python", "/path/to/model-env/bin/python"`。完整演示可能需要数分钟，请给客户端留足等待时间。按[权重与访问权限说明]({{ "/zh/models/" | relative_url }}#copyright)取得授权文件后，在 `args` 中追加 `"--checkpoints", "/path/to/checkpoints/upload"`。该目录下应有

```text
lsd/spider/lsd_450000.pt
lsd/spider/acrlsd_230000.pt
synful/e1sp5d3/paired_600000.pt
```
