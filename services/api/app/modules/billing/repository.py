from dataclasses import dataclass
from datetime import date
from uuid import UUID

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import Base
from app.core.errors import AppError, ErrorCode
from app.core.pagination import CursorPosition
from app.modules.billing.catalog import PLAN_SEEDS
from app.modules.billing.limits import LimitResource, current_period_start
from app.modules.billing.models import BillingPlan, Payment, Subscription, UsageCounter

RESOURCE_TABLES: dict[LimitResource, str] = {
    LimitResource.PROJECTS: "project",
    LimitResource.PRESETS: "preset",
    LimitResource.MEMBERS: "membership",
}


@dataclass(frozen=True)
class WorkspaceUsage:
    period_start: date
    projects: int
    generations: int
    presets: int
    members: int


class PlanRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def ensure_seeded(self) -> None:
        existing = set((await self._session.execute(select(BillingPlan.code))).scalars().all())
        for seed in PLAN_SEEDS:
            if seed.code in existing:
                continue
            try:
                async with self._session.begin_nested():
                    self._session.add(
                        BillingPlan(
                            code=seed.code,
                            name=seed.name,
                            price_minor=seed.price_minor,
                            currency=seed.currency,
                            max_projects=seed.max_projects,
                            max_generations_per_month=seed.max_generations_per_month,
                            max_presets=seed.max_presets,
                            max_members=seed.max_members,
                            white_label=seed.white_label,
                        )
                    )
                    await self._session.flush()
            except IntegrityError:
                continue

    async def list_all(self) -> list[BillingPlan]:
        statement = select(BillingPlan).order_by(BillingPlan.price_minor, BillingPlan.code)
        return list((await self._session.execute(statement)).scalars().all())

    async def get(self, code: str) -> BillingPlan | None:
        statement = select(BillingPlan).where(BillingPlan.code == code)
        return (await self._session.execute(statement)).scalar_one_or_none()


class SubscriptionRepository:
    def __init__(self, session: AsyncSession, workspace_id: UUID) -> None:
        self._session = session
        self._workspace_id = workspace_id

    async def get(self) -> Subscription | None:
        statement = select(Subscription).where(Subscription.workspace_id == self._workspace_id)
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def get_or_create(self) -> Subscription:
        subscription = await self.get()
        if subscription is not None:
            return subscription
        subscription = Subscription(
            workspace_id=self._workspace_id,
            plan="free",
            status="active",
        )
        self._session.add(subscription)
        await self._session.flush()
        return subscription


class PaymentRepository:
    def __init__(self, session: AsyncSession, workspace_id: UUID) -> None:
        self._session = session
        self._workspace_id = workspace_id

    async def get(self, payment_id: UUID) -> Payment | None:
        statement = select(Payment).where(
            Payment.workspace_id == self._workspace_id,
            Payment.id == payment_id,
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def get_by_idempotency_key(self, key: str) -> Payment | None:
        statement = select(Payment).where(
            Payment.workspace_id == self._workspace_id,
            Payment.idempotency_key == key,
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def create(
        self,
        *,
        plan_code: str,
        amount_minor: int,
        currency: str,
        provider: str,
        idempotency_key: str | None,
    ) -> Payment:
        payment = Payment(
            workspace_id=self._workspace_id,
            plan_code=plan_code,
            amount_minor=amount_minor,
            currency=currency,
            status="pending",
            provider=provider,
            idempotency_key=idempotency_key,
        )
        self._session.add(payment)
        await self._session.flush()
        return payment

    async def list_page(self, cursor: CursorPosition | None, limit: int) -> list[Payment]:
        statement = select(Payment).where(Payment.workspace_id == self._workspace_id)
        if cursor is not None:
            statement = statement.where(
                or_(
                    Payment.created_at < cursor.created_at,
                    and_(Payment.created_at == cursor.created_at, Payment.id < cursor.id),
                )
            )
        statement = statement.order_by(Payment.created_at.desc(), Payment.id.desc()).limit(limit)
        return list((await self._session.execute(statement)).scalars().all())


class UsageRepository:
    def __init__(self, session: AsyncSession, workspace_id: UUID) -> None:
        self._session = session
        self._workspace_id = workspace_id

    async def get_counter(self, resource: str, period_start: date) -> UsageCounter | None:
        statement = select(UsageCounter).where(
            UsageCounter.workspace_id == self._workspace_id,
            UsageCounter.resource == resource,
            UsageCounter.period_start == period_start,
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def generation_count(self, period_start: date) -> int:
        counter = await self.get_counter(LimitResource.GENERATIONS.value, period_start)
        return 0 if counter is None else counter.count

    async def increment_generation(self, period_start: date, limit: int) -> int | None:
        statement = (
            update(UsageCounter)
            .where(
                UsageCounter.workspace_id == self._workspace_id,
                UsageCounter.resource == LimitResource.GENERATIONS.value,
                UsageCounter.period_start == period_start,
                UsageCounter.count < limit,
            )
            .values(count=UsageCounter.count + 1)
            .returning(UsageCounter.count)
        )
        value = (await self._session.execute(statement)).scalar_one_or_none()
        return None if value is None else int(value)

    async def add_generation(self, period_start: date) -> UsageCounter:
        counter = UsageCounter(
            workspace_id=self._workspace_id,
            resource=LimitResource.GENERATIONS.value,
            period_start=period_start,
            count=1,
        )
        self._session.add(counter)
        await self._session.flush()
        return counter


async def count_workspace_rows(
    session: AsyncSession, workspace_id: UUID, resource: LimitResource
) -> int:
    table_name = RESOURCE_TABLES.get(resource)
    if table_name is None:
        raise AppError(
            ErrorCode.VALIDATION_FAILED,
            "Ресурс не считается по строкам таблицы",
            details={"resource": resource.value},
        )
    table = Base.metadata.tables.get(table_name)
    if table is None:
        raise AppError(
            ErrorCode.INTERNAL_ERROR,
            "Таблица ресурса не зарегистрирована",
            details={"resource": resource.value},
        )
    statement = (
        select(func.count()).select_from(table).where(table.c["workspace_id"] == workspace_id)
    )
    value = (await session.execute(statement)).scalar_one()
    return int(value)


async def load_workspace_usage(session: AsyncSession, workspace_id: UUID) -> WorkspaceUsage:
    period_start = current_period_start()
    usage = UsageRepository(session, workspace_id)
    return WorkspaceUsage(
        period_start=period_start,
        projects=await count_workspace_rows(session, workspace_id, LimitResource.PROJECTS),
        generations=await usage.generation_count(period_start),
        presets=await count_workspace_rows(session, workspace_id, LimitResource.PRESETS),
        members=await count_workspace_rows(session, workspace_id, LimitResource.MEMBERS),
    )


async def find_payment_by_provider_payment_id(
    session: AsyncSession, provider_payment_id: str
) -> Payment | None:
    statement = select(Payment).where(Payment.provider_payment_id == provider_payment_id)
    return (await session.execute(statement)).scalar_one_or_none()
