import hmac
from collections.abc import Mapping

from pydantic import SecretStr


def verify_webhook_secret(
    headers: Mapping[str, str], header_name: str, expected: SecretStr | None
) -> bool:
    if expected is None:
        return False
    supplied = header_value(headers, header_name)
    if supplied is None:
        return False
    return hmac.compare_digest(
        supplied.encode("utf-8"),
        expected.get_secret_value().encode("utf-8"),
    )


def header_value(headers: Mapping[str, str], header_name: str) -> str | None:
    target = header_name.lower()
    for key, value in headers.items():
        if key.lower() == target:
            return value
    return None
