import contextlib
import json
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID

import httpx
import pytest
from app.core.contracts import PaymentProviderError, PaymentProviderPort, PaymentStatus
from app.core.errors import AppError, ErrorCode
from app.core.registry import ModuleConfigurationError
from app.core.settings import BillingSettings, PlategaSettings, Settings
from app.modules.audit.models import AuditLog
from app.modules.billing.entitlements import BillingEntitlements
from app.modules.billing.mock_provider import MockPaymentProvider
from app.modules.billing.models import Payment, Subscription
from app.modules.billing.platega import PlategaPaymentProvider
from app.modules.billing.providers import build_payment_provider
from app.modules.pipeline.models import Project
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import select
from support import (
    Account,
    add_member,
    build_settings,
    create_account,
    create_api_key,
    create_workspace,
    error_code,
    make_client,
    opened_session,
    running_app,
)
from test_mcp import call_tool, mcp_session, tool_names
from uiforge_design_system import PresetCatalog

WEBHOOK_SECRET = "platega-webhook-secret-for-tests"


def billing_settings(**kwargs: Any) -> Settings:
    settings = build_settings(
        enabled_modules=["identity", "workspaces", "audit", "billing"],
        **kwargs,
    )
    platega = PlategaSettings(
        webhook_secret=SecretStr(WEBHOOK_SECRET),
        allowed_return_hosts=["frontend.test"],
    )
    return settings.model_copy(update={"platega": platega})


@pytest.fixture
def billing_config() -> Settings:
    return billing_settings()


@pytest.fixture
async def billing_app(billing_config: Settings) -> AsyncIterator[FastAPI]:
    async with running_app(billing_config) as application:
        yield application


FULL_MODULES = ["identity", "workspaces", "audit", "pipeline", "presets", "export", "billing"]


@contextlib.asynccontextmanager
async def full_billing_app(tmp_path: Any) -> AsyncIterator[FastAPI]:
    settings = build_settings(
        enabled_modules=FULL_MODULES,
        storage_root=str(tmp_path / "storage"),
    )
    platega = PlategaSettings(
        webhook_secret=SecretStr(WEBHOOK_SECRET),
        allowed_return_hosts=["frontend.test"],
    )
    async with running_app(settings.model_copy(update={"platega": platega})) as application:
        yield application


@contextlib.asynccontextmanager
async def open_account(app: FastAPI) -> AsyncIterator[Account]:
    account = await create_account(app)
    try:
        yield account
    finally:
        await account.client.aclose()


def provider(app: FastAPI) -> MockPaymentProvider:
    resolved = app.state.container.resolve(PaymentProviderPort)
    assert isinstance(resolved, MockPaymentProvider)
    return resolved


def mock_provider_id(payment_id: str) -> str:
    return f"mock_{UUID(payment_id).hex}"


async def post_webhook(
    account: Account,
    provider_payment_id: str,
    *,
    secret: str | None = WEBHOOK_SECRET,
    extra: dict[str, Any] | None = None,
) -> Any:
    payload: dict[str, Any] = {"id": provider_payment_id, "status": "CONFIRMED"}
    if extra:
        payload.update(extra)
    headers = {"X-Callback-Secret": secret} if secret is not None else {}
    return await account.client.post(
        "/api/v1/billing/webhooks/platega", json=payload, headers=headers
    )


async def checkout(account: Account, plan_code: str = "pro", **extra: Any) -> Any:
    return await account.client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": plan_code, **extra},
        headers=account.headers(),
    )


async def subscription_of(account: Account) -> dict[str, Any]:
    response = await account.client.get("/api/v1/billing/subscription", headers=account.headers())
    assert response.status_code == 200
    data: dict[str, Any] = response.json()["data"]
    return data


async def upgrade_plan(account: Account, plan_code: str) -> None:
    created = await checkout(account, plan_code)
    assert created.status_code == 201, created.text
    confirmed = await post_webhook(account, mock_provider_id(created.json()["data"]["id"]))
    assert confirmed.status_code == 200, confirmed.text


