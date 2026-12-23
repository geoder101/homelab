# Automation, managed state, and Brain's native OpenCode client

See [model profile](model-profile.md) for the active Strata deployment and
retained llama.cpp profiles. For the historical three-agent measurements,
see [capacity tuning](concurrency.md).

## Makefile entry points

Run `make help` from the repository. The default target only prints help.
Host-management targets automatically use `flatpak-spawn --host` from toolbox;
the same Makefile runs directly on Fedora. Paths are anchored to the checkout,
so `make -C /path/to/ai-station TARGET` also works.

Host prerequisites are GNU Make, Bash, Podman/Quadlets, curl, Python 3.11+
and PyYAML, plus NVIDIA CDI for inference. These were present on Brain during
verification. `validate-home` additionally needs Python `jsonschema` in the
environment running Make. Native OpenCode targets use that environment's
`opencode` executable, matching the actual client rather than assuming a host
and toolbox installation are interchangeable.

### Initial deployment and routine updates

```bash
make bootstrap    # first installation, after provisioning prerequisites
make deploy       # subsequent deployments; existing secrets are retained
```

`bootstrap` calls the existing secret generator, which refuses to overwrite
existing secret files. On an already configured host, use `deploy`. Provision
the Strata model pack and Podman secret separately and enable user lingering
as described in [bootstrap](operations.md#bootstrap).

`deploy` executes these operations in order:

1. Back up existing Open WebUI data while its service is stopped; resume it
   if it was running. On initial installation, absent UI data is skipped.
2. Pull the pinned images recorded in `config/images.lock.yaml`.
3. Download the pinned GGUF model, projector and chat template required by
   preflight, even when Strata is selected.
4. Verify local artifacts and run the Fedora Quadlet generator; only then
   install the Quadlets.
5. Reload user systemd.
6. Restart the selected backend and wait for readiness (Strata's Podman
   healthcheck or llama.cpp's `/health` endpoint).
7. Restart LiteLLM and wait for gateway liveness, then restart Open WebUI and
   wait for its `/health` endpoint.
8. Perform actual inference through LiteLLM with the existing smoke test.

The Makefile disables parallel target execution, including with `make -j`,
because downloads must finish before install/reload can activate `WantedBy`
services. Individual steps remain available:

| Target | Action |
| --- | --- |
| `secrets` | Initial secret-file creation only |
| `pull` | Pull pinned images from `config/images.lock.yaml` |
| `download` | Download the saved GGUF profile's model, projector and template |
| `download-template` | Download/check only the selected template |
| `preflight` | Hash artifacts; check lock/Quadlet agreement, default images and secret-file presence |
| `validate` | Fedora user Quadlet generator dry-run; no artifact requirement |
| `install` | Preflight + generator check + copy Quadlets |
| `reload` | User systemd daemon reload |
| `start` / `restart` | Readiness-ordered stack start/restart |
| `status` / `logs` | Service status / follow backend journal |
| `backend-status` | Active backend: GPU + profile, or CPU fallback |
| `swap-active-cpu` | llama.cpp only: hand inference to the CPU fallback |
| `swap-active-gpu` | llama.cpp only: restore inference to the GPU backend |
| `backup-webui` | Consistent private archive of persistent UI data |
| `smoke` | Quick real inference through LiteLLM |
| `audit` | llama.cpp routing: LiteLLM serialization checks, with mocked HTTP transport |
| `verify` | llama.cpp: live alias, reasoning, streaming and tool round trips |
| `verify-stress` | llama.cpp: verification plus bounded coding-plan tasks |
| `verify-budgets` | llama.cpp: exercise low/medium hard thinking ceilings |
| `verify-history` | llama.cpp: tool-error recovery and embedded local image request |
| `client-check` | Resolve and check Brain's native OpenCode settings and models |
| `client-smoke` | A real OpenCode off-profile request, with JSON streaming events |
| `verify-concurrency` | llama.cpp: concurrent streaming through LiteLLM |
| `client-concurrency` | Three independent native OpenCode read-only tool sessions |
| `profile-qwen38-q3` | Qwen3.8-27B UD-Q3_K_XL, b11960, three 256K slots (internal ID `capacity`) |
| `profile-qwen38-q4` | Qwen3.8-27B UD-Q4_K_XL, b11960, two 256K slots (internal ID `precision`) |
| `profile-ornith-q4` | Experimental Ornith Q4_K_M, b11960, two 256K slots (internal ID `ornith`) |
| `profile-ornith-q5` | Retained Ornith Q5_K_M GGUF profile, b12182 engine, two 256K slots and GPU vision |
| `backend-ornith` | Switch to retained Ornith Q5 and update Brain OpenCode |
| `backend-nemochonk` | Switch to NemoChonk Ultra via Strata and update Brain OpenCode |
| `profile-status` | Verify the selected and running profile (Strata or llama.cpp) |
| `download-qwen38-q3` | Prepare Q3 weights/projector/template before offline switching |
| `download-qwen38-q4` | Prepare Q4 weights/projector/template before offline switching |
| `download-ornith-q4` | Prepare pinned Ornith Q4_K_M weights/projector and history-fixed template |
| `download-ornith-q5` | Prepare the selected Q5 weights/projector and history-fixed template |
| `validate-home` | Validate the two separate offline Downloads copies |

Use the [backend switch](deployments/20261223-nemochonk-ultra.md#switch-between-nemochonk-and-ornith)
to move between Strata and Ornith. The model-specific `profile-*` targets
select among GGUF profiles.
The earlier targets have been removed: replace `profile-capacity` with
`profile-qwen38-q3`, `profile-precision` with `profile-qwen38-q4`, and
`profile-ornith` with `profile-ornith-q4`. Each `profile-*` now has a matching
`download-*` target with the same name (`download-qwen38-q3`, `download-qwen38-q4`,
`download-ornith-q4`, `download-ornith-q5`), so no profile lacks a download target.
The internal profile IDs in existing model records stay `capacity`, `precision`
and `ornith`, so historical selections and direct script commands remain valid.

For live Strata checks use `make profile-status`, `make smoke`, and the
[512K retrieval probe](deployments/20261223-nemochonk-ultra.md#512k-context-check).

Gateway tests default to `http://brain.local:4000`. Override it without `/v1`:

```bash
make smoke BASE_URL=http://192.168.1.11:4000
make verify BASE_URL=http://brain.local:4000
```

`BASE_URL` changes the probe address, not LiteLLM routing or client settings.
`WEBUI_URL` controls the UI health probe and defaults to `http://127.0.0.1:3000`.

GGUF profile switching checks artifacts/units before applying changes, snapshots the
previous state, restarts only the backend and gateway, and rolls back on failure.
It persists the selection in the checkout and installed unit; `make download`
and `make deploy` follow it. Run between tasks. See
[global profile switching](concurrency.md#global-profile-switching) for details.
`HOST=` can explicitly disable the toolbox wrapper; normally leave it automatic.

Install and startup follow the installed backend selection; a fresh install
defaults to Strata. Startup refuses an active vLLM service, running vLLM
container or the standard GPU candidate container. See the
[benchmark index](benchmarks/README.md) for isolated NVFP4 and GGUF trials.

### Artifact preflight

`scripts/install-quadlets` itself invokes `scripts/preflight` and the Quadlet
generator, so direct script usage gets the same checks as Make. Failure occurs
before creating the install target directory or copying units.

Preflight reads the model, chat-template and image lockfiles and checks:

- Exact model/projector filenames and template paths agree with the llama
  Quadlet's arguments and mounts.
- The selected template version agrees with its immutable revision directory.
- Full SHA256 hashes match for model weights, projector and template. This
  reads the large GGUF file; expect more I/O than a file-existence check.
- Images required by automatically started containers are pinned in the image
  lock and already present in Podman storage. Optional backend weights are not
  required for the default deployment.
- Both required secret files exist. Their values are not read or printed.

These are GGUF and shared-stack checks; preflight does not validate the Strata
model pack or Podman secret. Provision those before starting Strata.

Preflight performs no download, model loading or service changes. For a
deliberate embedded-template rollback, set the model lock's `chat_template` to
`embedded` and remove the explicit template arguments/volume from the llama
Quadlet. Other model/hash checks continue to apply. See the more complete
[rollback instructions](reasoning-profiles.md#rollback).

## Benchmark and candidate tooling

The `scripts/` directory holds an experiment pipeline that runs on `brain`
against the live GPU to benchmark candidate models and measure properties
(concurrency, reasoning, vision). These scripts are **not** wired into the
default `make` workflow (that targets the deployed llama.cpp backend); they run
while inference is idle or in disposable containers and restore the active
backend afterward. They follow three conventions: bounded and reproducible,
explicitly **not** SWE-bench or a leaderboard, and they return the GPU to the
production backend on completion.

**Benchmark harnesses** — run a bounded test against a backend and write their own results:

- `benchmark-coder` — coding-agent comparison in a disposable CPU container.
- `benchmark-concurrency` — synthetic local concurrency client on the private Podman network (JSON lines, no code execution, no keys).
- `benchmark-agent-repair` — multi-turn repair fixtures in the same disposable CPU container.
- `benchmark-vision-contracts` — synthetic color and CI-screenshot extraction checks.
- `benchmark-coder-concurrency` — wrapper running the concurrency harness against a running Brain backend (`URL LABEL`).
- `benchmark-coder-repeats` — CPU-only client against a ready backend (`URL LABEL [SEEDS …]`).

**Candidate pipeline** — download, run, and summarize a candidate experiment on Brain, restoring production:

- `download-benchmark-queue` — prepare one queued batch's immutable artifacts before GPU trials.
- `run-benchmark-queue` — run batch 2 and tuning after batch 1, with persisted progress and recovery.
- `run-queued-candidate` — launch a pinned queued variant on the private network.
- `download-moe-candidates` — download candidate repos on Brain (finish downloads before mounting candidate dirs).
- `run-coder-candidate` — run a GPU candidate; aborts if `llama-coder`/`vllm-coder` is already active.
- `evaluate-ornith-candidate` — run after downloading/verifying Ornith; restores the active backend on exit.
- `gpu-smoke-test` — container + NVIDIA GPU smoke test.

**Summaries** — publish results without rerunning inference:

- `summarize-moe-benchmarks` — publish progress/scorecards (the only benchmark script wired to `make`, via `make benchmark-status`).
- `summarize-concurrency` — summarize saved concurrency results.

## What belongs in Git, downloads, or backups

No symlink or bidirectional state synchronization is needed for templates.
The repository records **which immutable bytes to deploy**; the downloader
materializes them under `~/.local/share/ai-station/`. The template mount is
revision-specific and read-only. Do not edit that downloaded file in place.

| State | Treatment |
| --- | --- |
| Model weights/projector | Recreate with pinned downloader; verify against model lock hashes |
| Chat templates | Recreate from pinned revision/checksum; immutable revision directories |
| Hugging Face/download cache | Reusable cache; not authoritative deployment configuration |
| Open WebUI data | Back up; contains persistent accounts, chats, connections and keys |
| Secrets | Stay outside Git under `~/.config/ai-station/`; protect separately |
| Selected benchmark results | Record intentionally in `docs/benchmarks/` |
| Client configuration backup | Private local rollback copy, outside Git |

`make backup-webui` writes a mode-0600 compressed archive under the mode-0700
`~/.local/share/ai-station/backups/` directory. The stopped-service snapshot
includes SQLite databases and any WAL files. Gzip integrity is checked before
the helper reports success. The archive includes private UI state, so treat
it like a secret-bearing backup. Retention and off-machine backup storage are
manual; Make does not prune or upload data.

To restore a UI snapshot, stop Open WebUI, move its current data directory
aside, extract the selected archive into `~/.local/share/ai-station/`, then
start Open WebUI. For an upgrade rollback, also select the matching previous
Open WebUI image; restoring an old database against a migrated/new schema is
not assumed safe. No archive restore was performed during this work.

## Brain's simple native OpenCode configuration

This is separate from the **Home** handoff and its offline Downloads files.
The user subsequently authorized updating Brain's active config:

```text
~/.config/opencode/opencode.jsonc
```

Brain runs **OpenCode 1.19.5**, checked locally on 2026-11-08. Its config contains no external
plugins and no OmO settings. No packages were installed or updated. The
existing `@opencode-ai/plugin` package dependency is an SDK dependency, not an
OmO configuration.

The client keeps provider `brain`, `@ai-sdk/openai-compatible`, its local
`http://127.0.0.1:4000/v1` gateway and the existing API-key file reference.
Built-in authenticated providers remain available alongside `brain`; the
accidental provider allowlist was removed. Defaults use Brain, and the local
gateway has no remote model fallback.

| Use | Model |
| --- | --- |
| Primary/default, including native build and plan | `brain/coder-medium` |
| Small/background model | `brain/coder-off` |
| Explore and title | `brain/coder-off` |
| Summary and compaction | `brain/coder-low` |
| Explicit deeper reasoning choice | `brain/coder-xhigh` |
| Existing sessions referencing the old ID | `brain/coder` remains available |

All five model entries declare 524,288 context / 16,384 output, tools and
text-only input for Strata. Thinking models declare
`interleaved: {"field":"reasoning_content"}` to resend supplied reasoning in
assistant history. `reasoning_options: []` suppresses OpenCode's automatically
generated effort variants; select the actual LiteLLM model aliases instead.
Both fields were originally checked against the **1.19.4 source and installed runtime**;
the native client checks also passed on 1.19.5 during the 2026-11-05 trial.
See [OpenCode guidance](opencode.md) and the
[512K retrieval measurements](deployments/20261223-nemochonk-ultra.md#512k-context-check).
The current published editor schema may lag these runtime-supported fields.

The original config was backed up before editing:

```text
~/.local/share/ai-station/backups/opencode-before-profiles-20261031.jsonc
```

Restoring that file over the active config restores the previous native client
settings. The backup contains a key-file reference, not the actual API key.

### Restart and verification

**Quit and restart Brain's OpenCode once after this configuration update.**
The running session keeps its previously loaded config. New CLI processes
already pick up the updated settings. Existing sessions can retain a saved
model choice; select `brain/coder-medium` or start a new session if necessary.
No inference-service restart is needed for client-only edits.

```bash
make client-check
make client-smoke
opencode run --model brain/coder-medium --thinking --format json \
  'Use the read tool to inspect README.md and report its first Markdown heading. Do not edit files or use bash.'
```

These checks were actually performed. The resolved runtime listed all five
models with empty variants, correct limits and reasoning-history metadata.
The off request returned `READY` with **zero reasoning tokens**. The medium
request emitted reasoning, completed a structured `read` tool call and a
second inference turn, then returned `# AI Station`. Build/plan inherit the
medium default, while the four auxiliary agent overrides resolved as above.
Only new verification sessions were created; the user's existing session was
not restarted or rewritten.

### Automation verification performed

- `make help`, automatic toolbox wrapper and ordered `make -j8 -n deploy`.
- `make preflight`, `make validate`, `make audit`, and `make smoke` passed.
- An install attempt with an empty temporary HOME failed for the missing
  template before creating its intended installation directory.
- `make start` passed against the already running stack (idempotent start).
- `make backup-webui` created and gzip-checked a real archive, then returned
  the previously running UI to active status. All three services were active.
- Native client checks and actual off/medium inference passed as above.
- Shell/Python syntax and `git diff --check` are checked before completion.

The complete `make deploy` path was dry-run, not executed end-to-end during
this follow-up: pinned artifacts were already present, and no backend/image
upgrade was required. Restart timeout/failure paths and archive restoration
were not exercised against a deliberately failing production service.
