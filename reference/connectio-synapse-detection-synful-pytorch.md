---
layout: default
title: 'Synful PyTorch in ConnectIO'
permalink: /reference/connectio-synapse-detection-synful-pytorch/
---

# Synful PyTorch in ConnectIO

The integrated package is `connectio.synapse_detection.synful_pytorch`. It includes the valid-convolution Synful U-Net, TensorFlow-NPZ weight conversion, training and validation, resumable blockwise prediction, CC/NMS extraction, segmentation filtering, metrics, CSV interchange, and WEBKNOSSOS NML export. The standalone project's experiment outputs, logs, caches, hard-coded workspace wrappers, and checkpoints are deliberately not packaged.

该包提供 Synful PyTorch 网络、训练与验证、可恢复的分块推理、CC/NMS 提取、分割过滤、指标、CSV 交换和 WEBKNOSSOS NML 导出。原独立项目中的实验结果、日志、缓存、固定工作区包装器及 checkpoint 不进入 ConnectIO。

Private paired weights (authorized access required): [ConnectIO-Synful](https://huggingface.co/happyhua1/ConnectIO-Synful). Download, checksum and matching-model instructions: [English](https://happ1hua.github.io/ConnectIO-docs/en/models/) · [中文](https://happ1hua.github.io/ConnectIO-docs/zh/models/). 本地导出权重用于推理或初始化训练，不支持精确续训。

## Install and configure / 安装与配置

```bash
pip install -e '.[synful-pytorch]'
cp connectio/synapse_detection/configs/synful.example.json my-synful.json
connectio-synful --help
connectio-synful inspect --config my-synful.json
```

在 `my-synful.json` 中至少修改 `data.gt_file`、`data.inference_file`、训练/验证 ROI、输出目录及 `export.axis_order`。内部体数据、点和位移统一使用 ZYX 顺序和纳米单位；NML 的 XYZ 映射由 `export.axis_order` 显式控制，不应依靠重命名 CSV 表头修正。

At minimum, update the input paths, train/validation ROIs, output directories, and `export.axis_order`. Volumes, points, and vectors use ZYX order and nanometres internally. The NML XYZ mapping is explicit and dataset-specific.

## Commands / 命令

```bash
# 从头训练；--steps 表示本次新增步数
connectio-synful train --config my-synful.json --device cuda --steps 100

# 仅分块预测；相同签名和输出目录可安全续跑
connectio-synful predict --config my-synful.json \
  --checkpoint synful-results/training/latest.pt --device cuda

# 从已有完整预测场重新提取并导出
connectio-synful extract --config my-synful.json

# 预测完成后自动提取、过滤并导出 CSV/NML
connectio-synful run --config my-synful.json \
  --checkpoint synful-results/training/latest.pt --device cuda

# 在配置的验证 ROI 上评价 checkpoint
connectio-synful validate --config my-synful.json \
  --checkpoint synful-results/training/latest.pt --device cuda
```

`predict` and `run` require a checkpoint that provides both the indicator and partner-vector outputs. A legacy pair of independently trained single-task networks must remain a paired checkpoint; their encoders must not be merged.

预测结果使用 SQLite 完成记录和输入/权重/配置签名；签名变化时请使用新的输出目录。训练和全体积推理不会自动申请 Slurm 资源，请在 GPU allocation 内运行或由站点作业脚本调用。

Prediction uses an SQLite completion record plus an input/checkpoint/configuration signature. Use a new output directory when the signature changes. Training and full-volume inference do not request Slurm resources automatically.
