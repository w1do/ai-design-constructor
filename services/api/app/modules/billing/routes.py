from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.core.contracts import ActorContext, MembershipRole
from app.core.dependencies import (
    ContainerDep,
    SessionDep,
    WorkspaceAccess,
    require_role,
)
from app.core.errors import AppError, ErrorCode
from app.core.schemas import DataResponse, ListResponse
from app.modules.billing.schemas import (
    CheckoutRequest,
    CheckoutResponse,
    PaymentCallbackRequest,
    PaymentResponse,
    PlanResponse,
    SubscriptionResponse,
)
from app.modules.billing.serializers import (
    checkout_payload,
    payment_payload,
    plan_payload,
    subscription_payload,
)
from app.modules.billing.service import BillingService

billing_router = APIRouter(prefix="/billing", tags=["billing"])


async def payment_webhook_rate_limit(request: Request) -> None:
    settings = request.app.state.settings
    limiter = request.app.state.rate_limiter
    client = request.client.host if request.client else "unknown"
    result = await limiter.check(
        f"billing_webhook:{client}",
        limit=settings.billing.webhook_attempts_per_minute,
        window_seconds=settings.security.rate_limit.window_seconds,
    )
    if not result.allowed:
        raise AppError(
            ErrorCode.RATE_LIMITED,
            "Слишком много запросов вебхука, повторите позже",
            details={"retry_after_seconds": result.retry_after_seconds},
            headers={"Retry-After": str(result.retry_after_seconds)},
        )


WebhookRateLimitDep = Annotated[None, Depends(payment_webhook_rate_limit)]


@billing_router.get("/plans", response_model=DataResponse[list[PlanResponse]])
async def list_plans(
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[list[PlanResponse]]:
    plans = await BillingService(session, container).list_plans()
    return DataResponse(data=[plan_payload(plan) for plan in plans])


@billing_router.get("/subscription", response_model=DataResponse[SubscriptionResponse])
async def show_subscription(
    access: Annotated[
        WorkspaceAccess,
        Depends(require_role(MembershipRole.ADMIN, MembershipRole.EDITOR, MembershipRole.VIEWER)),
    ],
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[SubscriptionResponse]:
    subscription, plan, usage = await BillingService(session, container).subscription(
        access.workspace_id
    )
    return DataResponse(data=subscription_payload(access.workspace_id, subscription, plan, usage))


@billing_router.post(
    "/checkout",
    status_code=status.HTTP_201_CREATED,
    response_model=DataResponse[CheckoutResponse],
)
async def create_checkout(
    payload: CheckoutRequest,
    request: Request,
    access: Annotated[WorkspaceAccess, Depends(require_role(MembershipRole.ADMIN))],
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[CheckoutResponse]:
    idempotency_key = payload.idempotency_key or request.headers.get("Idempotency-Key")
    payment = await BillingService(session, container).create_checkout(
        actor=ActorContext.human(access.user.id),
        workspace_id=access.workspace_id,
        plan_code=payload.plan_code.value,
        idempotency_key=idempotency_key or None,
        return_url=payload.return_url,
        failed_url=payload.failed_url,
    )
    return DataResponse(data=checkout_payload(payment))


@billing_router.get("/payments", response_model=DataResponse[ListResponse[PaymentResponse]])
async def list_payments(
    access: Annotated[WorkspaceAccess, Depends(require_role(MembershipRole.ADMIN))],
    session: SessionDep,
    container: ContainerDep,
    cursor: Annotated[str | None, Query(description="Курсор следующей страницы")] = None,
    limit: Annotated[int, Query(ge=1, le=100, description="Сколько платежей вернуть")] = 30,
) -> DataResponse[ListResponse[PaymentResponse]]:
    rows, next_cursor = await BillingService(session, container).list_payments(
        workspace_id=access.workspace_id,
        cursor=cursor,
        limit=limit,
    )
    return DataResponse(
        data=ListResponse(
            data=[payment_payload(row) for row in rows],
            next_cursor=next_cursor,
        )
    )


@billing_router.post("/webhooks/platega", response_model=DataResponse[PaymentResponse])
async def platega_webhook(
    payload: PaymentCallbackRequest,
    request: Request,
    session: SessionDep,
    container: ContainerDep,
    _: WebhookRateLimitDep,
) -> DataResponse[PaymentResponse]:
    payment = await BillingService(session, container).handle_payment_callback(
        headers=dict(request.headers),
        provider_payment_id=payload.id,
    )
    return DataResponse(data=payment_payload(payment))
