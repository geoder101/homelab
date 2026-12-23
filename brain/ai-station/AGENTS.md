# AI Station agent notes

The [docs/](docs/README.md) directory is the index — read it for how-to. This file holds the operational essentials that must be known before touching the running stack.

## Deployment model

- **Active since 2026-12-23:** text-only NemoChonk Ultra via `strata-nemo` and `config/litellm-strata.yaml`; no CPU routing. `make start`/`restart`, status, logs and smoke now cover Strata. The llama.cpp profile/CPU procedures below describe the retained Ornith setup. See [Strata deployment and rollback](docs/deployments/20261223-nemochonk-ultra.md).

- Host is Fedora `brain`, user `geoder101`; run host commands there, prefix with `flatpak-spawn --host` from toolbox, use `systemctl --user`.
- Clients hit `coder-off`/`coder-low`/`coder-medium`/`coder-xhigh` through LiteLLM (`:4000/v1`); `coder` stays medium-compatible. Aliases and reasoning profiles: [docs/opencode.md](docs/opencode.md).
- **Run only one GPU backend at a time.** `llama-coder` and `vllm-coder` are retained alternatives. Switching also changes LiteLLM routing and its Quadlet `After` dependency.
- `llama-fallback` is retained for the historical GGUF deployment; it is not routed or started by Strata. The old `make profile-*`/standby procedures are for that deployment only.
- Retained GGUF profile: Ornith-1.5-35B-A3B **Q5_K_M** (`ornith-q5`), llama.cpp **b12182**, two 262144-token slots, GPU Q4 K/V + BF16 projector, 16 GiB RAM cache, temp 1.0, `ornith1.5-history-v1` template: [docs/model-profile.md](docs/model-profile.md).
- `make backend-ornith` / `make backend-nemochonk` persist the selection in the installed Quadlets, smoke-test the new backend, roll back on failure and update Brain's OpenCode settings. `make backend-status` reports the active service. See the [switching procedure](docs/deployments/20261223-nemochonk-ultra.md#switch-between-nemochonk-and-ornith).
- LiteLLM's Quadlet mounts `config/litellm-strata.yaml` from this checkout; `config/litellm-config.yaml` is retained for the Ornith rollback.

## Changes and verification

- `make profile-status` checks the selected Strata service, LiteLLM routing mount, upstream model reachability, and running settings/image; see [verification](docs/deployments/20261223-nemochonk-ultra.md#check-the-live-profile).
- Inkling Mini isolated trial: `scripts/prepare-inkling-mini-trial` verifies pinned downloads; `scripts/benchmark-inkling-mini` measures capacity/quality with CPU standby and Ornith recovery. Tuned result: 512K single / 2×256K, Q4 KV + microbatch 128, 21/21 coding, ~126 tok/s; Ornith retained. Pins, effort/vision diagnostics and rerun flags: [trial notes](docs/benchmarks/inkling-mini-20261127/README.md). Benchmark clients support the `inkling` sampling profile.
- Strata serial evaluation: `python3 scripts/report-strata-trials RESULT_DIR` reads artifacts without starting a backend; queue, pins, and scoring are in the [Strata trial notes](docs/benchmarks/strata-20261222.md).
- The [Strata OpenCode comparison](docs/benchmarks/strata-opencode-20261222.md) uses `scripts/benchmark-strata-opencode` to freeze and replay station tasks; `scripts/grade-strata-opencode` scores them in a CPU-only sandbox.
- `scripts/benchmark-strata-mixed` measures near-256K request overlap and cache reuse through LiteLLM; see the [896 MiB reserve results](docs/benchmarks/strata-opencode-20261222.md#mixed-load-vram-reserve-test).
- `python3 scripts/benchmark-strata-512k` checks cold and cached follow-up retrieval through live LiteLLM; [results](docs/deployments/20261223-nemochonk-ultra.md#512k-context-check) support the 524288-token limit now applied to Brain OpenCode.

- Keep [docs/model-profile.md](docs/model-profile.md) as current config first, dated history below; append rather than replace on model/engine changes.
- Before committing, document any near-significant change — a new or renamed script, any Quadlet `Exec` argument, a lockfile record (model/chat-template/image selection), or anything that changes how a command switches or verifies a backend — with a one-line note here and a fuller write-up in docs/ (see docs/README.md). Trivial edits (whitespace, comments) need not be documented.
- `make help` lists workflows (host commands auto-wrap `flatpak-spawn --host`); `make deploy` backs up WebUI, pulls/downloads, installs/reloads, waits for readiness (backend→gateway→UI) and smoke-tests: [docs/automation.md](docs/automation.md).
- `scripts/install-quadlets` runs `scripts/preflight` + Quadlet generator validation before copying units; `make preflight` and `make validate` run them independently.
- Deployment order: `create-secrets`, `pull-images`, `download-coder-candidate`, `validate-quadlets`, `install-quadlets`, `daemon-reload`. **Download before install/reload** (default units `WantedBy=default.target`); repo Quadlet edits need reinstall + reload + restart.
- All containers `Pull=never`; `pull-images` pulls every digest in `config/images.lock.yaml`. Image changes must sync the lockfile, Quadlets and hardcoded digests (preflight rejects lockless images); model/chat-template lockfiles are records (except `images.lock.yaml` and `models.lock.yaml`) — keep filenames, revisions and directory names consistent when changing profiles.
- Smoke-test after startup with `scripts/smoke-test` or `scripts/smoke-test http://192.168.1.11:4000` (URL excludes `/v1`); `/health/liveliness` alone does not exercise the backend.
- Stop Strata explicitly before running `scripts/run-coder-candidate`: the launcher only checks llama.cpp and vLLM. Follow the [candidate procedure](docs/benchmarks/README.md#historical-qwen38-single-agent-comparison) to restore the selected backend afterward. Run GPU benchmark controllers one at a time.

## Operational constraints

- Brain runs native OpenCode 1.19.6 without OmO (`make client-check` validates the runtime); do not install Home's OmO config on Brain.
- Secrets live in `~/.config/ai-station/{litellm,open-webui}.env` (outside the repo); `scripts/create-secrets` never overwrites them. Runtime state lives in `~/.local/share/ai-station/`.
- Keep `[Quadlet] DefaultDependencies=false` (host network-online caused startup timeouts).
- Both GPU Quadlets need CDI (`AddDevice=nvidia.com/gpu=all`) + `SecurityLabelDisable=true`; keep that SELinux exception GPU-only.
- Generated services can't be `systemctl disable`; remove `[Install] WantedBy` and reinstall/reload to change autostart.
- Client limits and backend context must agree (`/v1/models` isn't authoritative); context 524288 Strata / 262144 GGUF / 163840 NVFP4, client output cap 16384. Restart LiteLLM after routing changes, OpenCode after client-limit edits.
- Back up Open WebUI (incl. SQLite WAL) before upgrades; its DB holds connection keys that can override env values — a saved key may need `LITELLM_MASTER_KEY`, not a new LiteLLM database.
