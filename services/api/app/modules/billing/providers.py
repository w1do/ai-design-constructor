from app.core.contracts import PaymentProviderPort
from app.core.registry import ModuleConfigurationError
from app.core.settings import Settings
from app.modules.billing.mock_provider import MockPaymentProvider
from app.modules.billing.platega import PlategaPaymentProvider


def build_payment_provider(settings: Settings) -> PaymentProviderPort:
    platega = settings.platega
    if (
        platega.merchant_id is not None
        and platega.secret is not None
        and platega.webhook_secret is not None
    ):
        return PlategaPaymentProvider(platega)
    if settings.environment == "production":
        raise ModuleConfigurationError(
            "В production задайте merchant_id, secret и webhook_secret Platega"
        )
    return MockPaymentProvider(settings)
