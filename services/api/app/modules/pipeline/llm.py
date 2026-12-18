import asyncio
import json
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any
from urllib.parse import urlparse

import httpx
import structlog

from app.core.safe_http import (
    UnsafeUrlError,
    resolve_public_host,
    validate_host_addresses,
    validate_public_url,
)
from app.core.settings import LlmSettings

HostResolver = Callable[[str, int | None], Awaitable[list[str]]]
LOGGER = structlog.get_logger("pipeline.llm")
CONNECT_TIMEOUT_SECONDS = 10.0
CHECK_MAX_TOKENS = 256


class LlmError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class LlmNotConfiguredError(LlmError):
    def __init__(self, message: str = "Подключение LLM не настроено") -> None:
        super().__init__("llm_not_configured", message)


class LlmTimeoutError(LlmError):
    def __init__(self, timeout_seconds: float | None = None) -> None:
        message = "Превышен таймаут ожидания ответа LLM"
        if timeout_seconds is not None:
            message = f"{message} ({timeout_seconds:g} с)"
        super().__init__("llm_timeout", message)


class LlmHttpError(LlmError):
    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        super().__init__("llm_http_error", f"LLM вернула HTTP {status_code}")


class LlmConnectionError(LlmError):
    def __init__(self, error_type: str) -> None:
        self.error_type = error_type
        super().__init__("llm_connection_error", f"Ошибка соединения с LLM: {error_type}")


class LlmResponseError(LlmError):
    def __init__(self, message: str = "LLM вернула некорректный ответ") -> None:
        super().__init__("llm_invalid_response", message)


class LlmEmptyResponseError(LlmError):
    def __init__(self, message: str = "LLM вернула пустой ответ") -> None:
        super().__init__("llm_empty_response", message)


class LlmPartialResponseError(LlmError):
    def __init__(
        self,
        message: str = "LLM вернула неполный ответ",
        content: str = "",
    ) -> None:
        super().__init__("partial_response", message)
        self.content = content


class _RetryableStatusError(Exception):
    def __init__(self, status_code: int) -> None:
        super().__init__(str(status_code))
        self.status_code = status_code


