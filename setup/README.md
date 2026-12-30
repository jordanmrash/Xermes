# Xermes bootstrap — setup/

## What this does

Takes a bare Apple Silicon Mac to a proven local stack: oMLX serving a
tier-appropriate model, Hermes Agent pointed at it, an improved config, and a
governance layer (skills, memory graph) — ending with `verify_stack.py`
printing `STACK: PROVEN`. Hardware decides the model: `setup/tiers.json` is the
canonical data source, and the tier table lives in
[hardware-tiers.md](hardware-tiers.md). Never install a model above the
detected tier.

## Prerequisites

- Apple Silicon (arm64); macOS 15+ (oMLX requirement)
- ≥16GB unified RAM
- Free disk per tier (`disk_free_needed_gb` in tiers.json — 15/40/45/60/75/130 GB)
- Network for HF downloads
- `python3` (system is fine)
- Optional: `hf` CLI — `python3 -m pip install -U 'huggingface_hub[hf_xet]'`

## Agent path

If you are an AI agent, read [AGENTS.md](../AGENTS.md) first, then work these steps in order.

1. `bash setup/scripts/detect_hardware.sh` → note `ram_gb` / `arch`.
2. Pipe to `python3 setup/scripts/pick_tier.py --stdin` → the plan (tier,
   models, disk need). Honor its exit codes (5/6/7 = stop and ask the human).
3. Install oMLX — three routes (from tiers.json `host_requirements`):
   - DMG from https://omlx.ai (menu-bar app; signed/notarized)
   - `brew tap jundot/omlx && brew install jundot/omlx/omlx`
   - `git clone https://github.com/jundot/omlx && cd omlx && make install` (Python 3.10+)
   Start the server; note whether localhost API verification is on
   (admin dashboard `http://127.0.0.1:8000/admin`).
4. `bash setup/scripts/fetch_models.sh --stdin --dry-run` first, then without
   `--dry-run`. Downloads go to the standard HF cache (oMLX reads it) — never
   `--local-dir`.
5. Apply per-model oMLX settings per
   [config-templates/omlx-settings.md](config-templates/omlx-settings.md)
   (dashboard); enable SSD n-gram offload where the plan says
   `ssd_offload_recommended: true`. On the 128gb tier, optionally enable
   DFlash2 speculative decoding — section (e) of that file.
6. Install Hermes (desktop DMG from hermesagent.com, or
   `curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash`).
7. Apply [config-templates/hermes-config.local.yaml](config-templates/hermes-config.local.yaml):
   substitute `{{MAIN_MODEL_ID}}`/`{{WORKER_MODEL_ID}}` from the plan's
   `model_default`/`worker_model_default`, delete worker lines on non-team
   tiers, BACK UP the existing config first
   (`cp ~/.hermes/config.yaml ~/.hermes/config.yaml.bak-$(date +%Y%m%d)`),
   MERGE — never overwrite.
8. If oMLX localhost verification is on, make the key discoverable for the
   verify step (env `OMLX_API_KEY`, or the Hermes `key_env:` convention).
   Never paste the key into chat, files, or commits.
9. Install the governance layer: copy each `skills/<name>/` folder to
   `~/.hermes/skills/<name>/`; initialize the memory graph per
   [memory-graph/README.md](../memory-graph/README.md) (run `seed_example.py` —
   11 checks — then write an instance seed from durable records).
10. `python3 setup/scripts/verify_stack.py` (full) → require
    `STACK: PROVEN`. `--quick` skips the two slow live-generation checks.
11. Optional: register the governance cron shapes (the nightly-consolidation
    skill carries its procedure; a release-watch monitor for the model stack
    is the same pattern pointed at a checker script).

## Troubleshooting

- **401 on checks 6/8**: the auth chain is `--api-key` → env `OMLX_API_KEY` →
  env `OMLX_LOCAL_API_KEY` → `key_env:` name in `~/.hermes/config.yaml` → that
  var in env or `~/.hermes/.env`. The key value is never printed.
- **Check 8 empty content with finish=length**: thinking models spend small
  budgets on the reasoning trace — the script already uses max_tokens 1024;
  raise it if a model thinks longer.
- **Check 4 disk FAIL**: free space, or cached-model SKIP logic.
- **Check 11 timeout**: cold model load — retry once, then inspect oMLX.
- **16GB tier**: Qwen4-35B-A3B does not fit (smallest MLX builds exceed the
  ~11.8 GiB Metal ceiling); Gemma 4 12B is the tier pick (per tiers.json notes).
