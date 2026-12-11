---
layout: default
title: 'Joint digspider + E1Sp5D3 Mito checkpoint'
permalink: /reference/connectio-mito-segmentation-models-joint/
---

# Joint digspider + E1Sp5D3 Mito checkpoint

Selected joint iteration 2000 of 5000. The model is converted losslessly into the native Connectio `MitoUNet` state dictionary; original training optimizer state is not a native-trainer resume state.

- Local converted file: `connectio/mito_segmentation/models/joint/spider_fibsem_mito_v1.pt`.
- Original retained file: `checkpoints/retained/mito/joint/selected_checkpoint.pth.tar`.
- `manifest.json`: origin, hashes and original validation selection.
- `parity.json`: optional reference implementation comparison performed on actual weights.
- [English documentation](https://happ1hua.github.io/ConnectIO-docs/en/mito/) · [中文文档](https://happ1hua.github.io/ConnectIO-docs/zh/mito/).

The converted 14.7 MB weight file is distributed directly in GitHub and the Python wheel. The optional Hugging Face mirror bundle is local; no Hub publication is implied.
