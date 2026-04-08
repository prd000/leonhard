"""OpenRouter API adapter: chat completion with tool use, streaming, and retry."""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import httpx

_BASE_URL = "https://openrouter.ai/api/v1"
_CHAT_ENDPOINT = f"{_BASE_URL}/chat/completions"

# Status codes that warrant a retry
_RETRYABLE = {429, 500, 502, 503, 504}


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict  # parsed JSON


@dataclass
class ChatResponse:
    content: str | None
    tool_calls: list[ToolCall] = field(default_factory=list)
    finish_reason: str = ""
    input_tokens: int = 0
    output_tokens: int = 0


class OpenRouterError(RuntimeError):
    """Raised after all retries are exhausted or on a non-retryable error."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class OpenRouterAdapter:
    """Thin wrapper around the OpenRouter chat completions endpoint.

    Supports:
    - Tool use (JSON tool-call format)
    - Streaming (yields text chunks via ``stream_chat``)
    - Retry with exponential backoff on 429/5xx (up to ``max_retries`` attempts)
    """

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        max_retries: int = 3,
        timeout: int = 120,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._max_retries = max_retries
        self._timeout = timeout

    # ------------------------------------------------------------------ #
    # Public interface
    # ------------------------------------------------------------------ #

    def chat(
        self,
        messages: list[dict],
        *,
        tools: list[dict] | None = None,
        tool_choice: str | dict = "auto",
    ) -> ChatResponse:
        """Send a chat completion request and return the full response.

        Retries on 429/5xx up to ``max_retries`` times with exponential backoff.
        Raises ``OpenRouterError`` if all attempts fail.
        """
        payload = self._build_payload(messages, tools=tools, tool_choice=tool_choice, stream=False)
        response_data = self._post_with_retry(payload)
        return self._parse_response(response_data)

    def stream_chat(
        self,
        messages: list[dict],
        *,
        tools: list[dict] | None = None,
        tool_choice: str | dict = "auto",
    ) -> Iterator[str]:
        """Stream a chat completion, yielding text chunks as they arrive.

        Retries on 429/5xx *before* streaming begins (clean retry point).
        Mid-stream failures raise ``OpenRouterError`` immediately — the caller
        should catch and fall back to ``chat()`` if needed.
        Tool calls are not surfaced during streaming — use ``chat()`` for tools.
        """
        payload = self._build_payload(messages, tools=tools, tool_choice=tool_choice, stream=True)
        headers = self._headers()
        wait = 1.0

        for attempt in range(1, self._max_retries + 1):
            with httpx.Client(timeout=self._timeout) as client:
                with client.stream("POST", _CHAT_ENDPOINT, json=payload, headers=headers) as response:
                    if response.status_code == 200:
                        for line in response.iter_lines():
                            chunk = self._parse_sse_line(line)
                            if chunk is not None:
                                yield chunk
                        return

                    body = response.read().decode(errors="replace")
                    if response.status_code in _RETRYABLE and attempt < self._max_retries:
                        retry_after = response.headers.get("retry-after")
                        sleep_secs = float(retry_after) if retry_after else wait
                        time.sleep(sleep_secs)
                        wait *= 2
                        continue

                    raise OpenRouterError(
                        f"OpenRouter stream error {response.status_code}: {body}",
                        status_code=response.status_code,
                    )

        raise OpenRouterError("All stream retry attempts failed.")

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #

    def _build_payload(
        self,
        messages: list[dict],
        *,
        tools: list[dict] | None,
        tool_choice: str | dict,
        stream: bool,
    ) -> dict:
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "stream": stream,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = tool_choice
        return payload

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/prd000/leonhard",
            "X-Title": "Leonhard",
        }

    def _post_with_retry(self, payload: dict) -> dict:
        """POST *payload* to the chat endpoint, retrying on retryable errors."""
        headers = self._headers()
        last_error: OpenRouterError | None = None
        wait = 1.0

        for attempt in range(1, self._max_retries + 1):
            try:
                with httpx.Client(timeout=self._timeout) as client:
                    response = client.post(_CHAT_ENDPOINT, json=payload, headers=headers)
            except httpx.TimeoutException as exc:
                last_error = OpenRouterError(f"Request timed out (attempt {attempt}): {exc}")
                if attempt < self._max_retries:
                    time.sleep(wait)
                    wait *= 2
                continue
            except httpx.RequestError as exc:
                raise OpenRouterError(f"Network error: {exc}") from exc

            if response.status_code == 200:
                return response.json()

            if response.status_code in _RETRYABLE and attempt < self._max_retries:
                last_error = OpenRouterError(
                    f"OpenRouter {response.status_code} (attempt {attempt}): {response.text}",
                    status_code=response.status_code,
                )
                # Honour Retry-After header if present
                retry_after = response.headers.get("retry-after")
                sleep_secs = float(retry_after) if retry_after else wait
                time.sleep(sleep_secs)
                wait *= 2
                continue

            # Non-retryable error
            raise OpenRouterError(
                f"OpenRouter {response.status_code}: {response.text}",
                status_code=response.status_code,
            )

        raise last_error or OpenRouterError("All retry attempts failed.")

    @staticmethod
    def _parse_response(data: dict) -> ChatResponse:
        if not data.get("choices"):
            error_msg = (data.get("error") or {}).get("message", "Empty choices in response")
            raise OpenRouterError(error_msg)
        choice = data["choices"][0]
        message = choice["message"]
        usage = data.get("usage", {})

        content = message.get("content") or None
        finish_reason = choice.get("finish_reason", "")

        tool_calls: list[ToolCall] = []
        for tc in message.get("tool_calls") or []:
            args_raw = tc["function"].get("arguments", "{}")
            try:
                args = json.loads(args_raw)
            except json.JSONDecodeError:
                args = {"_raw": args_raw}
            tool_calls.append(
                ToolCall(
                    id=tc["id"],
                    name=tc["function"]["name"],
                    arguments=args,
                )
            )

        return ChatResponse(
            content=content,
            tool_calls=tool_calls,
            finish_reason=finish_reason,
            input_tokens=usage.get("prompt_tokens", 0),
            output_tokens=usage.get("completion_tokens", 0),
        )

    @staticmethod
    def _parse_sse_line(line: str) -> str | None:
        """Parse a Server-Sent Events data line; return text delta or None."""
        if not line.startswith("data: "):
            return None
        payload = line[6:]
        if payload.strip() == "[DONE]":
            return None
        try:
            data = json.loads(payload)
        except json.JSONDecodeError:
            return None
        delta = data.get("choices", [{}])[0].get("delta", {})
        return delta.get("content") or None
