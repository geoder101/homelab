# Documentation guide

| I want to... | Read |
| --- | --- |
| Understand the system, network, storage layout | [architecture.md](architecture.md) |
| Install or update the stack step by step | [operations.md](operations.md) |
| Verify Strata, including the 512K context check | [NemoChonk Ultra deployment](deployments/20261223-nemochonk-ultra.md) |
| Switch Brain between Ornith and NemoChonk | [Backend switching](deployments/20261223-nemochonk-ultra.md#switch-between-nemochonk-and-ornith) |
| Use `make` targets, managed state, client config | [automation.md](automation.md) |
| See the current profile settings at a glance | [model-profile.md](model-profile.md) |
| Connect OpenCode to Brain or use GPT-6.2 Sol | [opencode.md](opencode.md) |
| Review the retained llama.cpp capacity and precision profiles | [concurrency.md](concurrency.md) |
| Understand the `coder-*` aliases on each backend | [opencode.md](opencode.md), [reasoning history](reasoning-profiles.md) |
| Reproduce the coding-agent quality benchmarks | [benchmarking.md](benchmarking.md), [benchmarks/README.md](benchmarks/README.md) |
| Read historical NVFP4 vs GGUF results | [benchmark-results.md](benchmark-results.md) |
| Understand why Quadlets / SELinux are configured this way | [adr/](adr/) |

Conventions:

- [Model profile](model-profile.md) lists the current deployment first. Dated
  benchmarks document the settings under which their measurements were taken.
- `config/` contains pinned artifact records. See [artifact preflight](automation.md#artifact-preflight)
  for how the install workflow uses them.
- Keep secret values outside the repository. See [bootstrap](operations.md#bootstrap)
  for the secret files and the Strata Podman secret.