class LlmClient:
    def __init__(
        self,
        settings: LlmSettings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        resolver: HostResolver | None = None,
    ) -> None:
        self._settings = settings
        self._transport = transport
        self._resolver = resolver

    def _headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "text/event-stream, application/json",
            "x-opencode-session": self._settings.session_id,
        }
        if self._settings.api_key is not None:
            headers["Authorization"] = f"Bearer {self._settings.api_key.get_secret_value()}"
        return headers

    def _timeout(self) -> httpx.Timeout:
        return httpx.Timeout(
            connect=CONNECT_TIMEOUT_SECONDS,
            read=self._settings.timeout_seconds,
            write=CONNECT_TIMEOUT_SECONDS,
            pool=CONNECT_TIMEOUT_SECONDS,
        )

    def _log_failure(
        self,
        code: str,
        started: float,
        attempt: int | None,
        error_type: str,
        status_code: int | None,
    ) -> None:
        LOGGER.warning(
            "llm_request_failed",
            model=self._settings.model,
            code=code,
            error_type=error_type,
            status_code=status_code,
            attempt=attempt,
            duration_ms=round((time.monotonic() - started) * 1000, 1),
        )

    def _log_retry(
        self,
        code: str,
        started: float,
        attempt: int,
        error_type: str,
        status_code: int | None,
    ) -> None:
        LOGGER.warning(
            "llm_request_retry",
            model=self._settings.model,
            code=code,
            error_type=error_type,
            status_code=status_code,
            attempt=attempt,
            duration_ms=round((time.monotonic() - started) * 1000, 1),
        )

    def _log_success(self, started: float, attempt: int, chars: int) -> None:
        LOGGER.info(
            "llm_request_completed",
            model=self._settings.model,
            attempt=attempt,
            chars=chars,
            duration_ms=round((time.monotonic() - started) * 1000, 1),
        )

    def _retry_delay(self, attempt: int) -> float:
        backoff = self._settings.backoff_seconds
        return min(backoff * (2 ** (attempt - 1)), backoff * 10)

    async def _validate_endpoint(self, url: str) -> None:
        try:
            trusted_hosts = self._settings.trusted_hosts
            validate_public_url(url, trusted_hosts=trusted_hosts)
            parsed = urlparse(url)
            if parsed.hostname is None:
                raise UnsafeUrlError("В URL LLM не указан хост")
            if self._resolver is None:
                await resolve_public_host(parsed.hostname, parsed.port, trusted_hosts=trusted_hosts)
            else:
                addresses = await self._resolver(parsed.hostname, parsed.port)
                validate_host_addresses(parsed.hostname, addresses, trusted_hosts=trusted_hosts)
        except UnsafeUrlError as exc:
            raise LlmNotConfiguredError(f"LLM base_url отклонён: {exc}") from exc

    async def _read_sse(self, response: httpx.Response) -> tuple[str, str | None]:
        parts: list[str] = []
        finish_reason: str | None = None
        async for line in response.aiter_lines():
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if not data:
                continue
            if data == "[DONE]":
                break
            try:
                event = json.loads(data)
            except ValueError as exc:
                raise LlmResponseError("LLM вернула повреждённый SSE-поток") from exc
            if not isinstance(event, dict):
                continue
            choices = event.get("choices")
            if not isinstance(choices, list) or not choices:
                continue
            choice = choices[0]
            if not isinstance(choice, dict):
                continue
            delta = choice.get("delta")
            if isinstance(delta, dict):
                piece = delta.get("content")
                if isinstance(piece, str):
                    parts.append(piece)
            reason = choice.get("finish_reason")
            if isinstance(reason, str):
                finish_reason = reason
        return "".join(parts), finish_reason

    async def _read_json(self, response: httpx.Response) -> tuple[str | None, str | None]:
        try:
            body = json.loads(await response.aread())
            choice = body["choices"][0]
            content = choice["message"].get("content")
            finish_reason = choice.get("finish_reason")
        except (AttributeError, ValueError, KeyError, IndexError, TypeError) as exc:
            raise LlmResponseError("LLM вернула ответ без текста") from exc
        return content, finish_reason

    async def _send(self, url: str, payload: dict[str, Any]) -> str:
        async with httpx.AsyncClient(
            transport=self._transport,
            timeout=self._timeout(),
            follow_redirects=False,
        ) as client:
            async with client.stream(
                "POST", url, json=payload, headers=self._headers()
            ) as response:
                if response.status_code == 429 or response.status_code >= 500:
                    raise _RetryableStatusError(response.status_code)
                if not response.is_success:
                    raise LlmHttpError(response.status_code)
                content_type = response.headers.get("content-type", "")
                content: str | None
                finish_reason: str | None
                if "text/event-stream" in content_type:
                    content, finish_reason = await self._read_sse(response)
                else:
                    content, finish_reason = await self._read_json(response)
        if finish_reason == "length":
            raise LlmPartialResponseError(content=content or "")
        if not isinstance(content, str) or not content.strip():
            raise LlmEmptyResponseError
        return content

    async def _request_with_retries(
        self,
        url: str,
        payload: dict[str, Any],
        started: float,
    ) -> str:
        max_attempts = self._settings.max_attempts
        for attempt in range(1, max_attempts + 1):
            try:
                content = await self._send(url, payload)
            except _RetryableStatusError as exc:
                if attempt < max_attempts:
                    self._log_retry(
                        "llm_http_error", started, attempt, type(exc).__name__, exc.status_code
                    )
                    await asyncio.sleep(self._retry_delay(attempt))
                    continue
                self._log_failure(
                    "llm_http_error", started, attempt, type(exc).__name__, exc.status_code
                )
                raise LlmHttpError(exc.status_code) from exc
            except httpx.TimeoutException as exc:
                self._log_failure("llm_timeout", started, attempt, type(exc).__name__, None)
                raise LlmTimeoutError(self._settings.timeout_seconds) from exc
            except httpx.TransportError as exc:
                if attempt < max_attempts:
                    self._log_retry(
                        "llm_connection_error", started, attempt, type(exc).__name__, None
                    )
                    await asyncio.sleep(self._retry_delay(attempt))
                    continue
                self._log_failure(
                    "llm_connection_error", started, attempt, type(exc).__name__, None
                )
                raise LlmConnectionError(type(exc).__name__) from exc
            except LlmError as exc:
                self._log_failure(
                    exc.code,
                    started,
                    attempt,
                    type(exc).__name__,
                    getattr(exc, "status_code", None),
                )
                raise
            self._log_success(started, attempt, len(content))
            return content
        raise LlmConnectionError("UnknownError")

    async def _request(
        self,
        messages: Sequence[Mapping[str, str]],
        *,
        max_tokens: int,
    ) -> str:
        if self._settings.api_key is None:
            raise LlmNotConfiguredError("Не задан ключ LLM")
        url = f"{self._settings.base_url}/chat/completions"
        await self._validate_endpoint(url)
        payload: dict[str, Any] = {
            "model": self._settings.model,
            "messages": [dict(message) for message in messages],
            "max_tokens": max_tokens,
            "stream": True,
        }
        if self._settings.reasoning_effort is not None:
            payload["reasoning_effort"] = self._settings.reasoning_effort
        started = time.monotonic()
        try:
            async with asyncio.timeout(self._settings.timeout_seconds):
                return await self._request_with_retries(url, payload, started)
        except TimeoutError as exc:
            self._log_failure("llm_timeout", started, None, type(exc).__name__, None)
            raise LlmTimeoutError(self._settings.timeout_seconds) from exc

    async def chat(self, messages: Sequence[Mapping[str, str]]) -> str:
        return await self._request(messages, max_tokens=self._settings.max_output_tokens)

    async def check_connection(self) -> None:
        await self._request(
            [{"role": "user", "content": "ping"}],
            max_tokens=CHECK_MAX_TOKENS,
        )
