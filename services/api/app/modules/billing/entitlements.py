import contextlib
from collections.abc import AsyncIterator
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db import request_session
from app.core.errors import AppError, ErrorCode
from app.modules.billing.limits import (
    LimitResource,
    current_period_start,
    limit_for_plan,
    parse_limit_resource,
    raise_limit_exceeded,
)
from app.modules.billing.models import BillingPlan
from app.modules.billing.repository import (
    PlanRepository,
    SubscriptionRepository,
    UsageRepository,
    count_workspace_rows,
)


class BillingEntitlements:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    @contextlib.asynccontextmanager
    async def _session(self) -> AsyncIterator[AsyncSession]:
        active = request_session.get()
        if active is not None:
            yield active
            return
        async with self._session_factory() as session, session.begin():
            yield session

    async def can_use_white_label(self, workspace_id: UUID) -> bool:
        async with self._session() as session:
            plans = PlanRepository(session)
            await plans.ensure_seeded()
            subscription = await SubscriptionRepository(session, workspace_id).get()
            if subscription is None or subscription.status != "active":
                return False
            plan = await plans.get(subscription.plan)
            return bool(plan is not None and plan.white_label)

    async def check_limit(self, workspace_id: UUID, resource: str) -> None:
        limit_resource = parse_limit_resource(resource)
        async with self._session() as session:
            await self._check_limit(session, workspace_id, limit_resource)

    async def _check_limit(
        self, session: AsyncSession, workspace_id: UUID, resource: LimitResource
    ) -> None:
        plans = PlanRepository(session)
        await plans.ensure_seeded()
        subscription = await SubscriptionRepository(session, workspace_id).get()
        plan_code = subscription.plan if subscription is not None else "free"
        plan = await plans.get(plan_code)
        if plan is None:
            plan = await plans.get("free")
        if plan is None:
            raise AppError(ErrorCode.INTERNAL_ERROR, "Тариф workspace не найден")
        all_plans = await plans.list_all()
        if resource is LimitResource.GENERATIONS:
            await self._consume_generation(session, workspace_id, plan, all_plans)
            return
        used = await count_workspace_rows(session, workspace_id, resource)
        limit = limit_for_plan(plan, resource)
        if used >= limit:
            raise_limit_exceeded(
                resource=resource,
                plan=plan,
                used=used,
                limit=limit,
                plans=all_plans,
            )

    async def _consume_generation(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        plan: BillingPlan,
        all_plans: list[BillingPlan],
    ) -> None:
        period_start = current_period_start()
        limit = plan.max_generations_per_month
        usage = UsageRepository(session, workspace_id)
        if limit <= 0:
            raise_limit_exceeded(
                resource=LimitResource.GENERATIONS,
                plan=plan,
                used=await usage.generation_count(period_start),
                limit=limit,
                plans=all_plans,
            )
        if await usage.increment_generation(period_start, limit) is not None:
            return
        counter = await usage.get_counter(LimitResource.GENERATIONS.value, period_start)
        if counter is not None:
            raise_limit_exceeded(
                resource=LimitResource.GENERATIONS,
                plan=plan,
                used=counter.count,
                limit=limit,
                plans=all_plans,
            )
        try:
            async with session.begin_nested():
                await usage.add_generation(period_start)
            return
        except IntegrityError:
            pass
        if await usage.increment_generation(period_start, limit) is not None:
            return
        counter = await usage.get_counter(LimitResource.GENERATIONS.value, period_start)
        raise_limit_exceeded(
            resource=LimitResource.GENERATIONS,
            plan=plan,
            used=0 if counter is None else counter.count,
            limit=limit,
            plans=all_plans,
        )
