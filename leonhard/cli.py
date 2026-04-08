"""Interactive REPL entry point for Leonhard."""

from __future__ import annotations

import shlex
import sys
from pathlib import Path

import yaml
from rich.console import Console
from rich.table import Table

from leonhard.adapters.openrouter import OpenRouterAdapter, OpenRouterError
from leonhard.agents.evaluator import build_evaluator_context
from leonhard.config import Config, load_config
from leonhard.orchestrator import _get_diff, _parse_verdict, _run_agent_with_tools
from leonhard.state.manager import StateManager
from leonhard.tools.git import git_diff as _git_diff
from leonhard.tools.registry import ToolRegistry

console = Console()

_BANNER = "[bold blue]Leonhard[/bold blue] [dim]— model-agnostic agent harness[/dim]"
_PROMPT = "leonhard> "

# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


def main() -> None:
    """Launch the interactive REPL."""
    console.print(_BANNER)
    config = _load_config_safe()
    project_dir = Path.cwd()
    state = StateManager()

    # Conversation history for chat mode — reset on /init and session start
    chat_history: list[dict] = []

    while True:
        try:
            raw = input(_PROMPT)
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Bye.[/dim]")
            break

        line = raw.strip()
        if not line:
            continue

        if not line.startswith("/"):
            # Route to chat handler
            _cmd_chat(line, chat_history, config, project_dir, state)
            continue

        parts = shlex.split(line)
        cmd = parts[0].lower()
        args = parts[1:]

        try:
            if cmd == "/quit" or cmd == "/exit":
                console.print("[dim]Bye.[/dim]")
                break
            elif cmd == "/help":
                _cmd_help(config, project_dir)
            elif cmd == "/status":
                _cmd_status(state)
            elif cmd == "/resume":
                _cmd_resume(state)
            elif cmd == "/checkpoint":
                _cmd_checkpoint(state)
            elif cmd == "/init":
                _cmd_init(args, config, project_dir, state)
                chat_history.clear()
            elif cmd == "/run":
                _cmd_run(args, config, project_dir, state)
            elif cmd == "/eval":
                _cmd_eval(args, config, project_dir, state)
            elif cmd == "/plan":
                _cmd_plan(state, args=args, config=config, project_dir=project_dir)
            elif cmd == "/config":
                _cmd_config(args, config, project_dir)
                # Reload config after update
                config = _load_config_safe()
            elif cmd == "/clear":
                _cmd_clear(chat_history)
            else:
                # Check user-defined commands
                if not _try_user_command(cmd, args, config, project_dir, state):
                    console.print(
                        f"[red]Unknown command: {cmd}[/red]  "
                        "(type [bold]/help[/bold] for a list)"
                    )
        except KeyboardInterrupt:
            console.print("\n[yellow]Interrupted.[/yellow]")
        except Exception as exc:  # noqa: BLE001
            console.print(f"[red]Error:[/red] {exc}")


# ---------------------------------------------------------------------------
# Built-in command implementations
# ---------------------------------------------------------------------------


def _cmd_help(config: Config, project_dir: Path) -> None:
    """List all built-in and user-defined commands."""
    table = Table(title="Leonhard Commands", show_header=True, header_style="bold")
    table.add_column("Command", style="cyan", no_wrap=True)
    table.add_column("Description")

    built_ins = [
        ("/init <spec-path>", "Read spec, decompose into plan, create .state/ files"),
        ("/run [spec-path]", "Autonomous loop: fresh agent per plan item, evaluator gate"),
        ("/resume", "Show current state and progress"),
        ("/checkpoint", "Save session state to .state/ files"),
        ("/eval [item-description]", "Manually trigger evaluator on recent work"),
        ("/plan", "Show the current work plan"),
        ("/config <key> <value>", "Update config (e.g. /config models.coding_agent deepseek/deepseek-r1)"),
        ("/status", "Show plan progress (X/Y items, flagged items)"),
        ("/clear", "Reset conversation history (keep REPL running)"),
        ("/help", "List all commands"),
        ("/quit", "Exit the REPL"),
        ("<any text>", "Chat with the LLM — project context injected automatically"),
    ]
    for cmd, desc in built_ins:
        table.add_row(cmd, desc)

    # User-defined commands
    user_cmds = _discover_user_commands(config, project_dir)
    for name, path in sorted(user_cmds.items()):
        table.add_row(f"/{name}", f"[dim]User command from {path.name}[/dim]")

    console.print(table)


