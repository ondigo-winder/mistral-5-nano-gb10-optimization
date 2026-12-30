# mistral-5-nano-gb10-optimization

**How I made Mistral 5 Nano Preview faster on four DGX Spark / Dell Pro Max GB10 boxes in a switchless ring, without touching the model: six rounds of measurements, every result included.**

Status: the optimised settings went into service on my 4× Dell Pro Max GB10 cluster on 30 December 2026. They serve a 1,048,576-token context to coding agents and long-document analysis. [`scripts/node-m5nano.sh`](scripts/node-m5nano.sh) is the production start script.

This repo builds on [**SWITCHLESS-NCCL-RING-4-GB10**](https://github.com/ondigo-winder/SWITCHLESS-NCCL-RING-4-GB10), the patched NCCL that runs the four nodes as a ring without a switch. Build that first.

| | |
|---|---|
| Model | [`mistralai/NemoChonk-Nano-95B-A7B-Preview`](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview) (Mistral 5 Nano Preview, 95B MoE, ~7B active, MXFP4 experts, sparse MQA attention) |
| Hardware | 4× GB10 (DGX Spark class, SM121), 121.6 GiB unified memory, 1 TB NVMe each, DGX OS 7.6, driver 580.196.07 |
| Fabric | QSFP ring 01–02–03–04–01, both PCIe halves per cable, no switch |
| Engine | vLLM 0.35.0rc1.dev1031+g5443de9e9 (nightly) + [Mistral's fork](https://github.com/mistral/Mistral5-NemoChonk-Preview) + a one-line GB10 patch ([`patches/`](patches)) |
| Parallelism | tensor parallel 4 across the ring, **decode context parallel 4** |
| API | OpenAI- and Anthropic-compatible, reasoning (`low` / `high` / `max`) and tool calling |

## The result in one table

The baseline is the configuration the cluster ran before this work: TP4, MTP 3, CUDA graphs and prefix caching on, no context parallelism.
All figures are real measurements on the four GB10s unless marked synthetic. Every number links back to raw files in [`results/`](results) and [`raw/`](raw).

| What | Before | After | Change |
|---|---:|---:|---:|
| KV cache in production (1M context, GPU util 0.80) | 13.1M tokens (12.5 × 1M) | **51.1M tokens (48.7 × 1M)** | **3.9×** |
| Cold prefill of a 1M-token document (Speed engine) | 606 s | **288 s** | **−52%** |
| Single stream decode at 1M context (warm prefix) | 39.4 tok/s | **49.1 tok/s** | +25% |
| 48 parallel verification prompts on a 1M prefix | 25.3 s | **12.0 s** | −53% |
| Agent sessions, 4 × 120–210K tokens (synthetic load, real GPU) | 118–120 tok/s total, 18.2 s per turn | **141–144 tok/s, 15.8–16.3 s per turn** | +20% / −12% |
| Agent sessions, 4 × 350–400K tokens (synthetic load, real GPU) | 93–94 tok/s total, 23.6–28.5 s per turn | **134–137 tok/s, 16.3–18.1 s per turn** | +45% / −34% |
| Long 1M-token analysis report, median (pipeline + engine) | 118.8 s | **39.9–43.0 s** | **−65%** |
| Source-linked checkpoints in 1M reports | 28 of 36 | **32–35 of 36** (92.4% over 4 runs) | better |
| Reasoning `max` vs `high` (404 graded tasks) | – | same score (96.3%), **2.1× the tokens** | use `high` |

The biggest single win came from one engine flag, `--decode-context-parallel-size 4`.
The biggest lesson was that the engine is not reproducible from run to run, so one run per variant proves nothing.

## What changed in production

```
--decode-context-parallel-size 4                                   # new
--speculative-config '{"method":"mtp","num_speculative_tokens":2}'  # was 3
--max-num-seqs 16                                                   # was 8-12
```

Nothing else changed: same weights, image, drivers, network and NCCL.
The production check after the switch is in [FINDINGS.md](FINDINGS.md#production-roll-out-30-december-2026).

## Why decode context parallelism matters so much on this model

Mistral 5 Nano uses **sparse MQA**: one shared KV head plus a sparse indexer that picks the top-k tokens to attend to.
With plain tensor parallel 4, the single KV head cannot be split over the heads dimension. So every GPU stored the **full** 1M-token cache and scanned all of it at every decode step.

With `decode_context_parallel_size=4` each GPU stores a quarter of the tokens instead. The indexer merges its top-k across the four ranks and the partial attention results are combined.
The attention backend supports this officially (`supports_dcp`), so it is a flag, not a patch.

Effects measured here:

- KV capacity per 12 GiB pool goes from 2.15M to 8.38M tokens.
- Cold 1M prefill halves.
- The gain grows with context length: small at 262K, large at 1M.

## Read on

- [FINDINGS.md](FINDINGS.md): all six rounds, with what helped, what did not, and what does not run on GB10.
- [docs/METHODOLOGY.md](docs/METHODOLOGY.md): workloads, metrics, how runs were checked, and what is synthetic.
- [docs/REPRODUCE.md](docs/REPRODUCE.md): build, start and re-run the benchmarks.
- [docs/LIMITATIONS.md](docs/LIMITATIONS.md): what these numbers do and do not show.

## Repository layout

| Path | Contents |
|---|---|
| `docker/` | Dockerfile for the engine image (vLLM nightly + Mistral fork) |
| `patches/` | the SM121 → Hopper route patch for the MXFP4 routed experts |
| `scripts/node-m5nano.sh` | production start script with the optimised defaults |
| `config/` | the final Speed and Precision engine definitions used in the benchmarks |
| `harness/pipeline/` | the long-document analysis pipeline under test (final iteration 20, plus `iterations/it1`–`it20`) |
| `harness/launch/` | per-round launchers, starters, monitors and workload generators |
| `harness/tests/`, `harness/eval/` | unit tests, fake-model dry run, offline retrieval recall (**synthetic, not GPU measurements**) |
| `results/phase1-baseline/` | the reference run before optimisation (original Dutch report kept as `README.nl.md`) |
| `results/round1-engine-variants/` | CUDA graphs, MTP 2/3/4, 32K batched tokens |
| `results/pipeline-benchmark-analysis/` | per-run CSV/JSON summaries of every full benchmark run, rounds 1–4 |
| `results/round4-engine-variants/` | 38 engine variants on a fixed 1M micro-benchmark, configs and raw output per rank |
| `results/round5-agent-workload/` | coding-agent sessions (synthetic load, real GPU), configs and raw output |
| `results/round6-reasoning-effort/` | low / high / max A/B: tasks, gold answers, model outputs and grades |
| `raw/pipeline-runs-rounds1-4.tar.xz` | raw per-rank output of all full benchmark runs (17 MB packed, 370 MB unpacked) |

## Credits and licences

- Code, documentation and results in this repo: MIT Non-Commercial License (MIT-NC), see [LICENSE](LICENSE). Free for personal, educational, research and evaluation use; commercial use needs a separate licence.
- Model, vLLM, the Mistral fork and the test data keep their own licences. They are listed in [NOTICE](NOTICE).
- No model weights are included.
