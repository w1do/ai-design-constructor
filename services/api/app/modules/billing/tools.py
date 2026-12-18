from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.contracts import ActorContext
from app.core.errors import AppError, ErrorCode
from app.core.mcp.context import ToolContext
from app.core.mcp.scopes import ApiKeyScope
from app.core.mcp.tools import McpTool, build_tool
from app.modules.billing.schemas import PlanCode
from app.modules.billing.serializers import (
    checkout_payload,
    payment_payload,
    plan_payload,
    subscription_payload,
)
from app.modules.billing.service import BillingService


class BillingPlansListInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BillingSubscriptionShowInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BillingCheckoutCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_code: PlanCode = Field(description="Оплачиваемый тариф: pro или studio")
    idempotency_key: str = Field(
        min_length=8,
        max_length=128,
        description="Ключ идемпотентности: повтор с тем же ключом не создаёт второй платёж",
    )
    confirm: bool = Field(
        default=False,
        description="Подтверждение смены тарифа: без true платёж не создаётся",
    )


class BillingPaymentsListInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cursor: str | None = Field(default=None, description="Курсор следующей страницы")
    limit: int = Field(default=30, ge=1, le=100, description="Сколько платежей вернуть")


def _agent(context: ToolContext) -> ActorContext:
    return ActorContext.agent(
        context.principal.created_by_user_id,
        context.principal.id,
    )


def build_tools() -> list[McpTool]:
    async def list_plans(context: ToolContext, params: BillingPlansListInput) -> dict[str, Any]:
        plans = await BillingService(context.session, context.container).list_plans()
        return {"data": [plan_payload(plan).model_dump(mode="json") for plan in plans]}

    async def show_subscription(
        context: ToolContext, params: BillingSubscriptionShowInput
    ) -> dict[str, Any]:
        workspace_id = context.principal.workspace_id
        subscription, plan, usage = await BillingService(
            context.session, context.container
        ).subscription(workspace_id)
        return {
            "data": subscription_payload(workspace_id, subscription, plan, usage).model_dump(
                mode="json"
            )
        }

    async def create_checkout(
        context: ToolContext, params: BillingCheckoutCreateInput
    ) -> dict[str, Any]:
        if not params.confirm:
            raise AppError(
                ErrorCode.CONFIRMATION_REQUIRED,
                "Подтвердите смену тарифа: передайте confirm=true",
                details={
                    "action": "billing_checkout_create",
                    "plan_code": params.plan_code.value,
                },
            )
        payment = await BillingService(context.session, context.container).create_checkout(
            actor=_agent(context),
            workspace_id=context.principal.workspace_id,
            plan_code=params.plan_code.value,
            idempotency_key=params.idempotency_key,
            return_url=None,
            failed_url=None,
        )
        return {"data": checkout_payload(payment).model_dump(mode="json")}

    async def list_payments(
        context: ToolContext, params: BillingPaymentsListInput
    ) -> dict[str, Any]:
        rows, next_cursor = await BillingService(context.session, context.container).list_payments(
            workspace_id=context.principal.workspace_id,
            cursor=params.cursor,
            limit=params.limit,
        )
        return {
            "data": [payment_payload(row).model_dump(mode="json") for row in rows],
            "next_cursor": next_cursor,
        }

    return [
        build_tool(
            name="billing_plans_list",
            description="Тарифы Free, Pro и Studio с ценами и лимитами",
            scope=ApiKeyScope.BILLING_VIEW,
            input_model=BillingPlansListInput,
            handler=list_plans,
        ),
        build_tool(
            name="billing_subscription_show",
            description="Текущий тариф workspace, его лимиты и расход ресурсов",
            scope=ApiKeyScope.BILLING_VIEW,
            input_model=BillingSubscriptionShowInput,
            handler=show_subscription,
        ),
        build_tool(
            name="billing_checkout_create",
            description=(
                "Создать платёж на тариф Pro или Studio; требует confirm=true "
                "и ключ идемпотентности"
            ),
            scope=ApiKeyScope.BILLING_MANAGE,
            input_model=BillingCheckoutCreateInput,
            handler=create_checkout,
        ),
        build_tool(
            name="billing_payments_list",
            description="Платежи workspace с суммами, статусами и причинами неуспеха",
            scope=ApiKeyScope.BILLING_VIEW,
            input_model=BillingPaymentsListInput,
            handler=list_payments,
        ),
    ]
