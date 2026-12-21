# etGPU recipes

Hardware-specific local inference experiments. Each recipe pins the upstream source and documents its own validation and limits.

| Model | GPU | Runtime | Recipe |
|---|---|---|---|
| Muse Glimmer 1.5 30B Q4_K + DFlash-2 | Radeon AI PRO R9700 | Linux, ROCm, llama.cpp | [Adaptive drafting, CPU top-k and RDNA4 WMMA](glimmer-r9700/) |

These are standalone experiments. No etGPU installation or model weights are included.

## Glimmer references

- [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp/tree/8142a9c76663bf117b3583eea5c25f170f9e47f6) is the MIT-licensed base for the sampler, DFlash-2 and WMMA patches.
- [kazuho/Citri for RX 7900 XTX](https://github.com/kazuho/citri-museglimmer15-rx7900xtx/blob/ac5aaf9aaeeeb864cbed008a10cb0c4a49a18d91/benchmark-muse-glimmer.md) helped us compare time per verification round with tokens accepted per round after implementation.
- [NevermindNilas/glimmer-turbo](https://github.com/NevermindNilas/glimmer-turbo/tree/ae78e6a8d62210a5c3fa80c8fb906c81b1fa807c) informed our investigation of INT4 storage and attention scheduling on a different GPU.

Citri and glimmer-turbo are related work. We used no code from either project. The numbers here come from our own R9700 runs.
