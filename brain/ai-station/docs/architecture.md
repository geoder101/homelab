# Architecture

`brain` hosts a rootless Podman deployment under user `geoder101`. Systemd user units are generated from Quadlets. This avoids a daemon, matches Fedora Atomic, and makes the desired state reviewable in Git.

## Network boundary

`ai-station` is a Podman bridge network. Inference backends do not publish host ports. LiteLLM publishes TCP 4000 and Open WebUI publishes TCP 3000. Open WebUI calls `http://litellm:4000/v1`; LiteLLM routes to `http://strata-nemo:8080/v1` by default, or `http://llama-coder:8000/v1` when Ornith is selected.

Rootless Podman uses pasta to connect this bridge to the host. LiteLLM binds to `0.0.0.0` inside the container and publishes `0.0.0.0:4000:4000` on the host. The bridge does not prevent LAN access to published ports.

All Quadlets set `[Quadlet] DefaultDependencies=false`: images are pre-pulled (`Pull=never`) and model artifacts are local. This removes the implicit wait for `podman-user-wait-network-online.service`, which times out when the host's `network-online.target` is inactive. Explicit dependencies on the private Podman network remain in effect; normal systemd dependencies are retained.

The deployment intentionally uses HTTP because the LAN is trusted and Tailscale encrypts traffic between tailnet nodes. The LiteLLM bearer key remains required for its API. TLS can be added later at the gateway boundary without changing backend services.

LAN clients need a stable router DNS or DHCP reservation for `brain`. Tailscale clients use `brain.tail1fe190.ts.net` through MagicDNS. Do not rely on link-local IPv6 addresses as a client endpoint.

## Storage

```text
~/.local/share/ai-station/
  strata-nemochonk-trial/    NemoChonk Ultra model pack (read-only in Strata)
  models/ornith-1.5-35b-gguf-q5/  retained Ornith Q5 weights and projector
  models/qwen3.8-27b-gguf-q3/  Qwen3.8 Dynamic Q3_K_XL (the capacity 3-agent profile)
  models/qwen3-coder-30b-q4/   CPU fallback backend (Qwen3 Coder 30B-A3B Q4_K_M)
  models/qwen3.8-27b-gguf/   CPU vision projector + retained Q4 comparison weights
  models/qwen35-4b-helper/   optional local helper experiment, not deployed
  models/qwen3.8-27b-nvfp4/  optional vLLM profile
  models/coder/             original AWQ checkpoint
  huggingface/         Hugging Face cache
  open-webui/          Open WebUI SQLite data, uploads, and settings

~/.config/ai-station/
  litellm.env          LiteLLM master key, mode 0600
  open-webui.env       UI session secret and LiteLLM key, mode 0600
```

Strata stores its managed engine and data in the `ai-station-strata-nemo-data`
Podman volume. The upstream API credential lives in the `ai-station-strata-key`
Podman secret shared by Strata and LiteLLM.

Bind mounts use `:Z` so Podman applies a private SELinux label to persisted application data. GPU containers additionally require `SecurityLabelDisable=true`; see ADR 0002.

## Model lifecycle

One GPU backend serves the five `coder*` aliases at a time. Installation
enables autostart for the selected backend and renders the corresponding
LiteLLM routing. Strata is the checkout default; an existing host keeps its
installed selection. Strata has no automatic CPU or cloud route.

NemoChonk Ultra on Strata serves one 524,288-token text-only slot. The retained
Ornith Q5 llama.cpp profile offers two 262,144-token slots and GPU vision.
See [model profile](model-profile.md) for settings and other GGUF profiles.

The optional Qwen3.8 NVFP4 vLLM Quadlet has no autostart. Its settings use
163,840-token context, calibrated FP8 attention KV, and one concurrent
sequence. See the [benchmark results](benchmark-results.md) for historical
NVFP4 and GGUF measurements.

Additional profiles are possible, but the 32 GiB RTX 5090 runs one large model at a time.