def _cmd_status(state: StateManager) -> None:
    """Show plan progress."""
    if not state.state_exists():
        console.print("[yellow]No .state/ found. Run /init first.[/yellow]")
        return

    items = state.parse_plan_items()
    if not items:
        console.print("[yellow]plan.md has no items.[/yellow]")
        return

    done = sum(1 for it in items if it.status in ("x", "~"))
    flagged = [it for it in items if it.status == "!"]
    pending = [it for it in items if it.status == " "]

    console.print(f"[bold]Progress:[/bold] {done}/{len(items)} items complete")
    if pending:
        console.print(f"[cyan]Next:[/cyan] {pending[0].description}")
    if flagged:
        console.print(f"[red]Flagged ({len(flagged)}):[/red]")
        for it in flagged:
            console.print(f"  [!] {it.description}")


def _cmd_resume(state: StateManager) -> None:
    """Orient to current state, show progress, suggest next action."""
    if not state.state_exists():
        console.print("[yellow]No .state/ found. Run /init first.[/yellow]")
        return

    project_md = state.read_project()
    if project_md:
        console.print(project_md)

    _cmd_status(state)

    items = state.parse_plan_items()
    pending = [it for it in items if it.status == " "]
    flagged = [it for it in items if it.status == "!"]

    if pending:
        console.print(
            "\n[bold]Suggested next action:[/bold] "
            f"[cyan]/run[/cyan] to continue from: {pending[0].description}"
        )
    elif flagged:
        console.print(
            "\n[yellow]All non-flagged items are complete. "
            f"{len(flagged)} item(s) need manual attention.[/yellow]"
        )
    else:
        console.print("\n[green bold]All items complete.[/green bold]")


def _cmd_checkpoint(state: StateManager) -> None:
    """Save session state (rewrite project.md, append to log.md)."""
    if not state.state_exists():
        console.print("[yellow]No .state/ found. Run /init first.[/yellow]")
        return

    done, total = state.count_items()
    items = state.parse_plan_items()
    pending = [it for it in items if it.status == " "]
    next_item = pending[0].description if pending else "None"

    # Update progress line in project.md
    project_md = state.read_project()
    lines = project_md.splitlines()
    updated = []
    found = False
    for line in lines:
        if line.startswith("**Progress:**"):
            line = f"**Progress:** {done}/{total} items complete"
            found = True
        updated.append(line)
    if not found:
        updated.append(f"\n**Progress:** {done}/{total} items complete")
    state.write_project("\n".join(updated))

    state.append_log(
        f"Checkpoint saved.\n\n"
        f"**Progress:** {done}/{total} items complete\n\n"
        f"**Next item:** {next_item}"
    )
    console.print(f"[green]Checkpoint saved.[/green] {done}/{total} items complete.")


def _cmd_init(
    args: list[str],
    config: Config,
    project_dir: Path,
    state: StateManager,
) -> None:
    """Read spec, use LLM to decompose into plan, create .state/ files."""
    if not args:
        console.print("[red]Usage: /init <spec-path>[/red]")
        return

    spec_path = Path(args[0])
    if not spec_path.is_absolute():
        spec_path = project_dir / spec_path
    if not spec_path.exists():
        console.print(f"[red]Spec file not found: {spec_path}[/red]")
        return

    spec_md = spec_path.read_text(encoding="utf-8")
    spec_rel = spec_path.relative_to(project_dir) if spec_path.is_relative_to(project_dir) else spec_path

    console.print(f"[dim]Reading spec: {spec_rel}[/dim]")
    console.print("[dim]Spawning planning agent to decompose spec into plan...[/dim]")

    try:
        api_key = config.api_key
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        return

    adapter = OpenRouterAdapter(
        api_key,
        config.models.coding_agent,
        max_retries=config.execution.max_retries,
    )

    system_prompt = """\
You are a project planning assistant. Your job is to read a spec document and \
produce two files:

1. `.state/project.md` — Project state file with sections:
   - `# Project State`
   - `## What This Project Is` (1-2 sentence description)
   - `## Spec Reference` (just the filename, e.g. `spec.md`)
   - `## Current Status` (e.g. "Not started.")
   - `## Architecture Decisions` (empty initially)
   - `## Active Work` (empty initially)
   - `## Known Issues` (empty initially)
   - `## What's Next` (first planned item)
   - `## Do Not` (empty initially)

2. `.state/plan.md` — Work plan with sections and items:
   - `# Work Plan`
   - `**Source:** <spec filename>`
   - `**Generated:** <today's date>`
   - Segments named after major features/areas of the spec
   - Each segment contains `- [ ] <item description>` items
   - Items should be specific, implementable, and roughly equal in scope
   - Extract items directly from the spec's technical requirements

Use the write_file tool to create both files. Then stop.
"""

    messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": (
                f"## Spec\n{spec_md}\n\n"
                f"Create `.state/project.md` and `.state/plan.md` for this project. "
                f"The spec file is at `{spec_rel}`."
            ),
        },
    ]

    registry = ToolRegistry(project_dir.resolve())
    # Only allow write_file for /init
    from leonhard.tools.filesystem import write_file

    class _InitRegistry:
        def schemas(self) -> list[dict]:
            return [
                s for s in registry.schemas()
                if s["function"]["name"] in ("write_file", "read_file", "list_directory")
            ]

        def dispatch(self, name: str, arguments: dict | str) -> object:
            return registry.dispatch(name, arguments)

    try:
        _run_agent_with_tools(adapter, messages, _InitRegistry())  # type: ignore[arg-type]
    except OpenRouterError as exc:
        console.print(f"[red]API error during /init: {exc}[/red]")
        return

    # Ensure .state/ exists and log.md is initialized via the public API.
    # The agent already wrote project.md and plan.md via write_file; read them
    # back so we can call init_state() which handles log.md creation idempotently.
    project_content = state.read_project() or "# Project State\n"
    plan_content = state.read_plan() or "# Work Plan\n"
    state.init_state(project_content, plan_content)
    state.append_log(f"Project initialized from `{spec_rel}`.")

    # Build and display repo map (spec requires map at /init)
    from leonhard.mapper.repo_map import build_repo_map
    console.print("[dim]Building repo map...[/dim]")
    repo_map = build_repo_map(project_dir)
    console.print(repo_map)

    console.print("[green]Initialization complete.[/green] .state/ files created.")
    _cmd_status(state)


