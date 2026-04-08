"""Load and validate leonhard.yaml configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class ModelsConfig:
    coding_agent: str = "deepseek/deepseek-r1"
    evaluator_agent: str = "google/gemma-3-27b-it"


@dataclass
class OpenRouterConfig:
    api_key_env: str = "OPENROUTER_API_KEY"


@dataclass
class ContextConfig:
    max_context_tokens: int = 128000


@dataclass
class ExecutionConfig:
    max_retries: int = 3


@dataclass
class Config:
    models: ModelsConfig = field(default_factory=ModelsConfig)
    openrouter: OpenRouterConfig = field(default_factory=OpenRouterConfig)
    context: ContextConfig = field(default_factory=ContextConfig)
    execution: ExecutionConfig = field(default_factory=ExecutionConfig)
    commands_dir: str = "./commands"

    @property
    def api_key(self) -> str:
        key = os.environ.get(self.openrouter.api_key_env, "")
        if not key:
            raise ValueError(
                f"Environment variable {self.openrouter.api_key_env!r} is not set. "
                "Export your OpenRouter API key before running Leonhard."
            )
        return key


def load_config(path: Path | str | None = None) -> Config:
    """Load config from leonhard.yaml, falling back to defaults."""
    if path is None:
        path = Path("leonhard.yaml")
    else:
        path = Path(path)

    if not path.exists():
        return Config()

    with path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}

    _validate(raw, path)

    models_raw = raw.get("models", {})
    openrouter_raw = raw.get("openrouter", {})
    context_raw = raw.get("context", {})
    execution_raw = raw.get("execution", {})

    return Config(
        models=ModelsConfig(
            coding_agent=models_raw.get("coding_agent", "deepseek/deepseek-r1"),
            evaluator_agent=models_raw.get("evaluator_agent", "google/gemma-3-27b-it"),
        ),
        openrouter=OpenRouterConfig(
            api_key_env=openrouter_raw.get("api_key_env", "OPENROUTER_API_KEY"),
        ),
        context=ContextConfig(
            max_context_tokens=int(context_raw.get("max_context_tokens", 128000)),
        ),
        execution=ExecutionConfig(
            max_retries=int(execution_raw.get("max_retries", 3)),
        ),
        commands_dir=str(raw.get("commands_dir", "./commands")),
    )


def _validate(raw: dict, path: Path) -> None:
    """Raise ValueError for obviously wrong config values."""
    if not isinstance(raw, dict):
        raise ValueError(f"{path}: expected a YAML mapping at the top level")

    models = raw.get("models", {})
    if not isinstance(models, dict):
        raise ValueError(f"{path}: 'models' must be a mapping")

    context = raw.get("context", {})
    if context:
        tokens = context.get("max_context_tokens")
        if tokens is not None and (not isinstance(tokens, int) or tokens <= 0):
            raise ValueError(
                f"{path}: 'context.max_context_tokens' must be a positive integer"
            )

    execution = raw.get("execution", {})
    if execution:
        retries = execution.get("max_retries")
        if retries is not None and (not isinstance(retries, int) or retries < 0):
            raise ValueError(
                f"{path}: 'execution.max_retries' must be a non-negative integer"
            )
