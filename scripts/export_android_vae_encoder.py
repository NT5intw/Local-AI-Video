"""Export pretrained LTX VAE encoder for Android ONNX Runtime."""
import argparse
import json
from pathlib import Path
import numpy as np
import torch
import onnxruntime as ort
import onnx
from diffusers import AutoencoderKLLTXVideo

class Encoder(torch.nn.Module):
    def __init__(self, vae):
        super().__init__()
        self.vae = vae
        self.register_buffer("mean", vae.latents_mean.reshape(1,-1,1,1,1))
        self.register_buffer("std", vae.latents_std.reshape(1,-1,1,1,1))
    def forward(self, pixels):
        return (self.vae.encode(pixels, return_dict=True).latent_dist.mode()-self.mean)/self.std

def normalize_transpose_permutations(path):
    # PyTorch's legacy exporter can emit negative axes for movedim.
    # ONNX Transpose requires a permutation of nonnegative axes.
    graph = onnx.load(str(path))
    changed = 0
    for node in graph.graph.node:
        if node.op_type != "Transpose":
            continue
        for attr in node.attribute:
            if attr.name != "perm":
                continue
            rank = len(attr.ints)
            perm = [axis + rank if axis < 0 else axis for axis in attr.ints]
            if sorted(perm) != list(range(rank)):
                raise ValueError(f"Invalid transpose permutation: {node.name}: {perm}")
            if list(attr.ints) != perm:
                attr.ints[:] = perm
                changed += 1
    if changed:
        onnx.save(graph, str(path))
    print(f"Normalized {changed} ONNX Transpose permutations")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--vae", required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--size", type=int, default=512)
    a = p.parse_args()
    if a.size <= 0 or a.size % 32:
        raise ValueError("size must be a positive multiple of 32")
    a.output.parent.mkdir(parents=True, exist_ok=True)
    report = a.output.with_suffix(".validation.json")
    report.unlink(missing_ok=True)
    model = Encoder(AutoencoderKLLTXVideo.from_pretrained(a.vae, local_files_only=True).eval()).eval()
    g = torch.Generator().manual_seed(42)
    inputs = [torch.rand((1,3,1,a.size,a.size),generator=g)*2-1 for _ in range(3)]
    with torch.no_grad():
        expected = [model(x).numpy() for x in inputs]
        torch.onnx.export(model, (inputs[0],), str(a.output), input_names=["pixels"],
                          output_names=["latents"], opset_version=17, dynamo=False)
    del model
    normalize_transpose_permutations(a.output)
    onnx.checker.check_model(str(a.output))
    session = ort.InferenceSession(str(a.output), providers=["CPUExecutionProvider"])
    scores = []
    for x, y in zip(inputs, expected):
        actual = session.run(["latents"], {"pixels":x.numpy()})[0]
        if actual.shape != y.shape or y.shape != (1,128,1,a.size//32,a.size//32):
            raise ValueError("Unexpected latent shape")
        if not np.isfinite(actual).all() or not np.isfinite(y).all():
            raise ValueError("Non-finite output")
        mse = float(np.mean((actual.astype(np.float64)-y)**2))
        psnr = 10*np.log10(max(float(np.max(np.abs(y)))**2,1e-30)/max(mse,1e-30))
        if not np.isfinite(psnr) or psnr < 30:
            raise ValueError(f"Numerical validation failed: {psnr}")
        scores.append(float(psnr))
    report.write_text(json.dumps({"status":"passed","psnr_db":scores,"provider":"CPUExecutionProvider","size":a.size},indent=2))

if __name__ == "__main__":
    main()