async def test_plans_are_public_and_free_is_default(billing_app: FastAPI) -> None:
    async with make_client(billing_app) as client:
        plans = await client.get("/api/v1/billing/plans")
    assert plans.status_code == 200
    items = plans.json()["data"]
    assert [item["code"] for item in items] == ["free", "pro", "studio"]
    assert items[0]["price_minor"] == 0
    assert items[0]["limits"]["generations_per_month"] == 10
    assert items[2]["white_label"] is True
    assert items[2]["limits"]["members"] == 25
    async with open_account(billing_app) as account:
        data = await subscription_of(account)
        assert data["plan"] == "free"
        assert data["white_label_available"] is False
        assert data["usage"]["members"] == 1
        assert data["limits"]["projects"] == 1
        blocked = await account.client.get(
            "/api/v1/workspaces/current/white-label",
            headers=account.headers(),
        )
        assert blocked.status_code == 402
        assert error_code(blocked) == "plan_required"


async def test_checkout_requires_admin_and_writes_audit(billing_app: FastAPI) -> None:
    async with open_account(billing_app) as account:
        response = await checkout(
            account,
            "pro",
            return_url="http://frontend.test/billing/ok",
            failed_url="http://frontend.test/billing/fail",
        )
        assert response.status_code == 201
        payment = response.json()["data"]
        assert payment["status"] == "pending"
        assert payment["amount_minor"] == 199000
        assert payment["currency"] == "RUB"
        assert payment["payment_url"].startswith("http://frontend.test/")
        assert payment["message"] == "Ожидаем подтверждение оплаты"

        async with opened_session(billing_app) as session:
            row = await session.get(Payment, UUID(payment["id"]))
        assert row is not None
        assert row.provider == "mock"
        assert row.workspace_id == UUID(account.workspace_id or "")
        assert row.plan_code == "pro"

        async with opened_session(billing_app) as session:
            entries = (
                (
                    await session.execute(
                        select(AuditLog).where(
                            AuditLog.workspace_id == UUID(account.workspace_id or ""),
                            AuditLog.action == "billing.checkout_created",
                        )
                    )
                )
                .scalars()
                .all()
            )
        assert len(entries) == 1
        assert entries[0].actor == "admin"
        assert entries[0].entity == "payment"

        await upgrade_plan(account, "pro")
        editor = await add_member(billing_app, account, role="editor")
        try:
            forbidden = await checkout(editor)
            assert forbidden.status_code == 403
            assert error_code(forbidden) == "forbidden"
            payments = await editor.client.get("/api/v1/billing/payments", headers=editor.headers())
            assert payments.status_code == 403
            assert error_code(payments) == "forbidden"
            own = await editor.client.get("/api/v1/billing/subscription", headers=editor.headers())
            assert own.status_code == 200
        finally:
            await editor.client.aclose()

        async with make_client(billing_app) as client:
            unauthorized = await client.post("/api/v1/billing/checkout", json={"plan_code": "pro"})
        assert unauthorized.status_code == 401
        assert error_code(unauthorized) == "unauthorized"


async def test_checkout_rejects_open_redirect_and_client_tampering(
    billing_app: FastAPI,
) -> None:
    async with open_account(billing_app) as account:
        redirect = await checkout(account, "pro", return_url="https://evil.example/steal")
        assert redirect.status_code == 422
        assert error_code(redirect) == "validation_failed"
        failed_redirect = await checkout(account, "pro", failed_url="https://evil.example/steal")
        assert failed_redirect.status_code == 422
        assert error_code(failed_redirect) == "validation_failed"
        free = await checkout(account, "free")
        assert free.status_code == 422
        assert error_code(free) == "validation_failed"
        tampered = await account.client.post(
            "/api/v1/billing/checkout",
            json={"plan_code": "pro", "amount_minor": 1},
            headers=account.headers(),
        )
        assert tampered.status_code == 422
        assert error_code(tampered) == "validation_failed"
        unknown = await account.client.post(
            "/api/v1/billing/checkout",
            json={"plan_code": "enterprise"},
            headers=account.headers(),
        )
        assert unknown.status_code == 422
        assert error_code(unknown) == "validation_failed"


