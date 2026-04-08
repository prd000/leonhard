# Work Plan

**Source:** spec.md
**Generated:** 2026-04-08
**Last evaluated:** --

## Segment 1: Project Scaffolding
- [ ] Create `pyproject.toml` with dependencies (pyyaml, httpx, rich), entry point, and Python 3.12+ requirement
- [ ] Create `leonhard/__init__.py` and `leonhard.yaml` default config file
- [ ] Create `commands/` directory with a placeholder readme

## Segment 2: Config & State Layer
- [ ] `leonhard/config.py` — load and validate `leonhard.yaml` (two model slots, API key env, token limits, retry count, commands dir)
- [ ] `leonhard/state/manager.py` — read/write `.state/project.md`, `.state/plan.md`, `.state/log.md`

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
