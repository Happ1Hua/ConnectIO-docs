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

- [English guide](https://happ1hua.github.io/ConnectIO-docs/en/vesicle/)
- [中文指南](https://happ1hua.github.io/ConnectIO-docs/zh/vesicle/)
- [English model guide](https://happ1hua.github.io/ConnectIO-docs/en/models/) · [中文模型说明](https://happ1hua.github.io/ConnectIO-docs/zh/models/)
