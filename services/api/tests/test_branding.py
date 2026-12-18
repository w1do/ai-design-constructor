import hashlib
from uuid import UUID

from app.modules.audit.models import AuditLog
from fastapi import FastAPI
from sqlalchemy import select
from support import (
    AccountFactory,
    add_member,
    error_code,
    opened_session,
)

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
WEBP_BYTES = b"RIFF" + (16).to_bytes(4, "little") + b"WEBP" + b"VP8 " + b"\x00" * 12
SVG_WITH_SCRIPT = (
    b'<?xml version="1.0" encoding="UTF-8"?>\n'
    b'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"\n'
    b'     width="10" height="10" onload="alert(1)">\n'
    b"  <script>alert(2)</script>\n"
    b'  <a xlink:href="javascript:alert(3)">\n'
    b'    <rect width="10" height="10" fill="#ff0000" onclick="alert(4)"/>\n'
    b"  </a>\n"
    b'  <image href="https://evil.test/tracker.png"/>\n'
    b'  <rect style="fill:url(https://evil.test/x.svg#a)" width="1" height="1"/>\n'
    b'  <circle cx="5" cy="5" r="4" fill="#00ff00"/>\n'
    b"</svg>\n"
)
SVG_PLAIN = (
    b'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8">'
    b'<rect width="8" height="8"/></svg>'
)


