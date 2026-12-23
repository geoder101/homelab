# Strata OpenCode comparison and context limits

## Task set

These are requests against frozen copies of AI Station files. Both backends
get a fresh OpenCode session and initial files on every attempt. The scripts
are working copies; their changes do not become station patches.

| Task | What the agent actually does | How it is scored |
| --- | --- | --- |
| KV report repair | Fix cache-flag parsing in `scripts/summarize-moe-benchmarks` | Seven cases, including dangling flags, repeated flags and preferred-flag precedence |
| Partial telemetry | Make `scripts/summarize-concurrency` tolerate interrupted-run data | Malformed files and missing/mixed samples; numerical output, profile filter, units and schema checked |
| Greek profile filter | Change the same script from a Greek-language request | Whitespace and empty entries are ignored; case-sensitive matches and empty-filter semantics preserved |
| Markdown errors | Render literal diagnostics in `scripts/report-strata-trials` | Formatting-significant punctuation remains literal; content survives |
| Operator handoff | Read `AGENTS.md` and the model/operations docs; provide structured profile and verification details | Exact fields checked; no file changes permitted |

Four coding tasks and one read-only cross-file task, twice per backend. The
second run reverses case order. Each attempt has a 120 s deadline. OpenCode
can read/search and, for coding cases, edit the designated file; shell tools
are disabled. Candidate code is tested by a separate networkless CPU-only
container. Client version, sampling behavior, raw events, patches, times,
and acceptance checks matter more than agent claims of success. Repeated
attempts are not independent tasks. This is a local maintenance screen, not
a broad code benchmark or a test of unrestricted agent workflows.

The paired coding configurations are one 128K slot with vision off: Qwen4
Balanced v3 with its learned MTP sidecar (depth 3), and Qwen3.8 Flash-Next
IQ2_XS without learned drafting. Both use the same pinned Strata container
release but family-specific engine paths and defaults. Raw files and fixture
hashes are saved in the [broader-results archive](strata-20261222-artifacts/broader/).

## OpenCode results

OpenCode 1.19.6 completed both paired arms. Times are end-to-end CLI seconds;
the acceptance tests run outside that timer.

| Task | Qwen4 + MTP (two attempts) | Flash-Next IQ2_XS (two attempts) |
| --- | --- | --- |
| KV report repair | Pass 8.62 s, pass 5.57 s | Pass 8.48 s, pass 11.63 s |
| Partial telemetry | Pass 30.30 s, pass 17.59 s | **Fail 60.39 s**, pass 15.74 s |
| Greek profile filter | Pass 3.72 s, pass 3.27 s | Pass 4.97 s, pass 8.37 s |
| Markdown errors | Pass 24.39 s, pass 13.03 s | Pass 12.93 s, pass 22.94 s |
| Operator handoff | Pass 3.62 s, pass 3.12 s | Pass 14.43 s, pass 8.27 s |
| All attempts | **10/10**, 113.23 s total | **9/10**, 168.15 s total |

On the failed partial-telemetry attempt, Flash-Next described a patch in its
answer but left the working file unchanged. The process exited successfully;
the grader rejected it. Median passing-attempt wall time was 7.1 s for Qwen4
and 11.6 s for Flash-Next. The measured comparison is of the configured
profiles, including MTP for Qwen4, rather than equal-drafting model isolation.

## Context limits before this trial

| Model | Native model window | Previously demonstrated on Brain |
| --- | ---: | --- |
| [Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B/blob/main/config.json) | 1,048,576 | Balanced v3: one 128K slot with MTP, and two ~251K inputs in 256K slots with learned drafting off |
| [Qwen3.8 Flash-Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next/blob/main/config.json) | 262,144 | IQ2_XS: one 32K slot and a ~29K document replay. Larger Strata settings use RoPE scaling beyond the native window. |
| [NemoChonk Nano 95B](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview) | 1,048,576 | Ultra: one 32K slot and a ~27K replay. The packaged Strata engine supports one request slot. |
| Ornith 1.5 Q5 / llama.cpp | — | Current 2×262,144-token deployment |

