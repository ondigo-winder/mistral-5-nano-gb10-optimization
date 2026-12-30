# Mistral 5 Nano Preview (mistralai/NemoChonk-Nano-95B-A7B-Preview) on 4x GB10 (SM121, aarch64).
# Base: the official vLLM nightly image of exactly the commit Mistral's fork builds on
# (VLLM_PRECOMPILED_WHEEL_COMMIT=5443de9e from the model card). On top of it go the Python files of
# github.com/mistral/Mistral5-NemoChonk-Preview (model, parsers, Triton/CuTe-DSL kernels); the compiled
# .so files of the nightly stay in place (the same as the "precompiled" route in the fork's README).
# Resulting engine: vLLM 0.35.0rc1.dev1031+g5443de9e9.
#
#   docker build -t mistral5-nano-gb10:latest docker/
#
# Build it on every node (copying images with docker save | docker load between nodes corrupted them for us).
FROM vllm/vllm-openai:nightly-5443de9e975463966b139b7d0432f074b3f0cfc2
ARG FORK=https://github.com/mistral/Mistral5-NemoChonk-Preview.git
ARG REF=main
RUN (command -v git >/dev/null || (apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*)) \
 && git clone --depth 1 --branch "$REF" "$FORK" /opt/mistral5-vllm \
 && git -C /opt/mistral5-vllm log -1 --format='%H %cd' > /opt/mistral5-vllm.commit \
 && SITE=$(python3 -c "import vllm,os;print(os.path.dirname(vllm.__file__))") \
 && cp -a /opt/mistral5-vllm/vllm/. "$SITE"/ \
 && pip install --no-cache-dir "mistral_common[image]>=2.0.0rc1" ijson "transformers>=5.18.0,<5.28.0" \
 && python3 -c "import vllm, mistral_common; print('vllm', vllm.__version__, 'mistral_common', mistral_common.__version__)" \
 && cat /opt/mistral5-vllm.commit