def _cmd_run(
    args: list[str],
    config: Config,
    project_dir: Path,
    state: StateManager,
) -> None:
    """Kick off the autonomous /run loop."""
    from leonhard.mapper.repo_map import build_repo_map
    from leonhard.orchestrator import run_loop

    spec_path: Path | None = None
    if args:
        sp = Path(args[0])
        if not sp.is_absolute():
            sp = project_dir / sp
        spec_path = sp

    # Build repo map at /run start (spec requirement)
    console.print("[dim]Building repo map...[/dim]")
    repo_map = build_repo_map(project_dir)
    console.print(repo_map)

    try:
        run_loop(config, project_dir, state=state, spec_path=spec_path)
    except ValueError as exc:
        # Typically a missing API key
        console.print(f"[red]{exc}[/red]")


def _cmd_eval(
    args: list[str],
    config: Config,
    project_dir: Path,
    state: StateManager,
) -> None:
    """Manually trigger the evaluator on recent work."""
    if not state.state_exists():
        console.print("[yellow]No .state/ found. Run /init first.[/yellow]")
        return

    # Find the item to evaluate: first argument or last non-complete item
    if args:
        description = " ".join(args)
        items = state.parse_plan_items()
        item = next((it for it in items if description.lower() in it.description.lower()), None)
        if item is None:
            console.print(f"[red]No plan item matching: {description!r}[/red]")
            return
    else:
        # Find the most recent item that isn't [x]
        items = state.parse_plan_items()
        candidates = [it for it in items if it.status != "x"]
        if not candidates:
            console.print("[green]All items are marked complete.[/green]")
            return
        item = candidates[0]

    # Read spec
    project_md = state.read_project()
    from leonhard.orchestrator import _find_spec
    spec_path = _find_spec(project_md, project_dir)
    spec_md = spec_path.read_text(encoding="utf-8") if spec_path and spec_path.exists() else ""

    diff = _get_diff(project_dir)
    if not diff:
        console.print("[yellow]No diff found (nothing staged or committed).[/yellow]")
        diff = _git_diff(ref="", project_dir=project_dir)

    console.print(f"[dim]Evaluating: {item.description}[/dim]")
    console.print(f"[dim]Spawning evaluator ({config.models.evaluator_agent})[/dim]")

    try:
        api_key = config.api_key
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        return

    eval_adapter = OpenRouterAdapter(
        api_key,
        config.models.evaluator_agent,
        max_retries=config.execution.max_retries,
    )
    eval_messages = build_evaluator_context(item, diff, spec_md)

    try:
        response = eval_adapter.chat(eval_messages)
    except OpenRouterError as exc:
        console.print(f"[red]Evaluator API error: {exc}[/red]")
        return

    verdict_text = (response.content or "").strip()
    verdict = _parse_verdict(verdict_text)

    color = {"PASS": "green", "PARTIAL": "yellow", "FAIL": "red"}.get(verdict, "white")
    console.print(f"[{color} bold]{verdict}[/{color} bold]")
    console.print(verdict_text)

    # Update plan.md and log.md based on verdict
    state.append_log(
        f"**Manual eval — Item:** {item.description}\n\n"
        f"**Verdict:** {verdict}\n\n"
        f"**Evaluator notes:**\n{verdict_text}"
    )
    if verdict == "PASS":
        state.update_item_status(item.line_index, "x")
        console.print(f"[green]Marked [x]: {item.description}[/green]")
    elif verdict == "PARTIAL":
        state.update_item_status(item.line_index, "~")
        console.print(f"[yellow]Marked [~]: {item.description}[/yellow]")
    else:
        # FAIL — leave status unchanged, notes already in log
        console.print(f"[red]Item left unchanged. See evaluator notes above.[/red]")


