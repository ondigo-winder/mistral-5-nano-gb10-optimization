#!/usr/bin/env bash
# Mistral 5 Nano Preview (mistralai/NemoChonk-Nano-95B-A7B-Preview, MXFP4 experts, Mistral format) over a
# 4x GB10 switchless QSFP ring, tensor parallel 4, 1,048,576-token context.
#
# Defaults are the optimised production settings from this repo (2026-12-30):
#   decode context parallel 4 (DCP), MTP speculative decoding with 2 tokens, max_num_seqs 16.
#
#   HEAD_IP=<rank-0 management IP> node-m5nano.sh start <rank>   # 0 = head with the API on :8000, 1-3 = workers
#   node-m5nano.sh stop | status
# Start the ranks in the order 3, 2, 1, 0 (one call per node).
#
# Requirements per node:
#   - the image from docker/Dockerfile (mistral5-nano-gb10:latest)
#   - the patched switchless-ring NCCL from https://github.com/ondigo-winder/SWITCHLESS-NCCL-RING-4-GB10 in $NCCL_DIR
#   - the model weights in $MODEL_DIR
#   - patches/patched/*.py from patches/make_m5patch.py in $PATCH_DIR (SM121 -> Hopper route)
# Symmetric-memory all-reduce (the CuTe-DSL fused all-reduce) does not work across separate machines: it stays off.
set -euo pipefail
MODEL_DIR="${MODEL_DIR:-$HOME/models/Mistral5-Nano-95B-A7B-Preview}"
SERVED_NAME="${SERVED_NAME:-mistral-5-nano}"
IMAGE="${IMAGE:-mistral5-nano-gb10:latest}"
NCCL_DIR="${NCCL_DIR:-$HOME/nccl-switchless-4hca}"
PATCH_DIR="${PATCH_DIR:-$HOME/gb10-llm/mistral5/patched}"
HEAD_IP="${HEAD_IP:?set HEAD_IP to the management IP of rank 0}"
MGMT_IF="${MGMT_IF:-enP7s7}"                       # management (10GbE) interface on DGX OS
IB_HCAS="${IB_HCAS:-rocep1s0f0,roceP2p1s0f0,rocep1s0f1,roceP2p1s0f1}"   # both halves of both QSFP ports
PORT="${PORT:-8000}"
MAX_LEN="${MAX_LEN:-1048576}"
MAX_OUT="${MAX_OUT:-71680}"
GPU_UTIL="${GPU_UTIL:-0.80}"
CONTAINER="gb10-m5nano"
mgmt_ip() { ip -4 -br addr show "$MGMT_IF" | awk '{print $3}' | cut -d/ -f1; }
case "${1:-}" in
start)
  R="${2:?usage: node-m5nano.sh start <rank 0-3>}"
  [ -f "$MODEL_DIR/consolidated.safetensors.index.json" ] || { echo "no index in $MODEL_DIR"; exit 1; }
  [ -f "$NCCL_DIR/libnccl.so.2" ] || { echo "patched NCCL missing: $NCCL_DIR"; exit 1; }
  docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
  if [ "$R" = 0 ]; then TAIL=(--host 0.0.0.0 --port "$PORT"); else TAIL=(--headless); fi
  # GB10 patch (SM121 -> Hopper routes in the Mistral code); PATCH=0 starts without it
  N=/usr/local/lib/python3.14/dist-packages/vllm/models/mistral/mistral_large5/nvidia; XD=()
  if [ "${PATCH:-1}" = 1 ]; then for f in "$PATCH_DIR"/*.py; do XD+=(-v "$f:$N/$(basename "$f"):ro"); done; fi
  docker run -d --name "$CONTAINER" --network host --ipc host --shm-size 32g --gpus all \
    --device /dev/infiniband --cap-add IPC_LOCK --ulimit memlock=-1:-1 \
    -v "$NCCL_DIR":/opt/patched-nccl:ro -v "$MODEL_DIR":/model:ro -v "$HOME/vllm-cache":/root/.cache \
    -e LD_PRELOAD=/opt/patched-nccl/libnccl.so.2 -e VLLM_NCCL_SO_PATH=/opt/patched-nccl/libnccl.so.2 \
    -e NCCL_SWITCHLESS_RING_ONLY=1 -e NCCL_SKIP_TREE_CONNECT=1 \
    -e NCCL_SOCKET_IFNAME="$MGMT_IF" -e GLOO_SOCKET_IFNAME="$MGMT_IF" -e VLLM_HOST_IP="$(mgmt_ip)" \
    -e NCCL_NET=IB -e NCCL_IB_DISABLE=0 -e NCCL_IB_HCA="$IB_HCAS" \
    -e NCCL_IB_MERGE_NICS=0 -e NCCL_IB_ADDR_FAMILY=AF_INET -e NCCL_IB_ROCE_VERSION_NUM=2 -e NCCL_IB_SUBNET_PREFIX_LEN=24 -e NCCL_IB_SUBNET_AWARE_ROUTING=1 \
    -e NCCL_ALGO=Ring -e NCCL_PROTO=LL,LL128,Simple -e NCCL_P2P_LEVEL=SYS \
    -e NCCL_MIN_NCHANNELS=8 -e NCCL_MAX_NCHANNELS=8 -e NCCL_CROSS_NIC=1 -e NCCL_CUMEM_ENABLE=0 \
    -e NCCL_IGNORE_CPU_AFFINITY=1 -e NCCL_DEBUG=WARN \
    -e VLLM_ONE_GPU_PER_NODE=1 -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
    -e HF_HUB_OFFLINE=1 -e TRANSFORMERS_OFFLINE=1 \
    "${XD[@]}" \
    -e VLLM_MISTRAL_FUSED_AR_WIDE_RESIDUAL="${FUSED_AR:-0}" -e VLLM_MISTRAL_SP_RESIDUAL="${SP_RESIDUAL:-0}" -e VLLM_ALLREDUCE_USE_SYMM_MEM=0 \
    "$IMAGE" /model --served-model-name "$SERVED_NAME" mistral-5-nano-preview mistralai/NemoChonk-Nano-95B-A7B-Preview \
    --tokenizer-mode mistral --config-format mistral --load-format mistral --moe-backend "${MOE_BACKEND:-humming}" ${ATTN:+--attention-backend $ATTN} \
    --tensor-parallel-size 4 --nnodes 4 --node-rank "$R" \
    --master-addr "$HEAD_IP" --master-port 29641 --distributed-executor-backend mp \
    --max-model-len "$MAX_LEN" --gpu-memory-utilization "$GPU_UTIL" \
    --max-num-batched-tokens "${BATCH_TOKENS:-16384}" --max-num-seqs "${MAX_SEQS:-16}" \
    --trust-remote-code --enable-prefix-caching --disable-flashinfer-autotune \
    --override-generation-config '{"max_new_tokens": '"$MAX_OUT"'}' \
    --speculative-config '{"method":"mtp","num_speculative_tokens":'"${SPEC_TOKENS:-2}"'}' \
    --reasoning-parser mistral --enable-auto-tool-choice --tool-call-parser mistral \
    --decode-context-parallel-size "${DCP:-4}" ${EXTRA_VLLM:-} "${TAIL[@]}" >/dev/null
  echo "$(hostname): Mistral 5 Nano rank $R started (port $PORT)"
  ;;
stop)   docker rm -f "$CONTAINER" >/dev/null 2>&1 || true; echo "$(hostname): stopped" ;;
status) echo "$(hostname): $(docker inspect -f '{{.State.Status}} since {{.State.StartedAt}}' "$CONTAINER" 2>/dev/null || echo 'not running')" ;;
*) echo "usage: node-m5nano.sh start <rank> | stop | status"; exit 1 ;;
esac
