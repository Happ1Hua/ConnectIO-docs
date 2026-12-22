---
layout: default
title: Weights and inference configs
lang: en
permalink: /en/models/
---

# Match Pre-Trained Checkpoints to Your Volume

Running pre-trained inference requires only **a calibrated 3D raw volume** and **its matching model checkpoint** (ground-truth labels and masks are needed only for supervised training or fine-tuning). Among ConnectIO's four deep-learning workflows, the `mito-joint` checkpoint ships inside the repository under `connectio/mito_segmentation/models/joint/`, while LSD/ACRLSD, Synful, and vesicle weights are stored externally and paired with your raw volume via `connectio-models configure`.

## Copyright and access
{: #copyright}

Vesicle segmentation retains the [MIT notices](https://github.com/Happ1Hua/ConnectIO/blob/main/connectio/vesicle_segmentation/vesicle_pytorch/LICENSE) for [VesiclePy](https://github.com/PytorchConnectomics/VesiclePy) and [PyTorch Connectomics](https://github.com/PytorchConnectomics/pytorch_connectomics/tree/8f242a5a363c797e7dc63c07215518c1f01182fc). The six external vesicle files, including the random forest, require separate authorization for redistribution. See [vesicle settings and storage]({{ "/en/vesicle/" | relative_url }}).

Copyright © 2026 ConnectIO contributors. Original ConnectIO software is licensed under the [MIT license](https://github.com/Happ1Hua/ConnectIO/blob/main/LICENSE). Third-party components retain their own copyright notices and terms. See [third-party notices](https://github.com/Happ1Hua/ConnectIO/blob/main/THIRD_PARTY_NOTICES.md) for the [LSD](https://github.com/funkelab/lsd), [Synful](https://github.com/funkelab/synful), PyTorch Connectomics, mAP_3Dvolume and COCO attributions.

Users with access may download and use [ConnectIO-LSD](https://huggingface.co/happyhua1/ConnectIO-LSD) (LSD and ACRLSD) and [ConnectIO-Synful](https://huggingface.co/happyhua1/ConnectIO-Synful) under the applicable permissions and model terms. Sign in with an authorized account and use the pinned revisions and checksums below. If a repository is unavailable to your account, contact the repository owner for access.

The respective rights holders retain copyright in the checkpoints, images and annotations. The software license grants no additional rights to those materials. Obtain permission before mirroring, redistributing or sublicensing a model unless its terms already allow it. The ConnectIO package includes only the lab-trained mitochondrial checkpoint. See the [weight distribution policy](https://github.com/Happ1Hua/ConnectIO/blob/main/MODEL_WEIGHTS.md).

## 1. Available Model Bundles

| `--bundle` Name | Local Checkpoint Path(s) | Training Step(s) | Target Task & Input Convention |
| --- | --- | --- | --- |
| `spider` | `spider/lsd_450000.pt` + `spider/acrlsd_230000.pt` | 450,000 / 230,000 | `8×8×8 nm` `XYZ` FIB-SEM neuron affinity prediction |
| `digspider` | `digspider/lsd_20000.pt` + `digspider/acrlsd_5000.pt` | 20,000 / 5,000 | Digspider-fine-tuned neuron LSD + ACRLSD pair |
| `multidataset` | `multidataset/lsd_400000.pt` + `multidataset/acrlsd_200000.pt` | 400,000 / 200,000 | Multi-dataset general neuron LSD + ACRLSD pair |
| `synful-e1sp5d3` | `e1sp5d3/paired_600000.pt` | 600,000 | `ZYX` nm-calibrated postsynaptic site & partner vector prediction |
| `mito-joint` | Bundled `joint/spider_fibsem_mito_v1.pt` | 2,000 (selected on holdouts) | `8 nm` lateral `uint8` mitochondrial instance segmentation |
| `vesicle` | External `vesicle/{large,hard,hard_core,direct2,step40}.pt` + `ranker.joblib` | 1,500 (large) / 6,000 & 40 (small) | `8×8×8 nm` isotropic `uint8` large & small vesicle instance segmentation |

## 2. Download and Verify External LSD and Synful Checkpoints

If you do not yet have a local copy of the weights and your Hugging Face account has access to the model repositories, download the pinned revisions onto shared storage and verify `SHA256SUMS` before running jobs on compute nodes:

```bash
export HF_ENDPOINT=https://huggingface.co
hf auth login
hf download happyhua1/ConnectIO-LSD --revision 198285c3fa854981ffda10d314cafc347eb0a295 --local-dir checkpoints/lsd
hf download happyhua1/ConnectIO-Synful --revision 14f3f7eff804d1d63c53e988e5f08e585cc199b1 --local-dir checkpoints/synful
(cd checkpoints/lsd && sha256sum -c SHA256SUMS)
(cd checkpoints/synful && sha256sum -c SHA256SUMS)
```

*Hashes and training initialization*: Each manifest's `upload_sha256` identifies the distributed `.pt` export (which can differ from the original raw training archive hash). Distributed exports contain model weights and architecture metadata for inference and weights-only fine-tuning (`--init-checkpoint`); resuming an interrupted training session (`--resume`) requires a native training checkpoint containing optimizer and sampler states.

## 3. Generate Configurations Automatically and Run Read-Only Preflight (`inspect`)

Use `connectio-models configure` to populate absolute paths and matching architecture parameters automatically, then run `inspect` before requesting GPUs (run inside a CPU allocation or set `export CONNECTIO_EXECUTION_BACKEND=local` on a workstation; under the default Slurm backend, wait for each command to finish before running a dependent check):

### Configure and Inspect Spider Neuron Affinities

Supply an `XYZ` raw Zarr calibrated at `8 × 8 × 8 nm` with a valid physical `offset`:

```bash
connectio-models configure --bundle spider \
  --checkpoint-dir checkpoints/lsd --raw /path/to/raw.zarr \
  --output results/spider --config-dir runs/spider
connectio-models inspect runs/spider/lsd.json
connectio-models inspect runs/spider/acrlsd.json --allow-pending-lsd
```

This writes `lsd.json`, `acrlsd.json`, and the combined `affinity.json` stage config under `runs/spider/`. Because the 10-channel LSD output does not exist before stage 1 runs, `--allow-pending-lsd` validates the planned upstream/downstream connection; repeat `connectio-models inspect runs/spider/acrlsd.json` without that flag once descriptors are written. Next steps continue in [From affinities to labels]({{ "/en/lsd-guide/" | relative_url }}).

### Configure and Inspect Paired Synful Synapse Detection

Supply a `ZYX` raw Zarr calibrated in nanometers:

```bash
connectio-models configure --bundle synful-e1sp5d3 \
  --checkpoint-dir checkpoints/synful --raw /path/to/raw.zarr \
  --output results/synful --config-dir runs/synful
connectio-synful inspect --config runs/synful/synful.json --inference-only
```

**What `inspect` verifies before GPU execution**:
1. Loads the checkpoint, records its `checkpoint_sha256` for provenance, and extracts embedded architecture parameters (`model_kwargs` for LSD or `model` plus partner vector scale `d_scale` for Synful; older weights lacking embedded metadata require explicit config fields).
2. Validates U-Net tile divisibility and samples up to a `32³` voxel corner block from `volumes/raw` to verify dtype and finite values.
3. Reports `output_resume_checked=false` to indicate that static preflight did not open an existing prediction ledger; verify actual GPU VRAM usage and biological detection quality on a small pilot ROI next. Continue to [Synapse detection]({{ "/en/synful/" | relative_url }}), [Vesicle segmentation]({{ "/en/vesicle/" | relative_url }}), or [Mitochondrial segmentation]({{ "/en/mito/" | relative_url }}).
