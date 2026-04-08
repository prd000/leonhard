"""Tool registry: maps tool names to implementations and generates JSON schemas."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from leonhard.tools import filesystem, git, shell, web


# ---------------------------------------------------------------------------
# JSON schema definitions for each tool (OpenRouter / OpenAI tool-use format)
# ---------------------------------------------------------------------------

_SCHEMAS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the UTF-8 contents of a file inside the project directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to the file (relative to project root)."},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create or overwrite a file inside the project directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Destination path (relative to project root)."},
                    "content": {"type": "string", "description": "Full file contents to write."},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": (
                "Replace old_string with new_string in an existing file. "
                "old_string must be unique in the file unless replace_all is true."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to the file (relative to project root)."},
                    "old_string": {"type": "string", "description": "Exact text to find and replace."},
                    "new_string": {"type": "string", "description": "Replacement text."},
                    "replace_all": {
                        "type": "boolean",
                        "description": "Replace all occurrences (default: false).",
                    },
                },
                "required": ["path", "old_string", "new_string"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": "List the contents of a directory inside the project.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Directory path (relative to project root). Defaults to '.'.",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": "Search file contents using a regex pattern.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Regex pattern to search for."},
                    "path": {
                        "type": "string",
                        "description": "Directory to search (relative to project root). Defaults to '.'.",
                    },
                    "glob": {
                        "type": "string",
                        "description": "Glob pattern to filter files (e.g. '**/*.py'). Defaults to '**/*'.",
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Maximum number of matches to return (default 200).",
                    },
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "bash",
            "description": (
                "Execute a shell command in the project directory. "
                "Returns stdout, stderr, and return code."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Shell command to execute."},
                    "timeout": {
                        "type": "integer",
                        "description": "Timeout in seconds (default 120).",
                    },
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_status",
            "description": "Show the working tree status (git status --short).",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_diff",
            "description": "Show changes in the working tree or against a ref.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ref": {
                        "type": "string",
                        "description": "Optional git ref to diff against (e.g. 'HEAD').",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_commit",
            "description": "Commit staged changes (optionally stage all first).",
            "parameters": {
                "type": "object",
                "properties": {
                    "message": {"type": "string", "description": "Commit message."},
                    "add_all": {
                        "type": "boolean",
                        "description": "Run 'git add -A' before committing (default false).",
                    },
                },
                "required": ["message"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "http_request",
            "description": "Make an HTTP request and return the response.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL to request."},
                    "method": {
                        "type": "string",
                        "description": "HTTP method (default 'GET').",
                        "enum": ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"],
                    },
                    "headers": {
                        "type": "object",
                        "description": "Optional request headers.",
                        "additionalProperties": {"type": "string"},
                    },
                    "body": {"type": "string", "description": "Optional request body."},
                    "timeout": {
                        "type": "integer",
                        "description": "Timeout in seconds (default 30).",
                    },
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the web using DuckDuckGo (no API key required).",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query."},
                    "max_results": {
                        "type": "integer",
                        "description": "Maximum number of results (default 10).",
                    },
                },
                "required": ["query"],
            },
        },
    },
]


class ToolRegistry:
    """Dispatch tool calls by name and expose JSON schemas for LLM tool use."""

    def __init__(self, project_dir: Path) -> None:
        self._project_dir = project_dir
        self._handlers: dict[str, Callable[..., Any]] = self._build_handlers()

    def _build_handlers(self) -> dict[str, Callable[..., Any]]:
        pd = self._project_dir
        return {
            "read_file": lambda path, **_: filesystem.read_file(path, project_dir=pd),
            "write_file": lambda path, content, **_: filesystem.write_file(path, content, project_dir=pd),
            "edit_file": lambda path, old_string, new_string, replace_all=False, **_: filesystem.edit_file(
                path, old_string, new_string, project_dir=pd, replace_all=replace_all
            ),
            "list_directory": lambda path=".", **_: filesystem.list_directory(path, project_dir=pd),
            "search_files": lambda pattern, path=".", glob="**/*", max_results=200, **_: filesystem.search_files(
                pattern, path, project_dir=pd, glob=glob, max_results=max_results
            ),
            "bash": lambda command, timeout=120, **_: shell.bash(command, project_dir=pd, timeout=timeout),
            "git_status": lambda **_: git.git_status(project_dir=pd),
            "git_diff": lambda ref="", **_: git.git_diff(ref=ref, project_dir=pd),
            "git_commit": lambda message, add_all=False, **_: git.git_commit(
                message, project_dir=pd, add_all=add_all
            ),
            "http_request": lambda url, method="GET", headers=None, body=None, timeout=30, **_: web.http_request(
                url, method, headers=headers, body=body, timeout=timeout
            ),
            "web_search": lambda query, max_results=10, **_: web.web_search(
                query, max_results=max_results
            ),
        }

    def schemas(self) -> list[dict]:
        """Return the list of tool schemas in OpenRouter/OpenAI format."""
        return _SCHEMAS

    def dispatch(self, name: str, arguments: dict | str) -> Any:
        """Call the tool named *name* with *arguments*.

        *arguments* may be a JSON string or a dict (as returned by the LLM).
        Raises KeyError if the tool is unknown.
        """
        if isinstance(arguments, str):
            arguments = json.loads(arguments)

        handler = self._handlers.get(name)
        if handler is None:
            raise KeyError(f"Unknown tool: {name!r}")
        return handler(**arguments)