async def test_checkout_is_idempotent(billing_app: FastAPI) -> None:
    async with open_account(billing_app) as account:
        first = await checkout(account, "pro", idempotency_key="checkout-key-0001")
        second = await checkout(account, "pro", idempotency_key="checkout-key-0001")
        assert first.status_code == 201
        assert second.status_code == 201
        assert first.json()["data"]["id"] == second.json()["data"]["id"]
        assert first.json()["data"]["payment_url"] == second.json()["data"]["payment_url"]
        conflict = await checkout(account, "studio", idempotency_key="checkout-key-0001")
        assert conflict.status_code == 409
        assert error_code(conflict) == "idempotency_conflict"
        header_key = await account.client.post(
            "/api/v1/billing/checkout",
            json={"plan_code": "pro"},
            headers=account.headers(extra={"Idempotency-Key": "header-key-0001"}),
        )
        header_replay = await account.client.post(
            "/api/v1/billing/checkout",
            json={"plan_code": "pro"},
            headers=account.headers(extra={"Idempotency-Key": "header-key-0001"}),
        )
        assert header_key.status_code == 201
        assert header_replay.json()["data"]["id"] == header_key.json()["data"]["id"]
        listed = await account.client.get("/api/v1/billing/payments", headers=account.headers())
        assert listed.status_code == 200
        assert len(listed.json()["data"]["data"]) == 2


async def test_webhook_rejects_forged_secret(billing_app: FastAPI) -> None:
    async with open_account(billing_app) as account:
        created = await checkout(account, "pro")
        payment_id = created.json()["data"]["id"]
        provider_id = mock_provider_id(payment_id)
        wrong = await post_webhook(account, provider_id, secret="wrong-secret")
        assert wrong.status_code == 403
        assert error_code(wrong) == "forbidden"
        missing = await post_webhook(account, provider_id, secret=None)
        assert missing.status_code == 403
        assert error_code(missing) == "forbidden"
        async with opened_session(billing_app) as session:
            payment = await session.get(Payment, UUID(payment_id))
        assert payment is not None
        assert payment.status == "pending"
        data = await subscription_of(account)
        assert data["plan"] == "free"


async def test_webhook_confirms_payment_and_is_idempotent(billing_app: FastAPI) -> None:
    async with open_account(billing_app) as account:
        created = await checkout(account, "studio")
        payment_id = created.json()["data"]["id"]
        provider_id = mock_provider_id(payment_id)
        confirmed = await post_webhook(
            account,
            provider_id,
            extra={"status": "CONFIRMED", "amount": 1, "plan_code": "free"},
        )
        assert confirmed.status_code == 200
        data = confirmed.json()["data"]
        assert data["status"] == "succeeded"
        assert data["message"] == "Оплата подтверждена, тариф обновлён"
        assert data["paid_at"] is not None
        subscription = await subscription_of(account)
        assert subscription["plan"] == "studio"
        assert subscription["white_label_available"] is True
        assert subscription["limits"]["projects"] == 50
        period_end = subscription["current_period_end"]
        assert period_end is not None
        white_label = await account.client.get(
            "/api/v1/workspaces/current/white-label", headers=account.headers()
        )
        assert white_label.status_code == 200
        assert white_label.json()["data"]["white_label_available"] is True

        repeated = await post_webhook(account, provider_id)
        assert repeated.status_code == 200
        assert repeated.json()["data"]["status"] == "succeeded"
        assert (await subscription_of(account))["current_period_end"] == period_end
        async with opened_session(billing_app) as session:
            succeeded = (
                (
                    await session.execute(
                        select(AuditLog).where(
                            AuditLog.workspace_id == UUID(account.workspace_id or ""),
                            AuditLog.action == "billing.payment_succeeded",
                        )
                    )
                )
                .scalars()
                .all()
            )
            changed = (
                (
                    await session.execute(
                        select(AuditLog).where(
                            AuditLog.workspace_id == UUID(account.workspace_id or ""),
                            AuditLog.action == "billing.subscription_changed",
                        )
                    )
                )
                .scalars()
                .all()
            )
            subscription_row = (
                await session.execute(
                    select(Subscription).where(
                        Subscription.workspace_id == UUID(account.workspace_id or "")
                    )
                )
            ).scalar_one()
        assert len(succeeded) == 1
        assert succeeded[0].actor == "system"
        assert len(changed) == 1
        assert changed[0].details is not None
        assert changed[0].details["plan"] == "studio"
        assert changed[0].details["previous_plan"] == "free"
        assert subscription_row.provider == "mock"
        listed = await account.client.get("/api/v1/billing/payments", headers=account.headers())
        assert len(listed.json()["data"]["data"]) == 1
        assert listed.json()["data"]["data"][0]["status"] == "succeeded"


