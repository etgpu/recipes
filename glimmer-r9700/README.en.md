# Muse Glimmer 1.5 30B + DFlash-2 on Radeon AI PRO R9700 · llama.cpp / Linux / ROCm

[日本語](README.md) | English

**This recipe targets standalone llama.cpp on Linux with AMD ROCm.** Apply the patches to the llama.cpp source tree. They do not apply to the etGPU app on macOS. All measurements below are from Linux.

**Build for gfx1201 only.** The WMMA patch assumes the RDNA4 fragment layout. Do not use it for multi-target binaries, RDNA3 or CUDA.

## Recommended build F · long-context DFlash-2 · 2026-12-21

Apply [long-adaptive](patches/long-adaptive.patch) after build B (i24). Both use the same Q4_K target and draft weights, 270 W, two 262,144-token slots and 64 GiB of host prompt cache. Only the llama.cpp draft controller changed. Shelf is a design reference and is not required at runtime.

| After restoring ~66K tokens | B | F |
|---|---:|---:|
| Five Python completions (tok/s) | 103.98 | **115.89** |
| Total wall time (s) | 31.776 | **28.935** |
| Output tokens | 2,911 | 2,909 |
| Drafts accepted / proposed | 2,334 / 4,004 | 2,429 / 5,020 |
| Japanese prose (tok/s) | 37.15 | 38.21 |
| Japanese prose (s) | 20.27 | 16.47 |

One paired run, B then F, temperature 0, up to 1,536 tokens per response. Three variants of a grouping task, interval merging and deduplication all decoded faster. Four finished sooner and one took 0.10 s longer. Only one code answer matched verbatim. Both builds passed six generated assertions per task and 100 randomized checks per task with manual review before execution. The grouping tests used distinct timestamps. The Japanese answer shortened from 729 to 605 tokens, explaining much of the time gain.

Decode rate is the sum of API completion tokens minus one per request divided by total time after the first reasoning or content delta. Wall time includes that initial wait. In a separate 256-token test on the three grouping prompts, the pooled rate went from 73.50 to 78.26 tok/s. Both builds passed 17/17 exact checks in the 24-case suite. The older tables below use different timing or output limits.

### How F chooses a width

From position 8,192, a single greedy drafting sequence with room for 15 proposals starts with 8 rows including the anchor. Decay both counts by 0.85 each round, then add accepted drafts to the numerator and accepted drafts plus the first rejection, if any, to the denominator. Their ratio p estimates continuation probability. After four observations, widen when the estimated progress ratio 1 + p⁸ exceeds 1.16 and narrow at 1.11 or below. The existing confidence check can still trim 16 rows to 8. State resets per request. Short prompts, sampling and concurrent drafting retain their prior rules. Tune thresholds against local round costs.

## Earlier i24 comparison · 24 cases · 2026-12-21

**B won this earlier comparison.** The signed integer multiply improved pooled decode by 0.55% with matching output digests. The gain was small across two B runs and three A runs. Adding four-row verification raised draft acceptance but slowed Japanese email.

| Build | Runs | Overall | Code | Japanese email | Code after 66K restore | Accepted | Digests matching A0 per run |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 3 | 76.587 | 108.136 | 60.426 | 80.615 | 31.66% | 24/24 |
| B | 2 | 77.006 | 108.468 | 60.595 | 81.235 | 31.66% | 24/24 |
| C | 1 | 76.020 | 106.870 | 52.417 | 81.241 | 33.42% | 22/24 |
| D | 1 | 75.367 | 106.061 | 51.743 | 80.425 | 33.42% | 22/24 |
| E | 1 | 76.864 | 109.502 | 54.717 | 81.468 | 33.42% | 22/24 |

- A applies `sampler`, `width`, `mmq` and `adaptive-ffn`. The short-input policy selects 8 or 16 verification rows including the anchor. The FFN gate and up projections share input quantization on eligible paths.
- B adds `i24`. In the gfx1201 Q4_K WMMA path the 32-term dot product has magnitude at most 32 × 15 × 128. Multiplying by a scale of at most 63 with signed `__mul24` remains exact in FP32.
- C adds `four-row` to B. When the policy would use 8 rows and predicts progress below 4, it can verify three proposals plus the anchor. D applies this change to A. E extends C with four-row weight reads and FFN input sharing. Even E took 6.517 s per email including first-token latency, versus 5.755 s for A.

