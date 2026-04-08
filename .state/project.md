# Project State

## What This Project Is
Leonhard is a lightweight, model-agnostic agent harness that runs user-defined skill/command frameworks (like PDH) with swappable LLM backends via OpenRouter. It is a local CLI REPL tool written in Python 3.12+ that gives autonomous agents a fresh context window per plan item and an evaluator gate between each.

## Spec Reference
spec.md

## Current Status
All 7 segments complete. Project implementation done.

**Progress:** 18/18 items complete

## Architecture Decisions
- `.env` file used for API key storage; `python-dotenv` loads it automatically via `load_config()`. `leonhard.yaml` references the env var name (`OPENROUTER_API_KEY`), not the key itself.
- `StateManager` accepts an optional `state_dir` argument for testability; defaults to `Path(".state")`.
- `leonhard.yaml` is git-tracked; `.env` is gitignored.
- `ToolRegistry` is constructed with an absolute `project_dir` path; all tool sandboxing is cwd-level (consistent with spec intent).
- Evaluator plan.md updates are the orchestrator's responsibility, not the evaluator context builder's — clean separation of concerns.

## Active Work
None.

## Known Issues
None.

## What's Next
Plan complete.

## Do Not
