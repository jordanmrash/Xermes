# oMLX per-model settings — guidance (figures from setup/tiers.json)

## (a) Recommended per-model settings (from tiers.json `omlx_model_settings`)

Source: proven live settings on the 128GB Apple M4 Max host (oMLX 0.8.5, re-verified on oMLX 0.8.9 2026-12-29, ~/.omlx/model_settings.json); apply via the oMLX admin dashboard.

| Model (basename) | max_context_window | temperature | top_p | top_k |
|---|---|---|---|---|
| Qwen4-35B-A3B-oQ6e-mtp | 1048576 | 1.0 | 0.95 | 20 |
| Inkling-2-Mini-oQ4e-mtp | 262144 | 1.0 | 0.95 | 20 |
| Qwen3.8-Flash-Next-oQ4e-mtp | 262144 | 1.0 | 0.95 | 20 |

Caveat (16gb tier): No verified oMLX settings for the 16gb-tier model yet — use oMLX defaults until measured on real 16GB hardware.

## (b) SSD n-gram offload guidance

Enable SSD N-gram Offload when a model's resident footprint would exceed practical in-RAM headroom. From tiers.json:

| Tier | Main repo | Resident GB | SSD offload recommended |
|---|---|---|---|
| 16gb | mlx-community/gemma-4-12B-it-4bit | 9 | no (not listed; not recommended) |
| 24gb | mlx-community/Qwen4-35B-A3B-oQ3e-mtp | 17 | no (SSD streaming of the 20.5B PLE table) |
| 32gb | mlx-community/Qwen4-35B-A3B-oQ4e-mtp | 24.7 | no |
| 48gb | mlx-community/Qwen4-35B-A3B-oQ6e-mtp | 30.8 | yes |
| 64gb | mlx-community/Qwen4-35B-A3B-oQ6e-mtp | 30.8 | yes |
| 128gb | mlx-community/Qwen4-35B-A3B-oQ6e-mtp | 30.1 (measured) | yes |

Team tier (64gb, 128gb): main + worker Inkling-2-Mini-oQ4e-mtp (15.7 GB resident); ~46GB resident with offload.

## (c) localhost API key note

oMLX serves an OpenAI+Anthropic-compatible API on http://127.0.0.1:8000/v1. A Bearer key is required as an API key unless localhost verification is off. Configure the key in oMLX admin → global settings.

## (d) How to apply

Apply per-model settings via the oMLX admin dashboard at http://127.0.0.1:8000/admin.

## (e) Optional: DFlash2 speculative decoding (128gb tier, oMLX 0.8.9+)

Measured +13-44% decode speedup on the Qwen4 main model, lossless (output-identical generations verified). oMLX 0.8.9 supports DFlash2 natively for the Qwen4 family and Muse-Glimmer (batched drafter).

1. Fetch the drafter (small, ~1.1 GB): `hf download incoai/Qwen4-35B-A3B-DFlash2`
2. Move/copy it into `~/.omlx/drafts/Qwen4-35B-A3B-DFlash2` — **not** under `~/.omlx/models/`. oMLX discovers `models/` as loadable models; a draft model parked there shows up as a broken model entry and fails to load standalone.
3. Per-model settings for `Qwen4-35B-A3B-oQ6e-mtp` (admin dashboard or API):
   - `dflash_enabled`: true
   - `dflash_draft_model`: absolute path to the drafts/ folder
   - `mtp_enabled`: false (DFlash2 and MTP are mutually exclusive; keep one)
4. Reload the model. Verify from the server log: a "DFlash drafter attached" line for the model.
5. **Warm-up pitfall:** the first 1-2 generations after a reload (5 after a cache deep-reset) run cold — PLE/drafter components stream from SSD. Measured 73-92 tok/s cold vs ~195 warm on identical probes. Discard warm-up generations before benchmarking or judging.

Revert: `dflash_enabled: false` + `mtp_enabled: true`, reload.
