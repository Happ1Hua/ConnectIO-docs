---
layout: default
title: 'Vesicle instance segmentation / 大小囊泡实例分割'
permalink: /reference/connectio-vesicle-segmentation/
---

# Vesicle instance segmentation / 大小囊泡实例分割

Native PyTorch 3D large & small synaptic vesicle segmentation (`connectio-vesicle`) for 8 nm isotropic uint8 EM volumes. Large vesicles use residual-SE `UNet3D` with hysteresis BCD watershed and secondary watershed review; small vesicles use `SmallVesicleNet3DV2` (`g01`, `direct2`, or `s01` profiles), optional 51-feature random-forest reranking, cross-class overlap veto against large vesicles, two-shell background-adaptive gray trimming, and whole-instance screening.

```bash
pip install -r requirements-vesicle.txt
pip install -e . --no-deps
connectio-vesicle verify --weights-dir /path/to/checkpoints/vesicle --backend local
connectio-models configure --bundle vesicle \
  --checkpoint-dir /path/to/checkpoints/vesicle --raw /path/to/raw.zarr \
  --output vesicle-results --config-dir runs/vesicle
connectio-vesicle inspect --config runs/vesicle/vesicle.json --backend local
```

External weights (`large.pt`, `hard.pt`, `hard_core.pt`, `direct2.pt`, `step40.pt`, `ranker.joblib`) are not bundled in ConnectIO Python distributions and are verified against `connectio/vesicle_segmentation/models/default/sha256.json`. Set `CONNECTIO_VESICLE_WEIGHTS_DIR` or pass `--weights-dir` / `--checkpoints`.

Single-process runs write cores directly to `merged.h5`. Choose `plan` → `tile` → `finish` to keep resumable tile files. Precision and batch overrides can change labels. See the [module license](https://github.com/Happ1Hua/ConnectIO/blob/main/connectio/vesicle_segmentation/vesicle_pytorch/LICENSE) and [weight policy](https://github.com/Happ1Hua/ConnectIO/blob/main/MODEL_WEIGHTS.md).

单进程运行直接写入全局预测场。如需按块恢复，请使用分阶段命令。调整精度或批量可能改变标签。再分发软件时须保留模块许可，模型文件需单独授权。

## Quantitative evaluation / 定量评估

Run `connectio-vesicle evaluate` once per class against aligned, fully annotated 8 nm instance labels. Use the CPU `vesicle` MCP operation with `action=evaluate` and `mode=large` or `mode=small` for previews.

```bash
connectio-vesicle evaluate --kind large --gt gt-large.h5 \
  --prediction results/large/final.h5 --output eval-large --backend local
connectio-vesicle evaluate --kind small --gt gt-small.h5 \
  --prediction results/small/final.h5 --output eval-small --backend local
```

Each `metrics.json` reports foreground Dice and IoU plus instance precision, recall, F1 and TP/FP/FN counts. The default one-to-one matching threshold is IoU ≥ 0.5.

评估只读访问标签，按类别分别输出 `metrics.json`，包含前景 Dice、IoU 以及实例精确率、召回率、F1 和 TP、FP、FN。默认匹配条件为 IoU ≥ 0.5。

- [English guide](https://happ1hua.github.io/ConnectIO-docs/en/vesicle/)
- [中文指南](https://happ1hua.github.io/ConnectIO-docs/zh/vesicle/)
- [English model guide](https://happ1hua.github.io/ConnectIO-docs/en/models/) · [中文模型说明](https://happ1hua.github.io/ConnectIO-docs/zh/models/)
