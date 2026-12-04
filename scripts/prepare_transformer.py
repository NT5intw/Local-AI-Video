"""Prepare the MobileI2V transformer for the official Core ML exporter.
Only verified key/shape mappings are accepted; unmapped parameters fail closed.
"""
import argparse
import json
from pathlib import Path
import torch
import numpy as np
from safetensors.torch import save_file
from deployment.coreml.transformer import MobileI2VTransformer
from numpy.core.multiarray import _reconstruct

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--checkpoint",required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--config",type=Path,required=True)
    p.add_argument("--mapping",type=Path)
    args=p.parse_args()
    cfg=json.loads(args.config.read_text())
    model=MobileI2VTransformer(cfg,(2,16,16),(1,1,1))
    expected=model.state_dict()
    allowed=[(_reconstruct,"numpy._core.multiarray._reconstruct"),_reconstruct,np.ndarray,np.dtype,*[type(np.dtype(t)) for t in (np.float32,np.float64,np.int32,np.int64,np.uint32,np.uint64,np.uint8,np.bool_)]]
    with torch.serialization.safe_globals(allowed):
        raw=torch.load(args.checkpoint,map_location="cpu",weights_only=True)
    source=raw.get("state_dict",raw)
    mapping=json.loads(args.mapping.read_text()) if args.mapping else {}
    converted={}
    missing=[]
    for name,target in expected.items():
        key=mapping.get(name,name)
        candidates=[key,"module."+key,"model."+key]
        matches=[k for k in candidates if k in source and isinstance(source[k],torch.Tensor) and source[k].shape==target.shape]
        if len(matches)!=1:
            missing.append({"target":name,"shape":list(target.shape),"candidates":candidates})
        else:
            converted[name]=source[matches[0]].detach().cpu().contiguous().clone()
    args.output.mkdir(parents=True,exist_ok=True)
    report={"matched":len(converted),"expected":len(expected),"missing":missing,"source_keys":{k:list(v.shape) for k,v in source.items() if isinstance(v,torch.Tensor)}}
    (args.output/"mapping-report.json").write_text(json.dumps(report,indent=2))
    if missing:
        raise ValueError(f"{len(missing)} unmapped or incompatible tensors; inspect mapping-report.json")
    model.load_state_dict(converted,strict=True)
    save_file(converted,str(args.output/"diffusion_pytorch_model.safetensors"))
    (args.output/"config.json").write_text(json.dumps(cfg,indent=2))
if __name__=="__main__": main()
