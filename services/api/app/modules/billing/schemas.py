from datetime import date, datetime
from enum import StrEnum
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class PlanCode(StrEnum):
    FREE = "free"
    PRO = "pro"
    STUDIO = "studio"


class PlanLimitsResponse(BaseModel):
    projects: int = Field(description="Сколько проектов доступно на тарифе")
    generations_per_month: int = Field(description="Сколько генераций в месяц доступно")
    presets: int = Field(description="Сколько пресетов доступно")
    members: int = Field(description="Сколько участников доступно")


class PlanResponse(BaseModel):
    code: str = Field(description="Код тарифа: free, pro или studio")
    name: str = Field(description="Название тарифа")
    price_minor: int = Field(description="Цена в минорных единицах за период")
    currency: str = Field(description="Код валюты")
    white_label: bool = Field(description="Открывает ли тариф White Label")
    limits: PlanLimitsResponse = Field(description="Лимиты тарифа")


class UsageResponse(BaseModel):
    period_start: date = Field(description="Начало текущего периода учёта генераций")
    projects: int = Field(description="Сколько проектов уже создано")
    generations: int = Field(description="Сколько генераций израсходовано за период")
    presets: int = Field(description="Сколько пресетов уже создано")
    members: int = Field(description="Сколько участников в workspace")


class SubscriptionResponse(BaseModel):
    workspace_id: UUID = Field(description="Идентификатор workspace")
    plan: str = Field(description="Текущий тариф workspace")
    plan_name: str = Field(description="Название текущего тарифа")
    status: str = Field(description="Статус подписки")
    current_period_end: datetime | None = Field(description="Конец оплаченного периода")
    white_label_available: bool = Field(description="Доступен ли White Label на тарифе")
    limits: PlanLimitsResponse = Field(description="Лимиты текущего тарифа")
    usage: UsageResponse = Field(description="Текущее потребление ресурсов")


class PaymentResponse(BaseModel):
    id: UUID = Field(description="Идентификатор платежа")
    plan_code: str = Field(description="Тариф, который оплачивается")
    amount_minor: int = Field(description="Сумма в минорных единицах")
    currency: str = Field(description="Код валюты")
    status: str = Field(description="Статус платежа: pending, succeeded или failed")
    failure_reason: str | None = Field(description="Причина неуспеха платежа")
    message: str = Field(description="Понятное человеку состояние оплаты")
    created_at: datetime = Field(description="Когда платёж создан")
    paid_at: datetime | None = Field(description="Когда платёж подтверждён")


class CheckoutResponse(PaymentResponse):
    payment_url: str | None = Field(description="Ссылка на оплату у провайдера")


class CheckoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_code: PlanCode = Field(description="Оплачиваемый тариф: pro или studio")
    return_url: str | None = Field(
        default=None,
        max_length=2048,
        description="Адрес возврата после оплаты; хост должен быть разрешён настройками",
    )
    failed_url: str | None = Field(
        default=None,
        max_length=2048,
        description="Адрес возврата после неуспешной оплаты; хост должен быть разрешён",
    )
    idempotency_key: str | None = Field(
        default=None,
        min_length=8,
        max_length=128,
        description="Ключ повтора оплаты: повтор с тем же ключом не создаёт новый платёж",
    )


class PaymentCallbackRequest(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    id: str = Field(
        min_length=1,
        max_length=128,
        validation_alias=AliasChoices("id", "transactionId", "paymentId"),
        description="Идентификатор платежа у провайдера",
    )
    status: str = Field(
        default="",
        max_length=32,
        description="Статус из callback провайдера; подтверждается повторным запросом",
    )
