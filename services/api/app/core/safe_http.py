import asyncio
import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

import httpx

BLOCKED_HOST_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa")
BLOCKED_HOSTS = {"localhost", "metadata.google.internal", "metadata"}


class UnsafeUrlError(ValueError):
    pass


@dataclass(frozen=True)
class SafeHttpResponse:
    url: str
    status_code: int
    headers: dict[str, str]
    content: bytes


def _is_public_address(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or not ip.is_global
    )


def validate_public_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise UnsafeUrlError("Разрешены только схемы http и https")
    if parsed.username or parsed.password:
        raise UnsafeUrlError("Учётные данные в URL запрещены")
    hostname = parsed.hostname
    if not hostname:
        raise UnsafeUrlError("В URL не указан хост")
    host = hostname.lower().rstrip(".")
    if host in BLOCKED_HOSTS or host.endswith(BLOCKED_HOST_SUFFIXES):
        raise UnsafeUrlError(f"Хост заблокирован: {hostname}")
    try:
        ip_address = ipaddress.ip_address(host)
    except ValueError:
        return url
    if not _is_public_address(str(ip_address)):
        raise UnsafeUrlError(f"Адрес не является публичным: {hostname}")
    return url


async def resolve_public_host(host: str, port: int | None = None) -> list[str]:
    loop = asyncio.get_running_loop()
    try:
        records = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise UnsafeUrlError(f"Не удалось разрешить хост: {host}") from exc
    if not records:
        raise UnsafeUrlError(f"Хост не разрешился: {host}")
    addresses: list[str] = []
    for record in records:
        address = str(record[4][0])
        if not _is_public_address(address):
            raise UnsafeUrlError(f"Хост {host} указывает на непубличный адрес {address}")
        if address not in addresses:
            addresses.append(address)
    return addresses


async def safe_http_request(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout_seconds: float = 10.0,
    max_redirects: int = 3,
    max_response_bytes: int = 5_000_000,
) -> SafeHttpResponse:
    current_url = url
    for _ in range(max_redirects + 1):
        validate_public_url(current_url)
        parsed = urlparse(current_url)
        if parsed.hostname is None:
            raise UnsafeUrlError("В URL не указан хост")
        await resolve_public_host(parsed.hostname, parsed.port)
        async with httpx.AsyncClient(follow_redirects=False, timeout=timeout_seconds) as client:
            async with client.stream(method, current_url, headers=headers) as response:
                if response.is_redirect:
                    location = response.headers.get("location")
                    if not location:
                        raise UnsafeUrlError("Перенаправление без Location")
                    current_url = urljoin(current_url, location)
                    continue
                content = bytearray()
                async for chunk in response.aiter_bytes():
                    content.extend(chunk)
                    if len(content) > max_response_bytes:
                        raise UnsafeUrlError("Ответ превышает допустимый размер")
                return SafeHttpResponse(
                    url=current_url,
                    status_code=response.status_code,
                    headers=dict(response.headers),
                    content=bytes(content),
                )
    raise UnsafeUrlError("Слишком много перенаправлений")
