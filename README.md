# Local LLM tuning recipes for llama.cpp on Linux

**For standalone llama.cpp builds on Linux with AMD ROCm.** The etGPU organization hosts these experiments. They are not configuration recipes for the etGPU app on macOS. All performance numbers below were measured on Linux.

**Linux 上で llama.cpp を AMD ROCm 向けにビルドし、高速化する手順です。** 公開元は etGPU ですが、macOS の etGPU アプリ用の設定集ではありません。掲載している速度はすべて Linux 環境での実測値です。

| Model | GPU | Runtime | Recipe |
|---|---|---|---|
| Muse Glimmer 1.5 30B Q4_K + DFlash-2 | Radeon AI PRO R9700 | Linux, ROCm, llama.cpp | [English](glimmer-r9700/README.en.md) · [日本語](glimmer-r9700/) |

Each recipe lists the upstream revision, test conditions and limitations. Model weights are distributed separately.

## Latest R9700 results / 最新の実測（2026-12-21）

**Current build · 24 cases.** Adaptive 8/16-row verification with shared FFN inputs and signed 24-bit multiplication reached **108.468 tok/s for code, 60.595 for Japanese email and 81.235 for code after a 66K restore**. The multiplication change alone raised pooled server decode from 76.587 to 77.006 tok/s (+0.55%). All 24 output digests matched.

**現行版・24件。** 8/16行の可変検証とFFN入力共有に24ビット整数乗算を加え、**コード 108.468、日本語メール 60.595、約66K復元後のコード 81.235 tok/s**。乗算変更によるサーバー生成速度の改善は総合 76.587 → 77.006 tok/s（+0.55%）。24件すべてで出力ハッシュが一致しました。

[Current recipe](glimmer-r9700/README.en.md) · [現行レシピ](glimmer-r9700/) · [Results / 実測データ](glimmer-r9700/results/i24/)

## Earlier comparison · 16 short requests / 以前の公式版比較・短文16件

**107.61 tok/s for code, 58.53 tok/s for Japanese email.** On short prompts, this Linux llama.cpp build was 22% faster for code and 38% faster for Japanese email than the faster of the two official configurations tested.

**コード生成 107.61 tok/s、日本語メール 58.53 tok/s。** 短い入力で、公式版のうち速かった投機幅15と比べて、コード生成は22%、日本語メールは38%高速でした。

|Runtime / 実行環境|Code / コード|Japanese email / 日本語メール|Short answers / 短答|Overall / 全体|Mean TTFT / 平均初回応答|Correct / 短答正解|
|---|---:|---:|---:|---:|---:|---:|
|**llama.cpp 6a72ead8 + 3 patches (7/15)**|107.61|58.53|151.43|100.64|330 ms|12/12|
|muse-inference 0.1.0rc7 (7)|44.56|26.38|60.27|42.16|343 ms|12/12|
|muse-inference 0.1.0rc7 (15)|87.89|42.38|108.53|74.61|313 ms|12/12|

Rates in tok/s, 16 sequential requests at 270 W. GGUF Q4_K (256K × 2) and native INT4 (8K × 1) differ in format and context allocation. Only short answers were graded. In a separate server-side test, the same llama.cpp build generated code at **80.20 tok/s after restoring 66K tokens**.

生成速度は tok/s。270 Wで16件を順に測定しました。GGUF Q4_K（256K × 2）と公式の native INT4（8K × 1）で形式と確保した文脈長が異なります。採点は短答のみです。別のサーバー側計測では、同じ llama.cpp 版で**約66Kの文脈を復元後、コード生成は80.20 tok/s**でした。

[Measurements, Q4_K WMMA patch and ROCm setup](glimmer-r9700/README.en.md) · [測定条件・Q4_K 量子化行列積の高速化・ROCm 起動手順](glimmer-r9700/)

## Glimmer references

- [kazuho/Citri for RX 7900 XTX](https://github.com/kazuho/citri-museglimmer15-rx7900xtx/blob/ac5aaf9aaeeeb864cbed008a10cb0c4a49a18d91/benchmark-muse-glimmer.md) helped us compare time per verification round with tokens accepted per round after implementation.
- [NevermindNilas/glimmer-turbo](https://github.com/NevermindNilas/glimmer-turbo/tree/ae78e6a8d62210a5c3fa80c8fb906c81b1fa807c) informed our investigation of INT4 storage and attention scheduling on a different GPU.

Citri and glimmer-turbo are related work. We used no code from either project. The numbers here come from our own R9700 runs.
