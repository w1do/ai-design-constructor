from datetime import UTC, date, datetime
from enum import StrEnum
from typing import NoReturn

from app.core.db import utc_now
from app.core.errors import AppError, ErrorCode
from app.modules.billing.models import BillingPlan


class LimitResource(StrEnum):
    PROJECTS = "projects"
    GENERATIONS = "generations"
    PRESETS = "presets"
    MEMBERS = "members"


def parse_limit_resource(resource: str) -> LimitResource:
    try:
        return LimitResource(resource)
    except ValueError as exc:
        raise AppError(
            ErrorCode.VALIDATION_FAILED,
            "Неизвестный ресурс лимита",
            details={"resource": resource},
        ) from exc


def current_period_start(moment: datetime | None = None) -> date:
    current = (moment or utc_now()).astimezone(UTC)
    return date(current.year, current.month, 1)


def limit_for_plan(plan: BillingPlan, resource: LimitResource) -> int:
    if resource is LimitResource.PROJECTS:
        return plan.max_projects
    if resource is LimitResource.GENERATIONS:
        return plan.max_generations_per_month
    if resource is LimitResource.PRESETS:
        return plan.max_presets
    return plan.max_members


def suggested_plan_code(
    plans: list[BillingPlan],
    current: BillingPlan,
    resource: LimitResource,
    used: int,
) -> str | None:
    candidates = [
        plan
        for plan in plans
        if plan.code != current.code
        and plan.price_minor > current.price_minor
        and limit_for_plan(plan, resource) > used
    ]
    if not candidates:
        return None
    return min(candidates, key=lambda plan: plan.price_minor).code


def raise_limit_exceeded(
    *,
    resource: LimitResource,
    plan: BillingPlan,
    used: int,
    limit: int,
    plans: list[BillingPlan],
) -> NoReturn:
    suggested = suggested_plan_code(plans, plan, resource, used)
    raise AppError(
        ErrorCode.LIMIT_EXCEEDED,
        f"Лимит тарифа {plan.name} исчерпан: использовано {used} из {limit}",
        details={
            "resource": resource.value,
            "limit": limit,
            "used": used,
            "suggested_plan": suggested,
        },
    )