def _cmd_plan(
    state: StateManager,
    args: list[str] | None = None,
    config: Config | None = None,
    project_dir: Path | None = None,
) -> None:
    """Show or revise the current work plan.

    With no arguments: display plan.md.
    With arguments: pass the instruction to a planning agent to revise the plan.
    """
    if not state.state_exists():
        console.print("[yellow]No .state/ found. Run /init first.[/yellow]")
        return

    plan = state.read_plan()
    if not args:
        # Read-only display
        if plan:
            console.print(plan)
        else:
            console.print("[yellow]plan.md is empty.[/yellow]")
        return

    # Revision mode: spawn a planning agent
    if config is None or project_dir is None:
        console.print("[yellow]Cannot revise plan: missing config or project dir.[/yellow]")
        console.print(plan or "(empty)")
        return

    instruction = " ".join(args)
    console.print(f"[dim]Revising plan: {instruction}[/dim]")

    try:
        api_key = config.api_key
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        return

    adapter = OpenRouterAdapter(
        api_key,
        config.models.coding_agent,
        max_retries=config.execution.max_retries,
    )
    registry = ToolRegistry(project_dir.resolve())

    system_prompt = (
        "You are a project planning assistant. The user wants to revise the work plan "
        "in `.state/plan.md`. Read the current plan, apply the requested changes, and "
        "write the updated plan back using write_file. Preserve the existing format "
        "(segments, `- [ ]` items). Only change what the user asks."
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": (
                f"## Current plan.md\n{plan}\n\n"
                f"## Instruction\n{instruction}\n\n"
                "Apply the instruction and write the updated plan to `.state/plan.md`."
            ),
        },
    ]
    try:
        _run_agent_with_tools(adapter, messages, registry)
        console.print("[green]Plan updated.[/green]")
    except OpenRouterError as exc:
        console.print(f"[red]API error: {exc}[/red]")


def _cmd_config(args: list[str], config: Config, project_dir: Path) -> None:
    """Update a config key in leonhard.yaml.

    Usage: /config <dotted.key> <value>
    Example: /config models.coding_agent deepseek/deepseek-r1
    """
    if len(args) < 2:
        console.print("[red]Usage: /config <key> <value>[/red]")
        console.print("Keys: models.coding_agent, models.evaluator_agent, "
                      "openrouter.api_key_env, context.max_context_tokens, "
                      "execution.max_retries, commands_dir")
        return

    key = args[0]
    value: object = " ".join(args[1:])

    config_path = project_dir / "leonhard.yaml"
    if config_path.exists():
        with config_path.open("r", encoding="utf-8") as fh:
            raw: dict = yaml.safe_load(fh) or {}
    else:
        raw = {}

    # Parse value to int if possible
    try:
        value = int(value)  # type: ignore[assignment]
    except (ValueError, TypeError):
        pass  # keep as string

    # Navigate nested key
    key_parts = key.split(".")
    container = raw
    for part in key_parts[:-1]:
        if part not in container or not isinstance(container[part], dict):
            container[part] = {}
        container = container[part]
    container[key_parts[-1]] = value

    with config_path.open("w", encoding="utf-8") as fh:
        yaml.safe_dump(raw, fh, default_flow_style=False, allow_unicode=True)

    console.print(f"[green]Updated {key} = {value!r} in leonhard.yaml[/green]")


# ---------------------------------------------------------------------------
# Chat mode
# ---------------------------------------------------------------------------


