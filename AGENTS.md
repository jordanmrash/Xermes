# AGENTS.md — the agent contract

For any AI agent (Claude or other) pointed at this repo to run the bootstrap.

## Mission

Take a fresh Apple Silicon Mac to a proven local stack via
[setup/README.md](setup/README.md); then optionally adopt the governance layer
(skills, memory graph, lessons discipline).

## Reading order

This file → [README.md](README.md) → [setup/README.md](setup/README.md) →
[setup/tiers.json](setup/tiers.json) (canonical) → scripts as needed.

## Hard rules

1. Hardware decides the model. Never install a model above the detected tier;
   never override tier selection without the human's explicit say-so.
2. `setup/tiers.json` is canonical. Never hard-code or invent repo IDs, sizes,
   versions, or figures; quote the file.
3. Verify every step. The stack is only done when `verify_stack.py` prints
   `STACK: PROVEN`. A model that lists but does not generate is a failure (real
   handshake, never skipped).
4. Stop and ask the human: RAM < 16GB, disk below tier need, macOS < 15, any
   install needing elevated permissions, any step that fails twice.
5. Secrets never enter chat, files, or commits. oMLX keys stay in env/`.env`
   (or the `key_env` convention); the verify script never prints key values.
6. No `git push`, no commits to public repos, no publishing, without the
   human's explicit approval.
7. Report format: what ran, what passed/failed, with the actual output —
   evidence, not assertion.

## What this repo is NOT

It does not replace the official Hermes install docs (links in README); it adds
the local-model stack bootstrap + governance layer on top.
