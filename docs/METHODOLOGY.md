# Methodology

## Rules for every run

- **Real vs synthetic.** Every number in this repo comes from the four GB10s, with one exception: anything marked **synthetic**.
  - Synthetic means unit tests, a fake-model dry run, or the round-5 agent load, whose *shape* is synthetic and whose *timings* are real.
- **One model, four ranks.** Tensor parallel 4 over the ring. Times are reported from rank 0.
- **Rank check.** Ranks 1–3 must produce the same texts, verdicts, prompt hashes and call order as rank 0. The results are in `rank-checks.json` per run, and there were 0 mismatches in all runs.
- **Same inputs everywhere.** Model hashes, NCCL build, engine files and inputs were identical on all nodes. Every run records an `inputs.sha256`.
- **Exclusive GPUs.** Production was stopped during rounds 1–6. A per-node lock file and a `systemd --user` unit held the GPUs, so no other job could start.
- **Nothing outside the engine changed.** Weights, container image, drivers, firmware, network and dependencies were the same throughout. Only engine arguments, environment variables and the pipeline under test varied.

## Workload A: verified long-document analysis (rounds 1–4)

The corpus is public and pinned by SHA-256 in [`results/phase1-baseline/sources.json`](../results/phase1-baseline/sources.json):

- contracts from CUAD;
- Alice in Wonderland and the Federalist Papers (Project Gutenberg);
- RFC 8259, 9000, 9110, 9111 and 9112;
- source files from CPython 3.12.8 and Django 5.1.4.

[`harness/pipeline/build_inputs.py`](../harness/pipeline/build_inputs.py) builds two contexts from it: **1M** (1,000,000 tokens) and **262K** (262,144 tokens).

Per context:

- **21 short questions.** Each names the target file. Correct means the exact requested value with a literal source, or a correct refusal.
- **Long reports.** Three chapters with word budgets (850–1,100 words in total), or six chapters for the deep Django report (2,200–2,800 words).
- **Verification.** The pipeline retrieves passages and generates per chapter. Every line it keeps is checked separately by the same model against a named passage, fail-closed: a line that fails the check is dropped.
- **Linked checkpoints.** Each report has six predefined search patterns with reference lines. A checkpoint counts as linked when a matching pattern and the source tag of the right passage sit in the same paragraph. That gives 36 checkpoints at 1M and 24 at 262K.
- **Held-out set.** Written before the first GPU run and never used for tuning: 10 short repository questions and 1 long encoder report.

Time measured is pipeline time (retrieval, generation and verification), without the initial document indexing.
The analysis script is [`harness/pipeline/compare2.py`](../harness/pipeline/compare2.py), and per-run summaries are in [`results/pipeline-benchmark-analysis/`](../results/pipeline-benchmark-analysis).

## Workload B: fixed micro-benchmark at 1M (round 4)

The micro-benchmark uses a warm 1M prefix and forced output lengths, so noise is low (a repeat of DCP=4 differed by 1–4%). It measures:

- a cold 1M load;
- one stream decoding;
- 8 streams × 256 tokens;
- 48 verification prompts on the 1M prefix;
- a mix of generations and checks.

Code: [`harness/launch/round4/`](../harness/launch/round4). Variant configs: [`results/round4-engine-variants/variant-configs/`](../results/round4-engine-variants/variant-configs).

## Workload C: coding-agent sessions (round 5)

The workload is a synthetic load with the shape of 150 real agent runs. Only token counts were taken from those runs, never content. Scenarios:

| Scenario | Sessions | Start context | Turns |
|---|---:|---:|---:|
| S0 | 1 | ~150K | 6 |
| S1 | 4 | 120K | 12 |
| S2 | 8 | 120K | 8 |
| S3 | 4 | 350K | 8 |

Generator: [`harness/launch/round5/agent-workload-task1.py`](../harness/launch/round5/agent-workload-task1.py).

## Workload D: reasoning-effort A/B (round 6)

404 tasks with one attempt each, the same prompt and seed per task, and temperature 1.0:

- 60 bug-fix tasks: CPython/Django functions with one injected single-token bug each;
- HumanEval (164);
- MBPP sanitized test split (first 100);
- 80 output-prediction tasks on HumanEval reference solutions.

Grading ran offline in a sandbox with no network and CPU and memory limits. The grader first scored the reference solutions 404/404.
Task building, grading and the sign test are in [`harness/launch/round6/`](../harness/launch/round6).

## Repeat runs and noise

Greedy decoding on this engine build is not reproducible between runs (see [FINDINGS.md](../FINDINGS.md#round-1-pipeline-v1-and-cuda-graphs-27-december)). Therefore:

- finalists got two independent runs (a and b);
- a difference smaller than the run-to-run spread counts as no effect;
- the spread per measure is in [`run-to-run-variance.csv`](../results/pipeline-benchmark-analysis/run-to-run-variance.csv).