async def test_webhook_ignores_client_plan_and_amount(billing_app: FastAPI) -> None:
    async with open_account(billing_app) as account:
        created = await checkout(account, "pro")
        payment = created.json()["data"]
        assert payment["amount_minor"] == 199000
        confirmed = await post_webhook(
            account,
            mock_provider_id(payment["id"]),
            extra={"plan_code": "studio", "amount": 1, "status": "CONFIRMED"},
        )
        assert confirmed.status_code == 200
        data = confirmed.json()["data"]
        assert data["plan_code"] == "pro"
        assert data["amount_minor"] == 199000
        subscription = await subscription_of(account)
        assert subscription["plan"] == "pro"
        assert subscription["white_label_available"] is False
        blocked = await account.client.get(
            "/api/v1/workspaces/current/white-label", headers=account.headers()
        )
        assert blocked.status_code == 402


async def test_canceled_or_mismatched_payment_keeps_plan(billing_app: FastAPI) -> None:
    async with open_account(billing_app) as account:
        created = await checkout(account, "pro")
        payment_id = created.json()["data"]["id"]
        provider_id = mock_provider_id(payment_id)
        provider(billing_app).set_status(provider_id, PaymentStatus.CANCELED)
        canceled = await post_webhook(account, provider_id, extra={"status": "CANCELED"})
        assert canceled.status_code == 200
        data = canceled.json()["data"]
        assert data["status"] == "failed"
        assert data["failure_reason"] == "Платёж отменён провайдером"
        assert data["message"] == "Платёж отменён провайдером"
        subscription = await subscription_of(account)
        assert subscription["plan"] == "free"
        assert subscription["limits"]["projects"] == 1
        async with opened_session(billing_app) as session:
            failed = (
                (
                    await session.execute(
                        select(AuditLog).where(
                            AuditLog.workspace_id == UUID(account.workspace_id or ""),
                            AuditLog.action == "billing.payment_failed",
                        )
                    )
                )
                .scalars()
                .all()
            )
        assert len(failed) == 1
        assert failed[0].actor == "system"

        second = await checkout(account, "studio")
        second_id = second.json()["data"]["id"]
        second_provider_id = mock_provider_id(second_id)
        provider(billing_app).set_status(
            second_provider_id, PaymentStatus.CONFIRMED, amount_minor=100
        )
        mismatched = await post_webhook(account, second_provider_id)
        assert mismatched.status_code == 200
        mismatch_data = mismatched.json()["data"]
        assert mismatch_data["status"] == "failed"
        assert mismatch_data["failure_reason"] == "Сумма платежа не совпадает с суммой счёта"
        assert (await subscription_of(account))["plan"] == "free"


