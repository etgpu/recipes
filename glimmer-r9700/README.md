# Muse Glimmer 1.5 30B + DFlash-2 on Radeon AI PRO R9700

A reproducible A/B procedure for one GPU, with three small llama.cpp patches. **Build for gfx1201 only.** The WMMA patch assumes the RDNA4 fragment layout. Do not use it for multi-target binaries, RDNA3 or CUDA.

## どこを変えたか

1. [width](patches/width.patch) は DFlash-2 のブロック長16、最大幅15、確率的検証オフで動作。投機中の系列が1本、温度0、開始位置8,192未満なら幅15、それ以外は7。境界は経験値。2レーン構成でも単独利用時に広げられる。
2. [sampler](patches/sampler.patch) は AVX2 と libstdc++ の対象経路で、top-k が64以下なら先頭8,192候補を64群に分ける。各群最大値の最小を下限にすれば、少なくとも64候補が下限以上。後続の下限未満だけを除き、同点と順序を保つ。適用条件はパッチ参照。
3. [mmq](patches/mmq.patch) は検証時の Q4_K 行列積で各 GPU レーンが使う部分だけを展開。32 B分から16 B分に絞り、Kを特殊化。実メモリ通信の半減を意味しない。対象は8列または16列の連続配置、単一チャネル・サンプル、K→M が 6656→19968、19968→6656、6656→4096。語彙出力層は元のまま。

## 実測

Linux、ROCm 7.2.4、R9700 32 GB（270 W）、Xeon Platinum 8269CY ×2、DDR4 512 GB。256 Kiトークン ×2レーン、ホストキャッシュ64 GiB、テキストのみ、単一リクエスト。単位は生成 tok/s。

|課題|幅7・変更前の別試行|可変幅＋CPU改善 A|A＋WMMA改善 B|
|---|---:|---:|---:|
|コード|88.33|100.57|106.40|
|日本語メール|52.17|54.84|58.08|
|約66K後のコード|73.93|76.13|80.38|
|約66K後の台帳検索|75.11|77.63|82.24|
|短答12問|106.39|133.98|141.85|
|散文|38.02|38.34|40.98|

A/B は同一条件で最後のパッチだけを比較。集計は各群の生成数合計÷サーバー生成時間合計。24件の入力・回答・推論文・終了理由のハッシュが一致。短答12件と台帳3件は全問正答。コードは長さ上限あり、実行採点なし。約66Kは合成台帳66,683トークンの状態を復元して測定。初回入力処理や並列時の速度は含まない。単一環境での観測値。

実測サーバーには共通指示の先読みとプリフィル制御のローカル変更も両側にある。この配布物は生成部分の3ファイルに限定。固定版への適用後に実測ソースの当該3ファイルとバイト一致を確認。公開用構成全体での再ビルド・実機追試は未実施。

同梱の集計データだけで A/B を確認できる。Python 3.10以上、標準ライブラリのみ。

```sh
python3 bench.py compare results/before.json results/after.json
```

## 再現手順

[llama.cpp 8142a9c7](https://github.com/ggml-org/llama.cpp/tree/8142a9c76663bf117b3583eea5c25f170f9e47f6) の common/sampling.cpp、common/speculative.cpp、ggml/src/ggml-cuda/mmq-few.cu を改変。[上流 MIT ライセンス](LICENSE.llama.cpp)。[モデルとドラフト](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF/tree/916bf4e6737f6e99751310a7d4c569f21da516aa) は各利用条件に従い別途用意。

このディレクトリから Bash で実行。Linux、ROCm、CMake、Ninja、Git、GNU patch が必要。

```bash
set -euo pipefail
export PATH=/opt/rocm/bin:$PATH
work=$(mktemp -d)
slots="$work/slots"
mkdir -m 700 "$slots"
rev=8142a9c76663bf117b3583eea5c25f170f9e47f6
for arm in A B; do
    src="$work/$arm"
    git init -q "$src"
    git -C "$src" fetch --depth=1 https://github.com/ggml-org/llama.cpp.git "$rev"
    git -C "$src" checkout --detach FETCH_HEAD
    for p in sampler width mmq; do
        if [[ $arm == A && $p == mmq ]]; then continue; fi
        patch -d "$src" -p1 -F0 < "patches/$p.patch"
    done
    cmake -S "$src" -B "$src/build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
      -DGGML_HIP=ON -DGGML_HIP_GRAPHS=ON -DGGML_HIP_NO_VMM=ON -DGGML_HIP_RCCL=OFF \
      -DCMAKE_HIP_ARCHITECTURES=gfx1201 -DCMAKE_PREFIX_PATH=/opt/rocm -DGGML_NATIVE=ON \
      -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_UI=OFF -DLLAMA_CURL=OFF
    cmake --build "$src/build" --target llama-server -j 8
done
echo "$work"
```

同じシェルで DIR を GGUF のあるディレクトリに設定。専用の空きポートで起動する。測定機では CPU 0–11 に固定。環境に合わせて調整する。

```bash
serve() {
  taskset -c 0-11 "$work/$1/build/bin/llama-server" \
    -m "$DIR/Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf" \
    -md "$DIR/dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf" \
    -ngl 99 --fit off -lm none -t 12 -tb 12 -fa on -b 512 -ub 256 \
    -c 524288 -np 2 --cache-ram 65536 --jinja --no-webui --alias glimmer-1.5-30b \
    --host 127.0.0.1 --port 18119 --spec-type draft-dflash2 --spec-draft-n-max 15 \
    -ngld 99 --slot-save-path "$slots/"
}
serve A
```

別端末でこのディレクトリから順に実行。seed はスロット1の ledger.bin を書くため、実利用サーバーと共用しない。保存先に約1.3 GB必要。

```bash
python3 bench.py seed
# サーバー側で A を停止して serve A で再起動し、初期状態を揃える。
python3 bench.py run a.json
# サーバー側で A を停止し、同じ work と slots を使って serve B を起動。seed は繰り返さない。
python3 bench.py run b.json
python3 bench.py compare a.json b.json
```

changed は一致しなかったケース、misses は正解付きケースでの各側の誤答。復元失敗や計数不一致では停止する。別の環境やサンプリング条件では出力が変わり得る。完了後はサーバーを停止し、一時ディレクトリの管理は手元で行う。

## 参考にしたプロジェクト

- [Citri の RX 7900 XTX ベンチマーク](https://github.com/kazuho/citri-museglimmer15-rx7900xtx/blob/ac5aaf9aaeeeb864cbed008a10cb0c4a49a18d91/benchmark-muse-glimmer.md) は実装後に参照。投機検証1回の所要時間と、その回に採用されたトークン数を分けて見る際に参考にした。
- [glimmer-turbo](https://github.com/NevermindNilas/glimmer-turbo/tree/ae78e6a8d62210a5c3fa80c8fb906c81b1fa807c) の RTX 3090 向け最適化は、INT4 の格納方法と長文時の Attention の処理分担を調査するきっかけになった。

両プロジェクトからのコード移植はない。GPU・実装・入力条件が異なるため、上表には同一の R9700 で測った値だけを掲載した。

## パッチ適用の確認範囲

2026-12-21 に [v1.2.0](https://github.com/ggml-org/llama.cpp/releases/tag/v1.2.0) と [開発版 6a72ead8](https://github.com/ggml-org/llama.cpp/commit/6a72ead8115d17ffe8d37bd32d49cd1135548f96) の対象3ファイルで `git apply --check` が成功。両版のビルドと実機性能は未確認。実測の再現には上記の固定版を使用。
