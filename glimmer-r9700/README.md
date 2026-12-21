# Muse Glimmer 1.5 30B + DFlash-2 on Radeon AI PRO R9700 · llama.cpp / Linux / ROCm

日本語 | [English](README.en.md)

**対象は Linux＋AMD ROCm 版の llama.cpp です。** パッチの適用先は llama.cpp のソースコードです。macOS の etGPU アプリには適用できません。以下は Linux での実測値です。

**gfx1201 専用。** この WMMA パッチは RDNA4 のデータ配置を前提とする。複数アーキテクチャ向けの一括ビルド、RDNA3、CUDA には適用しない。

Radeon AI PRO R9700 32 GB · 270 W · ROCm 7.2.4 · 256K × 2 · 64 GiB RAM cache · 2026-12-21

| Workload / 用途 | tok/s |
|---|---:|
| Code / コード生成 | 110.41 |
| Python after 66K restore / 約66K復元後のPython完答 | **115.89** |
| Japanese email / 日本語メール | 61.58 |
| Japanese short answers / 日本語短答 | 152.21 |

Xeon Platinum 8269CY ×2、DDR4 512 GBでテキストを1件ずつ測定。最初のトークンとその待ち時間を除いて生成速度を算出した。

短い入力のコード生成は384トークン上限。約66K復元後は各問1,536トークンを上限にPython 5問を計28.94秒で完答し、ランダム入力500件に合格した。別の24件の試験では、台帳検索を含む採点対象17件すべてに正答した。

実測環境には起動処理とスケジューリングの独自変更もある。公開6パッチで推論部分の4ファイルは再現できる。公開構成単独の速度は未測定。

[検証履歴・公式版との比較・公式版のROCm起動手順](benchmarks.md) · [Python完答の測定データ](results/long-adaptive/F.json)

## 高速化の仕組み

- DFlash-2の検証幅を8行と16行で切り替える。位置8,192以降、単独の温度0生成ではShelfを参考に直近の投機採用実績から幅を選ぶ。
- CPUはtop-k候補をグループごとに絞り込む。GPUは条件を満たす隣接したFFNのgateとupで量子化済みの入力を共有する。
- RDNA4のWMMAでは各レーンが必要なQ4_K重みだけを展開し、スケール計算に符号付き24ビット乗算を使う。

## ビルドと起動

[llama.cpp 6a72ead8](https://github.com/ggml-org/llama.cpp/tree/6a72ead8115d17ffe8d37bd32d49cd1135548f96) の common/sampling.cpp、common/speculative.cpp、ggml/src/ggml-cuda/ggml-cuda.cu、ggml/src/ggml-cuda/mmq-few.cu を改変。[上流 MIT ライセンス](LICENSE.llama.cpp)。[モデルとドラフト](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF/tree/916bf4e6737f6e99751310a7d4c569f21da516aa) は各利用条件に従い別途用意。

このディレクトリから Bash で実行。Linux、ROCm、CMake、Ninja、Git、GNU patch が必要。

```bash
set -euo pipefail
export PATH=/opt/rocm/bin:$PATH
work=$(mktemp -d)
slots="$work/slots"
mkdir -m 700 "$slots"
rev=6a72ead8115d17ffe8d37bd32d49cd1135548f96
src="$work/F"
git init -q "$src"
git -C "$src" fetch --depth=1 https://github.com/ggml-org/llama.cpp.git "$rev"
git -C "$src" checkout --detach FETCH_HEAD
series=(sampler width mmq adaptive-ffn i24 long-adaptive)
for p in "${series[@]}"; do
    patch -d "$src" -p1 -F0 < "patches/$p.patch"
done
cmake -S "$src" -B "$src/build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DGGML_HIP=ON -DGGML_HIP_GRAPHS=ON -DGGML_HIP_NO_VMM=ON -DGGML_HIP_RCCL=OFF \
  -DCMAKE_HIP_ARCHITECTURES=gfx1201 -DCMAKE_PREFIX_PATH=/opt/rocm -DGGML_NATIVE=ON \
  -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_UI=OFF -DLLAMA_CURL=OFF
cmake --build "$src/build" --target llama-server -j 8
```

同じシェルで DIR を GGUF のあるディレクトリに設定。専用の空きポートで起動する。測定機では CPU 0–11 に固定。環境に合わせて調整する。

```bash
taskset -c 0-11 "$work/F/build/bin/llama-server" \
  -m "$DIR/Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf" \
  -md "$DIR/dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf" \
  -ngl 99 --fit off -lm none -t 12 -tb 12 -fa on -b 512 -ub 256 \
  -c 524288 -np 2 --cache-ram 65536 --jinja --no-webui --alias glimmer-1.5-30b \
  --host 127.0.0.1 --port 18119 --spec-type draft-dflash2 --spec-draft-n-max 15 \
  -ngld 99 --slot-save-path "$slots/"
```

## 参考にしたプロジェクト

- [kusuriya-labs/Shelf](https://github.com/kusuriya-labs/shelf) · [dflash2_adaptive_state.h @ 3b37e8f1](https://github.com/kusuriya-labs/shelf/blob/3b37e8f19dc0632fdebd066cc4031d97343c8730/include/shelf/runtime/dflash2/dflash2_adaptive_state.h)（MIT）の採用率推定と期待進捗の考え方を参考にした。閾値と信頼度判定はこのレシピ用。
- [Citri の RX 7900 XTX ベンチマーク](https://github.com/kazuho/citri-museglimmer15-rx7900xtx/blob/ac5aaf9aaeeeb864cbed008a10cb0c4a49a18d91/benchmark-muse-glimmer.md) は実装後に参照。投機検証1回の所要時間と、その回に採用されたトークン数を分けて見る際に参考にした。
- [glimmer-turbo](https://github.com/NevermindNilas/glimmer-turbo/tree/ae78e6a8d62210a5c3fa80c8fb906c81b1fa807c) の RTX 3090 向け最適化は、INT4 の格納方法と長文時の Attention の処理分担を調査するきっかけになった。

いずれも設計の参考とし、コードの移植はない。GPU・実装・入力条件が異なるため、上表には同一の R9700 で測った値だけを掲載した。
