from collections.abc import Mapping
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from app.core.contracts import (
    PaymentCheckout,
    PaymentProviderError,
    PaymentState,
    PaymentStatus,
)
from app.core.settings import PlategaSettings
from app.modules.billing.security import verify_webhook_secret

CREATE_PAYMENT_PATH = "/transaction/process"
STATUS_PAYMENT_PATH = "/transaction/{provider_payment_id}"
CALLBACK_HEADER = "X-Callback-Secret"

STATUS_MAP: dict[str, PaymentStatus] = {
    "CONFIRMED": PaymentStatus.CONFIRMED,
    "CANCELED": PaymentStatus.CANCELED,
    "CANCELLED": PaymentStatus.CANCELED,
    "FAILED": PaymentStatus.FAILED,
    "ERROR": PaymentStatus.FAILED,
    "PENDING": PaymentStatus.PENDING,
    "CREATED": PaymentStatus.PENDING,
    "NEW": PaymentStatus.PENDING,
}


class PlategaPaymentProvider:
    name = "platega"

    def __init__(
        self,
        settings: PlategaSettings,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._settings = settings
        self._transport = transport

    def _credentials_headers(self) -> dict[str, str]:
        merchant_id = self._settings.merchant_id
        secret = self._settings.secret
        if merchant_id is None or secret is None:
            raise PaymentProviderError("Platega не настроена")
        return {
            "X-MerchantId": merchant_id,
            "X-Secret": secret.get_secret_value(),
            "Content-Type": "application/json",
        }

    async def _request(
        self, method: str, path: str, payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        headers = self._credentials_headers()
        try:
            async with httpx.AsyncClient(
                base_url=self._settings.base_url,
                timeout=self._settings.timeout_seconds,
                transport=self._transport,
            ) as client:
                response = await client.request(method, path, json=payload, headers=headers)
        except httpx.HTTPError as exc:
            raise PaymentProviderError("Platega недоступна") from exc
        if response.status_code >= 400:
            raise PaymentProviderError(f"Platega вернула HTTP {response.status_code}")
        try:
            body = response.json()
        except ValueError as exc:
            raise PaymentProviderError("Platega вернула некорректный ответ") from exc
        if not isinstance(body, dict):
            raise PaymentProviderError("Platega вернула некорректный ответ")
        nested = body.get("data")
        if isinstance(nested, dict):
            return nested
        return body

    async def create_payment(
        self,
        *,
        payment_id: UUID,
        workspace_id: UUID,
        plan_code: str,
        amount_minor: int,
        currency: str,
        return_url: str,
        failed_url: str,
    ) -> PaymentCheckout:
        payload = {
            "paymentMethod": "SBP",
            "paymentDetails": {"amount": amount_minor, "currency": currency},
            "description": f"UI Forge: тариф {plan_code}",
            "returnUrl": return_url,
            "failedUrl": failed_url,
            "payload": str(payment_id),
        }
        body = await self._request("POST", CREATE_PAYMENT_PATH, payload)
        provider_payment_id = _first_text(body, ("transactionId", "id", "paymentId"))
        payment_url = _first_text(body, ("redirectUrl", "url", "paymentUrl", "payment_url"))
        if provider_payment_id is None or payment_url is None:
            raise PaymentProviderError("Platega вернула неполный ответ")
        return PaymentCheckout(
            provider_payment_id=provider_payment_id,
            payment_url=payment_url,
        )

    async def get_payment(self, provider_payment_id: str) -> PaymentState:
        path = STATUS_PAYMENT_PATH.format(provider_payment_id=quote(provider_payment_id, safe=""))
        body = await self._request("GET", path)
        raw_status = str(body.get("status", "")).upper()
        status = STATUS_MAP.get(raw_status, PaymentStatus.PENDING)
        return PaymentState(
            provider_payment_id=_first_text(body, ("transactionId", "id")) or provider_payment_id,
            status=status,
            amount_minor=_amount_minor(body.get("amount")),
        )

    def verify_callback(self, headers: Mapping[str, str]) -> bool:
        return verify_webhook_secret(headers, CALLBACK_HEADER, self._settings.webhook_secret)


def _first_text(body: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = body.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _amount_minor(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None
