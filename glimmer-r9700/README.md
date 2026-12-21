# Muse Glimmer 1.5 30B + DFlash-2 on Radeon AI PRO R9700 · llama.cpp / Linux / ROCm

日本語 | [English](README.en.md)

**対象は Linux＋AMD ROCm 版の llama.cpp です。** パッチの適用先は llama.cpp のソースコードです。macOS の etGPU アプリには適用できません。以下は Linux での実測値です。

**gfx1201 専用。** この WMMA パッチは RDNA4 のデータ配置を前提とする。複数アーキテクチャ向けの一括ビルド、RDNA3、CUDA には適用しない。

## 推奨版 F · 長文での投機幅制御（2026-12-21）

B（i24）に [long-adaptive](patches/long-adaptive.patch) を追加する。両版とも本体とドラフトに同じ Q4_K を使い、270 W、262,144トークン×2レーン、RAMキャッシュ64 GiB。llama.cpp の投機制御だけを変更した。Shelf は設計の参考にしており、実行時のインストールは不要。

| 約66Kの台帳を復元後 | B | F |
|---|---:|---:|
| Python 5件の完答速度（tok/s） | 103.98 | **115.89** |
| 合計完了時間（秒） | 31.776 | **28.935** |
| 出力トークン数 | 2,911 | 2,909 |
| 採用数 / 提案数 | 2,334 / 4,004 | 2,429 / 5,020 |
| 日本語説明文（tok/s） | 37.15 | 38.21 |
| 日本語説明文（秒） | 20.27 | 16.47 |

B→Fの順に各1回、温度0、上限1,536トークン。集計の類題3件、区間統合、重複除去の全件で生成速度が向上。完了時間は4件短縮し、1件は0.10秒延びた。コード本文の完全一致は1/5。実行前に内容を確認し、両版とも各問で生成したassert 6件とランダム入力100件に合格した。集計のテストでは同一時刻の競合は扱っていない。日本語は729→605トークンに短くなった影響も大きい。

速度はAPIの生成数から各回答の先頭1トークンを引いた合計を、最初の推論または本文の受信後にかかった合計秒数で割った。完了時間には最初の待ちも含む。別枠で集計3件を256トークンに制限すると73.50→78.26 tok/s。24件のうち厳密採点した17件は両版とも全問正解。以下の以前の比較とは計時方法や出力上限が異なる。

### Fの幅の決め方

位置8,192以降、単独の温度0で候補15個分の余裕がある場合に、起点を含む8行から開始。毎回、分子と分母を0.85倍し、分子に採用数、分母に採用数と最初の棄却があればその1件を加える。比を継続確率 p とし、4回観測後に期待進捗比 1 + p⁸ が1.16を超えると16行、1.11以下で8行に戻す。16行のときも従来の信頼度判定で8行に絞れる。履歴はリクエストごとに初期化。短文・サンプリング・同時ドラフトの制御は従来どおり。閾値は実機の検証時間に合わせて調整する。

## 以前のi24比較・24件（2026-12-21）

**この比較では B を採用した。** 符号付き整数乗算への変更で総合の生成速度が 0.55% 上がり、出力ハッシュは全件一致した。A は3回、B は2回の測定で差は小さい。4行検証を加えると投機採用率は上がったが、日本語メールが遅くなった。

| 版 | 回数 | 総合 | コード | 日本語メール | 約66K復元後のコード | 採用率 | 各回のA0との出力一致 |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 3 | 76.587 | 108.136 | 60.426 | 80.615 | 31.66% | 24/24 |
| B | 2 | 77.006 | 108.468 | 60.595 | 81.235 | 31.66% | 24/24 |
| C | 1 | 76.020 | 106.870 | 52.417 | 81.241 | 33.42% | 22/24 |
| D | 1 | 75.367 | 106.061 | 51.743 | 80.425 | 33.42% | 22/24 |
| E | 1 | 76.864 | 109.502 | 54.717 | 81.468 | 33.42% | 22/24 |

- A は `sampler`、`width`、`mmq`、`adaptive-ffn` を適用。短い入力では起点を含めて8行か16行を検証し、条件を満たすFFNのgate/upで入力量子化を共有する。
- B は A に `i24` を追加。gfx1201 の Q4_K WMMA では32項の内積の絶対値が最大 32 × 15 × 128、スケールは最大63。符号付き `__mul24` で計算した積はFP32でも正確に表せる。
- C は B に `four-row` を追加。従来8行を選ぶ場面で予測進捗が4未満なら、候補3個と起点の4行に短縮できる。D は A に同じ変更を適用。E は C の4行経路に重み読み出しの最適化とFFN入力共有を追加した。E でも初回応答を含むメールの平均完了時間は A の5.755秒から6.517秒に延びた。

