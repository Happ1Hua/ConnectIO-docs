---
layout: default
title: 权重与推理配置
lang: zh
permalink: /zh/models/
---

# 模型权重管理与推理配置预检

直接调用现成模型对新样本做推理时，你只需要准备好**带物理标定的三维原图数组**和**与该模型配套的权重文件**（只有监督微调或从头训练才需要人工真值标注）。ConnectIO 的四类深度学习模型中，线粒体分割（`mito-joint`）权重已随源码内置在 `connectio/mito_segmentation/models/joint/`；而 LSD / ACRLSD 神经元分割、Synful 突触检测与大小囊泡分割权重均以外部目录方式管理，可通过 `connectio-models configure` 一键生成匹配的配置。

## 版权与访问权限
{: #copyright}

囊泡模块保留了 [VesiclePy](https://github.com/PytorchConnectomics/VesiclePy) 和 [PyTorch Connectomics](https://github.com/PytorchConnectomics/pytorch_connectomics/tree/8f242a5a363c797e7dc63c07215518c1f01182fc) 的 [MIT 版权与许可声明](https://github.com/Happ1Hua/ConnectIO/blob/main/connectio/vesicle_segmentation/vesicle_pytorch/LICENSE)。六个外部文件（含随机森林）须单独确认再分发权限。详见[囊泡推理与存储设置]({{ "/zh/vesicle/" | relative_url }})。

版权所有 © 2026 ConnectIO 贡献者。ConnectIO 自有代码采用 [MIT 许可证](https://github.com/Happ1Hua/ConnectIO/blob/main/LICENSE)。第三方组件保留各自的版权声明和许可条款。[第三方声明](https://github.com/Happ1Hua/ConnectIO/blob/main/THIRD_PARTY_NOTICES.md)列出了 [LSD](https://github.com/funkelab/lsd)、[Synful](https://github.com/funkelab/synful)、PyTorch Connectomics、mAP_3Dvolume 和 COCO 等来源。

已获访问权限的用户可根据相应授权和模型条款，下载并使用 Hugging Face 上的 [ConnectIO-LSD](https://huggingface.co/happyhua1/ConnectIO-LSD)（含 LSD 和 ACRLSD）与 [ConnectIO-Synful](https://huggingface.co/happyhua1/ConnectIO-Synful) 权重。请用获授权的账号登录，按下文固定版本下载并核对文件哈希。若账号无法访问，请联系模型仓库所有者申请权限。

模型权重、图像和标注的版权归各自权利人所有。代码的 MIT 许可不额外授予这些材料的使用或分发权。除非模型条款已经允许，镜像、再分发或转授权前应另行取得许可。ConnectIO 软件包仅包含本实验室自行训练的线粒体权重，详见[模型分发说明](https://github.com/Happ1Hua/ConnectIO/blob/main/MODEL_WEIGHTS.md)。

## 1. 预设模型包（Bundle）一览

| `--bundle` 名称 | 本地相对路径与配套权重文件 | 训练迭代步数 | 适用任务与输入约定 |
| --- | --- | --- | --- |
| `spider` | `spider/lsd_450000.pt` + `spider/acrlsd_230000.pt` | 450,000 / 230,000 | 8×8×8 nm `XYZ` FIB-SEM 神经元亲和力预测 |
| `digspider` | `digspider/lsd_20000.pt` + `digspider/acrlsd_5000.pt` | 20,000 / 5,000 | 在 Spider 基线上针对 digspider 样本微调的神经元权重 |
| `multidataset` | `multidataset/lsd_400000.pt` + `multidataset/acrlsd_200000.pt` | 400,000 / 200,000 | 多数据集联合训练的通用神经元 LSD / ACRLSD 权重 |
| `synful-e1sp5d3` | `e1sp5d3/paired_600000.pt` | 600,000 | `ZYX` 纳米标定原图的突触后位点与配对向量联合预测 |
| `mito-joint` | 包内自带 `joint/spider_fibsem_mito_v1.pt` | 2,000（联合微调选优） | 横向 8 nm `uint8` 原图的线粒体实例分割 |
| `vesicle` | 外部 `vesicle/{large,hard,hard_core,direct2,step40}.pt` + `ranker.joblib` | 1,500（大泡）/ 6,000 与 40（小泡） | `8×8×8 nm` 等体素 `uint8` 大小囊泡三维实例分割 |

## 2. 下载并校验外部 LSD 与 Synful 权重

若本地尚未缓存权重，且你的账号具备对应 Hugging Face 仓库的访问权限，可按固定修订号（revision）下载并通过 `SHA256SUMS` 校验文件完整性（若集群计算节点无外网，请在登录节点下载到共享存储后直接使用本地路径）：

```bash
export HF_ENDPOINT=https://huggingface.co
hf auth login
hf download happyhua1/ConnectIO-LSD --revision 198285c3fa854981ffda10d314cafc347eb0a295 --local-dir checkpoints/lsd
hf download happyhua1/ConnectIO-Synful --revision 14f3f7eff804d1d63c53e988e5f08e585cc199b1 --local-dir checkpoints/synful
(cd checkpoints/lsd && sha256sum -c SHA256SUMS)
(cd checkpoints/synful && sha256sum -c SHA256SUMS)
```

*关于哈希与续训的说明*：随权重分发的清单中 `upload_sha256` 对应当前导出后的 `.pt` 文件（可能与早期原始训练归档的哈希不同）。这类分发权重只保留推理所需的网络参数与结构描述，因此既可直接用于推理，也可用 `--init-checkpoint` 作为新训练的初始权重；若要用 `--resume` 精确接续某次中断的训练，则必须使用你本地训练目录中包含了优化器动量与采样进度的保存点。

## 3. 自动生成推理配置并做只读预检（Inspect）

为避免手写 JSON 时填错模型结构参数或相对路径，建议用 `connectio-models configure` 自动生成写入绝对路径的配置文件，并在正式申请 GPU 前运行 `inspect` 做快速预检（在单机或已分配的交互式 CPU 节点上请先执行 `export CONNECTIO_EXECUTION_BACKEND=local`；若使用默认 Slurm 后端，请等前一条命令完成后再跑下一条）：

### 生成并预检 Spider 神经元亲和力配置

Spider 预设要求输入原图为 `XYZ` 轴序、`8 × 8 × 8 nm` 体素间距并带有有效物理原点：

```bash
connectio-models configure --bundle spider \
  --checkpoint-dir checkpoints/lsd --raw /path/to/raw.zarr \
  --output results/spider --config-dir runs/spider
connectio-models inspect runs/spider/lsd.json
connectio-models inspect runs/spider/acrlsd.json --allow-pending-lsd
```

执行后会在 `runs/spider/` 下生成底层的 `lsd.json`、`acrlsd.json` 以及串联两步的阶段配置 `affinity.json`。由于此时第一阶段的 10 通道 LSD 数组尚未生成，检查 `acrlsd.json` 时加上 `--allow-pending-lsd` 可以提前校验计划中的上下游路径与网格衔接关系；待 LSD 实际跑完后，去掉该参数再复查一次即可确认真实落盘数组无误。后续推理与分块凝聚步骤见[从亲和图生成标签]({{ "/zh/lsd-guide/" | relative_url }})。

### 生成并预检 Synful 突触检测配置

Synful 配对预设要求输入原图按 `ZYX` 存储且空间元数据以纳米（`nm`）为单位：

```bash
connectio-models configure --bundle synful-e1sp5d3 \
  --checkpoint-dir checkpoints/synful --raw /path/to/raw.zarr \
  --output results/synful --config-dir runs/synful
connectio-synful inspect --config runs/synful/synful.json --inference-only
```

**`inspect` 预检到底检查了什么？**
1. 加载权重文件并记录其 `checkpoint_sha256`（建议随实验日志一并保存以便溯源）；新版导出权重自带网络结构元数据，可自动填充 LSD 的 `model_kwargs` 或 Synful 的 `model`（以及配对向量缩放系数 `d_scale`），若使用缺少结构元数据的早期权重则需在 JSON 中显式补齐。
2. 校验网络输入/输出图块是否符合下采样池化网格，并从原图起始位置最多读取一个 `32³` 体素的小块核实数据类型与数值有限性。
3. 注意预检报告中的 `output_resume_checked=false` 表示本次只做静态输入检查、尚未核对旧输出目录的断点恢复清单；真实显存峰值与生物学检出效果仍需先在一块代表性小 ROI 上试跑确认。后续操作详见[突触检测]({{ "/zh/synful/" | relative_url }})、[囊泡分割]({{ "/zh/vesicle/" | relative_url }})与[线粒体分割]({{ "/zh/mito/" | relative_url }})。
