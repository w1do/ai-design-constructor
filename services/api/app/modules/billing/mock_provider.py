from collections.abc import Mapping
from uuid import UUID

from app.core.contracts import (
    PaymentCheckout,
    PaymentProviderError,
    PaymentState,
    PaymentStatus,
)
from app.core.settings import Settings
from app.modules.billing.security import verify_webhook_secret

CALLBACK_HEADER = "X-Callback-Secret"


class MockPaymentProvider:
    name = "mock"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._states: dict[str, PaymentState] = {}
        self.fail_create = False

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
        if self.fail_create:
            raise PaymentProviderError("Платёж отклонён провайдером")
        provider_payment_id = f"mock_{payment_id.hex}"
        self._states[provider_payment_id] = PaymentState(
            provider_payment_id=provider_payment_id,
            status=PaymentStatus.CONFIRMED,
            amount_minor=amount_minor,
        )
        payment_url = (
            f"{self._settings.services.frontend_url}/billing/checkout/mock?payment_id={payment_id}"
        )
        return PaymentCheckout(
            provider_payment_id=provider_payment_id,
            payment_url=payment_url,
        )

    async def get_payment(self, provider_payment_id: str) -> PaymentState:
        state = self._states.get(provider_payment_id)
        if state is None:
            raise PaymentProviderError("Платёж не найден у провайдера")
        return state

    def set_status(
        self,
        provider_payment_id: str,
        status: PaymentStatus,
        amount_minor: int | None = None,
    ) -> None:
        current = self._states.get(provider_payment_id)
        if current is None:
            raise KeyError(provider_payment_id)
        self._states[provider_payment_id] = PaymentState(
            provider_payment_id=provider_payment_id,
            status=status,
            amount_minor=current.amount_minor if amount_minor is None else amount_minor,
        )

    def verify_callback(self, headers: Mapping[str, str]) -> bool:
        return verify_webhook_secret(
            headers, CALLBACK_HEADER, self._settings.platega.webhook_secret
        )
