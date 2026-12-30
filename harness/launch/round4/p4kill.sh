#!/bin/bash
# Stop one round-4 run on this node: its container (by recorded id) and its unit. Only touches nano-e2e-p4-* runs.
cd "$HOME/nano-arm64.XYkZ57Zv"
name=$1
[[ "$name" =~ ^nano-e2e-p4-[a-z0-9-]+$ ]] || exit 2
p(){ podman --root "$PWD/store" --runroot "$XDG_RUNTIME_DIR/nano-Xkv01" --storage-driver overlay --events-backend=file --hooks-dir="$PWD/empty-hooks" "$@"; }
cid=$(cat nano-e2e-a/$name/cid 2>/dev/null)
[[ "$cid" =~ ^[0-9a-f]{64}$ ]] && p stop -t 10 "$cid" >/dev/null 2>&1
sleep 5
systemctl --user stop "p2-$name" 2>/dev/null
echo "$(hostname) stopped $name"