Limits are per slot and include input, tool history and output. A startup
setting or upstream maximum is not equivalent to an answered prompt at that
length. The separate boundary screen submits marker retrieval at roughly 95%
of the configured context and records request usage and latency. It does not
measure coding quality at the limit.

## Measured boundaries on Brain

| Profile | Actual cold prompt tokens | Exact markers | Visible first token |
| --- | ---: | --- | ---: |
| Qwen4 Balanced v3, 1×512K | 496,309 | Pass | 63.07 s |
| Qwen4 Balanced v3, 2×256K (earlier run) | 251,223 / 251,229 | Both pass | 20.19 / 44.82 s |
| Flash-Next IQ2_XS, 2×256K | 245,582 / 245,588 | Both pass | 35.03 / 62.16 s |
| NemoChonk Ultra, 1×256K | 247,924 | Pass | 51.66 s |

Learned drafting was off in the boundary tests. Flash-Next allocated both
slots, but the engine warned that its own 8 GiB host-memory headroom target
would retain only one slot. The two-slot pass is evidence of capacity, not
of production headroom. Neither native 1M ceiling was tested locally. The
queue recorded a GPU-backed Ornith recovery after each variant, and the final
selected and running production profile was `ornith-q5` at two 256K slots.

## Production gateway handoff: Qwen4 + MTP at 2×256K

The temporary Strata backend used the GPU backend's private network name and
the existing LiteLLM aliases. The engine reported two 262,144-token slots and
loaded the MTP sidecar with depth 3. Through LiteLLM, `coder-medium` streamed
an exact response and completed a structured tool call and result turn.
Two simultaneous cold `coder-medium` requests of **247,901 / 247,907** prompt
tokens both returned every marker. Visible first token was **21.07 / 45.58 s**;
the Strata log records both input sizes, ruling out CPU fallback for these
requests. Loading MTP does not establish a speedup for concurrent decode.

All five aliases passed the neutral exact-phrase check. `coder-off` used zero
reasoning tokens and passed that check, but refused the first exact-code
prompt. These short probes did not test enforcement at each alias's ceiling.
Whole-card VRAM at readiness was 31,243 MiB; Strata reported only 377 MiB free
during the near-limit run. Capacity passed, but a sustained mixed-load test
with an explicit VRAM reserve is warranted before promoting this profile.
Both handoffs restored GPU-backed Ornith and passed the gateway smoke.
Artifacts use the `strata-qwen4-gateway-*` prefixes in the
[broader-results archive](strata-20261222-artifacts/broader/).

## Mixed-load VRAM reserve test

Both arms used Balanced v3 with depth-3 MTP, 2×256K, and the production
LiteLLM `coder-medium` route. `scripts/benchmark-strata-mixed` ran two rounds
per arm. In each round one ~243K-token prompt began streaming a long answer,
a second ~243K prompt arrived before that stream ended, and both conversations
then received short follow-ups. `nvidia-smi` sampled whole-card VRAM every
250 ms. The engine start command confirmed the 896 MiB flag in the second arm.

| Metric | Default reserve | Explicit 896 MiB |
| --- | ---: | ---: |
| Lowest sampled free VRAM | 363 MiB | **875 MiB** |
| Second long request visible first token, rounds 1 / 2 | 26.97 / 34.14 s | 27.95 / 34.45 s |
| Longest gap between visible chunks of lead stream | 1.34 s | 1.15 s |
| Cached follow-up visible first token, range | 0.93–1.95 s | 0.92–2.01 s |
| Label checks | 8/8 | 7/8 |

Both arms overlapped in both rounds and had no inference transport errors.
All four cached follow-ups per arm recovered their labels and reused nearly
the entire ~243K prefix. The reserve arm's first lead response omitted the
requested opening label; its follow-up retrieved it correctly. This small
run does not isolate a quality or decode-latency effect from the reserve.
The main observed gain was 512 MiB more minimum sampled headroom at a small
cold-prefill cost. 896 MiB is a sensible candidate setting, not a hard floor
or a stability guarantee. Both swaps restored GPU-backed Ornith; the gateway
needed a restart during final recovery, after which the smoke passed.
Artifacts: [reserve-results archive](strata-20261222-artifacts/reserve/).