async def test_checkout_provider_failure_marks_payment_failed(billing_app: FastAPI) -> None:
    async with open_account(billing_app) as account:
        mock = provider(billing_app)
        mock.fail_create = True
        response = await checkout(account, "pro")
        assert response.status_code == 201
        data = response.json()["data"]
        assert data["status"] == "failed"
        assert data["payment_url"] is None
        assert data["failure_reason"] == "Не удалось создать платёж у провайдера"
        assert data["message"] == "Не удалось создать платёж у провайдера"
        assert (await subscription_of(account))["plan"] == "free"
        mock.fail_create = False
        retry = await checkout(account, "pro")
        assert retry.json()["data"]["status"] == "pending"


async def test_payments_are_isolated_by_workspace(billing_app: FastAPI) -> None:
    async with open_account(billing_app) as first:
        created = await checkout(first, "pro")
        assert created.status_code == 201
        second_workspace = await create_workspace(first, "Второй workspace")
        own = await first.client.get("/api/v1/billing/payments", headers=first.headers())
        other = await first.client.get(
            "/api/v1/billing/payments",
            headers=first.workspace_headers(second_workspace),
        )
        assert len(own.json()["data"]["data"]) == 1
        assert other.json()["data"]["data"] == []
        async with open_account(billing_app) as stranger:
            stranger_payments = await stranger.client.get(
                "/api/v1/billing/payments", headers=stranger.headers()
            )
            assert stranger_payments.json()["data"]["data"] == []
            stranger_subscription = await subscription_of(stranger)
            assert stranger_subscription["plan"] == "free"


async def test_check_limit_interface_counts_and_blocks(billing_app: FastAPI) -> None:
    async with open_account(billing_app) as account:
        workspace_id = UUID(account.workspace_id or "")
        entitlements = BillingEntitlements(billing_app.state.session_factory)
        for _ in range(10):
            await entitlements.check_limit(workspace_id, "generations")
        with pytest.raises(AppError) as error:
            await entitlements.check_limit(workspace_id, "generations")
        assert error.value.code is ErrorCode.LIMIT_EXCEEDED
        assert error.value.status_code == 402
        assert error.value.details == {
            "resource": "generations",
            "limit": 10,
            "used": 10,
            "suggested_plan": "pro",
        }
        usage = await subscription_of(account)
        assert usage["usage"]["generations"] == 10

        async with billing_app.state.session_factory() as session, session.begin():
            session.add(
                Project(
                    workspace_id=workspace_id,
                    name="Проект",
                    created_by_user_id=UUID(account.user_id),
                )
            )
        with pytest.raises(AppError) as project_error:
            await entitlements.check_limit(workspace_id, "projects")
        assert project_error.value.details == {
            "resource": "projects",
            "limit": 1,
            "used": 1,
            "suggested_plan": "pro",
        }
        with pytest.raises(AppError) as members_error:
            await entitlements.check_limit(workspace_id, "members")
        assert members_error.value.details["resource"] == "members"
        assert members_error.value.details["suggested_plan"] == "pro"

        upgraded = await checkout(account, "pro")
        payment_id = upgraded.json()["data"]["id"]
        confirmed = await post_webhook(account, mock_provider_id(payment_id))
        assert confirmed.status_code == 200
        await entitlements.check_limit(workspace_id, "generations")
        pro_usage = await subscription_of(account)
        assert pro_usage["plan"] == "pro"
        assert pro_usage["usage"]["generations"] == 11
        assert pro_usage["limits"]["generations_per_month"] == 100