Each run issued 24 requests serially. Rates are generated tokens divided by server decode seconds pooled within each group, excluding prefill. Run order was A0, B0, C0, D0, A1, then E0, B3, A3. All runs passed 17/17 exact checks including three ledger lookups. C–E changed `j5` and `jp`, with the final answer to `j5` still correct. Code was not executed. Run `python3 summarize.py` to aggregate [the saved trials](results/i24/).

All arms used the same local startup cache and two-slot scheduling changes. The public patches cover decoding only. We verified the four patched source files against the measured A, B, C and E builds. We have not separately timed the standalone recipe. The earlier client-side comparison below used different prompts and timing.

## Earlier three-patch build vs. the official muse-inference runtime · 2026-12-21

On the same R9700 at 270 W, we sent one short prompt at a time. Compared with the faster official configuration (15 draft tokens), this recipe generated code **22% faster** and Japanese email **38% faster**.

|Configuration|Code tok/s|Japanese email tok/s|Japanese short answers tok/s|Overall tok/s|Mean TTFT|Short answers correct|
|---|---:|---:|---:|---:|---:|---:|
|llama.cpp 6a72ead8 + 3 patches, adaptive 7/15|107.61|58.53|151.43|100.64|330 ms|12/12|
|muse-inference 0.1.0rc7, 7 drafts|44.56|26.38|60.27|42.16|343 ms|12/12|
|muse-inference 0.1.0rc7, 15 drafts|87.89|42.38|108.53|74.61|313 ms|12/12|

llama.cpp used GGUF Q4_K, ROCm 7.2.4 and two 262,144-token slots. The official runtime used PTN INT4, ROCm 10.0 and one 8,192-token slot. Quantization, runtime and allocated context differed, so the results cannot isolate the engine's contribution. This comparison excludes long prompts, concurrent requests and vision.

- From [cases.json](cases.json), exclude `warm` and measure 16 requests in order, `code`, `jp`, `j0` through `j11`, `code`, `jp`. Only short answers were graded by exact match. Every code response hit the 384-token cap. We did not test code correctness.
- This table uses client timings. TTFT runs from request submission to the first nonempty reasoning or content delta. Pooled decode rate is `Σ(usage.completion_tokens − 1) / Σ(seconds from first delta to SSE [DONE])`. The kernel comparison below uses a different measurement method.

### Code after restoring a 66K context

In a separate test, the same llama.cpp build generated code at **80.20 tok/s** across six requests (1,536 tokens), using server decode time and excluding restoration. We did not test the official runtime at this length. An experimental variant with shared WMMA inputs and parallel reduction increased throughput across all 48 requests including long prompts from 76.095 to 76.257 tok/s (+0.21%). All 48 output digests matched. We left this small gain out of the published patches.

## Base patches (F overrides the long-context width policy)

1. [Adaptive draft width](patches/width.patch). For DFlash-2 with a block size of 16, a maximum draft of 15 and probabilistic verification disabled, propose 15 tokens if one sequence is drafting at temperature zero below position 8,192. Otherwise propose seven. The threshold is a heuristic.
2. [CPU top-k filtering](patches/sampler.patch). On the eligible AVX2 and libstdc++ path with k ≤ 64, partition the first 8,192 candidates into 64 groups. The smallest group maximum is a lower bound on the 64th largest score. Discard later candidates strictly below that bound, preserving ties and order. See the patch for the exact guards.

### Faster Q4_K quantized matrix multiplication

The third patch, [mmq.patch](patches/mmq.patch), targets the matrix multiplications the main model runs to verify DFlash-2 proposals. Seven or fifteen proposed tokens plus one input token give eight or sixteen columns. Each GPU lane unpacks only the 16 bytes it needs from a 32-byte chunk. The dispatcher checks the inner dimension K at runtime. Physical memory traffic can change by a different amount.

The fast path requires contiguous rows and output, one channel and sample, 8 or 16 columns, and a K→M shape of 6656→19968, 19968→6656 or 6656→4096. The vocabulary projection keeps its original kernel.

