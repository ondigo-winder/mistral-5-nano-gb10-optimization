# Limitations

- **Noise.** The engine is not bit-reproducible between runs. Variants with one run (most of round 1, round-4 variants other than the winner, round-5 side variants) only show large effects reliably.
- **Self-judging.** In workload A the verifier is the same model. A linked checkpoint shows that a pattern and the right source appear together; it does not prove the statement is correct.
- **Small held-out set.** The development set was also used in phase 1. The held-out set (10 short questions, 1 long report, 16 retrieval cases) is small.
- **Synthetic agent load.** Round 5 uses token-count distributions from real agent runs, zero tool time and forced output lengths. Real agent runs also wait on tools and vary per task.
- **Single-shot quality test.** Round 6 grades single answers, not full agent loops. Planning and analysis quality were not measured.
- **Public benchmarks.** HumanEval and MBPP are public and may be in the training data. The difference between effort levels is the claim, not the absolute score. The bug-fix set is new to the model.
- **In-process vs HTTP.** Rounds 1–6 ran the engine in-process (`external_launcher`). Production runs the `mp` launcher behind the HTTP API. The production checks cover function and latency, not a full benchmark.
- **One cluster.** Four GB10s in a switchless ring with a patched NCCL. Results on a switched fabric or other Blackwell parts may differ.
- **Preview model.** NemoChonk-Nano-95B-A7B-Preview and the vLLM nightly are moving targets. Re-measure on newer builds.
