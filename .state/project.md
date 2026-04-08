# Project State

## What This Project Is
Leonhard is a lightweight, model-agnostic agent harness that runs user-defined skill/command frameworks (like PDH) with swappable LLM backends via OpenRouter. It is a local CLI REPL tool written in Python 3.12+ that gives autonomous agents a fresh context window per plan item and an evaluator gate between each.

## Spec Reference
spec.md

## Current Status
Segments 1 and 2 complete. 5 of 7 segments remaining.

**Progress:** 5/18 items complete

## Architecture Decisions
- `.env` file used for API key storage; `python-dotenv` loads it automatically via `load_config()`. `leonhard.yaml` references the env var name (`OPENROUTER_API_KEY`), not the key itself.
- `StateManager` accepts an optional `state_dir` argument for testability; defaults to `Path(".state")`.
- `leonhard.yaml` is git-tracked; `.env` is gitignored.

## Active Work
None — session ended after Segment 2.

## Known Issues
None.

## What's Next
Segment 3: Tool Suite
- `leonhard/tools/filesystem.py` — `read_file`, `write_file`, `edit_file`, `list_directory`, `search_files` with project-directory sandboxing
- `leonhard/tools/shell.py` — `bash` execution sandboxed to project directory
- `leonhard/tools/git.py` — `git_commit`, `git_status`, `git_diff`
- `leonhard/tools/web.py` — `http_request` and `web_search` (using a free search API)
- `leonhard/tools/registry.py` — tool dispatch: maps tool names to implementations, generates JSON schema for LLM tool use

Run `pip install -e .` first if dependencies haven't been installed yet.

## Do Not
