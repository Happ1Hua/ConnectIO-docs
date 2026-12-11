---
layout: default
title: 'E1Sp5D3 real-data integration run — 2026-10-03'
permalink: /reference/tests-synful-real-results/
---

# E1Sp5D3 real-data integration run — 2026-10-03

The numbered scripts in this directory were executed against the existing E1Sp5D3 annotated HDF5 crop, the corresponding raw/segmentation Zarr, and a trained independent-head paired checkpoint. The source GT contained 274 annotated pairs. The checkpoint architecture was read from the checkpoint; the generic `baseline.json` architecture did not match it. No large input data was copied into the repository.

The test used small, real ROIs and ran in a Slurm CPU allocation (`C64M256G`, 8 CPUs, 28 GiB). The compute run finished successfully in under one minute. GT-crop training/validation ROIs and the full-raw inference ROI were selected **independently**: the source project's GT-crop-to-full-raw transform has not been established. For full-raw inference, the test used the source project's known positive-control location `(4184, 10440, 5712)` nm in its internal ZYX convention. Preflight/inspection JSON, compute-step logs, resolved configuration, checkpoints, predictions, CSV/NML, metrics, and the machine-readable summary remain in the local Git-ignored workspace `tests/workspaces/synful_real/e1sp5d3_20261003_positive/`. They are deliberately not published with the source tree.

| Check | Observed result |
|---|---|
| Input/annotation inspection | GT raw 700³, labels 600³ at an 8 nm ZYX voxel size; 274 pairs total; selected train/validation ROIs contained 3/5 posts. |
| Paired-checkpoint fine-tuning | Two real-data steps completed; resume advanced from step 1 to 2; losses and validation loss were finite. |
| Real raw Zarr inference | One partial block was resumed to two completed blocks; probability/vector arrays were finite and carried the expected coordinates. |
| Positive-control raw-ROI extraction/filtering | At the configured source threshold, the small full-raw ROI yielded 7 candidates; 6 remained after neuron-segmentation filtering, producing a nonempty filtered NML. |
| Held-out GT validation | TP=1, FP=0, FN=4; precision=1.0, recall=0.2, F1≈0.333. |
| Nonempty real-candidate export | Validation yielded 1 candidate. Unfiltered CSV/NML contained 1 tree, 2 nodes and 1 edge; optional neuron-segmentation filtering rejected it, leaving 0 filtered trees. The NML coordinate mapping is checked against the real CSV and source voxel size. |
| Original TensorFlow NPZ conversion | The actual indicator and vector NPZ archives each converted successfully. All 38 tensors per model matched the corresponding side of the paired checkpoint exactly (maximum absolute difference 0). The converted single-task checkpoints were not treated as paired inference models. |

All stages passed their **functional assertions**. These values come from small, separately selected real ROIs after only two fine-tuning steps. The pre-trained checkpoint may already have seen the GT region, so the validation score is not an independent generalization estimate. The results are not a full-volume performance estimate, a statement that any candidate is biologically correct, or a substitute for manual visual review. The validation candidate's empty filtered result is an observed outcome of the current segmentation filter, not an export failure.

按顺序执行的脚本均通过真实数据功能检查。全量 raw 的已知阳性小 ROI 提取 7 对，分割过滤后剩 6 对；另行选定的 GT 验证 ROI 含 5 对，匹配 1 对，其验证候选经分割过滤后为 0。GT crop 到全量 raw 的坐标变换尚未确认，两组 ROI 不能直接对齐比较。两份真实 TensorFlow NPZ 的转换结果分别与 paired checkpoint 的 38 个对应张量完全一致。此结果只说明小 ROI 上的流程行为，不代表独立测试集或全体积精度，也不能代替人工审查。
