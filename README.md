# Local LLM tuning recipes for llama.cpp on Linux

**For standalone llama.cpp builds on Linux with AMD ROCm.** The etGPU organization hosts these experiments. They are not configuration recipes for the etGPU app on macOS. All performance numbers below were measured on Linux.

**Linux 上で llama.cpp を AMD ROCm 向けにビルドし、高速化する手順です。** 公開元は etGPU ですが、macOS の etGPU アプリ用の設定集ではありません。掲載している速度はすべて Linux 環境での実測値です。

| Model | GPU | Runtime | Recipe |
|---|---|---|---|
| Muse Glimmer 1.5 30B Q4_K + DFlash-2 | Radeon AI PRO R9700 | Linux, ROCm, llama.cpp | [English](glimmer-r9700/README.en.md) · [日本語](glimmer-r9700/) |

Each recipe lists the upstream revision, test conditions and limitations. Model weights are distributed separately.

## Q4_K quantized matrix multiplication on RDNA4

With adaptive DFlash-2 drafting and CPU top-k filtering held fixed, changing just the [Q4_K WMMA kernel](glimmer-r9700/patches/mmq.patch) increased code generation from **100.57 to 106.40 tok/s**. After restoring a 66K-token context, code generation went from **76.13 to 80.38 tok/s**. All 24 response digests matched.

**Q4_K量子化行列積の高速化**。投機幅の制御とCPU側の処理を揃え、検証時の行列積だけを変更。コード生成は **100.57 → 106.40 tok/s**、約66Kの文脈を復元した後は **76.13 → 80.38 tok/s**。比較した24件の出力は一致しました。

## Glimmer references

- [kazuho/Citri for RX 7900 XTX](https://github.com/kazuho/citri-museglimmer15-rx7900xtx/blob/ac5aaf9aaeeeb864cbed008a10cb0c4a49a18d91/benchmark-muse-glimmer.md) helped us compare time per verification round with tokens accepted per round after implementation.
- [NevermindNilas/glimmer-turbo](https://github.com/NevermindNilas/glimmer-turbo/tree/ae78e6a8d62210a5c3fa80c8fb906c81b1fa807c) informed our investigation of INT4 storage and attention scheduling on a different GPU.

Citri and glimmer-turbo are related work. We used no code from either project. The numbers here come from our own R9700 runs.