各回24件を1件ずつ実行。速度は各区分の総生成数をサーバー側の総生成秒数で割った値（tok/s）で、入力処理を除く。順序は A0、B0、C0、D0、A1、続いて E0、B3、A3。台帳検索3問を含む正解付き17問は毎回全問正解。C〜E は `j5` と `jp` の出力が変わったが、`j5` の最終回答は正解。生成コードは実行していない。[保存した測定結果](results/i24/)は `python3 summarize.py` で再集計できる。

全条件で同じ起動時キャッシュと2レーン制御を使用。公開パッチは生成部分のみ。A・B・C・E で適用後の4ファイルが測定版のソースと一致することを確認した。公開構成単独での再計測は未実施。以下の旧比較は短文中心でクライアント側の計時方法も異なる。

## 旧3パッチ版と公式 muse-inference との比較（2026-12-21）

同じ R9700（270 W）で、短い入力を1件ずつ処理した。公式版で速かった幅15と比べ、このレシピはコード生成で **22%**、日本語メールで **38%** 速かった。

|構成|コード tok/s|日本語メール tok/s|日本語短答 tok/s|全体 tok/s|平均初回応答|短答正解|
|---|---:|---:|---:|---:|---:|---:|
|llama.cpp 6a72ead8 ＋ 3パッチ、可変幅7/15|107.61|58.53|151.43|100.64|330 ms|12/12|
|muse-inference 0.1.0rc7、幅7|44.56|26.38|60.27|42.16|343 ms|12/12|
|muse-inference 0.1.0rc7、幅15|87.89|42.38|108.53|74.61|313 ms|12/12|

llama.cpp は GGUF Q4_K・ROCm 7.2.4・262,144 × 2レーン、公式版は PTN INT4・ROCm 10.0・8,192 × 1レーン。量子化、ランタイム、確保した文脈長が異なるので、差をエンジン単体の効果とは切り分けられない。長文・同時実行・画像はこの比較の対象外。

- [問題集](cases.json)の `warm` を除き、`code`、`jp`、`j0`〜`j11`、`code`、`jp` の順に16件。短答だけを完全一致で採点した。コードは全構成で毎回384トークンの上限に達し、動作は未評価。
- この表はクライアント側で計測。初回応答は送信から思考または本文の最初の非空データまで。生成速度は `Σ(usage.completion_tokens − 1) / Σ(初回応答から SSE [DONE] までの秒数)`。後述のカーネル比較とは集計条件が異なる。

### 約66Kの文脈を復元した場合

別の試験で、同じ llama.cpp 版の復元後のコード生成は **80.20 tok/s**（6件、計1,536トークン）。サーバーの生成時間で計算し、復元時間を除いた。公式版はこの長さで測定していない。WMMA の入力共有と合流並列化を追加した試作版は、長文を含む48件全体で 76.095 → 76.257 tok/s（+0.21%）。出力のハッシュは48件とも一致したが、差が小さいため公開パッチには含めていない。

## 基本の3パッチ（Fでは長文の幅制御を上書き）

1. [width](patches/width.patch) は DFlash-2 のブロック長16、最大幅15、確率的検証オフで動作。投機中の系列が1本、温度0、開始位置8,192未満なら幅15、それ以外は7。境界は経験値。2レーン構成でも単独利用時に広げられる。
2. [sampler](patches/sampler.patch) は AVX2 と libstdc++ の対象経路で、top-k が64以下なら先頭8,192候補を64群に分ける。各群最大値の最小を下限にすれば、少なくとも64候補が下限以上。後続の下限未満だけを除き、同点と順序を保つ。適用条件はパッチ参照。

### Q4_K 量子化行列積の高速化

3つ目の [mmq.patch](patches/mmq.patch) は DFlash-2 が出した候補を本体がまとめて検証するときに効く。投機幅7と15では、本体の入力を含めてそれぞれ8列と16列を処理する。この2通りに合わせて、Q4_K の重みから各 GPU レーンが使う部分だけを展開。各レーンで展開する重みを32 B分から16 B分に絞る。内積次元 K は実行時に判定する。実メモリ通信の半減を意味しない。対象は8列または16列の連続配置、単一チャネル・サンプル、K→M が 6656→19968、19968→6656、6656→4096。語彙出力層は元のまま。

初回の 8142a9c7 では、この変更だけでコード生成は **100.57 → 106.40 tok/s（+5.8%）**、約66Kの文脈を復元した後のコード生成は **76.13 → 80.38 tok/s（+5.6%）**。下表の A と B が対応する。

旧固定版で測ったカーネル単体の時間（各条件36回の中央値）。同じGPU入力で6形状・計11,760件の出力がビット単位で一致。語彙出力層の202,048行は別測定で遅くなったため（8列で1,279.40 → 1,293.86 µs）、対象から外した。

