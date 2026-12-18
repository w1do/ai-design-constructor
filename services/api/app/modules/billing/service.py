from collections.abc import Mapping
from datetime import timedelta
from typing import cast
from urllib.parse import urlparse
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container
from app.core.contracts import (
    ActorContext,
    AuditEvent,
    PaymentProviderError,
    PaymentProviderPort,
    PaymentStatus,
)
from app.core.db import utc_now
from app.core.errors import AppError, ErrorCode
from app.core.pagination import CursorPosition, decode_cursor, encode_cursor
from app.modules.billing.models import BillingPlan, Payment, Subscription
from app.modules.billing.repository import (
    PaymentRepository,
    PlanRepository,
    SubscriptionRepository,
    WorkspaceUsage,
    find_payment_by_provider_payment_id,
    load_workspace_usage,
)

SUBSCRIPTION_PERIOD_DAYS = 30


class BillingService:
    def __init__(self, session: AsyncSession, container: Container) -> None:
        self._session = session
        self._container = container

    async def list_plans(self) -> list[BillingPlan]:
        plans = PlanRepository(self._session)
        await plans.ensure_seeded()
        return await plans.list_all()

    async def subscription(
        self, workspace_id: UUID
    ) -> tuple[Subscription, BillingPlan, WorkspaceUsage]:
        plans = PlanRepository(self._session)
        await plans.ensure_seeded()
        subscription = await SubscriptionRepository(self._session, workspace_id).get_or_create()
        plan = await self._plan_or_error(subscription.plan)
        usage = await load_workspace_usage(self._session, workspace_id)
        return subscription, plan, usage

    async def _plan_or_error(self, plan_code: str) -> BillingPlan:
        plans = PlanRepository(self._session)
        await plans.ensure_seeded()
        plan = await plans.get(plan_code)
        if plan is None:
            plan = await plans.get("free")
        if plan is None:
            raise AppError(ErrorCode.INTERNAL_ERROR, "Тариф не найден")
        return plan

    def _provider(self) -> PaymentProviderPort:
        return cast(PaymentProviderPort, self._container.resolve(PaymentProviderPort))

    def _allowed_return_hosts(self) -> set[str]:
        settings = self._container.settings
        hosts = {host.lower() for host in settings.platega.allowed_return_hosts}
        frontend_host = urlparse(settings.services.frontend_url).hostname
        if frontend_host:
            hosts.add(frontend_host.lower())
        for configured in (settings.platega.return_url, settings.platega.failed_url):
            if configured:
                parsed = urlparse(configured)
                if parsed.hostname:
                    hosts.add(parsed.hostname.lower())
        return hosts

    def _resolve_return_urls(
        self, requested_return: str | None, requested_failed: str | None
    ) -> tuple[str, str]:
        settings = self._container.settings
        default_return = (
            settings.platega.return_url or f"{settings.services.frontend_url}/billing/success"
        )
        default_failed = (
            settings.platega.failed_url or f"{settings.services.frontend_url}/billing/failed"
        )
        allowed = self._allowed_return_hosts()
        resolved: list[str] = []
        for field, requested, default in (
            ("return_url", requested_return, default_return),
            ("failed_url", requested_failed, default_failed),
        ):
            candidate = (requested or default).strip()
            parsed = urlparse(candidate)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
            ):
                raise AppError(
                    ErrorCode.VALIDATION_FAILED,
                    "Некорректный адрес возврата",
                    details={"field": field},
                )
            if parsed.hostname.lower() not in allowed:
                raise AppError(
                    ErrorCode.VALIDATION_FAILED,
                    "Адрес возврата должен вести на разрешённый хост",
                    details={"field": field, "host": parsed.hostname},
                )
            resolved.append(candidate)
        return resolved[0], resolved[1]

    async def create_checkout(
        self,
        *,
        actor: ActorContext,
        workspace_id: UUID,
        plan_code: str,
        idempotency_key: str | None,
        return_url: str | None,
        failed_url: str | None,
    ) -> Payment:
        plan = await self._plan_or_error(plan_code)
        if plan.code != plan_code:
            raise AppError(
                ErrorCode.VALIDATION_FAILED,
                "Тариф не найден",
                details={"plan_code": plan_code},
            )
        if plan.price_minor <= 0:
            raise AppError(
                ErrorCode.VALIDATION_FAILED,
                "Тариф не требует оплаты",
                details={"plan_code": plan.code},
            )
        key = self._clean_idempotency_key(idempotency_key)
        resolved_return, resolved_failed = self._resolve_return_urls(return_url, failed_url)
        payments = PaymentRepository(self._session, workspace_id)
        if key is not None:
            existing = await payments.get_by_idempotency_key(key)
            if existing is not None:
                return self._replay_checkout(existing, plan, key)
        provider = self._provider()
        payment = await self._create_payment(payments, plan, provider.name, key)
        try:
            checkout = await provider.create_payment(
                payment_id=payment.id,
                workspace_id=workspace_id,
                plan_code=plan.code,
                amount_minor=payment.amount_minor,
                currency=payment.currency,
                return_url=resolved_return,
                failed_url=resolved_failed,
            )
        except PaymentProviderError:
            payment.status = "failed"
            payment.failure_reason = "Не удалось создать платёж у провайдера"
            await self._session.flush()
            await self._audit(
                actor=actor,
                workspace_id=workspace_id,
                action="billing.payment_failed",
                entity="payment",
                entity_id=str(payment.id),
                details={
                    "plan_code": payment.plan_code,
                    "amount_minor": payment.amount_minor,
                    "currency": payment.currency,
                    "reason": payment.failure_reason,
                },
            )
            return payment
        payment.provider_payment_id = checkout.provider_payment_id
        payment.checkout_url = checkout.payment_url
        await self._session.flush()
        await self._audit(
            actor=actor,
            workspace_id=workspace_id,
            action="billing.checkout_created",
            entity="payment",
            entity_id=str(payment.id),
            details={
                "plan_code": payment.plan_code,
                "amount_minor": payment.amount_minor,
                "currency": payment.currency,
                "provider": provider.name,
            },
        )
        return payment

    def _clean_idempotency_key(self, key: str | None) -> str | None:
        if key is None:
            return None
        cleaned = key.strip()
        if len(cleaned) < 8 or len(cleaned) > 128:
            raise AppError(
                ErrorCode.VALIDATION_FAILED,
                "Ключ идемпотентности должен быть от 8 до 128 символов",
                details={"field": "idempotency_key"},
            )
        return cleaned

    def _replay_checkout(self, payment: Payment, plan: BillingPlan, key: str) -> Payment:
        if payment.plan_code != plan.code or payment.amount_minor != plan.price_minor:
            raise AppError(
                ErrorCode.IDEMPOTENCY_CONFLICT,
                "Ключ идемпотентности уже использован с другими аргументами",
                details={"idempotency_key": key},
            )
        return payment

    async def _create_payment(
        self,
        payments: PaymentRepository,
        plan: BillingPlan,
        provider_name: str,
        key: str | None,
    ) -> Payment:
        try:
            async with self._session.begin_nested():
                return await payments.create(
                    plan_code=plan.code,
                    amount_minor=plan.price_minor,
                    currency=plan.currency,
                    provider=provider_name,
                    idempotency_key=key,
                )
        except IntegrityError:
            existing = await payments.get_by_idempotency_key(key) if key is not None else None
            if existing is None or key is None:
                raise
            return self._replay_checkout(existing, plan, key)

    async def list_payments(
        self, *, workspace_id: UUID, cursor: str | None, limit: int
    ) -> tuple[list[Payment], str | None]:
        repository = PaymentRepository(self._session, workspace_id)
        position = decode_cursor(cursor)
        rows = await repository.list_page(position, limit + 1)
        page = rows[:limit]
        next_cursor = None
        if len(rows) > limit and page:
            last = page[-1]
            next_cursor = encode_cursor(CursorPosition(created_at=last.created_at, id=last.id))
        return page, next_cursor

    async def handle_payment_callback(
        self, *, headers: Mapping[str, str], provider_payment_id: str
    ) -> Payment:
        provider = self._provider()
        if not provider.verify_callback(headers):
            raise AppError(ErrorCode.FORBIDDEN, "Неверный секрет вебхука")
        payment = await find_payment_by_provider_payment_id(self._session, provider_payment_id)
        if payment is None or payment.provider != provider.name:
            raise AppError(ErrorCode.NOT_FOUND, "Платёж не найден")
        if payment.status != "pending":
            return payment
        try:
            state = await provider.get_payment(provider_payment_id)
        except PaymentProviderError as exc:
            raise AppError(
                ErrorCode.PAYMENT_FAILED,
                "Не удалось проверить статус платежа у провайдера",
                details={"payment_id": str(payment.id)},
            ) from exc
        if state.status is PaymentStatus.CONFIRMED:
            if state.amount_minor is not None and state.amount_minor != payment.amount_minor:
                await self._fail_payment(payment, "Сумма платежа не совпадает с суммой счёта")
                return payment
            await self._apply_paid(payment)
            return payment
        if state.status is PaymentStatus.CANCELED:
            await self._fail_payment(payment, "Платёж отменён провайдером")
        elif state.status is PaymentStatus.FAILED:
            await self._fail_payment(payment, "Платёж отклонён провайдером")
        return payment

    async def _fail_payment(self, payment: Payment, reason: str) -> None:
        payment.status = "failed"
        payment.failure_reason = reason
        await self._session.flush()
        await self._audit(
            actor=ActorContext.system(),
            workspace_id=payment.workspace_id,
            action="billing.payment_failed",
            entity="payment",
            entity_id=str(payment.id),
            details={
                "plan_code": payment.plan_code,
                "amount_minor": payment.amount_minor,
                "currency": payment.currency,
                "reason": reason,
            },
        )

    async def _apply_paid(self, payment: Payment) -> None:
        plan = await self._plan_or_error(payment.plan_code)
        if plan.code != payment.plan_code:
            raise AppError(ErrorCode.INTERNAL_ERROR, "Оплаченный тариф не найден")
        subscription = await SubscriptionRepository(
            self._session, payment.workspace_id
        ).get_or_create()
        previous_plan = subscription.plan
        now = utc_now()
        payment.status = "succeeded"
        payment.paid_at = now
        payment.failure_reason = None
        subscription.plan = payment.plan_code
        subscription.status = "active"
        subscription.provider = payment.provider
        subscription.provider_subscription_id = payment.provider_payment_id
        subscription.current_period_end = now + timedelta(days=SUBSCRIPTION_PERIOD_DAYS)
        await self._session.flush()
        actor = ActorContext.system()
        await self._audit(
            actor=actor,
            workspace_id=payment.workspace_id,
            action="billing.payment_succeeded",
            entity="payment",
            entity_id=str(payment.id),
            details={
                "plan_code": payment.plan_code,
                "amount_minor": payment.amount_minor,
                "currency": payment.currency,
            },
        )
        await self._audit(
            actor=actor,
            workspace_id=payment.workspace_id,
            action="billing.subscription_changed",
            entity="subscription",
            entity_id=str(payment.workspace_id),
            details={
                "previous_plan": previous_plan,
                "plan": payment.plan_code,
                "payment_id": str(payment.id),
                "current_period_end": subscription.current_period_end.isoformat()
                if subscription.current_period_end
                else None,
            },
        )

    async def _audit(
        self,
        *,
        actor: ActorContext,
        workspace_id: UUID,
        action: str,
        entity: str,
        entity_id: str,
        details: dict[str, object] | None,
    ) -> None:
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action=action,
                entity=entity,
                entity_id=entity_id,
                details=details,
            ),
        )
