# Leonhard - Spec

## Vision

Leonhard is a lightweight, model-agnostic agent harness that runs user-defined skill/command frameworks (like PDH) with swappable LLM backends via OpenRouter. It exists because the current runtime (Claude Code) locks users to a single model provider and offers no control over context window lifecycle for long-running autonomous agents.

## Users

| User Type | Goal |
|---|---|
| Developer | Run autonomous agent workflows against their local codebase using any LLM backend, with persistent state and context management |

Single user, local CLI tool. Cross-platform (Windows, macOS, Linux). The developer both authors skills and runs them.

## Capabilities

### Model Routing

- Two model slots: `coding_agent` and `evaluator_agent`, each independently configurable
- Models configured in `leonhard.yaml`; CLI `/config` command updates the config file
- All LLM calls go through OpenRouter API
- Each model slot has an adapter implementing a shared interface (chat completion with tool use)

### Slash Command System

- Interactive REPL-style CLI — user types `/init`, `/run`, `/eval`, etc.
- Commands discovered from a `commands/` directory at startup
- Command invocation loads the corresponding markdown file as system prompt + context injection
- Commands can accept arguments (text after the command name, passed as context)
- Commands can spawn subagents (evaluator, scout)

### Execution Loop (`/run`)

- The harness reads `plan.md`, finds the next uncompleted item
- Spins up a **fresh coding agent context** for that single item
- The coding agent receives: the plan item, `project.md` for orientation, the spec for reference, the "Do Not" section, and the repo map
- The coding agent implements the item using its tools
- When complete, the harness spins up a **fresh evaluator context** to review the work
- Evaluator reviews the diff, checks against spec, updates `plan.md`
- If pass: harness moves to the next item (fresh context again)
- If fail: harness spins up a fresh coding agent context with the evaluator's feedback to fix
- After 3 failures: flag `[!]` and move on
- **Every plan item gets a clean context window** — no accumulated history across items
- `project.md` and `log.md` updated after each completed item

### Codebase Exploration (Subagent)

- The coding agent can spawn a read-only scout subagent for deep codebase exploration
- Scout runs in its own context, returns a structured summary
- Keeps the coding agent's context focused on implementation

### Repo Mapping

- At `/init` and `/run` start, build a project map (file tree, key entry points, dependencies)
- Map is injected into every coding agent spawn as orientation context
- Scout subagent available for deeper exploration on demand

### Tool Suite

