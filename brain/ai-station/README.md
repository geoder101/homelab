# AI Station

Declarative, rootless Podman deployment that turns the local AI workstation `brain` into a private, OpenAI-compatible inference endpoint.

## Current deployment

**NemoChonk Ultra on Strata** is the default backend on Brain's RTX 5090 since
2026-12-23. It serves **one text-only request at a time** with a **512K-token
context** (524,288 tokens, with experimental RoPE scaling).
[Deployment verification](docs/deployments/20261223-nemochonk-ultra.md#512k-context-check)
records long-context retrieval and the difference between cold and cached requests.

**Ornith 1.5 Q5_K_M on llama.cpp b12182** (`ornith-q5`) is the retained
alternative for **two concurrent 256K slots** and image input. vLLM is a
separate optional NVFP4 profile. Run only one GPU backend at a time.
See [model settings and selection history](docs/model-profile.md).

LiteLLM exposes `coder-off`, `coder-low`, `coder-medium`, `coder-xhigh`, and
the medium-compatible `coder`. The aliases stay the same when switching
between Strata and Ornith; their reasoning controls and client limits differ.
See [OpenCode configuration](docs/opencode.md).

## Architecture

```text
API client  -> http://brain:4000/v1 -> LiteLLM -> selected inference backend
Browser     -> http://brain:3000    -> Open WebUI -> LiteLLM
```

Rootless Podman Quadlets run as `geoder101` user systemd services. Only LiteLLM
and Open WebUI publish host ports. LiteLLM reaches `strata-nemo:8080` or
`llama-coder:8000` over the private Podman network, depending on the selection.

## Repository layout

- `quadlets/`: declarative user-systemd container definitions.
- `config/`: backend-specific LiteLLM routing, profiles, and artifact locks.
- [`docs/`](docs/README.md): architecture, operations, deployments, and benchmarks.
- `scripts/`: host bootstrap, validation, and benchmark helpers.

## Manage Brain

| To… | Run |
| --- | --- |
| List workflows | `make help` |
| Verify the selected and running profile | `make profile-status` |
| Check inference through LiteLLM | `make smoke` |
| Switch to Ornith on llama.cpp | `make backend-ornith` |
| Switch to NemoChonk Ultra on Strata | `make backend-nemochonk` |

Switch between tasks: inference pauses while the new model loads. The switch
persists and updates Brain's native OpenCode settings; restart running OpenCode
sessions afterward. See the [switching procedure](docs/deployments/20261223-nemochonk-ultra.md#switch-between-nemochonk-and-ornith).

For a fresh Strata install, follow [bootstrap and prerequisites](docs/operations.md#bootstrap):
the NemoChonk model pack and Strata Podman secret must be provisioned separately
before `make bootstrap`. For routine updates, `make deploy` backs up Open WebUI,
prepares pinned artifacts, and restarts the selected stack in readiness order.
Make wraps host-management commands automatically from Fedora toolbox.
