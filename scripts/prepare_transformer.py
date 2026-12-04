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
    # Original training checkpoint uses fused QKV and different module names.
    aliases={"scale_shift_table":"final_layer.scale_shift_table","patch_embed.proj":"x_embedder.proj","time_embed.emb.timestep_embedder.linear_1":"t_embedder.mlp.0","time_embed.emb.timestep_embedder.linear_2":"t_embedder.mlp.2","time_embed.linear":"t_block.1","flow_embed.emb.timestep_embedder.linear_1":"flow_embedder.mlp.0","flow_embed.emb.timestep_embedder.linear_2":"flow_embedder.mlp.2","flow_embed.linear":"flow_block.1","caption_projection.linear_1":"y_embedder.y_proj.fc1","caption_projection.linear_2":"y_embedder.y_proj.fc2","caption_norm":"attention_y_norm","proj_out":"final_layer.linear"}
    block_aliases={"scale_shift_table":"scale_shift_table","attn1.norm_q":"attn.q_norm","attn1.norm_k":"attn.k_norm","attn1.to_out.0":"attn.proj","ff.conv_inverted":"mlp.inverted_conv.conv","ff.conv_depth":"mlp.depth_conv.conv","ff.conv_point":"mlp.point_conv.conv"}
    def resolve(name):
        if name in mapping: return source.get(mapping[name])
        if name.startswith("transformer_blocks."):
            _,idx,tail=name.split(".",2)
            prefix=f"blocks.{idx}."
            for i,q in enumerate(("to_q","to_k","to_v")):
                if tail.startswith("attn1."+q+"."):
                    v=source.get(prefix+"attn.qkv."+tail.rsplit(".",1)[1])
                    return None if v is None else v.chunk(3,dim=0)[i]
            for a,b in block_aliases.items():
                if tail==a or tail.startswith(a+"."): return source.get(prefix+b+tail[len(a):])
        for a,b in aliases.items():
            if name==a or name.startswith(a+"."): return source.get(b+name[len(a):])
        return source.get(name)
    converted={}
    missing=[]
    for name,target in expected.items():
        key=mapping.get(name,name)
        candidates=[key,"module."+key,"model."+key]
        value=resolve(name)
        if not isinstance(value,torch.Tensor) or value.shape!=target.shape:
            missing.append({"target":name,"shape":list(target.shape),"candidates":candidates})
        else:
            converted[name]=value.detach().cpu().contiguous().clone()
    args.output.mkdir(parents=True,exist_ok=True)
    report={"matched":len(converted),"expected":len(expected),"missing":missing,"source_keys":{k:list(v.shape) for k,v in source.items() if isinstance(v,torch.Tensor)}}
    (args.output/"mapping-report.json").write_text(json.dumps(report,indent=2))
    if missing:
        raise ValueError(f"{len(missing)} unmapped or incompatible tensors; inspect mapping-report.json")
    model.load_state_dict(converted,strict=True)
    save_file(converted,str(args.output/"diffusion_pytorch_model.safetensors"))
    (args.output/"config.json").write_text(json.dumps(cfg,indent=2))
if __name__=="__main__": main()
