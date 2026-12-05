"""Export and validate a fixed-shape pretrained LTX video VAE decoder."""
import argparse
import json
from pathlib import Path
import numpy as np
import torch
import onnx
import onnxruntime as ort
from diffusers import AutoencoderKLLTXVideo
from export_android_vae_encoder import normalize_transpose_permutations

class Decoder(torch.nn.Module):
    def __init__(self, vae):
        super().__init__()
        self.vae = vae
        self.register_buffer("mean", vae.latents_mean.reshape(1,-1,1,1,1))
        self.register_buffer("std", vae.latents_std.reshape(1,-1,1,1,1))
    def forward(self, latents):
        return self.vae.decode(latents*self.std+self.mean, return_dict=False)[0]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--vae", required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--size", type=int, default=512)
    p.add_argument("--latent-frames", type=int, default=2)
    a = p.parse_args()
    if a.size <= 0 or a.size % 32 or a.latent_frames < 2:
        raise ValueError("Require multiple of 32 and at least two latent frames")
    a.output.parent.mkdir(parents=True, exist_ok=True)
    report = a.output.with_suffix(".validation.json")
    report.unlink(missing_ok=True)
    torch.manual_seed(42)
    model = Decoder(AutoencoderKLLTXVideo.from_pretrained(a.vae, local_files_only=True).eval()).eval()
    g = torch.Generator().manual_seed(42)
    shape = (1,128,a.latent_frames,a.size//32,a.size//32)
    inputs = [torch.randn(shape,generator=g) for _ in range(3)]
    with torch.no_grad():
        expected = [model(x).numpy() for x in inputs]
        torch.onnx.export(model,(inputs[0],),str(a.output),input_names=["latents"],output_names=["pixels"],opset_version=17,dynamo=False)
    del model
    normalize_transpose_permutations(a.output)
    onnx.checker.check_model(str(a.output))
    session = ort.InferenceSession(str(a.output),providers=["CPUExecutionProvider"])
    scores = []
    for x,y in zip(inputs,expected):
        actual = session.run(["pixels"],{"latents":x.numpy()})[0]
        if actual.shape != y.shape or y.shape != (1,3,1+8*(a.latent_frames-1),a.size,a.size):
            raise ValueError(f"Unexpected video shape: {actual.shape}, reference {y.shape}")
        if not np.isfinite(actual).all() or not np.isfinite(y).all():
            raise ValueError("Non-finite output")
        mse = float(np.mean((actual.astype(np.float64)-y)**2))
        psnr = 10*np.log10(max(float(np.max(np.abs(y)))**2,1e-30)/max(mse,1e-30))
        if not np.isfinite(psnr) or psnr < 30:
            raise ValueError(f"Numerical validation failed: {psnr}")
        scores.append(float(psnr))
    report.write_text(json.dumps({"status":"passed","psnr_db":scores,"provider":"CPUExecutionProvider","input_shape":shape,"output_shape":list(expected[0].shape)},indent=2))

if __name__ == "__main__":
    main()
