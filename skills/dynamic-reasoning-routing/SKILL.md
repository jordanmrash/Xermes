---
name: dynamic-reasoning-routing
description: "Route reasoning effort for local-team/delegation tasks."
version: 1.0.0
author: "Hermes Agent (for Jordan Rash)"
license: MIT
metadata:
  hermes:
    tags: [local-ai, delegation, reasoning, orchestration, mcp]
    related_skills: [hermes-agent]
---

# Dynamic Reasoning-Effort Routing (local model team)

A standing policy that maps *task difficulty* to an explicit reasoning-effort
level and a target model, so a multi-model local stack is used deliberately
instead of every call inheriting one default. The concrete model names below
are this host's stack (oMLX-served Qwen4-35B-A3B (the host's large model since 2026-12; previously Qwen 3.8 27B) + Inkling 2 Mini via an
omlx-team MCP server); the routing *shape* is portable to any strong/weak
model pair.

## When to Use
- Before any reviewer/specialist consult call into the local model team (MCP).
- Before any `delegate_task` spawn for coding/rendering/repo work.
- Whenever the user mentions a reasoning level (`/reasoning`, "use low/xhigh
  reasoning").

**Coding default:** local coding work routes to a coding-CLI delegation skill
(e.g. OpenCode). This skill governs reasoning levels for team consults and
`delegate_task` spawns only — it does not pick the coding tool.

## 1. User override — always wins
If the user's prompt specifies a level ("/reasoning xhigh", "use low
reasoning"), honor that exact level. Never substitute the auto-routing below.

## 2. Auto-routing (when the user specifies no level)
Pick (level, model) per task:

| Level | Route to | When |
|---|---|---|
| `none` / `low` — fast execution | the small/fast model | Boilerplate scaffolding, HTML/CSS layout, DOM/UI wiring, 3D scene/prop assembly, file formatting, straightforward edits, or concise well-specified prompts where the implementation path is unambiguous. |
| `medium` — balanced default | the large model; small model only for complex multi-requirement tasks | Multi-file refactoring, custom shaders, coordinate/camera math, moderate-complexity logic, or prompts with multiple interacting requirements. |
| `xhigh` — deep reasoning | the large model **only** | Ambiguous or under-specified architectural prompts requiring design decomposition, tricky root-cause debugging, failed shader/render recovery, or end-to-end code audits where subtle state/math bugs would break execution. Use xhigh for architecture/planning of large builds and for bugs that survive two attempts. |

Never route `xhigh` to the small model — it has no meaningful top tier.

## 3. Host-specific failure modes are part of the policy
Measure, then encode. On this host, the *large* model's MCP path was observed
to time out (300 s) or return empty for big requests despite completing
server-side, so the proven fallback is: route builds and audits to the small
model at `low` and audit results mechanically (grep IDs/selectors, balance
script tags, check shader uniforms, verify via screenshots). Re-test the large
model only with a small (<4k-token) prompt; if it fails again, keep the
fallback for the session. Corollaries learned the same way:

- A hard `xhigh` prompt can exceed the MCP client timeout while the request is
  still in flight server-side — poll the server log for the completion line
  (tokens, finish_reason) instead of treating the timeout as failure. If a
  genuinely hard prompt ends `finish_reason=length`, re-issue with an explicit
  larger thinking budget, not the level default.
- After a gateway restart, verify the MCP server process was actually restarted
  (`ps -eo pid,lstart,command | grep <server>`) — a stale pre-restart process
  keeps serving the old code.

## 4. How to apply
- **MCP team tools:** pass the level in the `reasoning_effort` parameter
  (`"none" | "low" | "medium" | "xhigh"`; omit = server default).
- **delegate_task children:** name the level + target model in the task's
  `context` string so the child follows the same tier.
- **Main agent turns:** driven by `agent.reasoning_effort` +
  `agent.reasoning_overrides` (per-model map) in the agent config; an
  OpenAI-compat wire sends `reasoning_effort` top-level to the server.

## 5. Compatibility guards (enforce in the server — don't re-implement per call)
- If a level is schema-valid but the model's chat template rejects it (e.g.
  `"high"` on some Qwen builds), normalize it server-side before building the
  payload; verify every level on the wire after changes.
- If a small model's template ignores `"none"` (thinking cannot be disabled),
  auto-degrade `none` → `low` and retry once on a thinking-off 400.

## 6. Where it lives (host adaptation)
- The routing guards live in the MCP server file itself, so every client
  (agent + any desktop app sharing the server) gets identical behavior — edit
  once, all clients update.
- The (level, model) table above is a policy statement; the server + agent
  config enforce it.