- `read_file` — read file contents
- `write_file` — create/overwrite a file
- `edit_file` — patch a file (old_string/new_string replacement, matching Claude Code's Edit tool)
- `list_directory` — list directory contents
- `search_files` — search file contents (grep-style)
- `bash` — execute shell commands
- `http_request` — make HTTP requests (fetch docs, read GitHub files)
- `web_search` — search the web (find library documentation)
- `git_commit` — commit staged changes
- `git_status` — show working tree status
- `git_diff` — show changes
- All file operations sandboxed to the project directory
- Shell commands sandboxed to project directory

### Git Integration

- Git tools available to the coding agent (`git_commit`, `git_status`, `git_diff`)
- Auto-commit after each plan item passes evaluation
- Everything else (branching, merging, remotes) is the developer's choice via bash

### State Management

- Same `.state/` file structure as PDH: `project.md`, `plan.md`, `log.md`
- `project.md` rewritten after each completed plan item
- `log.md` appended after each item
- Manual recovery: if interrupted, user reruns and the harness picks up from the first uncompleted `[ ]` item

## Technical Design

**Stack:**
- Language: Python 3.12+
- Config: YAML (`leonhard.yaml`)
- LLM API: OpenRouter (HTTP)
- State: Markdown files (`.state/project.md`, `.state/plan.md`, `.state/log.md`)
- Distribution: Git clone

**Project Structure:**
```
leonhard/
├── leonhard/
│   ├── __init__.py
│   ├── cli.py              # REPL entry point
│   ├── config.py           # YAML config loading
│   ├── orchestrator.py     # Agent spawn loop
│   ├── adapters/
│   │   └── openrouter.py   # OpenRouter API adapter
│   ├── agents/
│   │   ├── coding.py       # Coding agent context builder
│   │   └── evaluator.py    # Evaluator agent context builder
│   ├── tools/
│   │   ├── filesystem.py   # read, write, edit, list, search
│   │   ├── shell.py        # bash execution
│   │   ├── web.py          # http_request, web_search
│   │   ├── git.py          # git_commit, git_status, git_diff
│   │   └── registry.py     # Tool discovery and dispatch
│   ├── commands/            # Built-in slash commands
│   │   └── ...
│   ├── state/
│   │   └── manager.py      # Read/write .state/ files
│   └── mapper/
│       └── repo_map.py     # Project structure mapping
├── commands/                # User-defined slash commands (markdown)
├── leonhard.yaml            # Config file
├── pyproject.toml
└── README.md
```

**Config Schema (`leonhard.yaml`):**
```yaml
models:
  coding_agent: "deepseek/deepseek-r1"
  evaluator_agent: "google/gemma-3-27b-it"

openrouter:
  api_key_env: "OPENROUTER_API_KEY"

context:
  max_context_tokens: 128000

execution:
  max_retries: 3

commands_dir: "./commands"
```

**Data Model (runtime):**
- `AgentRun`: model slot, system prompt, context messages, tool calls/results, token count
- `PlanItem`: description, status (pending/complete/partial/flagged), evaluator notes
- `ToolCall`: name, arguments (JSON), result, success/failure
- `Config`: parsed from `leonhard.yaml`

## Interface

**REPL:**
```
$ cd my-project
$ python -m leonhard
leonhard> /init spec.md
leonhard> /run
leonhard> /checkpoint
leonhard> /resume
```

**Built-in Commands:**

| Command | Description |
|---|---|
| `/init <spec-path>` | Read spec, decompose into plan, create `.state/` files |
| `/run` | Autonomous loop: fresh agent per plan item, evaluator gate between each |
| `/resume` | Orient to current state, show progress, suggest next action |
| `/checkpoint` | Save session state to `.state/` files |
| `/eval` | Manually trigger evaluator on recent work |
| `/plan` | Create or revise the work plan |
| `/config <key> <value>` | Update config (e.g., `/config model coding_agent deepseek/deepseek-r1`) |
| `/status` | Show plan progress (X/Y items, current item, flagged items) |
| `/help` | List available commands (built-in + user-defined) |
| `/quit` | Exit the REPL |

**User-defined commands:** Any `.md` file in `commands/` directory becomes a `/command-name` in the REPL.

**Output during `/run` (verbose):**
```
leonhard> /run
[1/12] Set up project scaffolding
  → Spawning coding agent (deepseek/deepseek-r1)
  → Created: src/__init__.py, src/main.py, pyproject.toml
  → Modified: README.md
  → Tokens used: 4,230 / 128,000
  → Spawning evaluator (google/gemma-3-27b-it)
  → Evaluator: PASS — scaffolding matches spec, entry point correct
  → Auto-committed: "leonhard: Set up project scaffolding"
  → project.md updated

[2/12] Create database schema
  → Spawning coding agent (deepseek/deepseek-r1)
  → Created: src/models.py, migrations/001_initial.sql
  → Tokens used: 8,102 / 128,000
  → Spawning evaluator (google/gemma-3-27b-it)
  → Evaluator: FAIL — Missing index on user_id column. users.email has no unique constraint.
  → Retry 1/3: Spawning coding agent with evaluator feedback...
  → Modified: migrations/001_initial.sql
  → Tokens used: 3,450 / 128,000
  → Spawning evaluator (google/gemma-3-27b-it)
  → Evaluator: PASS — Schema complete, constraints verified
  → Auto-committed: "leonhard: Create database schema"
  → project.md updated

[3/12] ...
```

## Constraints

- Cross-platform (Windows, macOS, Linux)
- Python 3.12+
- No paid external APIs beyond OpenRouter
- File operations sandboxed to project directory
- Performance bounded by LLM response time
- Security and disk management are the developer's responsibility
- Minimal opinionation — bare-bones and customizable

## Edge Cases and Error Handling

**LLM API failures:**
- 429/5xx from OpenRouter: Notify user, retry with backoff, up to 3 attempts. After 3 failures, report the error and pause for user input.

**Malformed tool calls:**
- Ask the model to fix the call. If it keeps returning malformed calls, move on to the next plan item and flag the current one `[!]`.

**Tool failures:**
- Print the error to the user. The coding agent sees the error in its context and can decide how to handle it.

**State files missing:**
- `/run` without `.state/` → tell the user to run `/init`.

**Empty plan:**
- `plan.md` has no uncompleted items → tell the user the plan is complete.

**Everything else:** Print the error, let the developer decide.

## Out of Scope

- No GUI or web interface — CLI REPL only
- No multi-user or server deployment
- No built-in testing framework
- No model hosting — OpenRouter only
- No automatic crash recovery (user reruns manually)
- Not a replacement for Claude Code — a parallel runtime for autonomous workflows

## Acceptance Criteria

### Model Routing
- [ ] Two model slots (`coding_agent`, `evaluator_agent`) independently configurable in `leonhard.yaml`
- [ ] CLI `/config` command updates model selection in the config file
- [ ] Both models can complete a tool-use conversation through OpenRouter

### Slash Command System
- [ ] `.md` files in `commands/` directory are discoverable as `/command-name` in the REPL
- [ ] Command invocation injects the markdown content as system prompt
- [ ] Arguments after the command name are passed as context to the agent
- [ ] `/help` lists all available commands (built-in + user-defined)

### Execution Loop
- [ ] Reads `plan.md`, finds next `[ ]` item, spawns a fresh coding agent context
- [ ] Coding agent receives: plan item, `project.md`, spec reference, "Do Not" section, repo map
- [ ] On completion, spawns a fresh evaluator context with the diff and spec
- [ ] Evaluator updates `plan.md` (`[x]`, `[~]`, or leaves `[ ]` with notes)
- [ ] Pass → moves to next item. Fail → respawns coding agent with feedback.
- [ ] After 3 failures, flags `[!]` and moves on
- [ ] `project.md` and `log.md` updated after each item
- [ ] Loop terminates when no `[ ]` items remain

### Tool Suite
- [ ] `read_file`, `write_file`, `edit_file`, `list_directory`, `search_files` work within project directory
- [ ] `bash` executes shell commands sandboxed to project directory
- [ ] `http_request` can fetch URLs
- [ ] `web_search` returns results using a free search API
- [ ] `git_commit`, `git_status`, `git_diff` work correctly
- [ ] File tools refuse to operate outside project directory

### Repo Mapping
- [ ] `/init` and `/run` build a project map (file tree, entry points, dependencies)
- [ ] Map is injected into every coding agent spawn
- [ ] Scout subagent can be spawned for deeper exploration, returns summary

### State Management
- [ ] `/init` creates `.state/project.md`, `.state/plan.md`, `.state/log.md`
- [ ] `/checkpoint` rewrites `project.md` and appends to `log.md`
- [ ] `/resume` reads state files and presents orientation
- [ ] Interrupted `/run` can be restarted — picks up from first `[ ]` item

### Error Handling
- [ ] OpenRouter 429/5xx retries with backoff up to 3 times, then reports to user
- [ ] Malformed tool calls: asks model to fix, moves on if persistent
- [ ] Missing `.state/` files: tells user to run `/init`
- [ ] Empty plan: tells user plan is complete

### REPL
- [ ] `python -m leonhard` launches interactive prompt
- [ ] Verbose output during `/run` (files changed, evaluator findings, token usage)
- [ ] `/quit` exits cleanly

### Git Integration
- [ ] `git_commit`, `git_status`, `git_diff` tools available to coding agent
- [ ] Auto-commit after each plan item passes evaluation
