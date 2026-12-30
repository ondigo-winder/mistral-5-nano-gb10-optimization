# Reproduce

## 1. Serve the model with the optimised settings

On each of the four nodes:

1. **Build the patched NCCL** from [SWITCHLESS-NCCL-RING-4-GB10](https://github.com/ondigo-winder/SWITCHLESS-NCCL-RING-4-GB10) into `~/nccl-switchless-4hca`.
2. **Download the weights** of `mistralai/NemoChonk-Nano-95B-A7B-Preview` into `~/models/Mistral5-Nano-95B-A7B-Preview`.
3. **Build the image.** Build it on every node rather than copying it:
   ```
   docker build -t mistral5-nano-gb10:latest docker/
   ```
4. **Make the GB10 patch:**
   ```
   mkdir -p ~/gb10-llm/mistral5/orig && cd ~/gb10-llm/mistral5
   docker run --rm --entrypoint cat mistral5-nano-gb10:latest \
     /usr/local/lib/python3.14/dist-packages/vllm/models/mistral/mistral_large5/nvidia/mxfp4_routed_experts.py \
     > orig/mxfp4_routed_experts.py
   python3 /path/to/repo/patches/make_m5patch.py orig patched     # prints: ok mxfp4_routed_experts.py
   ```
5. **Drop the page cache of the model files before every start.** On 121.6 GiB unified memory, a full page cache can push the engine into OOM.

Then start the ranks in the order 3, 2, 1, 0, with `HEAD_IP` set to the management IP of rank 0:

```
HEAD_IP=<rank0-ip> ./scripts/node-m5nano.sh start 3    # on node 4
HEAD_IP=<rank0-ip> ./scripts/node-m5nano.sh start 2    # on node 3
HEAD_IP=<rank0-ip> ./scripts/node-m5nano.sh start 1    # on node 2
HEAD_IP=<rank0-ip> ./scripts/node-m5nano.sh start 0    # on node 1, API on :8000
```

Loading takes about 4–5 minutes. Check that it is up from the head node:

```
curl -s http://localhost:8000/v1/models
```

Expected: a JSON list containing `mistral-5-nano`.

The engine log should show `GPU KV cache size: ~51,000,000 tokens` at GPU util 0.80 and 1M context.
A `deep_ep` "Duplicate NCCL runtime" traceback in the log is harmless.

To compare against the old settings, set `DCP=1 SPEC_TOKENS=3 MAX_SEQS=12`.

## 2. Re-run the benchmarks

The benchmarks run the engine in-process: one container per rank, with `external_launcher`. Each container gets a mounted `/model`, `/input` and `/out`.

- `harness/launch/nano-e2e-p2.sh <name>` starts one rank in a rootless podman store under `~/nano-arm64.*/nano-e2e-a`.
- `p2start.sh <name> precision|speed` (and `p4start.sh`, `p5start.sh`, `p6start.sh` for later rounds) starts it as a `systemd --user` unit and feeds the engine file and inputs. Run it on every node, for ranks 3, 2, 1, 0.
- Each run writes `results/<run>/rank<N>-gb10-0X/` with the raw JSON, `job.log`, `memory.log`, `gpu.csv` and `inputs.sha256`.

Rebuild the workload-A inputs with:

```
python3 harness/pipeline/build_inputs.py
```

It downloads the public corpus and checks every SHA-256.

Compare a run with the baseline:

```
python3 harness/pipeline/compare2.py results/phase1-baseline <RESULT-dir> <OUT-dir>
```

`RESULT` uses the layout `<profile>/<rank>/`.

Unit tests and the fake-model dry run need no GPU:

```
cd harness/tests && python3 -m unittest test_phase2     # expected: Ran 38 tests ... OK
```

Their output is synthetic, see `harness/tests/SYNTHETIC-output/`.

The scripts assume user-level `systemd`, rootless `podman`, a per-node lock file in `$HOME`, and node names `gb10-01` to `gb10-04`. Adjust these to your cluster.

## 3. Unpack the raw runs

```
tar -xJf raw/pipeline-runs-rounds1-4.tar.xz     # creates results/ (370 MB)
```
