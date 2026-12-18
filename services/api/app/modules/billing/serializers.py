from app.modules.billing.models import BillingPlan, Payment, Subscription
from app.modules.billing.repository import WorkspaceUsage
from app.modules.billing.schemas import (
    CheckoutResponse,
    PaymentResponse,
    PlanLimitsResponse,
    PlanResponse,
    SubscriptionResponse,
    UsageResponse,
)


def plan_limits(plan: BillingPlan) -> PlanLimitsResponse:
    return PlanLimitsResponse(
        projects=plan.max_projects,
        generations_per_month=plan.max_generations_per_month,
        presets=plan.max_presets,
        members=plan.max_members,
    )


def plan_payload(plan: BillingPlan) -> PlanResponse:
    return PlanResponse(
        code=plan.code,
        name=plan.name,
        price_minor=plan.price_minor,
        currency=plan.currency,
        white_label=plan.white_label,
        limits=plan_limits(plan),
    )


def payment_message(payment: Payment) -> str:
    if payment.status == "succeeded":
        return "Оплата подтверждена, тариф обновлён"
    if payment.status == "failed":
        return payment.failure_reason or "Оплата не прошла"
    return "Ожидаем подтверждение оплаты"


def payment_payload(payment: Payment) -> PaymentResponse:
    return PaymentResponse(
        id=payment.id,
        plan_code=payment.plan_code,
        amount_minor=payment.amount_minor,
        currency=payment.currency,
        status=payment.status,
        failure_reason=payment.failure_reason,
        message=payment_message(payment),
        created_at=payment.created_at,
        paid_at=payment.paid_at,
    )


def checkout_payload(payment: Payment) -> CheckoutResponse:
    return CheckoutResponse(
        **payment_payload(payment).model_dump(),
        payment_url=payment.checkout_url,
    )


def subscription_payload(
    workspace_id: object,
    subscription: Subscription,
    plan: BillingPlan,
    usage: WorkspaceUsage,
) -> SubscriptionResponse:
    return SubscriptionResponse(
        workspace_id=workspace_id,
        plan=subscription.plan,
        plan_name=plan.name,
        status=subscription.status,
        current_period_end=subscription.current_period_end,
        white_label_available=plan.white_label,
        limits=plan_limits(plan),
        usage=UsageResponse(
            period_start=usage.period_start,
            projects=usage.projects,
            generations=usage.generations,
            presets=usage.presets,
            members=usage.members,
        ),
    )