async def test_workspace_isolation_roles_and_white_label_on_billing_entitlements(
    billing_app: FastAPI,
) -> None:
    assert isinstance(billing_app.state.container.entitlements, BillingEntitlements)
    async with open_account(billing_app) as owner:
        async with open_account(billing_app) as stranger:
            free_white_label = await owner.client.get(
                "/api/v1/workspaces/current/white-label", headers=owner.headers()
            )
            assert free_white_label.status_code == 402
            assert error_code(free_white_label) == "plan_required"
            assert free_white_label.json()["error"]["details"]["required_plan"] == "studio"

            await upgrade_plan(owner, "studio")
            studio_white_label = await owner.client.get(
                "/api/v1/workspaces/current/white-label", headers=owner.headers()
            )
            assert studio_white_label.status_code == 200
            assert studio_white_label.json()["data"]["white_label_available"] is True

            viewer = await add_member(billing_app, owner, role="viewer")
            editor = await add_member(billing_app, owner, role="editor")
            try:
                viewer_headers = viewer.headers()
                viewer_read = await viewer.client.get(
                    "/api/v1/workspaces/current/white-label", headers=viewer_headers
                )
                assert viewer_read.status_code == 200
                viewer_branding = await viewer.client.patch(
                    "/api/v1/workspaces/current/branding",
                    json={"display_name": "Чужое имя"},
                    headers=viewer_headers,
                )
                assert viewer_branding.status_code == 403
                assert error_code(viewer_branding) == "forbidden"
                viewer_invite = await viewer.client.post(
                    "/api/v1/workspaces/current/invitations",
                    json={"email": "blocked-viewer@example.com", "role": "viewer"},
                    headers=viewer_headers,
                )
                assert viewer_invite.status_code == 403
                assert error_code(viewer_invite) == "forbidden"

                editor_headers = editor.headers()
                editor_read = await editor.client.get(
                    "/api/v1/workspaces/current/members", headers=editor_headers
                )
                assert editor_read.status_code == 200
                editor_branding = await editor.client.patch(
                    "/api/v1/workspaces/current/branding",
                    json={"display_name": "Чужое имя"},
                    headers=editor_headers,
                )
                assert editor_branding.status_code == 403
                assert error_code(editor_branding) == "forbidden"

                owner_workspace = owner.workspace_id or ""
                stranger_probe = await stranger.client.get(
                    "/api/v1/workspaces/current",
                    headers=stranger.workspace_headers(owner_workspace),
                )
                assert stranger_probe.status_code == 404
                assert error_code(stranger_probe) == "not_found"
                stranger_white_label = await stranger.client.get(
                    "/api/v1/workspaces/current/white-label",
                    headers=stranger.workspace_headers(owner_workspace),
                )
                assert stranger_white_label.status_code == 404
                owner_probe = await owner.client.get(
                    "/api/v1/workspaces/current",
                    headers=owner.workspace_headers(stranger.workspace_id or ""),
                )
                assert owner_probe.status_code == 404
                assert error_code(owner_probe) == "not_found"
            finally:
                await viewer.client.aclose()
                await editor.client.aclose()


async def test_member_limit_blocks_invitation_with_suggested_plan(
    billing_app: FastAPI,
) -> None:
    async with open_account(billing_app) as account:
        blocked = await account.client.post(
            "/api/v1/workspaces/current/invitations",
            json={"email": "member@example.com", "role": "viewer"},
            headers=account.headers(),
        )
        assert blocked.status_code == 402
        assert error_code(blocked) == "limit_exceeded"
        assert blocked.json()["error"]["details"] == {
            "resource": "members",
            "limit": 1,
            "used": 1,
            "suggested_plan": "pro",
        }


async def test_member_limit_blocks_acceptance_with_suggested_plan(
    billing_app: FastAPI,
) -> None:
    async with open_account(billing_app) as account:
        await upgrade_plan(account, "pro")
        email = f"invited-{UUID(account.workspace_id or '').hex[:8]}@example.com"
        invitation = await account.client.post(
            "/api/v1/workspaces/current/invitations",
            json={"email": email, "role": "editor"},
            headers=account.headers(),
        )
        assert invitation.status_code == 201, invitation.text
        token = invitation.json()["data"]["token"]
        invited = await create_account(billing_app, email=email, create_workspace=False)
        try:
            async with billing_app.state.session_factory() as session, session.begin():
                subscription = (
                    await session.execute(
                        select(Subscription).where(
                            Subscription.workspace_id == UUID(account.workspace_id or "")
                        )
                    )
                ).scalar_one()
                subscription.plan = "free"
            blocked = await invited.client.post(
                "/api/v1/invitations/accept",
                json={"token": token},
                headers=invited.headers(workspace=False),
            )
            assert blocked.status_code == 402
            assert error_code(blocked) == "limit_exceeded"
            assert blocked.json()["error"]["details"] == {
                "resource": "members",
                "limit": 1,
                "used": 1,
                "suggested_plan": "pro",
            }
        finally:
            await invited.client.aclose()


