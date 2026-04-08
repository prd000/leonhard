# Project State

## What This Project Is
Leonhard is a lightweight, model-agnostic agent harness that runs user-defined skill/command frameworks (like PDH) with swappable LLM backends via OpenRouter. It is a local CLI REPL tool written in Python 3.12+ that gives autonomous agents a fresh context window per plan item and an evaluator gate between each.

## Spec Reference
spec.md

## Current Status
Segments 1–5 complete. 2 of 7 segments remaining.

**Progress:** 14/18 items complete (all 14 through Segment 5 are `[x]`)

## Architecture Decisions
- `.env` file used for API key storage; `python-dotenv` loads it automatically via `load_config()`. `leonhard.yaml` references the env var name (`OPENROUTER_API_KEY`), not the key itself.
- `StateManager` accepts an optional `state_dir` argument for testability; defaults to `Path(".state")`.
- `leonhard.yaml` is git-tracked; `.env` is gitignored.
- `ToolRegistry` is constructed with an absolute `project_dir` path; all tool sandboxing is cwd-level (consistent with spec intent).
- Evaluator plan.md updates are the orchestrator's responsibility, not the evaluator context builder's — clean separation of concerns.

## Active Work
None — session ended after Segment 5.

## Known Issues
None.

## What's Next
Segment 6: Execution Orchestrator
- `leonhard/orchestrator.py` — full `/run` loop: find next `[ ]` item → spawn coding agent → spawn evaluator → pass/fail/retry (3 max, then `[!]`) → auto-commit → update state → next item

Segment 7: REPL & Built-in Commands
- `leonhard/cli.py` — interactive REPL (`python -m leonhard`), command parsing, user-defined command discovery from `commands/*.md`
- Built-in commands: `/init`, `/run`, `/resume`, `/checkpoint`, `/eval`, `/plan`, `/config`, `/status`, `/help`, `/quit`

## Do Not
