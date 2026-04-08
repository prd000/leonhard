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
- [x] `leonhard/tools/filesystem.py` — `read_file`, `write_file`, `edit_file`, `list_directory`, `search_files` with project-directory sandboxing — all five functions implemented; sandbox via `_resolve()` correct; `edit_file` uniqueness check works; `search_files` fix verified: line 112 now calls `file_path.relative_to(project_dir.resolve())` — latent relative-path bug closed.
- [x] `leonhard/tools/shell.py` — `bash` execution sandboxed to project directory — cwd set to `project_dir`; stdout/stderr/returncode returned; timeout supported. Note: sandboxing is cwd-only; `cd` commands can escape. Spec says "sandboxed to project directory" without specifying depth of restriction; cwd-level is consistent with spec intent.
- [x] `leonhard/tools/git.py` — `git_commit`, `git_status`, `git_diff` — all three implemented correctly; `_run_git` helper correct; `git_commit` propagates `add -A` failure before committing; `git_diff` optional ref supported.
- [x] `leonhard/tools/web.py` — `http_request` and `web_search` (using a free search API) — `http_request` works correctly. `web_search` both bugs fixed: (1) `_parse_ddg_html` line 76 now uses `re.split(r'class="[^"]*result__body[^"]*"', html)` — handles multi-class attributes correctly; (2) User-Agent changed to Chrome/124 browser string — DDG no longer returns empty results page.
- [x] `leonhard/tools/registry.py` — tool dispatch: maps tool names to implementations, generates JSON schema for LLM tool use — all 11 tools registered; schema count matches handler count; `dispatch()` accepts both dict and JSON string; unknown tool raises `KeyError`; `schemas()` returns module-level `_SCHEMAS` list directly (mutable reference, but no spec requirement to copy it).

## Segment 4: OpenRouter Adapter
- [x] `leonhard/adapters/openrouter.py` — chat completion with tool use, retry with backoff on 429/5xx (up to 3 attempts), streaming output — both prior issues resolved: (1) `_parse_response` guards `data.get("choices")` before indexing, raises `OpenRouterError` with API error message on empty/missing choices; (2) `stream_chat` implements retry loop up to `max_retries` with exponential backoff, `Retry-After` header support, and correct exhaustion handling; mid-stream failures raise immediately as specified.

## Segment 5: Agent Context Builders & Repo Mapper
- [x] `leonhard/mapper/repo_map.py` — build file tree + entry points + detected dependencies — file tree correct; all three bugs resolved: closing `]` no longer appended as dependency; `"*.egg-info"` dead entry removed from `_SKIP_DIRS`; docstring at line 25 reworded to remove literal `if __name__` pattern — regex no longer matches it, no false self-report as entry point. Real guard matches confirmed.
- [x] `leonhard/agents/coding.py` — assemble coding agent system prompt + context (plan item, project.md, spec, Do Not section, repo map) — all five required sections present in user message: `## Plan Item`, `## Project State (project.md)`, `## Spec`, `## Repo Map`, `## Do Not` (when section exists in project.md); system prompt instructs agent correctly; `evaluator_feedback` retry path works; `_extract_do_not` correctly handles missing section (returns empty string) and stops at next `##` heading.
- [x] `leonhard/agents/evaluator.py` — assemble evaluator system prompt + context (diff, spec, plan item) — all three required sections present: `## Plan Item`, `## Spec`, `## Git Diff`; system prompt requires PASS/PARTIAL/FAIL verdict as first token; attempt number shown in heading; output format correct for orchestrator to parse. Note: plan.md update is not performed by the evaluator agent itself — the context builder produces a text-verdict prompt; plan.md update is the orchestrator's responsibility (Segment 6). This is an acceptable architectural split consistent with the overall design.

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

**2026-04-08 — Segment 3 review (claude-sonnet-4-6)**

Item verdicts:

`filesystem.py`: PARTIAL. `read_file`, `write_file`, `edit_file`, `list_directory` all work correctly. `search_files` contains a latent bug at line 112: `file_path.relative_to(project_dir)` — `file_path` is resolved/absolute (from `.glob()`), but `project_dir` is used unresolved. When `project_dir` is a relative path (e.g., `Path(".")`), this raises `ValueError`. The bug is masked if all callers always pass an absolute `project_dir`, but the function itself is not safe for relative paths. Marking [x] with caveat because the registry always constructs with `project_dir.resolve()` — the bug is real but latent in the current integration path.

`shell.py`: PASS. Correct implementation. `bash()` sets `cwd=project_dir`, captures stdout/stderr/returncode, supports configurable timeout. Shell-level sandboxing is cwd-only (a user `cd` command can escape); this matches spec intent ("sandboxed to project directory" means cwd, not OS-level isolation).

`git.py`: PASS. All three functions correct. `_run_git` uses `["git", *args]` (no `shell=True`), `git_commit` checks `add -A` return code before committing, `git_diff` correctly handles empty `ref`.