async def test_preset_limit_blocks_on_free_with_suggested_plan(tmp_path: Any) -> None:
    catalog = PresetCatalog.load_default()
    spec = catalog.find_by_name("SaaS Light")
    assert spec is not None
    content = spec.model_dump(mode="json")
    async with full_billing_app(tmp_path) as app, open_account(app) as account:
        for index in range(3):
            created = await account.client.post(
                "/api/v1/presets",
                json={"name": f"Пресет {index}", "tags": ["custom"], "content": content},
                headers=account.headers(),
            )
            assert created.status_code == 201, created.text
        blocked = await account.client.post(
            "/api/v1/presets",
            json={"name": "Лишний", "tags": ["custom"], "content": content},
            headers=account.headers(),
        )
        assert blocked.status_code == 402
        assert error_code(blocked) == "limit_exceeded"
        assert blocked.json()["error"]["details"] == {
            "resource": "presets",
            "limit": 3,
            "used": 3,
            "suggested_plan": "pro",
        }


async def test_webhook_rate_limit_custom_settings() -> None:
    settings = billing_settings().model_copy(
        update={"billing": BillingSettings(webhook_attempts_per_minute=2)}
    )
    async with running_app(settings) as app:
        async with open_account(app) as account:
            created = await checkout(account, "pro")
            provider_id = mock_provider_id(created.json()["data"]["id"])
            for _ in range(2):
                response = await post_webhook(account, provider_id, secret="wrong")
                assert response.status_code == 403
            limited = await post_webhook(account, provider_id, secret="wrong")
            assert limited.status_code == 429
            assert error_code(limited) == "rate_limited"
            assert limited.headers["Retry-After"]


async def test_mcp_billing_tools(billing_app: FastAPI) -> None:
    async with open_account(billing_app) as account:
        view_key = await create_api_key(account, scopes=["billing.view"], name="Биллинг просмотр")
        async with mcp_session(billing_app, view_key["key"]) as session:
            names = await tool_names(session)
            assert names == {
                "capabilities",
                "billing_plans_list",
                "billing_subscription_show",
                "billing_payments_list",
            }
            is_error, plans = await call_tool(session, "billing_plans_list")
            assert is_error is False
            assert [plan["code"] for plan in plans["data"]] == ["free", "pro", "studio"]
            is_error, subscription = await call_tool(session, "billing_subscription_show")
            assert is_error is False
            assert subscription["data"]["plan"] == "free"
            is_error, payments = await call_tool(session, "billing_payments_list")
            assert is_error is False
            assert payments["data"] == []
            is_error, forbidden = await call_tool(
                session,
                "billing_checkout_create",
                {
                    "plan_code": "pro",
                    "idempotency_key": "mcp-checkout-0001",
                    "confirm": True,
                },
            )
            assert is_error is True
            assert forbidden["error"]["code"] == "forbidden"
            assert forbidden["error"]["details"]["required_scope"] == "billing.manage"

        manage_key = await create_api_key(
            account,
            scopes=["billing.view", "billing.manage"],
            name="Биллинг управление",
        )
        async with mcp_session(billing_app, manage_key["key"]) as session:
            is_error, unconfirmed = await call_tool(
                session,
                "billing_checkout_create",
                {
                    "plan_code": "pro",
                    "idempotency_key": "mcp-checkout-0002",
                    "confirm": False,
                },
            )
            assert is_error is True
            assert unconfirmed["error"]["code"] == "confirmation_required"
            is_error, empty = await call_tool(session, "billing_payments_list")
            assert empty["data"] == []
            is_error, created = await call_tool(
                session,
                "billing_checkout_create",
                {
                    "plan_code": "pro",
                    "idempotency_key": "mcp-checkout-0002",
                    "confirm": True,
                },
            )
            assert is_error is False
            payment = created["data"]
            assert payment["status"] == "pending"
            assert payment["amount_minor"] == 199000
            assert payment["payment_url"]
            is_error, replay = await call_tool(
                session,
                "billing_checkout_create",
                {
                    "plan_code": "pro",
                    "idempotency_key": "mcp-checkout-0002",
                    "confirm": True,
                },
            )
            assert replay["data"]["id"] == payment["id"]
            is_error, listed = await call_tool(session, "billing_payments_list")
            assert len(listed["data"]) == 1
            assert listed["data"][0]["id"] == payment["id"]

        async with opened_session(billing_app) as session:
            entries = (
                (
                    await session.execute(
                        select(AuditLog).where(
                            AuditLog.workspace_id == UUID(account.workspace_id or ""),
                            AuditLog.action == "billing.checkout_created",
                            AuditLog.actor == "agent",
                        )
                    )
                )
                .scalars()
                .all()
            )
        assert len(entries) == 1
        assert entries[0].user_id is not None


