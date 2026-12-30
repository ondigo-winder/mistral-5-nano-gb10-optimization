set -euo pipefail
umask 077
cd "$HOME/nano-arm64.XYkZ57Zv"
base=$PWD/nano-e2e-a
host=$(hostname -s)
uuid=$(cat "$base/uuid")
name=$1
[[ "$host" =~ ^gb10-0[1-4]$ && "$name" =~ ^nano-e2e-[a-z0-9-]+$ ]]
p(){ podman --root "$PWD/store" --runroot "$XDG_RUNTIME_DIR/nano-Xkv01" --storage-driver overlay --events-backend=file --hooks-dir="$PWD/empty-hooks" "$@"; }
id=$(awk '/^Loaded image: sha256:/{print $3}' "$base/load.log" | cut -d: -f2)
test "$(p image inspect --format '{{.Id}}' "$id")" = "${id#sha256:}"
exec 9>"$base/local.lock"; flock -n 9
reserve(){
 systemctl --user is-active --quiet nano-e2e-a && lslocks -no PID,PATH |grep -F "$(systemctl --user show nano-e2e-a -p MainPID --value) " |grep -Fq "$HOME/.gb10-gpu0.lock" && test ! -e /etc/hermes-gb10/lease.json
}
reserve
dir=$base/$name
mkdir "$dir"; mkdir "$dir/in" "$dir/out"
# Round 4: optional per-variant environment (NCCL_/VLLM_ variables only), passed after the fixed settings.
extra=()
if [ -f "$base/$name.env" ]; then
 while IFS= read -r line; do
  [[ "$line" =~ ^(NCCL|VLLM)_[A-Z0-9_]+=[A-Za-z0-9,._:-]*$ ]] || { echo "rejected env line: $line"; exit 3; }
  extra+=(--env "$line")
 done < "$base/$name.env"
 cp "$base/$name.env" "$dir/extra.env"
fi
cp "$base/$name.py" "$dir/in/engine.py"
if docker inspect gb10-m5nano >/dev/null 2>&1; then docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' gb10-m5nano|grep -E '^(NCCL_|GLOO_SOCKET_IFNAME=)' > "$dir/ring.env"; else grep -E '^(NCCL_|GLOO_SOCKET_IFNAME=)' "$base/../nano-e2e-a/p2-ring.env" > "$dir/ring.env"; fi
rank=$(("${host: -1}"-1))
test "$(nvidia-smi --query-gpu=uuid --format=csv,noheader)" = "$uuid"
test -z "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader)"
test -z "$(docker ps -q)"
awk '/MemAvailable:/{exit ($2<67108864)}' /proc/meminfo
date -u +%FT%TZ > "$dir/start"
dev=(--device=/dev/nvidia0:rw --device=/dev/nvidiactl:rw --device=/dev/nvidia-uvm:rw --env LD_LIBRARY_PATH=/opt/nvdriver:/usr/local/cuda/lib64:/usr/local/lib)
for lib in cuda nvidia-ml nvidia-ptxjitcompiler nvidia-gpucomp nvidia-nvvm; do
 f=/usr/lib/aarch64-linux-gnu/lib$lib.so.580.196.07
 test -r "$f"
 dest=$(readelf -d "$f" | awk '/SONAME/{gsub(/[][]/,"",$NF); print $NF}')
 test -n "$dest"
 dev+=(-v "$f:/opt/nvdriver/$dest:ro")
done

prefix=/usr/local/lib/python3.14/dist-packages/vllm/models/mistral/mistral_large5/nvidia
for f in /dev/infiniband/uverbs{0..3} /dev/infiniband/rdma_cm;do dev+=(--device="$f:rw");done
p run --pull=never --detach --name "$name" --label nano=real1m --network=host --env-file "$dir/ring.env" --env RANK=$rank --env LOCAL_RANK=0 --env WORLD_SIZE=4 --env MASTER_ADDR=192.0.2.101 --env MASTER_PORT=29753 --env LD_PRELOAD=/usr/local/lib/python3.14/dist-packages/nvidia/nccl/lib/libnccl.so.2 --env VLLM_NCCL_SO_PATH=/usr/local/lib/python3.14/dist-packages/nvidia/nccl/lib/libnccl.so.2 -v "$HOME/nccl-switchless-4hca/libnccl.so.2.30.7:/usr/local/lib/python3.14/dist-packages/nvidia/nccl/lib/libnccl.so.2:ro" --ulimit memlock=-1:-1 --read-only --cap-drop=ALL --security-opt=no-new-privileges --userns=keep-id "${dev[@]}" --cpus=10 --pids-limit=1024 --memory=111g --memory-swap=111g --timeout=80000 --hostname "$host" --env EXPECTED_HOST="$host" --env EXPECTED_UUID="$uuid" --env HOME=/cache --env OMP_NUM_THREADS=2 --env OPENBLAS_NUM_THREADS=1 --env VLLM_ENABLE_V1_MULTIPROCESSING=0 --env VLLM_HOST_IP=192.0.2.10$((rank+1)) --env VLLM_NO_USAGE_STATS=1 --env HF_HUB_OFFLINE=1 --env TRANSFORMERS_OFFLINE=1 --env VLLM_MISTRAL_FUSED_AR_WIDE_RESIDUAL=0 --env VLLM_MISTRAL_SP_RESIDUAL=0 --env VLLM_ENABLE_CUDA_COMPATIBILITY=0 --env PYTHONDONTWRITEBYTECODE=1 --env TORCHINDUCTOR_COMPILE_THREADS=2 --env MAX_JOBS=3 --env PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True --shm-size=6g --tmpfs /tmp:rw,size=8g,mode=1777 -v "$base/cache:/cache:rw" -v "$base/model:/model:ro" -v "$base/src/nvidia/mxfp4_routed_experts.py:$prefix/mxfp4_routed_experts.py:ro" -v "$dir/in:/input:ro" -v "$dir/out:/out:rw" "${extra[@]}" --entrypoint=/usr/bin/python3 "$id" -u /input/engine.py > "$dir/cid"
cid=$(cat "$dir/cid")
[[ "$cid" =~ ^[0-9a-f]{64}$ ]]
while [ "$(p inspect --format '{{.State.Running}}' "$cid")" = true ]; do
 sleep 5
 if ! reserve; then echo lost-reservation; p stop -t 5 "$cid"; break; fi
 nvidia-smi --query-compute-apps=pid --format=csv,noheader > "$dir/pids"
 while read -r pid; do
  if [[ "$pid" =~ ^[0-9]+$ && -e /proc/$pid/cgroup ]] && ! grep -Fq "$cid" "/proc/$pid/cgroup" && [ -e "/proc/$pid/cgroup" ]; then
   echo "unexpected process $pid"; p stop -t 5 "$cid"; exit 14
  fi
 done < "$dir/pids"
 grep MemAvailable /proc/meminfo >> "$dir/memory.log"
 nvidia-smi --query-gpu=timestamp,utilization.gpu,temperature.gpu --format=csv,noheader >> "$dir/gpu.csv"
done
p logs "$cid" >"$dir/job.log" 2>&1
rc=$(p inspect --format '{{.State.ExitCode}}' "$cid")
echo "$rc" > "$dir/exit"
date -u +%FT%TZ > "$dir/end"
tail -10 "$dir/job.log"
test "$rc" = 0


