import pytest
from app.core.safe_http import (
    UnsafeUrlError,
    resolve_public_host,
    safe_http_request,
    validate_public_url,
)


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/admin",
        "http://10.0.0.5/",
        "http://172.16.0.1/",
        "http://192.168.1.1/",
        "http://169.254.169.254/latest/meta-data",
        "http://0.0.0.0/",
        "http://[::1]/",
        "http://[fc00::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://localhost/",
        "http://service.localhost/",
        "http://metadata.google.internal/",
        "http://internal.local/",
        "file:///etc/passwd",
        "gopher://example.com/",
        "http://user:password@example.com/",
        "http:///no-host",
    ],
)
def test_validate_public_url_blocks_unsafe_targets(url: str) -> None:
    with pytest.raises(UnsafeUrlError):
        validate_public_url(url)


def test_validate_public_url_allows_public_http_urls() -> None:
    assert validate_public_url("https://example.com/path?x=1") == "https://example.com/path?x=1"
    assert validate_public_url("https://8.8.8.8/api") == "https://8.8.8.8/api"


async def test_resolve_public_host_rejects_loopback() -> None:
    with pytest.raises(UnsafeUrlError):
        await resolve_public_host("127.0.0.1")
    with pytest.raises(UnsafeUrlError):
        await resolve_public_host("localhost")
    with pytest.raises(UnsafeUrlError):
        await resolve_public_host("::1")


async def test_safe_http_request_rejects_private_target_before_network() -> None:
    with pytest.raises(UnsafeUrlError):
        await safe_http_request("GET", "http://127.0.0.1:8080/secret")
    with pytest.raises(UnsafeUrlError):
        await safe_http_request("GET", "http://169.254.169.254/latest/meta-data")


async def test_resolve_public_host_accepts_public_literal() -> None:
    addresses = await resolve_public_host("8.8.8.8")
    assert addresses == ["8.8.8.8"]


def test_validate_public_url_allows_trusted_private_address() -> None:
    url = "http://240.0.0.8:8080/v1"
    assert validate_public_url(url, trusted_hosts=["240.0.0.8"]) == url


async def test_resolve_public_host_allows_trusted_private_address() -> None:
    addresses = await resolve_public_host("10.0.0.5", trusted_hosts=["10.0.0.5"])
    assert addresses == ["10.0.0.5"]


@pytest.mark.parametrize(
    "host",
    ["127.0.0.1", "169.254.169.254", "::1"],
)
def test_trusted_hosts_do_not_allow_loopback_or_metadata(host: str) -> None:
    netloc = f"[{host}]" if ":" in host else host
    with pytest.raises(UnsafeUrlError):
        validate_public_url(f"http://{netloc}/", trusted_hosts=[host])


async def test_trusted_hosts_do_not_allow_loopback_resolution() -> None:
    with pytest.raises(UnsafeUrlError):
        await resolve_public_host("127.0.0.1", trusted_hosts=["127.0.0.1"])
