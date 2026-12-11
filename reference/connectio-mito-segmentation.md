---
layout: default
title: 'Mitochondrial instance segmentation / 线粒体实例分割'
permalink: /reference/connectio-mito-segmentation/
---

# Mitochondrial instance segmentation / 线粒体实例分割

Native PyTorch MitoEM residual-SE U-Net+; JSON configuration, strict checkpoint conversion, paired multi-volume training, tiled BC inference, global watershed and native-grid export. No PyTorch Connectomics runtime dependency.

```bash
pip install -r requirements-mito.txt
pip install -e . --no-deps
connectio-models configure --bundle mito-joint \
  --checkpoint-dir connectio/mito_segmentation/models --raw /path/to/raw.zarr \
  --output mito-results --config-dir runs/mito
connectio-mito inspect --config runs/mito/mito.json
```

Allocate compute before `train`, `predict`, `segment` or `run`. 输入支持 XYZ/ZYX 并按块适配，最终 native 输出恢复输入轴顺序；模型内部仍为 ZYX、30×8×8 nm。联合权重是两个 GT 验证选出的第 2000 步。

- [English guide](https://happ1hua.github.io/ConnectIO-docs/en/mito/)
- [中文指南](https://happ1hua.github.io/ConnectIO-docs/zh/mito/)
- [English model guide](https://happ1hua.github.io/ConnectIO-docs/en/models/) · [中文模型说明](https://happ1hua.github.io/ConnectIO-docs/zh/models/)
