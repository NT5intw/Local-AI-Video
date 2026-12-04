# Single-image video generation

Primary candidate: https://github.com/hustvl/MobileI2V (270M diffusion model). Research: https://arxiv.org/abs/2511.21475. Weights: https://huggingface.co/hustvl/MobileI2V. Verify checkpoint availability, license, export scripts and exact iOS deployment revision before integrating. The public documentation describes separate transformer, VAE encoder and VAE decoder packages; these are not interchangeable with RIFE.

Alternative: https://github.com/haplollc/Mirage with https://huggingface.co/jc-builds/Wan2.2-TI2V-5B-iOS. Verify memory requirements on the actual device before selecting this larger model.

Acceptance: one input photo, optional motion prompt (only if supported by selected pipeline), locally generated novel frames, MP4 output, offline inference, thermal and peak memory measurements. No crossfade or RIFE-only sequence may be labeled single-image generative AI. RIFE remains an optional interpolation mode. No remote inference or API key.

Current status: research only; single-image generative model not integrated. RIFE model bundle build is separate and requires interface and device validation.
