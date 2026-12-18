from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any
from urllib.parse import urlparse

import httpx
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.core.safe_http import (
    UnsafeUrlError,
    resolve_public_host,
    validate_host_addresses,
    validate_public_url,
)
from app.core.settings import LlmSettings

HostResolver = Callable[[str, int | None], Awaitable[list[str]]]


class LlmError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class LlmNotConfiguredError(LlmError):
    def __init__(self, message: str = "Подключение LLM не настроено") -> None:
        super().__init__("llm_not_configured", message)


class LlmUnavailableError(LlmError):
    def __init__(self, message: str = "LLM недоступна, повторите позже") -> None:
        super().__init__("llm_unavailable", message)


class LlmResponseError(LlmError):
    def __init__(self, message: str = "LLM вернула некорректный ответ") -> None:
        super().__init__("llm_invalid_response", message)


class LlmEmptyResponseError(LlmError):
    def __init__(self, message: str = "LLM вернула пустой ответ") -> None:
        super().__init__("llm_empty_response", message)


class LlmPartialResponseError(LlmError):
    def __init__(self, message: str = "LLM вернула неполный ответ") -> None:
        super().__init__("partial_response", message)


class _RetryableLlmError(Exception):
    pass


CHECK_MAX_TOKENS = 256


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
            "Accept": "application/json",
            "x-opencode-session": self._settings.session_id,
        }
        if self._settings.api_key is not None:
            headers["Authorization"] = f"Bearer {self._settings.api_key.get_secret_value()}"
        return headers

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
        }

        async def attempt() -> str:
            async with httpx.AsyncClient(
                transport=self._transport,
                timeout=self._settings.timeout_seconds,
                follow_redirects=False,
            ) as client:
                response = await client.post(url, json=payload, headers=self._headers())
            if response.status_code in {429} or response.status_code >= 500:
                raise _RetryableLlmError
            if response.status_code in {401, 403}:
                raise LlmUnavailableError("LLM отклонила ключ или доступ")
            if response.status_code >= 400:
                raise LlmUnavailableError(f"LLM вернула ошибку {response.status_code}")
            try:
                body = response.json()
                choice = body["choices"][0]
                content = choice["message"]["content"]
                finish_reason = choice.get("finish_reason")
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                raise LlmResponseError("LLM вернула ответ без текста") from exc
            if finish_reason == "length":
                raise LlmPartialResponseError
            if not isinstance(content, str) or not content.strip():
                raise LlmEmptyResponseError
            return content

        retrying = AsyncRetrying(
            stop=stop_after_attempt(self._settings.max_attempts),
            wait=wait_exponential(
                multiplier=self._settings.backoff_seconds,
                min=self._settings.backoff_seconds,
                max=self._settings.backoff_seconds * 10,
            ),
            retry=retry_if_exception_type(
                (_RetryableLlmError, httpx.TimeoutException, httpx.TransportError)
            ),
            reraise=True,
        )
        try:
            async for outcome in retrying:
                with outcome:
                    return await attempt()
        except (httpx.TimeoutException, httpx.TransportError, _RetryableLlmError) as exc:
            raise LlmUnavailableError("LLM недоступна или превышен таймаут") from exc
        except LlmError:
            raise
        raise LlmUnavailableError("LLM недоступна")

    async def chat(self, messages: Sequence[Mapping[str, str]]) -> str:
        return await self._request(messages, max_tokens=self._settings.max_output_tokens)

    async def check_connection(self) -> None:
        await self._request(
            [{"role": "user", "content": "ping"}],
            max_tokens=CHECK_MAX_TOKENS,
        )
