# Inference benchmarks

| Date | Evaluation |
| --- | --- |
| 2026-12-23 | [NemoChonk Ultra deployment and 512K context check](../deployments/20261223-nemochonk-ultra.md#512k-context-check): cold and cached retrieval through the live Strata gateway. |
| 2026-12-22 | [Strata RTX 5090 trials](strata-20261222.md), [native OpenCode comparison](strata-opencode-20261222.md), and [raw artifacts](strata-20261222-artifacts/). |
| 2026-11-27 | [Inkling 2 Mini isolated llama.cpp trial](inkling-mini-20261127/README.md): tuned 21/21 coding contracts, validated 512K single / 2×256K context, ~126 tok/s versus Ornith's ~224 at short context. Ornith was retained at the time. |
| 2026-11-08 | Ornith Q5_K_M on b12182 was promoted after the [expanded MoE comparison](moe-20261107-queue/SUMMARY.md); see its [deployment verification](../deployments/20261108-ornith-q5/README.md). |
| 2026-11-05 | [Ornith Q4_K_M versus Qwen precision](ornith-20261105.md): Q4 was faster and matched the small coding suite but failed native checks; Qwen precision was retained at the time. |
| 2026-10-31 | [llama.cpp capacity tuning](../concurrency.md) and [alias/template checks](../reasoning-profiles.md). |
| 2026-10-29 | [Qwen3.8 NVFP4 versus GGUF results](../benchmark-results.md); reproduction below. |

See [model profile](../model-profile.md) for the current deployment and retained profiles.

## Historical Qwen3.8 single-agent comparison

The 2026-10-29 comparison used the original embedded template and one slot.
The later Qwen Q4 precision profile uses two slots and a fixed template.

Pinned evaluation artifacts are recorded in `config/candidates.lock.yaml`.
The comparison uses the same Qwen3.8-27B family, medium thinking, no MTP,
and the sampling parameters recommended by the
[Unsloth guide](https://unsloth.ai/docs/models/qwen3.8).

The two candidates are vLLM/NVFP4 with calibrated FP8 attention KV cache,
and llama.cpp Dynamic V3 `UD-Q4_K_XL` with Q8 K/V cache. Both load their vision
encoder/projector, but this comparison tests text-based coding-agent behavior.
Both candidate profiles schedule one request at a time, matching a single
coding agent and avoiding reservations for large concurrent batches. Set
`CONTEXT_TOKENS` when launching the vLLM candidate to test a different context cap.

The small suite in `scripts/benchmark-coder` checks:

- Streamed first-token latency and generation rate (three 512-token-budget runs;
  the first starts cold, subsequent runs can reuse the prompt prefix).
- Generated Python functions against edge-case tests, in a disposable CPU-only
  benchmark container, with a constrained child process.
- Three nested JSON tool calls at seeds 42–44 followed by tool-result handling.
- Exact retrieval from the beginning, middle and end of long synthetic context,
  followed by another turn over the same history to measure cache reuse.

These checks do not establish SWE-bench performance or broad quality parity.
Speed figures from the Unsloth page are not assumed to apply to an RTX 5090.
Cold versus warm prefix cache and different kernels can affect timings.

Run downloads from a host terminal:

```bash
scripts/download-qwen38-candidates nvfp4
scripts/download-qwen38-candidates gguf
podman pull ghcr.io/ggml-org/llama.cpp@sha256:ae676f2ecfdeb66db48b7c32f1f013c62cdbc3e380b1f6e8b425c981dd34ac99
```

Schedule a maintenance window on a managed Strata or llama.cpp deployment:
the gateway cannot serve the selected GPU model during this benchmark. Stop
any running GPU backend before starting a candidate. The launcher checks
llama.cpp and vLLM, but does not check Strata. Keep the installed profile
unchanged and run only one candidate at a time:

```bash
systemctl --user stop strata-nemo llama-coder vllm-coder
scripts/run-coder-candidate nvfp4  # or gguf-baseline, in a separate host terminal
```

After candidate readiness, run the suite from the repository on the host:

```bash
podman run --rm --pull never --network ai-station --memory 2g --cpus 4 \
  --security-opt no-new-privileges --cap-drop all \
  --volume "$PWD/scripts/benchmark-coder:/benchmark.py:ro,z" \
  --volume "$PWD/docs/benchmarks:/results:z" \
  --entrypoint python3 \
  docker.io/vllm/vllm-openai@sha256:6ee133356d49ed24cee03dd0cda3d3980279a11c107ce3e752c89e76540f41c9 \
  /benchmark.py --backend vllm --label qwen38-nvfp4 \
  --contexts 32000,122000,154000 --output /results/qwen38-nvfp4.json
```

For GGUF, use `--backend llama --label qwen38-gguf-q4-k-xl`, add a
`253000` context probe, and write `/results/qwen38-gguf-q4-k-xl.json`.
The results capture actual API-reported token counts, not just target sizes.

Stop the candidate if it is still running, then start the installed profile
(Strata or llama.cpp) and check gateway inference:

```bash
podman stop ai-station-coder-candidate  # if still running
make start
make smoke
```