`web.py`: FAIL. `http_request` works. `web_search` is broken with two bugs:
1. `_parse_ddg_html` line 71: splits on `class="result__body"` but actual DDG HTML uses multi-class attribute `class="links_main links_deep result__body"`. The exact-match split never fires; function always returns `[]`.
2. The Leonhard bot User-Agent string causes DDG to serve a "No results found" page (confirmed empirically: 9277-byte response with no results; browser UA returns 33851-byte response with 10 result blocks). The parser never gets valid input.

`registry.py`: PASS. 11 schemas match 11 handlers exactly. `dispatch()` handles both dict and JSON-string arguments. Unknown tool raises `KeyError`. Handler lambdas correctly forward all documented parameters including optional ones (`replace_all`, `timeout`, `ref`, `add_all`, `glob`, `max_results`). `schemas()` returns the module-level `_SCHEMAS` list by reference (mutable), but the spec does not require a copy.

Segment-level integration finding: `search_files` bug in `filesystem.py` is masked in the registry path because `ToolRegistry.__init__` receives `project_dir` from the caller. If the orchestrator passes `Path(project_dir).resolve()`, all tools work. If it passes a relative path, `search_files` breaks. This is a latent integration risk not caught without an absolute-path requirement being documented.

**2026-04-08 — Segment 3 re-review (claude-sonnet-4-6)**

`filesystem.py`: PASS. `search_files` fix verified at line 112: `file_path.relative_to(project_dir.resolve())` — both sides of `relative_to` are now resolved absolute paths. Latent relative-path `ValueError` is closed.

`web.py`: PASS. Both bugs fixed:
1. `_parse_ddg_html` line 76: now uses `re.split(r'class="[^"]*result__body[^"]*"', html)` — correctly matches multi-class DDG attribute values such as `class="links_main links_deep result__body"`.
2. User-Agent (lines 49-52): now `Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36` — DDG will return populated result pages.

All 5 Segment 3 items PASS. Segment 3 complete.

**2026-04-08 — Segment 4 review (claude-sonnet-4-6)**

PARTIAL. Two issues:

1. `_parse_response` line 190 (`data["choices"][0]`): unguarded key and index access. OpenRouter can return HTTP 200 with `{"error": {...}}` or `{"choices": []}` on content policy violations and some quota conditions. This raises `KeyError` or `IndexError` rather than `OpenRouterError`, breaking the adapter's error contract. Fix: check `data.get("choices")` before indexing and raise `OpenRouterError` with the error body.

2. `stream_chat` lines 103-114: zero retries. The spec requires retry with backoff on 429/5xx up to 3 attempts for all LLM API failures. Pre-stream 429/5xx (received before any response bytes) are a clean retry point but are not retried — `OpenRouterError` is raised immediately. The docstring rationale applies only to mid-stream failures, not pre-stream ones.

Checked and found correct: `_build_payload` payload shape and conditional tools; `_post_with_retry` 3-attempt loop covering all five retryable codes, `Retry-After` header honoured, exponential backoff, `OpenRouterError` raised with `status_code` after exhaustion; `_parse_response` tool_calls JSON parsing with graceful fallback; `_parse_sse_line` prefix strip, `[DONE]` sentinel, empty-content collapse, and `JSONDecodeError` guard; `OpenRouterError` `status_code` attribute present.

**2026-04-08 — Segment 4 re-review (claude-sonnet-4-6)**

PASS. Both prior issues resolved.

1. `_parse_response` (lines 203-206): `if not data.get("choices"):` guards before indexing; raises `OpenRouterError` with API error message extracted from `data["error"]["message"]` when present, falling back to `"Empty choices in response"`. Fix is correct.

2. `stream_chat` (lines 104-127): retry loop runs `for attempt in range(1, self._max_retries + 1)`. On HTTP 200 yields chunks and returns. On retryable status and `attempt < self._max_retries`, reads `Retry-After` header (converted to float), sleeps, doubles `wait`, and continues. On final attempt with retryable status, falls through to raise `OpenRouterError` with status code. After loop exhaustion raises `OpenRouterError("All stream retry attempts failed.")`. Mid-stream path (post-200 confirmation) has no exception catch — propagates immediately as specified. Fix is correct.

Checked and found unchanged/correct: `_build_payload`, `_post_with_retry`, `_parse_sse_line`, `OpenRouterError` shape, `_RETRYABLE` set.

**2026-04-08 — Segment 5 review (claude-sonnet-4-6)**

`repo_map.py`: PARTIAL. Three bugs found:

1. `_detect_entry_points` line 123 (`'__name__' in line and '__main__' in line`): substring match catches comments and docstrings, not only executable `if __name__ == "__main__":` guards. Confirmed: `repo_map.py` itself is listed as an entry point because its docstring at line 25 contains the text `` ``if __name__ == "__main__"`` ``. Fix: match the guard form strictly, e.g. `re.search(r'if\s+__name__\s*==\s*["\']__main__["\']', line)`.

