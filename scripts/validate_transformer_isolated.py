"""Separate native runtimes while preserving upstream validation samples."""
import argparse,json
from pathlib import Path
import numpy as np
p=argparse.ArgumentParser()
p.add_argument("stage",choices=["reference","coreml"])
for name in ("weights","model","work"): p.add_argument("--"+name,type=Path,required=True)
a=p.parse_args()
a.work.mkdir(parents=True,exist_ok=True)
if a.stage=="reference":
    import torch
    from deployment.coreml.export import load_transformer,make_inputs
    torch.set_num_threads(1)
    model=load_transformer(a.weights,(2,16,16),(1,1,1))
    g=torch.Generator().manual_seed(42)
    make_inputs("transformer",model.in_channels,(2,16,16),g)
    for i in range(3):
        sample=make_inputs("transformer",model.in_channels,(2,16,16),g)
        sample["timestep"].fill_(0 if i==0 else 1000/(i+1))
        sample["flow_score"].fill_(0 if i==0 else 1.2)
        with torch.no_grad(): expected=model(*sample.values()).numpy()
        assert np.isfinite(expected).all()
        np.savez(a.work/f"{i}.npz",expected=expected,**{k:v.numpy() for k,v in sample.items()})
else:
    import coremltools as ct
    model=ct.models.MLModel(str(a.model),compute_units=ct.ComputeUnit.CPU_ONLY)
    report=json.loads(a.model.with_suffix(".validation.json").read_text())
    report["samples"]=[]
    report["status"]="failed"
    try:
        for i in range(3):
            with np.load(a.work/f"{i}.npz") as data:
                expected=data["expected"].astype(np.float64)
                actual=model.predict({k:data[k] for k in data.files if k!="expected"})["sample"].astype(np.float64)
            assert actual.shape==expected.shape and np.isfinite(actual).all()
            error=actual-expected
            mse=float(np.mean(error**2))
            psnr=None if mse==0 else float(10*np.log10(max(float(np.max(np.abs(expected)))**2,1e-30)/mse))
            report["samples"].append({"psnr_db":psnr,"max_abs_error":float(np.max(np.abs(error)))})
            assert psnr is None or psnr>=30, psnr
        report["status"]="passed"
    finally:
        a.model.with_suffix(".validation.json").write_text(json.dumps(report,indent=2,allow_nan=False))
