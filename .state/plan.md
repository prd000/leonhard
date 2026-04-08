# Work Plan

**Source:** spec.md
**Generated:** 2026-04-08
**Last evaluated:** 2026-04-08

## Segment 1: Project Scaffolding
- [x] Create `pyproject.toml` with dependencies (pyyaml, httpx, rich), entry point, and Python 3.12+ requirement — all three deps present with correct version floors; entry point `leonhard.cli:main` correct; `requires-python = ">=3.12"` correct
- [x] Create `leonhard/__init__.py` and `leonhard.yaml` default config file — `__init__.py` exists; `leonhard.yaml` matches spec schema exactly (two model slots, api_key_env, max_context_tokens, max_retries, commands_dir)
- [x] Create `commands/` directory with a placeholder readme — `commands/README.md` present, explains user-defined command usage

## Segment 2: Config & State Layer
- [x] `leonhard/config.py` — load and validate `leonhard.yaml` (two model slots, API key env, token limits, retry count, commands dir) — all validation gaps fixed: `models.coding_agent`, `models.evaluator_agent`, `openrouter.api_key_env` validated as non-empty strings when present; `commands_dir` validated as string when present; all six keys load with correct defaults; `api_key` property correctly raises on missing env var. No tests exist but spec does not require them at this layer.
- [x] `leonhard/state/manager.py` — read/write `.state/project.md`, `.state/plan.md`, `.state/log.md` — `__init__` default uses `Path(".state")` directly (no `STATE_DIR` reference); all read/write methods correct; `parse_plan_items()` records 0-based `line_index`; `next_pending_item()` returns first pending or None; `update_item_status()` preserves CRLF line endings correctly; `append_log()` writes `## YYYY-MM-DD HH:MM UTC` heading; `init_state()` is idempotent for log file.

## Segment 3: Tool Suite
- [ ] `leonhard/tools/filesystem.py` — `read_file`, `write_file`, `edit_file`, `list_directory`, `search_files` with project-directory sandboxing
- [ ] `leonhard/tools/shell.py` — `bash` execution sandboxed to project directory
- [ ] `leonhard/tools/git.py` — `git_commit`, `git_status`, `git_diff`
- [ ] `leonhard/tools/web.py` — `http_request` and `web_search` (using a free search API)
- [ ] `leonhard/tools/registry.py` — tool dispatch: maps tool names to implementations, generates JSON schema for LLM tool use

## Segment 4: OpenRouter Adapter
- [ ] `leonhard/adapters/openrouter.py` — chat completion with tool use, retry with backoff on 429/5xx (up to 3 attempts), streaming output

## Segment 5: Agent Context Builders & Repo Mapper
- [ ] `leonhard/mapper/repo_map.py` — build file tree + entry points + detected dependencies
- [ ] `leonhard/agents/coding.py` — assemble coding agent system prompt + context (plan item, project.md, spec, Do Not section, repo map)
- [ ] `leonhard/agents/evaluator.py` — assemble evaluator system prompt + context (diff, spec, plan item)

## Segment 6: Execution Orchestrator
- [ ] `leonhard/orchestrator.py` — full `/run` loop: find next `[ ]` item → spawn coding agent → spawn evaluator → pass/fail/retry (3 max, then `[!]`) → auto-commit → update state → next item

## Segment 7: REPL & Built-in Commands
- [ ] `leonhard/cli.py` — interactive REPL (`python -m leonhard`), command parsing, user-defined command discovery from `commands/*.md`
- [ ] Built-in commands: `/init`, `/run`, `/resume`, `/checkpoint`, `/eval`, `/plan`, `/config`, `/status`, `/help`, `/quit`

## Evaluator Notes

**2026-04-08 — Segment 1 item-level review (claude-sonnet-4-6)**

All three Segment 1 items passed. Checked:
- `pyproject.toml`: deps pyyaml, httpx, rich all present with version floors; entry point `leonhard.cli:main` matches spec; `requires-python = ">=3.12"` correct; setuptools package discovery scoped to `leonhard*`.
- `leonhard/__init__.py`: exists, contains version string.
- `leonhard.yaml`: all six schema keys from spec present (`models.coding_agent`, `models.evaluator_agent`, `openrouter.api_key_env`, `context.max_context_tokens`, `execution.max_retries`, `commands_dir`) with correct structure and spec-matching default values.
- `commands/README.md`: exists, describes user-defined command usage accurately.

**2026-04-08 — Segment 2 item-level review (claude-sonnet-4-6)**

`config.py`: PARTIAL. All six keys parse correctly with correct defaults. `api_key` property correctly reads from env and raises `ValueError` if unset. `_validate()` is incomplete: it checks that `models` is a dict but does not validate the string values of `models.coding_agent` or `models.evaluator_agent` (empty strings pass). `openrouter.api_key_env` and `commands_dir` receive no validation at all. `int()` conversion on `max_context_tokens`/`max_retries` is called after type-check in `_validate()`, which is correct but fragile for float YAML values. No tests exist.

`state/manager.py`: PASS. All specified methods implemented correctly. `_ITEM_RE` matches all four status markers. `parse_plan_items()` records `line_index` (0-based). `next_pending_item()` returns first pending item or None. `update_item_status()` rewrites the correct line in-place. `append_log()` writes `## YYYY-MM-DD HH:MM UTC` heading before entry. `init_state()` is idempotent (does not overwrite existing log). Module-level `STATE_DIR`/`PROJECT_FILE`/`PLAN_FILE`/`LOG_FILE` constants are dead code. `update_item_status()` unconditionally writes `\n` line endings, which may corrupt CRLF files on Windows (spec requires cross-platform support).

**2026-04-08 — Segment 2 re-review (claude-sonnet-4-6)**

`config.py`: PASS. All validation gaps from prior review are fixed. `models.coding_agent` and `models.evaluator_agent` validated as non-empty strings when present (lines 98-103). `openrouter.api_key_env` validated as non-empty string when present (lines 106-111). `commands_dir` validated as string when present (lines 113-115). `commands_dir` empty-string case is not rejected, but spec only requires it to be a string. Float YAML values for `max_context_tokens`/`max_retries` are correctly rejected by the `isinstance(..., int)` check before `int()` conversion is reached.

`state/manager.py`: FAIL — regression introduced. Dead constants `STATE_DIR`, `PROJECT_FILE`, `PLAN_FILE`, `LOG_FILE` were removed (correct), but `StateManager.__init__` line 28 still contains `self._dir = STATE_DIR` in the `else` branch. `STATE_DIR` is now undefined. Any call to `StateManager()` with no argument raises `NameError: name 'STATE_DIR' is not defined`. The CRLF fix itself (lines 102-114) is correct and complete. The `state/manager.py` item is being reverted to `[ ]` pending the NameError fix.

**2026-04-08 — Segment 2 state/manager.py re-review after NameError fix (claude-sonnet-4-6)**

`state/manager.py`: PASS. `StateManager.__init__` line 28 now uses `Path(".state")` directly — no reference to `STATE_DIR` anywhere in the module. All nine specified behaviors verified: read/write for each of the three state files, `parse_plan_items()`, `next_pending_item()`, `update_item_status()` with CRLF preservation, `append_log()`, and `init_state()`. Item marked [x].