|Columns / 列数|Output rows / 出力行数|Original (µs)|Narrow loads (µs)|
|---:|---:|---:|---:|
|8|4,096|35.26|30.04|
|8|6,656|142.88|111.26|
|8|19,968|131.52|110.04|
|16|4,096|38.72|32.80|
|16|6,656|152.70|113.16|
|16|19,968|137.46|113.46|

## 初回のカーネル比較（8142a9c7）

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

実測サーバーには共通指示の先読みとプリフィル制御のローカル変更も両側にある。初回比較では生成部分の3ファイルに限定。固定版への適用後に実測ソースの当該3ファイルとバイト一致を確認。公開用構成全体での再ビルド・実機追試は未実施。

同梱の集計データだけで A/B を確認できる。Python 3.10以上、標準ライブラリのみ。

```sh
python3 bench.py compare results/before.json results/after.json
```

## 上流バージョンの比較（2026-12-21）

[8142a9c7](https://github.com/ggml-org/llama.cpp/commit/8142a9c76663bf117b3583eea5c25f170f9e47f6) → [6a72ead8](https://github.com/ggml-org/llama.cpp/commit/6a72ead8115d17ffe8d37bd32d49cd1135548f96)

ここからは A が従来版、B が新版。両方に3パッチを適用した。新版は公開パッチだけでビルド後、従来版と同じ起動時RAM復元と2レーン制御を追加して実測した。追加前後で HIP と llama-common のライブラリはハッシュ一致。この比較では両版とも sampler、width、mmq のみを適用した。

|項目|従来版|新版|
|---|---:|---:|
|初回応答の平均（24件×2回）|464.65 ms|417.57 ms|
|約66K後のコードの初回応答|541.76 ms|446.03 ms|
|約66K後の台帳検索の初回応答|751.88 ms|662.64 ms|
|全体の生成速度|76.15 tok/s|75.92 tok/s|
|コードの生成速度|106.40 tok/s|106.16 tok/s|
|約66K後のコードの生成速度|80.35 tok/s|80.27 tok/s|
|投機採用率|27.14%|27.14%|
|台帳66,588トークンを再利用なしで入力した初回応答（各1回）|66.47秒|67.34秒|

初回応答は起動済みのローカルサーバーに送信する直前から、推論文か回答本文の最初の空でない断片を受信するまで。従来版が保存した状態で A0 → B0、新版が保存した状態で B1 → A1 の順に測定。全48比較で出力ハッシュが一致し、正解を設定した17問（サンプリングあり2問を含む）は毎回全問正答。再利用なしの台帳検索でも両版とも5件すべて正答。全48比較で初動は速くなったが、初回の長文処理と生成速度には改善が見られなかった。

```sh
python3 bench.py compare results/upstream/A0.json results/upstream/B0.json
python3 bench.py compare results/upstream/A1.json results/upstream/B1.json
```

## 再現手順

[llama.cpp 6a72ead8](https://github.com/ggml-org/llama.cpp/tree/6a72ead8115d17ffe8d37bd32d49cd1135548f96) の common/sampling.cpp、common/speculative.cpp、ggml/src/ggml-cuda/ggml-cuda.cu、ggml/src/ggml-cuda/mmq-few.cu を改変。[上流 MIT ライセンス](LICENSE.llama.cpp)。[モデルとドラフト](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF/tree/916bf4e6737f6e99751310a7d4c569f21da516aa) は各利用条件に従い別途用意。

このディレクトリから Bash で実行。Linux、ROCm、CMake、Ninja、Git、GNU patch が必要。

下のループは B と F をビルドする。以前のi24比較には A と B を使う。試験版も必要なら arm の一覧に C D E を追加する。初回の 8142a9c7 比較は A が sampler と width、B はそこに mmq のみを追加。

```bash
set -euo pipefail
export PATH=/opt/rocm/bin:$PATH
work=$(mktemp -d)
slots="$work/slots"
mkdir -m 700 "$slots"
rev=6a72ead8115d17ffe8d37bd32d49cd1135548f96
for arm in B F; do
    src="$work/$arm"
    git init -q "$src"
    git -C "$src" fetch --depth=1 https://github.com/ggml-org/llama.cpp.git "$rev"
    git -C "$src" checkout --detach FETCH_HEAD
    series=(sampler width mmq adaptive-ffn)
    case "$arm" in
        A) ;;
        B) series+=(i24) ;;
        F) series+=(i24 long-adaptive) ;;
        C) series+=(i24 four-row) ;;
        D) series+=(four-row) ;;
        E) series+=(i24 four-row four-row-ffn) ;;
        *) exit 1 ;;
    esac
    for p in "${series[@]}"; do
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
serve B
```

別端末でこのディレクトリから順に実行。seed はスロット1の ledger.bin を書くため、実利用サーバーと共用しない。保存先に約1.3 GB必要。

```bash
python3 bench.py seed
# Restart B / B を再起動
python3 bench.py full b.json
# Stop B and run serve F with the same slots / B を止めて同じ slots で serve F を実行
python3 bench.py full f.json
python3 bench.py summary results/long-adaptive/B.json
python3 bench.py summary results/long-adaptive/F.json
```

full は計時・件数・回答ハッシュのみ保存し、生成コードの実行や採点は行わない。従来の短い出力の試験は各版の再起動後に `python3 bench.py run FILE`、最後に `python3 bench.py compare FILE1 FILE2` を使う。6パッチ適用後の4ファイルは実測ソースとバイト一致。実測した両版には起動時の先読みとスケジューリングのローカル変更もある。公開構成単独での再計測は未実施。

## 公式版を R9700 で起動する

[公式の手順](https://github.com/meta-models/muse-inference/blob/v0.1.0rc7/docs/rocm.md)をもとに、Linux x86-64 の R9700（gfx1201）で確認した。GPU ドライバーとデバイスへのアクセス権、Bash、uv、curl、hf CLI が必要。空の作業ディレクトリで実行する。ROCm 10 のライブラリは仮想環境に入る。専用の [native-int4](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-ExecuTorch/tree/e290bb1556dce9ffc4d90b19ee819ea3b5ad89f9/native-int4) 3ファイルは計約19.8 GB。今回 Vision は使用していない。

```bash
set -euo pipefail
uv venv --python 3.12 .venv
wheel=muse_inference-0.1.0rc7+rocm10.0-py3-none-manylinux_2_34_x86_64.whl
curl -fLsS --retry 3 -o "$wheel" \
  "https://github.com/meta-models/muse-inference/releases/download/v0.1.0rc7/${wheel/+/%2B}"
echo "7f360e28d7d145bf1393e78abe6f02a0098b5ac18a89dbc31d3503cae2e6384b  $wheel" | sha256sum -c -
uv pip install --python .venv/bin/python "./$wheel"
sdk=()
for part in core libraries device-gfx1201; do
  w="rocm_sdk_${part//-/_}-10.0.0-py3-none-linux_x86_64.whl"
  curl -fLsS --retry 3 -o "$w" "https://stable.repo.amd.com/rocm/whl-next/rocm-sdk-$part/$w"
  sdk+=("./$w")
done
uv pip install --python .venv/bin/python --no-index --no-deps "${sdk[@]}"

hf download meta-models/Muse-Glimmer-1.5-30B-ExecuTorch \
  native-int4/model.ptn native-int4/dflash2.ptn native-int4/vision/vision.ptn \
  --revision e290bb1556dce9ffc4d90b19ee819ea3b5ad89f9 --local-dir ./weights
```

GPU とポート18119を空けてから起動する。幅7を試すときは Ctrl+C で停止し、`--dflash-n-draft 15` を `--dflash-n-draft 7` に変更して再起動する。

```bash
.venv/bin/muse-inference serve --native-device gpu \
  --model ./weights/native-int4/model.ptn --native-kv-storage q4_1 \
  --context 8192 --concurrency 1 --prefix-cache-entries 0 \
  --dflash --dflash-draft ./weights/native-int4/dflash2.ptn \
  --dflash-n-draft 15 --native-dflash-stats --host 127.0.0.1 --port 18119
```

別の端末で `curl -fsS http://127.0.0.1:18119/v1/models` を実行し、返されたモデル ID を `/v1/chat/completions` に指定する。サーバーログで GPU 名と `speculative stats` を確認する。

## 参考にしたプロジェクト

- [kusuriya-labs/Shelf](https://github.com/kusuriya-labs/shelf) · [dflash2_adaptive_state.h @ 3b37e8f1](https://github.com/kusuriya-labs/shelf/blob/3b37e8f19dc0632fdebd066cc4031d97343c8730/include/shelf/runtime/dflash2/dflash2_adaptive_state.h)（MIT）の採用率推定と期待進捗の考え方を参考にした。閾値と信頼度判定はこのレシピ用。
- [Citri の RX 7900 XTX ベンチマーク](https://github.com/kazuho/citri-museglimmer15-rx7900xtx/blob/ac5aaf9aaeeeb864cbed008a10cb0c4a49a18d91/benchmark-muse-glimmer.md) は実装後に参照。投機検証1回の所要時間と、その回に採用されたトークン数を分けて見る際に参考にした。
- [glimmer-turbo](https://github.com/NevermindNilas/glimmer-turbo/tree/ae78e6a8d62210a5c3fa80c8fb906c81b1fa807c) の RTX 3090 向け最適化は、INT4 の格納方法と長文時の Attention の処理分担を調査するきっかけになった。

いずれも設計の参考とし、コードの移植はない。GPU・実装・入力条件が異なるため、上表には同一の R9700 で測った値だけを掲載した。
