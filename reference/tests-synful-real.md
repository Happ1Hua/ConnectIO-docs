---
layout: default
title: 'Synful real-data end-to-end test / Synful 真实数据端到端测试'
permalink: /reference/tests-synful-real/
---

# Synful real-data end-to-end test / Synful 真实数据端到端测试

These numbered scripts run the **integrated ConnectIO Synful package** on an existing annotated HDF5 crop, a real raw Zarr with a segmentation layer, and a trained paired checkpoint. Inputs are opened read-only. The workspace, logs, configs, checkpoints, predictions, CSV/NML, metrics, and summary stay under the Git-ignored `tests/workspaces/synful_real/`; do not commit the data or absolute source paths.

这些脚本使用真实 HDF5 标注、raw Zarr、分割层和 paired checkpoint，按顺序检查 ConnectIO 中的新实现。原始输入只读，全部输出写入 Git 忽略的 `tests/workspaces/synful_real/`。

| Step | Script | What is checked |
|---|---|---|
| 00 | `00_preflight.py` | Input existence and geometry, annotation counts, checkpoint compatibility; selects small, disjoint annotated train/validation ROIs and writes an isolated config. |
| 01 | `01_inspect.py` | Public `inspect` command reports correct GT/raw geometry, paired annotations, and network output shape. |
| 02 | `02_train.py` | Two real-data fine-tuning steps, including optimizer resume, finite losses, and saved checkpoints. |
| 03 | `03_predict.py` | Real raw inference: one partial block, restart, two completed blocks, valid Zarr arrays and coordinates. |
| 04 | `04_extract_export.py` | Candidate extraction, CSV, optional segmentation filtering, and structurally valid WEBKNOSSOS NML. |
| 05 | `05_validate.py` | Held-out annotated ROI inference and TP/FP/FN, precision, recall, F1 checks. |
| 06 | `06_export_validation.py` | Export nonempty real held-out detections to CSV/NML both with and without optional segmentation filtering. |
| 07 | `07_verify.py` | Final provenance and output summary. |
| 08 (optional) | `08_convert_tf.py` | Convert actual indicator/vector TensorFlow NPZ archives and compare every tensor to the source paired checkpoint. Requires those two original archives. |

The source JSON should include `postprocessing` if the segmentation-filtering branch is to be tested. Step 00 reads the checkpoint's model architecture because a generic baseline configuration may not match a particular trained checkpoint. **Do not map a GT-crop annotation directly into the full raw Zarr** unless that transform has been established. Step 00 selects training/validation ROIs from GT and selects the full-raw inference ROI independently, using `--inference-anchor-nm Z Y X` or the source JSON's `test_roi`. It uses a reduced valid-convolution tile, so this is a **functional test on real data**, not a full-volume benchmark or a claim about production accuracy.

From the ConnectIO root, activate the environment containing PyTorch, HDF5, Zarr, and the Synful dependencies. Replace the example paths below with accessible real inputs:

```bash
SYNFUL_SOURCE_JSON=/path/to/pretrained.json
SYNFUL_CHECKPOINT=/path/to/paired_checkpoint.pt
SYNFUL_TEST_DIR="$PWD/tests/workspaces/synful_real/my_run"

python tests/synful_real/00_preflight.py \
  --workspace "$SYNFUL_TEST_DIR" \
  --source-config "$SYNFUL_SOURCE_JSON" --checkpoint "$SYNFUL_CHECKPOINT" \
  --inference-anchor-nm Z Y X
python tests/synful_real/01_inspect.py --workspace "$SYNFUL_TEST_DIR"

sbatch --chdir="$PWD" --output="$SYNFUL_TEST_DIR/slurm-%j.out" \
  --error="$SYNFUL_TEST_DIR/slurm-%j.err" \
  --export=ALL,SYNFUL_PYTHON="$(command -v python)" \
  tests/synful_real/run_gpu.sbatch --workspace "$SYNFUL_TEST_DIR" --start 2
```

The GPU job runs steps 02–07 sequentially. A CPU compute-node alternative is `run_cpu.sbatch`; prepare a fresh workspace with `00_preflight.py --input-shape 110 268 268 --cpu-threads 8`, then submit the same command with `run_cpu.sbatch`. CPU execution can be much slower. To run one step inside an existing allocation, invoke its Python script with `--workspace "$SYNFUL_TEST_DIR"`; set `SYNFUL_TEST_DEVICE=cpu` for a CPU allocation. `run_all.py` writes each step's log to `logs/` and its status to `run_status.json`; inspect `summary.json` after completion. Use a **new workspace** for a different checkpoint, ROI, extraction policy, or fresh run. The scripts never silently replace an existing preflight workspace.

On clusters with an available `C64M256G` queue, the tested CPU submission used `--partition=C64M256G --cpus-per-task=8 --mem=28G` to override the defaults in `run_cpu.sbatch`. Keep the Slurm output/error paths inside the prepared workspace and pass `--start 2` to `run_all.py` as in the GPU example.

If the original TensorFlow NPZ archives are available, run the optional conversion check separately inside a compute allocation:

```bash
python tests/synful_real/08_convert_tf.py --workspace "$SYNFUL_TEST_DIR" \
  --indicator-npz /path/to/indicator_tf.npz \
  --vectors-npz /path/to/vectors_tf.npz
```

The optional step writes converted checkpoints and a tensor-parity report to `tf_conversion/` in the ignored workspace. For Slurm, submit `run_tf_conversion.sbatch` with the same arguments and export `SYNFUL_PYTHON` as above. It is not part of `run_all.py` because most users will not possess the original NPZ archives.

训练与完整推理需先取得 Slurm GPU 或 CPU 计算资源，不要在登录节点运行。CPU 方案可用 `--input-shape 110 268 268 --cpu-threads 8` 和 `run_cpu.sbatch`，但可能较慢。`run_status.json` 和每步日志记录成功/失败，`summary.json` 汇总真实样本的结果。真实数据测试也不能代替完整体数据评估和人工图像审查。