On 8142a9c7, with the first two patches held fixed, this change increased code generation from **100.57 to 106.40 tok/s (+5.8%)** and code generation after restoring a 66K context from **76.13 to 80.38 tok/s (+5.6%)**.

Median GPU kernel time for each shape on the original pinned build, 36 samples per variant. The six shapes produced 11,760 bitwise matches on identical GPU inputs. The 202,048-row vocabulary projection slowed down in a separate probe (8 columns, 1,279.40 → 1,293.86 µs), so it retains the original implementation.

|Columns / 列数|Output rows / 出力行数|Original (µs)|Narrow loads (µs)|
|---:|---:|---:|---:|
|8|4,096|35.26|30.04|
|8|6,656|142.88|111.26|
|8|19,968|131.52|110.04|
|16|4,096|38.72|32.80|
|16|6,656|152.70|113.16|
|16|19,968|137.46|113.46|

## Original kernel comparison · 8142a9c7

Linux, ROCm 7.2.4, R9700 32 GB at 270 W, dual Xeon Platinum 8269CY, 512 GB DDR4, two 262,144-token slots, 64 GiB host prompt cache. One text request at a time. Rates are generated tokens per second.

|Workload|Earlier fixed-width 7 run|A · adaptive + CPU|B · A plus WMMA|
|---|---:|---:|---:|
|Code|88.33|100.57|106.40|
|Japanese email|52.17|54.84|58.08|
|Code after 66K|73.93|76.13|80.38|
|Ledger lookup after 66K|75.11|77.63|82.24|
|12 short answers|106.39|133.98|141.85|
|Prose|38.02|38.34|40.98|

Only the WMMA patch changed between A and B. Each rate divides total generated tokens by total server decode time in that group. The request, response, reasoning and finish reason digests matched across all 24 cases. Both runs passed all 12 short questions and three ledger lookups. Code generation was capped and the code was not executed. Long cases restored a synthetic 66,683-token snapshot. These figures exclude cold prefill and concurrent requests.

The original measurements used local server startup and prefill scheduling changes on both sides. The original comparison used only the first three decode patches. The patched files match the three corresponding files in the original measured build. The standalone build at the original revision has not been independently benchmarked.

Compare the bundled results with Python 3.10 or newer, standard library only.

```sh
python3 bench.py compare results/before.json results/after.json
```

## Upstream revision comparison · 2026-12-21

