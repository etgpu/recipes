# etGPU recipes

Hardware-specific local inference experiments. Each recipe pins the upstream source and documents its own validation and limits.

| Model | GPU | Runtime | Recipe |
|---|---|---|---|
| Muse Glimmer 1.5 30B Q4_K + DFlash-2 | Radeon AI PRO R9700 | Linux, ROCm, llama.cpp | [Adaptive drafting, CPU top-k and RDNA4 WMMA](glimmer-r9700/) |

These are standalone experiments. No etGPU installation or model weights are included.
