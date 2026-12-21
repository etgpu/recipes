# Muse Glimmer 1.5 30B + DFlash-2 on Radeon AI PRO R9700 · llama.cpp / Linux / ROCm

[日本語](README.md) | English

**This recipe targets standalone llama.cpp on Linux with AMD ROCm.** Apply the patches to the llama.cpp source tree. They do not apply to the etGPU app on macOS. All measurements below are from Linux.

**Build for gfx1201 only.** The WMMA patch assumes the RDNA4 fragment layout. Do not use it for multi-target binaries, RDNA3 or CUDA.

Radeon AI PRO R9700 32 GB · 270 W · ROCm 7.2.4 · 256K × 2 · 64 GiB RAM cache · 2026-12-21

| Workload / 用途 | tok/s |
|---|---:|
| Code / コード生成 | 110.41 |
| Python after 66K restore / 約66K復元後のPython完答 | **115.89** |
| Japanese email / 日本語メール | 61.58 |
| Japanese short answers / 日本語短答 | 152.21 |

One text request at a time on dual Xeon Platinum 8269CY CPUs with 512 GB DDR4. Rates exclude the first streamed token and its latency.

Short code generation was capped at 384 tokens. After a 66K restore, five Python tasks finished in 28.94 seconds combined with a 1,536-token cap per answer. All 500 randomized checks passed. In a separate 24-case suite, all 17 graded answers passed, including ledger lookups.

The measured server also used local startup and scheduling changes. The six patches reproduce the four inference files. The standalone build has not been timed separately.

[Benchmark history, official runtime comparison and ROCm setup](benchmarks.en.md) · [Python measurements](results/long-adaptive/F.json)

## How it works

- DFlash-2 switches between 8 and 16 verification rows. From position 8,192, a Shelf-inspired controller uses recent acceptance to choose a width for a single greedy sequence.
- The CPU filters top-k candidates in groups. The GPU shares quantized inputs between eligible adjacent FFN gate and up projections.
- The RDNA4 WMMA kernel unpacks only the Q4_K weights each lane needs and uses signed 24-bit multiplication for scaling.

## Build and run

The patches modify common/sampling.cpp, common/speculative.cpp, ggml/src/ggml-cuda/ggml-cuda.cu and ggml/src/ggml-cuda/mmq-few.cu from [llama.cpp 6a72ead8](https://github.com/ggml-org/llama.cpp/tree/6a72ead8115d17ffe8d37bd32d49cd1135548f96) under the [upstream MIT license](LICENSE.llama.cpp). Obtain the [model and drafter](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF/tree/916bf4e6737f6e99751310a7d4c569f21da516aa) separately under their applicable terms.

Run from this directory in Bash with Linux, ROCm, CMake, Ninja, Git and GNU patch.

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

In the same shell, set DIR to the directory containing both GGUF files. Use an isolated server on a free port. Adjust the CPU mask for your host. The test machine used logical CPUs 0–11.

```bash
taskset -c 0-11 "$work/F/build/bin/llama-server" \
  -m "$DIR/Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf" \
  -md "$DIR/dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf" \
  -ngl 99 --fit off -lm none -t 12 -tb 12 -fa on -b 512 -ub 256 \
  -c 524288 -np 2 --cache-ram 65536 --jinja --no-webui --alias glimmer-1.5-30b \
  --host 127.0.0.1 --port 18119 --spec-type draft-dflash2 --spec-draft-n-max 15 \
  -ngld 99 --slot-save-path "$slots/"
```

## Related work

- [kusuriya-labs/Shelf](https://github.com/kusuriya-labs/shelf) · [dflash2_adaptive_state.h @ 3b37e8f1](https://github.com/kusuriya-labs/shelf/blob/3b37e8f19dc0632fdebd066cc4031d97343c8730/include/shelf/runtime/dflash2/dflash2_adaptive_state.h) (MIT) informed the acceptance estimator and expected progress model. The thresholds and confidence check are specific to this recipe.
- [Citri on RX 7900 XTX](https://github.com/kazuho/citri-museglimmer15-rx7900xtx/blob/ac5aaf9aaeeeb864cbed008a10cb0c4a49a18d91/benchmark-muse-glimmer.md) helped us compare time per verification round with tokens accepted per round after implementation.
- [glimmer-turbo](https://github.com/NevermindNilas/glimmer-turbo/tree/ae78e6a8d62210a5c3fa80c8fb906c81b1fa807c) informed our investigation of INT4 storage and long-context attention scheduling.

We implemented the changes independently. All measurements here are from the R9700.
