from pathlib import Path
from typing import Any

from pipeline_support import (
    create_project,
    new_account,
    pipeline_app,
    unused_llm_handler,
)
from support import error_code
from uiforge_design_system import PresetCatalog


def preset_content(name: str = "SaaS Light") -> dict[str, Any]:
    catalog = PresetCatalog.load_default()
    spec = catalog.find_by_name(name)
    assert spec is not None
    return spec.model_dump(mode="json")


async def test_builtin_presets_search_and_filters(tmp_path: Path) -> None:
    async with pipeline_app(
        tmp_path,
        unused_llm_handler,
    ) as (app, _):
        account = await new_account(app)
        headers = account.headers()
        all_presets = await account.client.get("/api/v1/presets", headers=headers)
        assert all_presets.status_code == 200
        all_body = all_presets.json()["data"]
        assert len(all_body["data"]) == 9
        assert all_body["next_cursor"] is None

        by_name = await account.client.get(
            "/api/v1/presets", params={"search": "saas"}, headers=headers
        )
        names = {item["name"] for item in by_name.json()["data"]["data"]}
        assert {"SaaS Modern", "SaaS Light"} <= names

        by_tag = await account.client.get(
            "/api/v1/presets", params={"tags": ["ecommerce"]}, headers=headers
        )
        assert [item["name"] for item in by_tag.json()["data"]["data"]] == ["E-commerce Editorial"]

        by_search_tag = await account.client.get(
            "/api/v1/presets", params={"search": "purple"}, headers=headers
        )
        assert [item["name"] for item in by_search_tag.json()["data"]["data"]] == ["SaaS Modern"]

        both = await account.client.get(
            "/api/v1/presets",
            params={"tags": ["saas", "dark"], "match": "all"},
            headers=headers,
        )
        assert [item["name"] for item in both.json()["data"]["data"]] == ["SaaS Modern"]

        by_type = await account.client.get(
            "/api/v1/presets", params={"project_type": "blog"}, headers=headers
        )
        assert [item["name"] for item in by_type.json()["data"]["data"]] == ["Blog Readable"]

        missing = await account.client.get(
            "/api/v1/presets", params={"tags": ["no-such-tag"]}, headers=headers
        )
        assert missing.json()["data"]["data"] == []

        shown = await account.client.get("/api/v1/presets/builtin:saas-modern", headers=headers)
        assert shown.status_code == 200
        assert shown.json()["data"]["content"]["meta"]["name"] == "SaaS Modern"

        page = await account.client.get("/api/v1/presets", params={"limit": 2}, headers=headers)
        page_body = page.json()["data"]
        page_data = page_body["data"]
        assert len(page_data) == 2
        cursor = page_body["next_cursor"]
        assert cursor
        next_page = await account.client.get(
            "/api/v1/presets", params={"limit": 2, "cursor": cursor}, headers=headers
        )
        next_items = next_page.json()["data"]["data"]
        assert len(next_items) == 2
        assert {item["id"] for item in page_data}.isdisjoint({item["id"] for item in next_items})
        bad_cursor = await account.client.get(
            "/api/v1/presets", params={"cursor": "broken"}, headers=headers
        )
        assert bad_cursor.status_code == 422
        assert error_code(bad_cursor) == "validation_failed"


async def test_custom_preset_create_validate_and_apply(tmp_path: Path) -> None:
    async with pipeline_app(
        tmp_path,
        unused_llm_handler,
    ) as (app, _):
        account = await new_account(app)
        headers = account.headers()
        payload = {
            "name": "Мой SaaS",
            "description": "Пользовательский пресет",
            "tags": ["saas", "custom"],
            "content": preset_content(),
        }
        created = await account.client.post("/api/v1/presets", json=payload, headers=headers)
        assert created.status_code == 201, created.text
        preset = created.json()["data"]
        assert preset["source"] == "workspace"
        assert preset["name"] == "Мой SaaS"
        assert preset["content"]["meta"]["name"] == "Мой SaaS"
        assert preset["tags"] == ["saas", "custom"]

        found = await account.client.get(
            "/api/v1/presets", params={"search": "мой", "tags": ["custom"]}, headers=headers
        )
        assert [item["id"] for item in found.json()["data"]["data"]] == [preset["id"]]

        invalid_spec = dict(preset_content())
        invalid_spec["tokens"] = {"broken": True}
        bad_spec = await account.client.post(
            "/api/v1/presets",
            json={"name": "Битый", "tags": ["saas"], "content": invalid_spec},
            headers=headers,
        )
        assert bad_spec.status_code == 422
        assert error_code(bad_spec) == "validation_failed"
        assert bad_spec.json()["error"]["details"]["errors"]

        bad_tag = await account.client.post(
            "/api/v1/presets",
            json={"name": "Плохой тег", "tags": ["Bad Tag"], "content": preset_content()},
            headers=headers,
        )
        assert bad_tag.status_code == 422
        assert error_code(bad_tag) == "validation_failed"

        project = await create_project(account)
        project_id = project["id"]
        applied = await account.client.post(
            f"/api/v1/projects/{project_id}/preset",
            json={"preset_id": preset["id"]},
            headers=headers,
        )
        assert applied.status_code == 200, applied.text
        spec = applied.json()["data"]
        assert spec["version"] == 1
        assert spec["content"]["meta"]["name"] == "Мой SaaS"
        fetched = await account.client.get(f"/api/v1/projects/{project_id}/spec", headers=headers)
        assert fetched.status_code == 200
        assert fetched.json()["data"]["content"]["meta"]["name"] == "Мой SaaS"

        applied_again = await account.client.post(
            f"/api/v1/projects/{project_id}/preset",
            json={"preset_id": "builtin:saas-light"},
            headers=headers,
        )
        assert applied_again.status_code == 200
        assert applied_again.json()["data"]["version"] == 2
        assert applied_again.json()["data"]["content"]["meta"]["name"] == "SaaS Light"

        missing = await account.client.post(
            f"/api/v1/projects/{project_id}/preset",
            json={"preset_id": "builtin:missing"},
            headers=headers,
        )
        assert missing.status_code == 404
        assert error_code(missing) == "not_found"
