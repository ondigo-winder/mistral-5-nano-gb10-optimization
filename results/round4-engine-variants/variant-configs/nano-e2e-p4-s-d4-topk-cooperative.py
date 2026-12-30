import os,sys,time,json,traceback,socket
from pathlib import Path
assert os.geteuid()!=0 and socket.gethostname()==os.environ['EXPECTED_HOST']
import torch
from vllm.engine.arg_utils import EngineArgs
from vllm.v1.engine.llm_engine import LLMEngine
from vllm import SamplingParams
assert torch.cuda.device_count()==1
assert str(torch.cuda.get_device_properties(0).uuid).removeprefix('GPU-')==os.environ['EXPECTED_UUID'].removeprefix('GPU-')
start=time.monotonic()
args=EngineArgs(model='/model',tokenizer_mode='mistral',config_format='mistral',load_format='mistral',moe_backend='humming',tensor_parallel_size=4,speculative_config={"method":"mtp","num_speculative_tokens":3},distributed_executor_backend="external_launcher",kv_cache_memory_bytes=12*1024**3,enable_extensible_kv_cache=False,max_model_len=1048576,max_num_batched_tokens=16384,max_num_seqs=8,gpu_memory_utilization=0.82,enable_prefix_caching=True,enable_flashinfer_autotune=False,language_model_only=True,enforce_eager=False,decode_context_parallel_size=4,sparse_indexer_topk_backend='cooperative',seed=42,disable_log_stats=False)
import vllm.v1.worker.gpu.attn_utils as au
origalloc=au.allocate_kv_cache
def measured(cfg,*a,**kw):
 print('POOL',[(t.size,t.layers[:1],len(t.layers),getattr(t,"block_stride",0),getattr(t,"layer_stride",0)) for t in cfg.kv_cache_tensors][:10],flush=True)
 x=origalloc(cfg,*a,**kw)
 print('VIEWS',[(k,list(v.shape),v.stride(),v.storage_offset()) for k,v in x.items() if isinstance(v,torch.Tensor) and k.endswith('self_attn.attn')],flush=True)
 return x
au.allocate_kv_cache=measured
engine=LLMEngine.from_engine_args(args)
tok=engine.get_tokenizer()
print('READY',time.monotonic()-start,torch.cuda.memory_allocated(),flush=True)
print('VARIANT','s-d4-topk-cooperative',repr(args),{k:v for k,v in sorted(os.environ.items()) if k.startswith(('NCCL_','VLLM_'))},flush=True)
out=Path('/out');(out/'ready').write_text(str(time.monotonic()-start))
for num in range(100):
 path=Path(f'/input/task{num}.py')
 t0=time.monotonic()
 while not path.exists():
  if Path('/input/finish').exists() or time.monotonic()-t0>1800:sys.exit(0)
  time.sleep(1)
 try:
  exec(compile(path.read_text(),str(path),'exec'),globals())
  (out/f'done{num}').write_text('0')
 except Exception:
  traceback.print_exc()
  (out/f'done{num}').write_text('1')


