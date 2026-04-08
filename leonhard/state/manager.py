"""Read and write .state/ files (project.md, plan.md, log.md)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


# Matches plan item lines: - [ ], - [x], - [~], - [!]
_ITEM_RE = re.compile(r"^(\s*-\s*)\[( |x|~|!)\]\s+(.+)$")


@dataclass
class PlanItem:
    description: str
    status: str  # ' ' = pending, 'x' = complete, '~' = partial, '!' = flagged
    notes: list[str] = field(default_factory=list)
    line_index: int = -1  # line index in plan.md (0-based)


class StateManager:
    def __init__(self, state_dir: Path | str | None = None) -> None:
        if state_dir is not None:
            self._dir = Path(state_dir)
        else:
            self._dir = Path(".state")

    @property
    def project_file(self) -> Path:
        return self._dir / "project.md"

    @property
    def plan_file(self) -> Path:
        return self._dir / "plan.md"

    @property
    def log_file(self) -> Path:
        return self._dir / "log.md"

    # ------------------------------------------------------------------ #
    # project.md
    # ------------------------------------------------------------------ #

    def read_project(self) -> str:
        if not self.project_file.exists():
            return ""
        return self.project_file.read_text(encoding="utf-8")

    def write_project(self, content: str) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        self.project_file.write_text(content, encoding="utf-8")

    # ------------------------------------------------------------------ #
    # plan.md
    # ------------------------------------------------------------------ #

    def read_plan(self) -> str:
        if not self.plan_file.exists():
            return ""
        return self.plan_file.read_text(encoding="utf-8")

    def write_plan(self, content: str) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        self.plan_file.write_text(content, encoding="utf-8")

    def parse_plan_items(self) -> list[PlanItem]:
        """Return all plan items in order with their status and line index."""
        lines = self.read_plan().splitlines()
        items: list[PlanItem] = []
        for idx, line in enumerate(lines):
            m = _ITEM_RE.match(line)
            if m:
                items.append(
                    PlanItem(
                        description=m.group(3).strip(),
                        status=m.group(2),
                        line_index=idx,
                    )
                )
        return items

    def next_pending_item(self) -> PlanItem | None:
        """Return the first uncompleted (status=' ') plan item, or None."""
        for item in self.parse_plan_items():
            if item.status == " ":
                return item
        return None

    def count_items(self) -> tuple[int, int]:
        """Return (completed, total) counts (completed = x or ~)."""
        items = self.parse_plan_items()
        done = sum(1 for it in items if it.status in ("x", "~"))
        return done, len(items)

    def update_item_status(self, line_index: int, new_status: str) -> None:
        """Rewrite a single plan item's status marker in-place."""
        lines = self.read_plan().splitlines(keepends=True)
        line = lines[line_index]
        # Preserve the original line ending (handles CRLF on Windows)
        if line.endswith("\r\n"):
            ending = "\r\n"
            stripped = line.rstrip("\r\n")
        elif line.endswith("\n"):
            ending = "\n"
            stripped = line.rstrip("\n")
        else:
            ending = ""
            stripped = line
        m = _ITEM_RE.match(stripped)
        if not m:
            raise ValueError(f"Line {line_index} is not a plan item: {line!r}")
        lines[line_index] = f"{m.group(1)}[{new_status}] {m.group(3)}{ending}"
        self.write_plan("".join(lines))

    # ------------------------------------------------------------------ #
    # log.md
    # ------------------------------------------------------------------ #

    def read_log(self) -> str:
        if not self.log_file.exists():
            return ""
        return self.log_file.read_text(encoding="utf-8")

    def append_log(self, entry: str) -> None:
        """Append a timestamped entry to log.md."""
        self._dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        block = f"\n## {ts}\n\n{entry.strip()}\n"
        with self.log_file.open("a", encoding="utf-8") as fh:
            fh.write(block)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #

    def state_exists(self) -> bool:
        """Return True if the .state directory and plan.md both exist."""
        return self._dir.exists() and self.plan_file.exists()

    def init_state(
        self,
        project_content: str,
        plan_content: str,
        log_header: str = "# Log\n",
    ) -> None:
        """Create .state/ directory and write initial state files."""
        self._dir.mkdir(parents=True, exist_ok=True)
        self.write_project(project_content)
        self.write_plan(plan_content)
        if not self.log_file.exists():
            self.log_file.write_text(log_header, encoding="utf-8")
