#!/usr/bin/env python3
"""GB10 (SM121) patch for Mistral 5 Nano (fork Mistral5-NemoChonk-Preview).

The fork only routes SM90 (Hopper) and SM100 (Blackwell datacenter) to its MXFP4 routed-expert methods.
GB10 is SM121 (compute capability family 120). This gives SM12x the same portable route as Hopper.
Without it, the routed experts fall through to a path that does not load on GB10.

Usage:
    # copy the original file out of the image
    docker run --rm --entrypoint cat mistral5-nano-gb10:latest \
      /usr/local/lib/python3.14/dist-packages/vllm/models/mistral/mistral_large5/nvidia/mxfp4_routed_experts.py \
      > orig/mxfp4_routed_experts.py
    python3 make_m5patch.py orig patched

node-m5nano.sh bind-mounts every file in patched/ read-only over the copy in the image (PATCH=0 disables that).
The result is identical to sm121-hopper-route.diff in this folder.
"""
import os
import sys

src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
SM12 = "current_platform.is_device_capability_family(120)"


def patch(fname, edits):
    s = open(os.path.join(src, fname)).read()
    for old, new in edits:
        assert s.count(old) == 1, (fname, old[:70], s.count(old))
        s = s.replace(old, new)
    open(os.path.join(dst, fname), "w").write(s)
    print("ok", fname)


patch("mxfp4_routed_experts.py", [
    ("            if current_platform.is_device_capability(90):\n                if self.packed_routed_experts:",
     f"            if current_platform.is_device_capability(90) or {SM12}:  # GB10: Hopper-route\n"
     "                if self.packed_routed_experts:"),
])
