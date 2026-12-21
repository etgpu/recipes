# Local LLM tuning recipes for llama.cpp on Linux

**For standalone llama.cpp builds on Linux with AMD ROCm.** The etGPU organization hosts these experiments. They are not configuration recipes for the etGPU app on macOS. All performance numbers below were measured on Linux.

**Linux 上で llama.cpp を AMD ROCm 向けにビルドし、高速化する手順です。** 公開元は etGPU ですが、macOS の etGPU アプリ用の設定集ではありません。掲載している速度はすべて Linux 環境での実測値です。

## Muse Glimmer 1.5 30B Q4_K + DFlash-2

Radeon AI PRO R9700 32 GB · 270 W · ROCm 7.2.4 · 256K × 2 · 64 GiB RAM cache · 2026-12-21

| Workload / 用途 | tok/s |
|---|---:|
| Code / コード生成 | 110.41 |
| Python after 66K restore / 約66K復元後のPython完答 | **115.89** |
| Japanese email / 日本語メール | 61.58 |
| Japanese short answers / 日本語短答 | 152.21 |

One request at a time. Short code generation was capped at 384 tokens. The 66K test measured five complete Python answers. The measured server also included local startup and scheduling changes.

1件ずつ測定。短い入力のコード生成は384トークン上限、約66K復元後はPython 5問の完答です。実測環境では起動処理とスケジューリングにも独自の変更を加えています。

**[日本語レシピ](glimmer-r9700/README.md) · [English recipe](glimmer-r9700/README.en.md)**

[検証記録・公式版との比較](glimmer-r9700/benchmarks.md) · [Benchmarks and official runtime comparison](glimmer-r9700/benchmarks.en.md)
