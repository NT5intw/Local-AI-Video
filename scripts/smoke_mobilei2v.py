"""Experimental end-to-end Core ML smoke test, not a quality benchmark.
Uses a synthetic image, seeded noise and an Euler flow schedule.
Does not establish parity with the official mobile sampler.
"""
import argparse,json
from pathlib import Path
import numpy as np
import coremltools as ct
from PIL import Image
import subprocess

p=argparse.ArgumentParser()
p.add_argument("--packages",type=Path,required=True)
p.add_argument("--output",type=Path,required=True)
a=p.parse_args()
a.output.mkdir(parents=True,exist_ok=True)
def load(name):
    paths=list(a.packages.rglob(name+".mlpackage"))
    assert len(paths)==1, (name,paths)
    return ct.models.MLModel(str(paths[0]),compute_units=ct.ComputeUnit.CPU_ONLY)
def check(x,shape):
    assert x.shape==shape and np.isfinite(x).all(), (x.shape,shape)
    return x.astype(np.float32)
size=512
y,x=np.mgrid[:size,:size]
rgb=np.stack([np.clip(0.2+0.6*x/size,0,1),np.clip(0.2+0.6*y/size,0,1),np.where((x-256)**2+(y-256)**2<120**2,0.9,0.15)],axis=-1)
Image.fromarray((rgb*255).astype(np.uint8)).save(a.output/"input.png")
enc=load("VAEEncoder")
cond=check(enc.predict({"pixels":(rgb.transpose(2,0,1)[None,:,None]*2-1).astype(np.float32)})["latents"],(1,128,1,16,16))
del enc
transformer=load("Transformer")
z=np.random.default_rng(42).standard_normal((1,128,2,16,16)).astype(np.float32)
z[:,:,:1]=cond
mask=np.zeros((1,512),np.float32);mask[:,:256]=1
for t,next_t in zip(np.linspace(1,0,9)[:-1],np.linspace(1,0,9)[1:]):
    pred=check(transformer.predict({"hidden_states":z,"timestep":np.array([t*1000],np.float32),"cond_mask":mask,"flow_score":np.array([0.6],np.float32)})["sample"],z.shape)
    z=z+np.float32(next_t-t)*pred
    z[:,:,:1]=cond
del transformer
decoder=load("VAEDecoder")
video=check(decoder.predict({"latents":z})["sample"],(1,3,9,512,512))
frames=np.clip((video[0].transpose(1,2,3,0)+1)*127.5,0,255).astype(np.uint8)
for i,frame in enumerate(frames): Image.fromarray(frame).save(a.output/f"frame{i:03d}.png")
motion=float(np.abs(np.diff(frames.astype(np.float32),axis=0)).mean())
assert motion>0.1, "No meaningful frame variation"
subprocess.run(["ffmpeg","-y","-framerate","9","-i",str(a.output/"frame%03d.png"),"-c:v","libx264","-pix_fmt","yuv420p",str(a.output/"smoke.mp4")],check=True)
(a.output/"report.json").write_text(json.dumps({"status":"passed","frames":9,"resolution":[512,512],"mean_frame_difference":motion,"sampler":"experimental Euler; official parity not validated","device":"macOS CPU; not iPhone"},indent=2))