[8142a9c7](https://github.com/ggml-org/llama.cpp/commit/8142a9c76663bf117b3583eea5c25f170f9e47f6) → [6a72ead8](https://github.com/ggml-org/llama.cpp/commit/6a72ead8115d17ffe8d37bd32d49cd1135548f96)

Both builds include all three patches. Here A means the previous build and B means the newer one. We built the newer revision with the published patches, then added the same local startup restore and two-slot scheduling changes used by A. The HIP and llama-common libraries had identical hashes before and after those server changes. For that comparison, use only sampler, width and mmq on each revision.

|Metric|Previous|Newer|
|---|---:|---:|
|Mean time to first streamed token, 24 cases × 2|464.65 ms|417.57 ms|
|Code after 66K, first token|541.76 ms|446.03 ms|
|Ledger lookup after 66K, first token|751.88 ms|662.64 ms|
|Combined decode speed|76.15 tok/s|75.92 tok/s|
|Code decode speed|106.40 tok/s|106.16 tok/s|
|Code decode speed after 66K|80.35 tok/s|80.27 tok/s|
|Draft acceptance|27.14%|27.14%|
|Cold 66,588-token ledger, first token (one run each)|66.47 s|67.34 s|

Time to first token starts before the local HTTP request and ends at the first nonempty reasoning or content delta. The server was already running. We ran A0 then B0 using A's snapshot, then B1 and A1 using B's snapshot. The 48 paired comparisons had identical output digests. Each run passed all 17 checks with known answers, including two sampled controls. Both cold ledger runs returned all five identifiers correctly. The newer build responded sooner in all 48 paired cases. Cold prefill and sustained generation showed no speedup.

```sh
python3 bench.py compare results/upstream/A0.json results/upstream/B0.json
python3 bench.py compare results/upstream/A1.json results/upstream/B1.json
```

## Reproduce the kernel comparison

The patches modify common/sampling.cpp, common/speculative.cpp, ggml/src/ggml-cuda/ggml-cuda.cu and ggml/src/ggml-cuda/mmq-few.cu from [llama.cpp 6a72ead8](https://github.com/ggml-org/llama.cpp/tree/6a72ead8115d17ffe8d37bd32d49cd1135548f96) under the [upstream MIT license](LICENSE.llama.cpp). Obtain the [model and drafter](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF/tree/916bf4e6737f6e99751310a7d4c569f21da516aa) separately under their applicable terms.

Run from this directory in Bash with Linux, ROCm, CMake, Ninja, Git and GNU patch.

Build B and F for the current comparison. Use A and B for the earlier i24 test. Append C D E to the arm list for the experimental variants. For the original 8142a9c7 comparison use sampler and width for A, adding only mmq for B.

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

In the same shell, set DIR to the directory containing both GGUF files. Use an isolated server on a free port. Adjust the CPU mask for your host. The test machine used logical CPUs 0–11.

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

From another terminal in this directory, run these steps in order. Reserve about 1.3 GB of snapshot storage. The seed step writes ledger.bin from slot 1. Use a dedicated instance and a fresh slot directory.

```bash
python3 bench.py seed
# Restart B / B を再起動
python3 bench.py full b.json
# Stop B and run serve F with the same slots / B を止めて同じ slots で serve F を実行
python3 bench.py full f.json
python3 bench.py summary results/long-adaptive/B.json
python3 bench.py summary results/long-adaptive/F.json
```

The full runner saves timings, counters and answer hashes only. It does not execute or grade generated code. For the older short-output suite use `python3 bench.py run FILE` on each restarted build, then `python3 bench.py compare FILE1 FILE2`. The six patches reproduced all four measured source files byte for byte. Both measured servers also used local startup and scheduling changes. The standalone recipe has not been benchmarked separately.

## Run the official runtime on an R9700

We tested this adaptation of the official [ROCm](https://github.com/meta-models/muse-inference/blob/v0.1.0rc7/docs/rocm.md) instructions on Linux x86-64 with an R9700 (gfx1201). Start in an empty directory with a working GPU driver, GPU access, Bash, uv, curl and the hf CLI. The ROCm 10 libraries stay in the virtual environment. The three [native-int4](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-ExecuTorch/tree/e290bb1556dce9ffc4d90b19ee819ea3b5ad89f9/native-int4) files total about 19.8 GB. Vision was unused.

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

Make sure the GPU and port 18119 are free. To test seven drafts, stop the server with Ctrl+C and restart with `--dflash-n-draft 7` in place of `--dflash-n-draft 15`.

```bash
.venv/bin/muse-inference serve --native-device gpu \
  --model ./weights/native-int4/model.ptn --native-kv-storage q4_1 \
  --context 8192 --concurrency 1 --prefix-cache-entries 0 \
  --dflash --dflash-draft ./weights/native-int4/dflash2.ptn \
  --dflash-n-draft 15 --native-dflash-stats --host 127.0.0.1 --port 18119
```

In another terminal, run `curl -fsS http://127.0.0.1:18119/v1/models` and use the returned model ID for `/v1/chat/completions`. Check the server log for the GPU name and `speculative stats`.

## Related work

- [kusuriya-labs/Shelf](https://github.com/kusuriya-labs/shelf) · [dflash2_adaptive_state.h @ 3b37e8f1](https://github.com/kusuriya-labs/shelf/blob/3b37e8f19dc0632fdebd066cc4031d97343c8730/include/shelf/runtime/dflash2/dflash2_adaptive_state.h) (MIT) informed the acceptance estimator and expected progress model. The thresholds and confidence check are specific to this recipe.
- [Citri on RX 7900 XTX](https://github.com/kazuho/citri-museglimmer15-rx7900xtx/blob/ac5aaf9aaeeeb864cbed008a10cb0c4a49a18d91/benchmark-muse-glimmer.md) helped us compare time per verification round with tokens accepted per round after implementation.
- [glimmer-turbo](https://github.com/NevermindNilas/glimmer-turbo/tree/ae78e6a8d62210a5c3fa80c8fb906c81b1fa807c) informed our investigation of INT4 storage and long-context attention scheduling.

We implemented the changes independently. All measurements here are from the R9700.
