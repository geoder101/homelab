# Brain deployment — 2026-12-23

NemoChonk Ultra now serves Brain's five `coder*` aliases via LiteLLM and
`strata-nemo.service`. `llama-coder` and `llama-fallback` were inactive after
the cutover. Strata's port 8080 is private to the Podman network.

- Image and startup settings: `quadlets/strata-nemo.container` and
  `config/images.lock.yaml`. Engine 0.1.91 was observed at deployment; Strata
  manages the engine in its persistent volume and downloaded it on first start.
- Local artifact: `~/.local/share/ai-station/strata-nemochonk-trial/`, mounted
  read-only. Server: one request slot, 524288 context with experimental RoPE
  scaling, zero MiB requested VRAM reserve, `VISION=off`. The previous vision
  probe failed with `native ERR image_failed`.
- Routing: `config/litellm-strata.yaml`. `coder-off` sends `none`; `coder-low`
  sends `low`; `coder-medium` and legacy `coder` send `high`; `coder-xhigh`
  sends `xhigh` (Strata's max effort). These are effort settings, not the old
  per-alias hard thinking budgets. There is no automatic cloud or CPU route.
- Brain OpenCode: text-only input and output, tools, 524288 context and 16384
  output. Thinking aliases use `reasoning_content`.
  See [OpenCode setup](../opencode.md) for the config and direct GPT-6.2 Sol option.

The direct Strata probe returned `STRATA_TEXT_OK` with a separate
`reasoning_content` field. The gateway smoke test returned `brain inference ready`
with `coder-off`; a native OpenCode `coder-medium` session successfully read
`docs/README.md` and returned its first heading. The OpenAI OAuth route returned
`OPENAI_READY` in a separate test.

## 512K context check

Run `python3 scripts/benchmark-strata-512k` on Brain against the live local
gateway. The probe sends document text with six reference records spread
across the prompt, then asks for three values and retrieves the other three
in a follow-up that replays the full history. Both sizes returned every value
exactly. Latency is client-observed time to first visible answer text.

| Request | Prompt tokens | Cached tokens | First text |
| --- | ---: | ---: | ---: |
| 256K cold | 246,834 | 0 | 51.83 s |
| 256K follow-up | 247,114 | 247,087 | 0.84 s |
| 512K cold | 499,538 | 0 | 264.43 s |
| 512K follow-up | 499,934 | 499,907 | 1.44 s |

Brain's OpenCode context limit was raised from 262144 to 524288 for the five
aliases while keeping the 16384 output limit. The benchmark measures retrieval
with one request active and an intact cache; cold work or cache misses can
take minutes. It does not measure general coding quality at 512K.

## Reinstall or roll back

For a new install with the pinned image and local model pack in place, create
the shared upstream credential once in the host user's Podman secret store:

```bash
openssl rand -hex 32 | tr -d '\n' | podman secret create ai-station-strata-key -
```

Do not include a trailing newline in the credential. Run
`scripts/install-quadlets`, `systemctl --user daemon-reload` and
`scripts/start-stack restart` on the host. `scripts/smoke-test` exercises inference.

To roll back to Ornith, stop `strata-nemo` first. Remove its
`[Install]` section and restore `WantedBy=default.target` under `[Install]`
in `quadlets/llama-coder.container`. In `quadlets/litellm.container`, restore
`llama-coder.container` in `After=`, mount `config/litellm-config.yaml` in place
of `config/litellm-strata.yaml` and remove `Secret=ai-station-strata-key,...`.
Reinstall and reload the Quadlets, run `scripts/start-stack restart`, then
run `scripts/smoke-test`. The retained CPU fallback need not be started.
Restore the historical 262144 context limit and client capabilities described
in [OpenCode setup](../opencode.md), then restart OpenCode.
