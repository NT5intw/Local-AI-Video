# MobileI2V checkpoint inspection
# Only restricted PyTorch loading is permitted. Never fall back to weights_only=False.
import argparse
import hashlib
import json
from pathlib import Path
import torch
import numpy as np
from numpy._core.multiarray import _reconstruct

p = argparse.ArgumentParser()
p.add_argument("checkpoint", type=Path)
p.add_argument("--output", type=Path, required=True)
args = p.parse_args()
with args.checkpoint.open("rb") as f:
    digest = hashlib.file_digest(f, "sha256").hexdigest()
allowed = [_reconstruct, np.ndarray, np.dtype, *[type(np.dtype(x)) for x in (np.float32,np.float64,np.int32,np.int64,np.uint32,np.uint64,np.uint8,np.bool_)]]
with torch.serialization.safe_globals(allowed):
    obj = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
if not isinstance(obj, dict):
    raise ValueError("Expected checkpoint mapping")
state = obj.get("state_dict", obj)
if not isinstance(state, dict):
    raise ValueError("Expected state_dict mapping")
tensors = {k: {"shape": list(v.shape), "dtype": str(v.dtype), "parameters": v.numel()} for k,v in state.items() if isinstance(v,torch.Tensor)}
if not tensors:
    raise ValueError("No model tensors found")
report = {"sha256":digest,"size_bytes":args.checkpoint.stat().st_size,"tensor_count":len(tensors),"parameters":sum(v["parameters"] for v in tensors.values()),"tensors":tensors,"status":"inventory_only_not_converted"}
args.output.write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps({k:v for k,v in report.items() if k!="tensors"},indent=2))
