# Session Log

## Session: 2026-04-08
**Mode:** interactive
**Goal:** Project initialization
**Work Done:**
- Spec read and analyzed (spec.md)
- Codebase confirmed greenfield — no implementation exists
- Plan decomposed into 7 segments, 18 items
- Plan approved by user
**Handoff Notes:**
Ready for implementation. Start with Segment 1: Project Scaffolding.

---

## Session: 2026-04-08
**Mode:** autonomous + interactive
**Goal:** Begin implementation — Segments 1 and 2 (Project Scaffolding, Config & State Layer)
**Work Done:**
- Initialized git repository
- Segment 1 complete: `pyproject.toml`, `leonhard/__init__.py`, `leonhard.yaml`, `commands/README.md`
- Segment 2 complete: `leonhard/config.py` (YAML loader + validator), `leonhard/state/manager.py` (plan/project/log read-write)
- Added `.env` support: `python-dotenv` added as dependency, `load_dotenv()` called in `load_config()`, `.env` created with API key, `.gitignore` added to exclude `.env`
- `leonhard.yaml` restored to reference env var name; API key moved out of YAML
**Eval Results:**
- Segment 1: All 3 items PASS on first review
- Segment 2: config.py required one retry (validation gaps for model slot strings, api_key_env, commands_dir); state/manager.py required one retry (NameError from removed constant, CRLF fix). Both ultimately PASS.
**Deferred:**
- Segment 3: Tool Suite (filesystem, shell, git, web, registry)
- Segment 4: OpenRouter adapter
- Segment 5: Agent context builders + repo mapper
- Segment 6: Execution orchestrator
- Segment 7: REPL + built-in commands
**Issues Encountered:**
- API key was placed directly in `leonhard.yaml`; resolved by adding `.env` + `python-dotenv`
- `state/manager.py` had a regression after dead constant removal (NameError on `STATE_DIR`); fixed
**Handoff Notes:**
Resume with Segment 3. `python-dotenv` is a new dependency — run `pip install -e .` before continuing. `.env` holds the OpenRouter API key. Git repo initialized but no commits yet (all files staged).

---

## Session: 2026-04-08
**Mode:** autonomous
**Goal:** Implement Segments 3–5 (Tool Suite, OpenRouter Adapter, Agent Context Builders & Repo Mapper)
**Work Done:**
- Segment 3 complete: `leonhard/tools/filesystem.py`, `shell.py`, `git.py`, `web.py`, `registry.py`
- Segment 4 complete: `leonhard/adapters/openrouter.py` (chat completion, tool use, streaming, retry with backoff)
- Segment 5 complete: `leonhard/mapper/repo_map.py`, `leonhard/agents/coding.py`, `leonhard/agents/evaluator.py`
**Eval Results:**
- Segment 3: 2 items required fixes — `filesystem.py` (`search_files` relative_to bug), `web.py` (DDG multi-class regex + bot User-Agent). Both PASS after fixes.
- Segment 4: Required 1 retry — empty `choices` guard in `_parse_response`; pre-stream retry in `stream_chat`. PASS after fixes.
- Segment 5: `coding.py` and `evaluator.py` PASS first pass. `repo_map.py` required 3 retries: TOML `]` dep bug, false entry-point from docstring (resolved by rewording the docstring). PASS after fixes.
**Deferred:**
- Segment 6: Execution orchestrator (`orchestrator.py`)
- Segment 7: REPL + built-in commands (`cli.py` + commands)
**Issues Encountered:**
- `search_files`: `file_path.relative_to(project_dir)` raised `ValueError` with relative `project_dir`; fixed to `.resolve()`
- `web_search`: DDG multi-class attributes broke exact-string split; bot UA returned empty results; both fixed
- `openrouter.py`: Unguarded `choices[0]` on empty list; no retry on pre-stream 429/5xx; both fixed
- `repo_map.py`: Module docstring contained literal `if __name__ == "__main__"` text; resolved by rewording the docstring
**Handoff Notes:**
Resume with Segment 6 (orchestrator). All tools, adapter, agent builders, and repo mapper are in place. Wire them together per the `/run` loop spec.

---
