"""Export a deterministic LTX image encoder to Core ML.
Requires the official LTX VAE checkpoint and matching latent normalization.
The output is a normalized latent tensor; validation is mandatory.
"""
import argparse
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import numpy as np
if '--validate-coreml' not in sys.argv:
    import torch
    from diffusers import AutoencoderKLLTXVideo

class Encoder(torch.nn.Module if '--validate-coreml' not in sys.argv else object):
    def __init__(self, vae):
        super().__init__()
        self.vae = vae
        self.register_buffer("mean", vae.latents_mean.reshape(1,-1,1,1,1))
        self.register_buffer("std", vae.latents_std.reshape(1,-1,1,1,1))
    def forward(self, pixels):
        z = self.vae.encode(pixels, return_dict=True).latent_dist.mode()
        return (z-self.mean)/self.std

def main():
    if len(sys.argv)>1 and sys.argv[1]=='--validate-coreml':
        import coremltools as ct
        package, fixture, report = sys.argv[2:]
        ml=ct.models.MLModel(package,compute_units=ct.ComputeUnit.CPU_ONLY)
        reports=[]
        with np.load(fixture,allow_pickle=False) as data:
            for i in range(3):
                expected=data[f'y{i}']
                actual=ml.predict({'pixels':data[f'x{i}']})['latents']
                assert actual.shape==expected.shape and np.isfinite(actual).all() and np.isfinite(expected).all()
                mse=float(np.mean((actual-expected)**2))
                psnr=10*np.log10(max(float(np.max(np.abs(expected)))**2,1e-30)/max(mse,1e-30))
                if not np.isfinite(psnr) or psnr<30: raise ValueError(f'Validation failed: {psnr}')
                reports.append(float(psnr))
        Path(report).write_text(json.dumps({'status':'passed','psnr_db':reports,'latent_mode':'deterministic','normalization':'LTX mean/std'},indent=2))
        return
    p=argparse.ArgumentParser()
    p.add_argument("--vae", required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--size", type=int, default=512)
    args=p.parse_args()
    if args.size % 32 or args.size <= 0: raise ValueError("size must be a positive multiple of 32")
    # torch.concatenate is an alias of torch.cat, but Core ML 8.3
    # does not register the former TorchScript operator.
    original_movedim = torch.movedim
    def movedim_as_permute(x, source, destination):
        src = [source] if isinstance(source, int) else list(source)
        dst = [destination] if isinstance(destination, int) else list(destination)
        src = [i % x.ndim for i in src]
        dst = [i % x.ndim for i in dst]
        order = [i for i in range(x.ndim) if i not in src]
        for d, s in sorted(zip(dst, src)):
            order.insert(d, s)
        return x.permute(*order)
    original_tensor_movedim = torch.Tensor.movedim
    original_moveaxis = torch.moveaxis
    original_tensor_moveaxis = torch.Tensor.moveaxis
    torch.movedim = movedim_as_permute
    torch.moveaxis = movedim_as_permute
    torch.Tensor.movedim = movedim_as_permute
    torch.Tensor.moveaxis = movedim_as_permute
    original_concatenate = torch.concatenate
    torch.concatenate = torch.cat
    original_repeat = torch.Tensor.repeat
    def repeat_without_empty_tile(x, *reps):
        sizes = tuple(reps[0]) if len(reps)==1 and isinstance(reps[0], (tuple,list)) else reps
        if any(int(r)==0 for r in sizes):
            # Fixed-shape trace: zero repetition is an empty slice, not MIL tile.
            while x.ndim < len(sizes):
                x = x.unsqueeze(0)
            for axis, r in enumerate(sizes):
                if int(r)==0:
                    x = x.narrow(axis, 0, 0)
            sizes = tuple(max(1,int(r)) for r in sizes)
            if all(r==1 for r in sizes):
                return x
            return original_repeat(x,*sizes)
        return original_repeat(x,*reps)
    torch.Tensor.repeat = repeat_without_empty_tile
    vae=AutoencoderKLLTXVideo.from_pretrained(args.vae,local_files_only=True).eval()
    model=Encoder(vae).eval()
    g=torch.Generator().manual_seed(42)
    sample=torch.rand((1,3,1,args.size,args.size),generator=g)*2-1
    with torch.no_grad():
        reference=model(sample)
        assert tuple(reference.shape)==(1,128,1,args.size//32,args.size//32), reference.shape
        traced=torch.jit.trace(model,sample,check_trace=True)
    torch.Tensor.repeat = original_repeat
    torch.concatenate = original_concatenate
    torch.movedim = original_movedim
    torch.moveaxis = original_moveaxis
    torch.Tensor.movedim = original_tensor_movedim
    torch.Tensor.moveaxis = original_tensor_moveaxis
    assert 'aten::movedim' not in str(traced.inlined_graph), 'Unsupported movedim remains in trace'
    assert 'aten::concatenate' not in str(traced.inlined_graph), 'Unsupported concatenate remains in trace'
    with tempfile.TemporaryDirectory() as tmp:
        fixture=Path(tmp)/"reference.npz"
        data={}
        for i in range(3):
            x=torch.rand(sample.shape,generator=g)*2-1
            with torch.no_grad(): expected=model(x).numpy()
            data[f"x{i}"]=x.numpy()
            data[f"y{i}"]=expected
        np.savez(fixture,**data)
        import coremltools as ct
        ml=ct.convert(traced, inputs=[ct.TensorType(name="pixels",shape=sample.shape,dtype=np.float32)], outputs=[ct.TensorType(name="latents",dtype=np.float32)], convert_to="mlprogram",minimum_deployment_target=ct.target.iOS18, compute_precision=ct.precision.FLOAT32,compute_units=ct.ComputeUnit.CPU_ONLY,skip_model_load=True)
        args.output.parent.mkdir(parents=True,exist_ok=True)
        ml.save(str(args.output))
        report=args.output.with_suffix(".validation.json")
        report.unlink(missing_ok=True)
        subprocess.run([sys.executable,__file__,"--validate-coreml",str(args.output),str(fixture),str(report)],check=True)
if __name__=="__main__": main()