def _build_chat_system_prompt(state: StateManager) -> str:
    """Build a chat system prompt with project context."""
    lines = [
        "You are Leonhard, a helpful assistant for software development. "
        "You have access to the current project context below."
    ]

    if state.state_exists():
        project_md = state.read_project()
        if project_md:
            lines.append(f"\n## Project State\n{project_md}")

        items = state.parse_plan_items()
        if items:
            done = sum(1 for it in items if it.status in ("x", "~"))
            pending = [it for it in items if it.status == " "]
            flagged = [it for it in items if it.status == "!"]
            status_parts = [f"Progress: {done}/{len(items)} items complete."]
            if pending:
                status_parts.append(f"Next: {pending[0].description}")
            if flagged:
                status_parts.append(f"Flagged items: {len(flagged)}")
            lines.append(f"\n## Plan Status\n" + " ".join(status_parts))

    return "\n".join(lines)


def _cmd_chat(
    user_text: str,
    chat_history: list[dict],
    config: Config,
    project_dir: Path,
    state: StateManager,
) -> None:
    """Send user_text to the LLM and stream the response."""
    try:
        api_key = config.api_key
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        return

    system_prompt = _build_chat_system_prompt(state)

    # Append user turn to history
    chat_history.append({"role": "user", "content": user_text})

    # Build messages: system + full history
    messages: list[dict] = [{"role": "system", "content": system_prompt}] + chat_history

    adapter = OpenRouterAdapter(
        api_key,
        config.models.coding_agent,
        max_retries=config.execution.max_retries,
    )

    try:
        chunks: list[str] = []
        for chunk in adapter.stream_chat(messages):
            console.print(chunk, end="", highlight=False)
            chunks.append(chunk)
        console.print()  # newline after streamed output
        assistant_text = "".join(chunks)
        chat_history.append({"role": "assistant", "content": assistant_text})
    except Exception as exc:  # noqa: BLE001
        console.print(f"[red]Chat error: {exc}[/red]")
        # Remove the user turn we just added since we couldn't complete the response
        chat_history.pop()


def _cmd_clear(chat_history: list[dict]) -> None:
    """Reset conversation history."""
    chat_history.clear()
    console.print("[dim]Conversation history cleared.[/dim]")


# ---------------------------------------------------------------------------
# User-defined commands
# ---------------------------------------------------------------------------


def _discover_user_commands(config: Config, project_dir: Path) -> dict[str, Path]:
    """Return a mapping of command name → markdown path from the commands dir."""
    commands_dir = Path(config.commands_dir)
    if not commands_dir.is_absolute():
        commands_dir = project_dir / commands_dir
    if not commands_dir.exists():
        return {}
    return {
        p.stem.lower(): p
        for p in commands_dir.glob("*.md")
        if p.is_file() and p.stem.lower() != "readme"
    }


def _try_user_command(
    cmd: str,
    args: list[str],
    config: Config,
    project_dir: Path,
    state: StateManager,
) -> bool:
    """Attempt to run a user-defined command from commands/*.md.

    Returns True if the command was found and executed (or attempted).
    """
    name = cmd.lstrip("/")
    user_cmds = _discover_user_commands(config, project_dir)
    if name not in user_cmds:
        return False

    md_path = user_cmds[name]
    command_md = md_path.read_text(encoding="utf-8")
    user_args = " ".join(args) if args else ""

    console.print(f"[dim]Running user command /{name}...[/dim]")

    try:
        api_key = config.api_key
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        return True

    adapter = OpenRouterAdapter(
        api_key,
        config.models.coding_agent,
        max_retries=config.execution.max_retries,
    )

    project_md = state.read_project() if state.state_exists() else ""
    messages = [
        {"role": "system", "content": command_md},
        {
            "role": "user",
            "content": (
                f"{user_args}\n\n## Project State\n{project_md}"
                if project_md
                else user_args or "Run the command."
            ),
        },
    ]

    registry = ToolRegistry(project_dir.resolve())
    try:
        final_messages, tokens = _run_agent_with_tools(adapter, messages, registry)
    except OpenRouterError as exc:
        console.print(f"[red]API error: {exc}[/red]")
        return True

    # Print final assistant message
    for msg in reversed(final_messages):
        if msg.get("role") == "assistant" and msg.get("content"):
            console.print(msg["content"])
            break

    console.print(f"[dim]Tokens used: {tokens:,}[/dim]")
    return True


# ---------------------------------------------------------------------------
# Config loader
# ---------------------------------------------------------------------------


def _load_config_safe() -> Config:
    """Load config, printing a warning on failure but not crashing."""
    try:
        return load_config()
    except Exception as exc:  # noqa: BLE001
        console.print(f"[yellow]Warning: could not load leonhard.yaml: {exc}[/yellow]")
        from leonhard.config import Config
        return Config()