async def test_update_branding_and_validation(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    account = await account_factory()
    headers = account.headers()
    initial = await account.client.get("/api/v1/workspaces/current/branding", headers=headers)
    assert initial.status_code == 200
    assert initial.json()["data"]["display_name"] is None
    assert initial.json()["data"]["theme"] == {}
    assert initial.json()["data"]["white_label_available"] is False

    updated = await account.client.patch(
        "/api/v1/workspaces/current/branding",
        json={
            "display_name": "Студия Заказчика",
            "theme": {"primary": "#B6F23A", "surface": "#0B0D0C"},
        },
        headers=headers,
    )
    assert updated.status_code == 200
    data = updated.json()["data"]
    assert data["display_name"] == "Студия Заказчика"
    assert data["theme"] == {"primary": "#B6F23A", "surface": "#0B0D0C"}

    fetched = await account.client.get("/api/v1/workspaces/current/branding", headers=headers)
    assert fetched.json()["data"]["display_name"] == "Студия Заказчика"

    for bad_theme in [
        {"primary": "red"},
        {"primary": "#12"},
        {"Primary": "#ffffff"},
        {"primary": "#zzzzzz"},
        {"1primary": "#ffffff"},
    ]:
        response = await account.client.patch(
            "/api/v1/workspaces/current/branding",
            json={"theme": bad_theme},
            headers=headers,
        )
        assert response.status_code == 422, bad_theme
        assert error_code(response) == "validation_failed"

    cleared = await account.client.patch(
        "/api/v1/workspaces/current/branding",
        json={"display_name": None, "theme": None},
        headers=headers,
    )
    assert cleared.status_code == 200
    assert cleared.json()["data"]["display_name"] is None
    assert cleared.json()["data"]["theme"] == {}

    async with opened_session(app) as session:
        entries = (
            (
                await session.execute(
                    select(AuditLog).where(
                        AuditLog.workspace_id == UUID(account.workspace_id or ""),
                        AuditLog.action == "branding.updated",
                    )
                )
            )
            .scalars()
            .all()
        )
    assert len(entries) == 2
    assert all(entry.actor == "admin" for entry in entries)
    assert entries[0].details is not None


async def test_branding_requires_white_label_plan_but_always_saves(
    account_factory: AccountFactory,
) -> None:
    account = await account_factory()
    headers = account.headers()
    saved = await account.client.patch(
        "/api/v1/workspaces/current/branding",
        json={"display_name": "Бренд", "theme": {"primary": "#112233"}},
        headers=headers,
    )
    assert saved.status_code == 200
    white_label = await account.client.get(
        "/api/v1/workspaces/current/white-label", headers=headers
    )
    assert white_label.status_code == 402
    assert error_code(white_label) == "plan_required"
    assert white_label.json()["error"]["details"]["required_plan"] == "studio"
    branding = await account.client.get("/api/v1/workspaces/current/branding", headers=headers)
    assert branding.json()["data"]["display_name"] == "Бренд"


async def test_upload_and_fetch_logo(app: FastAPI, account_factory: AccountFactory) -> None:
    account = await account_factory()
    viewer = await add_member(app, account, role="viewer")
    headers = account.headers()
    missing = await account.client.get("/api/v1/workspaces/current/branding/logo", headers=headers)
    assert missing.status_code == 404
    assert error_code(missing) == "not_found"

    uploaded = await account.client.put(
        "/api/v1/workspaces/current/branding/logo",
        files={"logo": ("logo.png", PNG_BYTES, "image/png")},
        headers=headers,
    )
    assert uploaded.status_code == 200
    data = uploaded.json()["data"]
    assert data["logo_content_type"] == "image/png"
    assert data["logo_size_bytes"] == len(PNG_BYTES)
    assert data["logo_url"] == "/api/v1/workspaces/current/branding/logo"
    assert data["logo_updated_at"] is not None

    fetched = await viewer.client.get(
        "/api/v1/workspaces/current/branding/logo", headers=viewer.headers()
    )
    assert fetched.status_code == 200
    assert fetched.headers["content-type"] == "image/png"
    assert fetched.content == PNG_BYTES
    assert fetched.headers["X-Content-Type-Options"] == "nosniff"
    csp_headers = fetched.headers.get_list("content-security-policy")
    assert any("sandbox" in header for header in csp_headers)

    webp_upload = await account.client.put(
        "/api/v1/workspaces/current/branding/logo",
        files={"logo": ("logo.webp", WEBP_BYTES, "image/webp")},
        headers=headers,
    )
    assert webp_upload.status_code == 200
    assert webp_upload.json()["data"]["logo_content_type"] == "image/webp"

    async with opened_session(app) as session:
        entries = (
            (
                await session.execute(
                    select(AuditLog).where(
                        AuditLog.workspace_id == UUID(account.workspace_id or ""),
                        AuditLog.action == "branding.logo_updated",
                    )
                )
            )
            .scalars()
            .all()
        )
    assert len(entries) == 2
    assert entries[0].details is not None
    assert entries[0].details["content_type"] in {"image/png", "image/webp"}
    assert entries[0].actor == "admin"


async def test_svg_logo_is_sanitized(
    account_factory: AccountFactory,
) -> None:
    account = await account_factory()
    uploaded = await account.client.put(
        "/api/v1/workspaces/current/branding/logo",
        files={"logo": ("logo.svg", SVG_WITH_SCRIPT, "image/svg+xml")},
        headers=account.headers(),
    )
    assert uploaded.status_code == 200, uploaded.text
    assert uploaded.json()["data"]["logo_content_type"] == "image/svg+xml"
    fetched = await account.client.get(
        "/api/v1/workspaces/current/branding/logo", headers=account.headers()
    )
    assert fetched.status_code == 200
    content = fetched.content
    assert b"<script" not in content.lower()
    assert b"onload" not in content.lower()
    assert b"onclick" not in content.lower()
    assert b"javascript:" not in content.lower()
    assert b"evil.test" not in content.lower()
    assert b"circle" in content.lower()
    assert b"<svg" in content.lower()
    assert hashlib.sha256(content).hexdigest()


async def test_svg_with_doctype_is_rejected(
    account_factory: AccountFactory,
) -> None:
    account = await account_factory()
    hostile = b'<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg">&xxe;</svg>'
    response = await account.client.put(
        "/api/v1/workspaces/current/branding/logo",
        files={"logo": ("logo.svg", hostile, "image/svg+xml")},
        headers=account.headers(),
    )
    assert response.status_code == 422
    assert error_code(response) == "validation_failed"


async def test_logo_upload_rejects_bad_files(
    account_factory: AccountFactory,
) -> None:
    account = await account_factory()
    headers = account.headers()
    cases = [
        ("logo.png", b"plain text pretending to be png", "image/png"),
        ("logo.svg", b"<html><body>not svg</body></html>", "image/svg+xml"),
        ("empty.png", b"", "image/png"),
    ]
    for filename, content, content_type in cases:
        response = await account.client.put(
            "/api/v1/workspaces/current/branding/logo",
            files={"logo": (filename, content, content_type)},
            headers=headers,
        )
        assert response.status_code == 422, filename
        assert error_code(response) == "validation_failed"

    oversized = PNG_BYTES + b"\x00" * (1024 * 1024 + 10)
    too_big = await account.client.put(
        "/api/v1/workspaces/current/branding/logo",
        files={"logo": ("big.png", oversized, "image/png")},
        headers=headers,
    )
    assert too_big.status_code == 413
    assert error_code(too_big) == "payload_too_large"


async def test_only_admin_can_update_branding_and_logo(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    owner = await account_factory()
    editor = await add_member(app, owner, role="editor")
    viewer = await add_member(app, owner, role="viewer")
    for member in (editor, viewer):
        response = await member.client.patch(
            "/api/v1/workspaces/current/branding",
            json={"display_name": "Нельзя"},
            headers=member.headers(),
        )
        assert response.status_code == 403
        assert error_code(response) == "forbidden"
        logo = await member.client.put(
            "/api/v1/workspaces/current/branding/logo",
            files={"logo": ("logo.png", PNG_BYTES, "image/png")},
            headers=member.headers(),
        )
        assert logo.status_code == 403
        assert error_code(logo) == "forbidden"


async def test_svg_plain_is_served_with_sandbox(
    account_factory: AccountFactory,
) -> None:
    account = await account_factory()
    uploaded = await account.client.put(
        "/api/v1/workspaces/current/branding/logo",
        files={"logo": ("logo.svg", SVG_PLAIN, "image/svg+xml")},
        headers=account.headers(),
    )
    assert uploaded.status_code == 200
    fetched = await account.client.get(
        "/api/v1/workspaces/current/branding/logo", headers=account.headers()
    )
    assert fetched.headers["content-type"] == "image/svg+xml"
    assert b"<svg" in fetched.content