async def test_platega_provider_uses_credentials_and_parses_status() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.method == "POST":
            return httpx.Response(
                200,
                json={
                    "data": {
                        "transactionId": "trx-1",
                        "redirectUrl": "https://pay.test/1",
                    }
                },
            )
        return httpx.Response(200, json={"status": "CONFIRMED", "amount": 199000})

    settings = PlategaSettings(
        merchant_id="merchant-1",
        secret=SecretStr("api-secret-value"),
        webhook_secret=SecretStr(WEBHOOK_SECRET),
        base_url="https://platega.test",
    )
    provider_instance = PlategaPaymentProvider(settings, transport=httpx.MockTransport(handler))
    payment_id = UUID(int=1)
    checkout_result = await provider_instance.create_payment(
        payment_id=payment_id,
        workspace_id=UUID(int=2),
        plan_code="pro",
        amount_minor=199000,
        currency="RUB",
        return_url="https://frontend.test/ok",
        failed_url="https://frontend.test/fail",
    )
    assert checkout_result.provider_payment_id == "trx-1"
    assert checkout_result.payment_url == "https://pay.test/1"
    first = requests[0]
    assert str(first.url) == "https://platega.test/transaction/process"
    assert first.headers["X-MerchantId"] == "merchant-1"
    assert first.headers["X-Secret"] == "api-secret-value"
    body = json.loads(first.content)
    assert body["paymentDetails"] == {"amount": 199000, "currency": "RUB"}
    assert body["payload"] == str(payment_id)
    state = await provider_instance.get_payment("trx-1")
    assert state.status is PaymentStatus.CONFIRMED
    assert state.amount_minor == 199000
    assert str(requests[1].url) == "https://platega.test/transaction/trx-1"
    assert provider_instance.verify_callback({"X-Callback-Secret": WEBHOOK_SECRET}) is True
    assert provider_instance.verify_callback({"X-Callback-Secret": "wrong"}) is False
    assert provider_instance.verify_callback({}) is False


async def test_platega_provider_errors_hide_secrets() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="secret body")

    settings = PlategaSettings(
        merchant_id="merchant-1",
        secret=SecretStr("api-secret-value"),
        webhook_secret=SecretStr(WEBHOOK_SECRET),
        base_url="https://platega.test",
    )
    provider_instance = PlategaPaymentProvider(settings, transport=httpx.MockTransport(handler))
    with pytest.raises(PaymentProviderError) as error:
        await provider_instance.get_payment("trx-1")
    assert "api-secret-value" not in str(error.value)
    assert "secret body" not in str(error.value)


def test_production_requires_platega_configuration() -> None:
    settings = build_settings().model_copy(update={"environment": "production"})
    with pytest.raises(ModuleConfigurationError):
        build_payment_provider(settings)
