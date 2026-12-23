# Strata larger-model benchmark report

**Status:** Queue ended. See individual outcomes; the end of the queue does not imply a passing benchmark.

Brain: RTX 5090 (32 GiB), Ryzen 9 9950X, 62 GiB usable RAM. Each larger model
was scheduled in isolation in the pinned Strata 0.2.38 CUDA image, at one
32K text slot with learned drafting off. Native suffix lookup may still
be active. The OpenCode test is one real bug fix with seven acceptance cases;
document replay is three factual lookups plus an exact-title side request.

| Configuration | Queue outcome | API smoke | Patch checks | Patch time | Docs | Visible TTFT cold | Warm | After title | Cached tokens after title | Ready VRAM | Ornith recovery |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| NemoChonk Nano 95B Ultra | finished code 0 | Pass | 7/7 | 13.48 s | 4/4 | 4.21 s | 0.26 s | 3.63 s | 0 | 31,863 MiB | Verified |
| Qwen3.8 Flash-Next 125B IQ2_XS | finished code 0 | Pass | 7/7 | 10.18 s | 4/4 | 5.12 s | 0.34 s | 0.33 s | 29571 | 31,447 MiB | Verified |
| Ling 3.2 Air SQ-96 | finished code 0 | Pass | 7/7 | 23.76 s | 3/4 | 22.75 s | 0.86 s | 23.26 s | 0 | 31,835 MiB | Verified |
| Hy4-Flash SQ-64 | finished code 1 | Fail | 7/7 | 44.58 s | 4/4 | 22.65 s | 21.39 s | 22.27 s | 0 | 29,799 MiB | Verified |

## Reference runs (different serving settings)

- **Ornith Q5 / llama.cpp, 2×256K:** 7/7 checks in 12.97, 15.22 and 19.42 s on successful attempts; one earlier upstream timeout. Document replay: 4.37 s cold, 0.58 s warm, 0.65 s after the title; 3/4 exact.
- **Qwen4 Balanced v3 / Strata, 1×128K, MTP depth 3:** 7/7 checks in 10.13 s; 2.44 s cold, 0.13 s warm, 0.18 s after the title; 3/4 exact. In a separate two-slot run with learned drafting off, Qwen4 handled two near-251K requests.

## Interpretation

Use a large model as an interactive replacement only if it improves held-out
task success or time to a passing result and meets client capability requirements.
This pilot screens compatibility, exactness and cache behavior. A single patch and
one replay do not establish quality superiority or percentile latency.
Tokenizers, model templates, profile capacity and gateway paths differ.
Ready VRAM is whole-card usage at startup, not peak memory or host RAM.


Raw artifacts: `./` (copied into this repository).
