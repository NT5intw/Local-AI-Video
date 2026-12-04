"""Validate an exported decoder with PyTorch and Core ML in separate processes.
Avoid mixing native runtimes in a single validation process.
"""
import argparse, json
from pathlib import Path
import numpy as np

p=argparse.ArgumentParser()
p.add_argument("stage",choices=["reference","coreml"])
p.add_argument("--model",type=Path,required=True)
p.add_argument("--checkpoint",type=Path)
p.add_argument("--work",type=Path,required=True)
p.add_argument("--size",type=int,default=512)
p.add_argument("--frames",type=int,default=9)
a=p.parse_args()
a.work.mkdir(parents=True,exist_ok=True)
if a.stage=="reference":
    import torch
    from deployment.coreml.export import load_vae
    import deployment.coreml.export as exporter
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    model=load_vae(Path(exporter.__file__).with_name("turbo_vae.json"),a.checkpoint)
    rng=np.random.default_rng(42)
    for i in range(3):
        x=rng.standard_normal((1,128,(a.frames-1)//8+1,a.size//32,a.size//32)).astype(np.float32)
        with torch.inference_mode(): y=model(torch.from_numpy(x)).numpy()
        assert y.shape==(1,3,a.frames,a.size,a.size) and np.isfinite(y).all()
        np.save(a.work/f"input{i}.npy",x)
        np.save(a.work/f"reference{i}.npy",y)
else:
    import coremltools as ct
    model=ct.models.MLModel(str(a.model),compute_units=ct.ComputeUnit.CPU_ONLY)
    results=[]
    for i in range(3):
        x=np.load(a.work/f"input{i}.npy")
        expected=np.load(a.work/f"reference{i}.npy")
        actual=model.predict({"latents":x})["sample"]
        assert actual.shape==expected.shape and np.isfinite(actual).all()
        mse=float(np.mean((actual.astype(np.float64)-expected)**2))
        psnr=10*np.log10(max(float(np.max(np.abs(expected)))**2,1e-30)/max(mse,1e-30))
        results.append(float(psnr))
    passed=min(results)>=30
    a.model.with_suffix(".validation.json").write_text(json.dumps({"status":"passed" if passed else "failed","psnr_db":results,"validation":"isolated native runtimes"},indent=2))
    if not passed: raise ValueError(results)
