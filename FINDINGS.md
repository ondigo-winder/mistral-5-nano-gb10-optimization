# Findings

Six rounds between 27 and 30 December 2026, then a production roll-out.
Every figure is a real measurement on the four GB10s (TP4, one model over four ranks, rank 0 reported) unless it is marked **synthetic**.
In every GPU run, ranks 1–3 produced the same texts, verdicts, prompt hashes and call order as rank 0 (`rank-checks.json`: 0 mismatches). No crashes, OOMs or hangs occurred.

Two engine profiles run through rounds 1–4:

- **Precision**: FP8 KV cache, prefix caching, no speculative decoding.
- **Speed**: the same plus MTP (multi-token prediction) speculative decoding.

The workloads are described in [docs/METHODOLOGY.md](docs/METHODOLOGY.md).

Contents:

1. [Phase 1: the baseline](#phase-1-the-baseline-27-december)
2. [Round 1: pipeline v1 and CUDA graphs](#round-1-pipeline-v1-and-cuda-graphs-27-december)
3. [Round 2: parallel verification](#round-2-parallel-verification-28-december)
4. [Round 3: twenty pipeline iterations](#round-3-twenty-pipeline-iterations-2829-december)
5. [Round 4: 38 engine variants](#round-4-38-engine-variants-29-december)
6. [Round 5: the coding-agent profile](#round-5-the-coding-agent-profile-29-december)
7. [Round 6: reasoning effort A/B on quality](#round-6-reasoning-effort-ab-on-quality-30-december)
8. [Production roll-out](#production-roll-out-30-december-2026)
9. [Lessons](#lessons)

---

## Phase 1: the baseline (27 December)

The reference run, kept unchanged in [`results/phase1-baseline/`](results/phase1-baseline).

| Measure | Precision | Speed (MTP 3) |
|---|---:|---:|
| Exact capacity (prompt + output) | 1,015,808 + 32,768 = 1,048,576 ✔ | 1,048,576 ✔ |
| One token more | refused | refused |
| Cold prime, 1M mixed corpus | 544–547 s (1,835 tok/s) | 601 s (1,664 tok/s) |
| Cold prime, 262K | 61.8 s | 66.5 s |
| Decode 256 tokens at 16K–512K | 25.8–26.4 tok/s | 48.4–51.2 tok/s |
| Warm TTFT, same prompt | 0.09–0.13 s | 0.11–0.14 s |
| 1M: median long analysis | 202.7 s | 118.8 s |
| 1M: source-linked checkpoints | 29 / 36 | 28 / 36 |
| 1M: reports within 850–1,100 words | 2 / 6 | 4 / 6 |
| 262K: median long analysis | 147.2 s | 78.3 s |

Peak PyTorch allocation was 27.8–32.1 GiB per GPU. The lowest free system memory per node was 78.6–81.7 GiB.

## Round 1: pipeline v1 and CUDA graphs (27 December)

**Pipeline.** Four changes to the long-document pipeline (all in `harness/pipeline/`):

- adaptive verification (`verify.py`);
- code-aware source selection (`codeindex.py`, `codeseek.py`);
- chapter repair (`topics.py`);
- de-duplication (`dedup.py`).

With all four switched off the call sequence is identical to phase 1. A unit test (`TestBaselineEquivalence`) and live replicas prove this.

- Repetition halved: 1M 10% → 5–6%, 262K 14–17% → 5–7%.
- Verification calls dropped by 25%.
- Short answers and source links stayed equal.
- The 90% source-link target at 1M was **not** reached (78–81%).

**Engine variants** ([`results/round1-engine-variants/`](results/round1-engine-variants)), same 262K workload, cold engine start each:

| Variant | Decode in pipeline | Natural output | Median long analysis | Links |
|---|---:|---:|---:|---:|
| Speed eager (MTP 3), reference | 58.8 tok/s | 57.4 | 78.0 s | 22/24 |
| **Speed + CUDA graphs (MTP 3)** | **64.9** | **70.1** | **67.6 s** | 23/24 |
| Speed + graphs, MTP 2 | 65.1 | 70.3 | 75.3 s | 23/24 |
| Speed + graphs, MTP 4 | 54.2 | 60.4 | 78.5 s | 22/24 |
| Speed + graphs, 32K batched tokens | 66.6 | 71.2 | 70.7 s | 22/24 |
| Precision eager | 26.2 | 25.5 | 132.2 s | 23/24 |
| **Precision + CUDA graphs** | **39.9** | **39.9** | **105.0 s** | 22/24 |

Conclusions:

- CUDA graphs speed up decode (+52% for Precision) and leave prefill unchanged.
- MTP 2 equals MTP 3. MTP 4 is slower.
- 32K batched tokens costs 1.9 GiB more memory and gives no faster prefill.

**The measurement problem.** Greedy decoding on this build is not bit-reproducible between runs, and not even within one session.

- The unchanged phase-1 pipeline gave 915, 928 and 584 words for the same Django report in three runs.
- An identical prompt with an identical cache state gave a different answer.

From round 2 on, finalists got at least two independent runs. A difference smaller than the run-to-run spread is reported as no effect (`pipeline-benchmark-analysis/run-to-run-variance.csv`).

## Round 2: parallel verification (28 December)

Pipeline iterations 5–8, with CUDA graphs and `max_num_seqs=8` in both profiles.

- Every claim is still checked on its own, but many checks run in the same engine batch.
- The first generation round of a chapter also runs in parallel.
- Retries ask for concrete terms from the passage that the report does not contain yet.
- "The fragment states X" is rewritten to X and then verified, instead of being thrown away.

| Measure (run a / b) | Precision phase 1 | **Precision round 2** | Speed phase 1 | **Speed round 2** |
|---|---:|---:|---:|---:|
| 1M: linked checkpoints (of 36) | 29 | 33 / 31 | 28 | 32 / 33 |
| 1M: reports within budget | 2/6 | 6/6 / 6/6 | 4/6 | 6/6 / 6/6 |
| 1M: median long analysis | 202.7 s | 158 / 147 s | 118.8 s | 140 / 127 s |
| 262K: median long analysis | 147.2 s | 68 / 60 s | 78.3 s | 51 / 48 s |

Reports became more complete: about 1,000 words and 85 checks instead of 700–900 words and 60 checks.
At 1M, though, the time barely moved. Each verification check costs about 500–800 new prompt tokens on top of a 1M context, and that prefill grows linearly.

## Round 3: twenty pipeline iterations (28–29 December)

The engine stayed unchanged; every gain in round 3 is in the pipeline. The final version is iteration 20 (`harness/pipeline/`); all twenty are in `harness/pipeline/iterations/`.

What made the difference:

- **Split judge prompt (it9).** Instructions and passage come first, aligned to a 384-token KV block, with the claim last. Later claims on the same passage reuse those blocks from the prefix cache. Per check, TTFT went from 2.6–5.7 s to 0.6–1.7 s and new prompt tokens from ~500–800 to ~30–50.
- **Report-wide first round and parallel repair (it10–it12).**
- **Streaming follow-ups (it14).** As soon as one answer in a batch finishes, its follow-up requests join the running engine batch.
- **Ask for 30% more words in the first round, at most +60 (it16–it17).** Fewer sequential extra rounds are needed.
- **Echo filters (it18–it20).** A code retry when the model copies code back, and no verification of rows that only repeat the instructions.

| Measure (run a / b) | Precision phase 1 | **Precision it20** | Speed phase 1 | **Speed it20** |
|---|---:|---:|---:|---:|
| 1M: median long analysis | 202.7 s | **81.0 / 86.4 s (−59%)** | 118.8 s | **72.5 / 75.0 s (−38%)** |
| 1M: linked checkpoints (of 36) | 29 | 32 / 32 | 28 | 33 / 32 |
| 262K: median long analysis | 147.2 s | **34.8 / 41.9 s (−74%)** | 78.3 s | **33.0 / 30.0 s (−60%)** |
| Deep Django report (target 2,200–2,800 words) | 799 w. | 2,234 / 2,248 w. | 1,250 w. | 2,157 / 2,322 w. |

**Why round 3 stopped.**

- Iterations 16–20 all fall within the run-to-run spread: Speed between 63 and 78 s at 1M, Precision between 81 and 89 s.
- The remaining cost sat in the engine. The sparse indexer read the whole 1M key cache at every decode step, for every sequence.
- That led to round 4.

## Round 4: 38 engine variants (29 December)

Only engine settings were tested. Weights, image, drivers, network and production stayed untouched.

Method:

1. A fixed micro-benchmark at 1M context with forced lengths, so there is little noise. A repeat of DCP=4 differed by 1–4%.
2. Then the full benchmark with the winner, two runs per profile.

Configs: [`results/round4-engine-variants/variant-configs/`](results/round4-engine-variants/variant-configs). Raw output per rank: [`raw/`](results/round4-engine-variants/raw). Summary: [`variants-round4.csv`](results/round4-engine-variants/variants-round4.csv).

**Micro-benchmark** (Speed unless noted, warm 1M prefix):

| Variant | 1M cold | 1 stream | 8 × 256 tokens | 48 checks | Mixed generations + checks |
|---|---:|---:|---:|---:|---:|
| engine after round 3 | 606 s | 39.4 tok/s | 12.4 s | 25.3 s | 31.8 s |
| DCP=2 | 385 s | 43.4 | 10.5 s | 17.6 s | 24.4 s |
| **DCP=4** | **286 s** | 43.5 | 9.2 s | 13.7 s | 20.1 s |
| DCP=4 + MTP 2 | 285 s | 50.2 | 8.4 s | 13.3 s | 18.9 s |
| DCP=4 + MTP 4 | 285 s | 35.2 | 11.0 s | 13.8 s | 21.3 s |
| DCP=4 + max_num_seqs 16 | 285 s | 45.0 | 9.1 s | 12.0 s | 19.0 s |
| **DCP=4 + MTP 2 + max_num_seqs 16 (chosen)** | 288 s | 49.1 | **8.4 s** | **12.0 s** | **17.4 s** |
| same + async scheduling + SP residual | 286 s | 50.2 | 8.4 s | 11.9 s | 17.8 s |
| Precision: before → DCP=4 → DCP=4 + seqs 16 | 548 → 265 → 265 s | 34.4 → 38.1 → 38.0 | 11.2 → 9.4 → 9.4 s | 22.6 → 12.7 → 11.4 s | 29.1 → 20.0 → 19.8 s |

KV capacity per 12 GiB pool: Precision 2.43M → **9.59M** tokens, Speed 2.15M → **8.38M**.

**No gain beyond noise** on top of DCP=4:

- `dcp_q_replicate` and `dcp_comm_backend='a2a'`;
- CUDA graphs up to 32 tokens, async scheduling, SP residual (`VLLM_MISTRAL_SP_RESIDUAL=1`);
- 8K or 32K batched tokens, `long_prefill_token_threshold=2048`;
- BF16 KV cache;
- top-k backends `per_row` and `flashinfer`;
- NCCL with 4 or 16 channels;
- `performance_mode` throughput or interactivity;
- FlashInfer autotune (only one stream slightly faster);
- expert parallel;
- priority scheduling (generations before checks).

**Worse:** MTP 4; DCP=2 (half the gain); `NCCL_PROTO=LL` (cold 1M load 450 s).

**Does not run on this combination** (stopped at once, logged):

- TP1 × PCP4: "PCP currently supports MLA models only".
- TP2 × PCP2: NCCL error during setup.
- Top-k `cooperative` (not on SM12x) and `deep_select` (SM100 only).
- `linear_backend='flashinfer_cutedsl'`: no MXFP8 kernel.
- KV interleave > 1: not together with MTP.
- Batch-invariant mode (`VLLM_BATCH_INVARIANT=1`): internal NCCL error on the switchless ring.

**Out of reach without kernel or dependency changes:**

- an indexer that reads a shared 1M prefix once for all sequences in a batch;
- suppressing JIT compilation on the first request.

**Full benchmark, pipeline it20 + round-4 engine** (runs a / b):

| Measure | Precision phase 1 | Precision round 3 | **Precision round 4** | Speed phase 1 | Speed round 3 | **Speed round 4** |
|---|---:|---:|---:|---:|---:|---:|
| 1M: median long analysis | 202.7 s | 81.0 / 86.4 s | **53.4 / 54.0 s (−74%)** | 118.8 s | 72.5 / 75.0 s | **43.0 / 39.9 s (−65%)** |
| 1M: linked checkpoints (of 36) | 29 | 32 / 32 | **33 / 33** | 28 | 33 / 32 | **35 / 32** |
| 1M: reports within budget | 2/6 | 5/6 / 6/6 | **6/6 / 6/6** | 4/6 | 6/6 / 6/6 | 6/6 / 6/6 |
| 1M: short answers (of 21) | 20 | 19 / 20 | 20 / 19 | 19 | 20 / 19 | 19 / 19 |
| 1M: short question, median time | 1.43 s | 3.64 / 3.63 s | **1.96 / 1.98 s** | 3.50 s | 3.88 / 3.88 s | **2.04 / 1.96 s** |
| 262K: median long analysis | 147.2 s | 34.8 / 41.9 s | 45.1 / 40.6 s | 78.3 s | 33.0 / 30.0 s | **26.9 / 28.3 s** |
| Deep Django report | 799 w. | 2,234 / 2,248 w., 214 / 205 s | 1,978 / 2,123 w., 214 / 228 s | 1,250 w. | 2,157 / 2,322 w., 199 / 159 s | **2,317 / 2,052 w., 114 / 125 s** |
| Held-out short questions (of 10) | – | 10 / 9 | 9 / 10 | – | 10 / 10 | 10 / 10 |

Source linking at 1M over the four runs: 133 of 144 = **92.4%** (round 3: 89.6%).
For Precision at 262K the new engine gives no gain (within noise). The DCP gain grows with context length.

## Round 5: the coding-agent profile (29 December)

The most important workload on this cluster is coding agents: agent workers that call the model through the Anthropic API on vLLM.
Rounds 1–4 optimised for document analysis, so round 5 re-tested the engine against an agent profile.

The load is **synthetic**. Its shape comes from counts over 150 real agent runs on this cluster (17–29 December); no project content was used.
The timings are real GPU measurements on the four GB10s. All runs gave identical output on the four ranks.

| Real agent runs | Value |
|---|---|
| First prompt (system prompt, tools, task) | p50 39.3K tokens |
| Turns per run | p50 42, p90 101, max 365 |
| Prompt per turn | p50 150K, p90 331K, max 645K tokens |
| Growth per turn | p50 1.4K, p90 13.2K tokens |
| Output per turn | p50 ~350, p90 ~1.7K tokens; ~67% reasoning plus one tool call |

How the synthetic sessions were built:

- Each session starts with a shared 38K-token prefix plus its own part.
- Each turn is the previous prompt, the generated tokens, a tool result and an end-of-turn token, so the history comes from the prefix cache.
- Lengths are drawn from the distributions above with a fixed seed.
- Tool time is zero, which is the heaviest possible load.

Results ([`results/round5-agent-workload/`](results/round5-agent-workload)), two runs for the baseline and the winner:

| Scenario | Measure | Baseline (MTP 3, 12 seqs) | **DCP=4 + MTP 2 (12 seqs)** | Change |
|---|---|---:|---:|---:|
| S1: 4 sessions, 120–210K | total output | 118 / 120 tok/s | **141 / 144 tok/s** | +20% |
|  | mean turn | 18.2 / 18.2 s | **15.8 / 16.3 s** | −12% |
| S2: 8 sessions, 120–270K | total output | 165 / 140 tok/s | **185 / 189 tok/s** | +22% |
|  | mean turn | 27.8 / 27.1 s | **22.6 / 20.5 s** | −21% |
| S3: 4 sessions, 350–400K | total output | 93 / 94 tok/s | **137 / 134 tok/s** | +45% |
|  | mean turn | 28.5 / 23.6 s | **16.3 / 18.1 s** | −34% |
|  | load a new 312K session (×4) | 391 s | **264 s** | −32% |
| S0: 1 session | decode | 69 / 68 tok/s | 72 / 72 tok/s | +5% |

Other variants (one run each):

- DCP=4 + MTP 3: about equal at 4 sessions, worse at 8 (164 tok/s).
- DCP=4 + MTP 1: worse (128 tok/s at S1, 121 tok/s at S3).
- DCP=4 + MTP 2 + 16 seqs: no gain at these session counts.

Conclusion: **DCP=4 + MTP 2** wins for agents too, and the gain is largest for long sessions, where a turn takes a third less time.
Going from 4 to 8 parallel sessions raised total throughput by only 31% while every turn took 43% longer. Lanes should only be added when the queue is structurally full.

## Round 6: reasoning effort A/B on quality (30 December)

About two thirds of an agent's output is reasoning. So the question was whether a lower effort level is good enough.
All three levels got the same 404 tasks with the same prompts and seeds. Sampling matched production for agent requests (temperature 1.0, top_p 1.0).
The grader was checked first: the reference solutions scored 404/404. Generated code ran only in an isolated sandbox, never on the GB10s.

| Set (count) | What it measures | low | **high** | max |
|---|---|---:|---:|---:|
| Bug fix in CPython/Django code (60) | find one injected bug and repair it exactly | 46 (77%) | **54 (90%)** | 53 (88%) |
| HumanEval (164) | implement a function, tested | 154 (94%) | 158 (96%) | 160 (98%) |
| MBPP (100) | implement a function, tested | 95 | 97 | 96 |
| Output prediction (80) | reason about code | 78 | 80 | 80 |
| **Total (404)** | | **373 (92.3%)** | **389 (96.3%)** | **389 (96.3%)** |
| Output tokens per task (mean / p50 / p90) | | 441 / 215 / 718 | 1,082 / 417 / 1,992 | 2,325 / 797 / 4,623 |
| Compute time for all 404 tasks | | 428 s | 983 s | 2,050 s |
| Cut off at the token limit | | 2 | 4 | 7 |

Paired per task (same prompt and seed):

| Comparison | only the first right | only the second right | Sign test |
|---|---:|---:|---|
| low vs high | 5 | 21 | p ≈ 0.002, high significantly better |
| high vs max | 5 | 5 | no difference |
| low vs max | 4 | 20 | p ≈ 0.002 |

Conclusions:

- `low` clearly costs quality, most of all when finding and fixing bugs (−13 percentage points).
- `max` adds nothing over `high` and costs 2.1× the tokens and time.
- Routing advice that was adopted: keep standard and deep work on `high`, move heavy work from `max` to `high`, and keep `low` for documentation and simple tasks only.

## Production roll-out (30 December 2026)

Production now runs DCP=4 + MTP 2 + `max_num_seqs` 16 via [`scripts/node-m5nano.sh`](scripts/node-m5nano.sh), on the multi-node `mp` launcher behind the OpenAI/Anthropic HTTP API.
Rounds 1–6 ran in-process with `external_launcher`, so this was the first time the new engine ran on the HTTP path.

Checks after the switch:

| Check | Result |
|---|---|
| KV cache at 1M context, GPU util 0.80 | **51,059,535 tokens, 48.69 × 1M** (was 13.1M, 12.5 ×) |
| Engine init (profile, KV cache, warm-up) | 120 s |
| `/v1/models` | 200, `mistral-5-nano` |
| Chat, reasoning `high` | correct answer in 3.1 s |
| Anthropic `/v1/messages` with a tool | `stop_reason: tool_use` in 0.8 s |
| 226K-token prompt | cold 62.7 s; a cached follow-up of 700 tokens in 12.9 s (≈54 tok/s) |
| Coding-agent worker, effort high | bug fixed, 11 turns, 30.3 s |
| Coding-agent worker, effort low | success, 4 turns, 17.1 s |
| Reviewer run, effort high | valid structured review in 11.5 s |

The agent platform went from 4 to 5 parallel lanes on this cluster. The remaining sequences stay available to other clients.

## Lessons

1. **Read the attention design before tuning flags.** One shared KV head under TP4 meant four full copies of the cache. A single supported flag (DCP=4) fixed that and quadrupled capacity.
2. **Measure the engine's noise first.** Greedy decoding was not reproducible between runs. Iterations 16–20 each looked like a win in a single run, yet all of them fall within the run-to-run spread. Give every finalist at least two independent runs.
3. **Fewer speculative tokens can be faster.** MTP 2 beat MTP 3 once DCP was on, and MTP 4 was always worse.
4. **Optimise for the real workload.** Document analysis favoured 16 sequences. Agent sessions gained nothing from 16, but gained most from DCP at long context.
5. **Higher reasoning effort is not free quality.** `max` doubled the cost for zero measurable gain over `high`.
6. **Prefix-cache-aware prompts beat batching.** Putting the shared part of the judge prompt first, block-aligned, cut new prompt tokens per check from ~650 to ~40.
7. **Most knobs do nothing.** Of 38 engine variants, two mattered: DCP and MTP length. Write the no-effect list down so nobody re-tests it.