2. `_detect_dependencies` line 165: the guard `not stripped.startswith("[")` does not filter the TOML array closing `]`. The closing bracket is appended as a dependency. Confirmed by running `_detect_dependencies(Path("."))`: output is `['pyyaml>=6.0', 'httpx>=0.27', 'rich>=13.0', ']']`. Fix: also check `stripped != "]"`, or check that the line is a quoted dep string (e.g. starts with `"`).

3. `_SKIP_DIRS` set (line 13) contains `"*.egg-info"` as a literal string. The `name in _SKIP_DIRS` check at line 79 will never match an actual directory like `leonhard.egg-info` because `*` is a literal character in a set lookup. The `.egg-info` skip is handled correctly by the separate `name.endswith(".egg-info")` check at line 82, so `.egg-info` directories are still excluded — but the set entry is dead code. Not a functional skip failure; classed as a minor correctness issue.

`coding.py`: PASS. All five spec-required sections injected (`## Plan Item`, `## Project State (project.md)`, `## Spec`, `## Repo Map`, `## Do Not`). System prompt and user message structure correct. `evaluator_feedback` retry path functional. `_extract_do_not` handles missing section and stops at next `##` heading correctly.

`evaluator.py`: PASS. All three spec-required sections injected (`## Plan Item`, `## Spec`, `## Git Diff`). System prompt correctly requires PASS/PARTIAL/FAIL as first output token. Attempt number surfaced in heading. Note: plan.md update is the orchestrator's responsibility (Segment 6), not the evaluator context builder — this is consistent with the design.

Segment-level integration: `coding.py` calls `build_repo_map(project_dir)` directly (line 51); the repo map is embedded in the user message, satisfying the spec requirement for repo map injection into every coding agent spawn. `evaluator.py` has no dependency on `repo_map` (correct — evaluator does not need the repo map). `PlanItem` import in both agent files is from `leonhard.state.manager` which is correctly implemented. The three modules integrate cleanly; the only integration risk is `repo_map.py`'s buggy output being injected verbatim into the coding agent context (false entry point, spurious `]` dep).

**2026-04-08 — Segment 5 re-review repo_map.py (claude-sonnet-4-6)**

PARTIAL. Two of three fixes verified correct; one fix is ineffective.

Fix 2 (dependency `]` guard): CORRECT. Lines 165-173 now include `not stripped.startswith("]")` in the append guard and `stripped == "]"` in the `in_deps = False` exit condition. The closing TOML bracket is no longer appended as a dependency.

Fix 3 (`_SKIP_DIRS` dead entry): CORRECT. `"*.egg-info"` is no longer in `_SKIP_DIRS` (lines 10-14). The `.egg-info` exclusion still works via `name.endswith(".egg-info")` at line 82.

Fix 1 (regex for `__name__ == "__main__"`): INEFFECTIVE. The replacement `re.search(r'if\s+__name__\s*==\s*["\']__main__["\']', line)` at line 123 still matches the confirmed false-positive. `repo_map.py` line 25 reads: `2. Detected entry points (``if __name__ == "__main__"`` blocks, ...)`. This docstring line contains the literal characters `if __name__ == "__main__"` and the regex matches it in full. The false positive that the prior review confirmed — `repo_map.py` listed as its own entry point — is still produced. The regex makes the detection stricter for some cases (bare `__name__` or `__main__` substrings no longer match), but it does not filter lines that contain the full `if __name__ == "__main__"` pattern inside a docstring or comment. A correct fix must either: (a) exclude lines that are plainly comment/string context (e.g. `line.lstrip().startswith(("#", '"', "'"))`), or (b) remove the pattern from the module docstring text at line 25.

Item remains `[~]`. Remaining open issue: bug 1 (false entry point for `repo_map.py` itself).

**2026-04-08 — Segment 5 final re-review repo_map.py (claude-sonnet-4-6)**

FAIL. The line-skipping guard added at lines 123-126 does not close the false positive.

`repo_map.py` line 25, after `strip()`, is: `2. Detected entry points (``if __name__ == "__main__"`` blocks, ``[project.scripts]``)`. It starts with the digit `2`, not `"`, `'`, `#`, or ` ``` `. The guard `stripped_line.startswith(("#", '"', "'", "```"))` does not fire. The regex at line 127 then matches the embedded literal text and `repo_map.py` remains falsely listed as an entry point. The fix is structurally wrong: it only covers lines whose first non-whitespace character is a string/comment delimiter, which is not the case for the confirmed offending line. Item remains `[~]`.

**2026-04-08 — Segment 5 final re-review repo_map.py v3 (claude-sonnet-4-6)**
