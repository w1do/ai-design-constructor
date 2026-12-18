import io
import json
import zipfile
from pathlib import Path
from typing import Any

import httpx
from app.core.contracts import CodeAgentPort, CodeAgentResult
from pipeline_support import (
    chat_completion,
    create_project,
    new_account,
    openspec_payload,
    pipeline_app,
    unused_llm_handler,
    wait_run,
)
from support import error_code


async def _apply_preset(account: Any, project_id: str) -> None:
    response = await account.client.post(
        f"/api/v1/projects/{project_id}/preset",
        json={"preset_id": "builtin:saas-modern"},
        headers=account.headers(),
    )
    assert response.status_code == 200, response.text


async def test_export_builds_zip_with_manifest_and_safe_paths(tmp_path: Path) -> None:
    async with pipeline_app(tmp_path, unused_llm_handler) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        await _apply_preset(account, project["id"])
        built = await account.client.post(
            f"/api/v1/projects/{project['id']}/exports", headers=account.headers()
        )
        assert built.status_code == 201, built.text
        data = built.json()["data"]
        assert data["incomplete"] is False
        assert data["missing_components"] == []
        assert data["issues"] == []
        assert data["spec_version"] == 1
        assert data["manifest"]["targets"] == ["react", "astro"]
        assert data["download_url"].endswith(f"/exports/{data['id']}/download")

        info = await account.client.get(
            f"/api/v1/projects/{project['id']}/exports/{data['id']}",
            headers=account.headers(),
        )
        assert info.status_code == 200

        downloaded = await account.client.get(
            f"/api/v1/projects/{project['id']}/exports/{data['id']}/download",
            headers=account.headers(),
        )
        assert downloaded.status_code == 200
        assert downloaded.headers["content-type"] == "application/zip"
        assert "attachment;" in downloaded.headers["content-disposition"]
        with zipfile.ZipFile(io.BytesIO(downloaded.content)) as archive:
            names = set(archive.namelist())
            assert {
                "design-system.json",
                "manifest.json",
                "README.md",
                "react/components/Button.tsx",
                "astro/components/Button.astro",
                "react/tokens.css",
            } <= names
            assert all(not name.startswith("/") and ".." not in name.split("/") for name in names)
            manifest = json.loads(archive.read("manifest.json"))
            assert manifest["incomplete"] is False
            stored = json.loads(archive.read("design-system.json"))
            assert stored["meta"]["name"] == "SaaS Modern"


class FakeCodeAgent:
    def __init__(self) -> None:
        self.mode = "incomplete"

    async def generate(
        self,
        *,
        openspec: Any,
        spec: Any,
        targets: Any,
    ) -> CodeAgentResult:
        if self.mode == "incomplete":
            return CodeAgentResult(
                files={"README.md": "# Пакет", "design-system.json": "{}"},
                targets=("react", "astro"),
                manifest={
                    "targets": ["react", "astro"],
                    "incomplete": True,
                    "missing_components": ["react/Button"],
                },
                incomplete=True,
                missing_components=("react/Button",),
                issues=(),
            )
        if self.mode == "issues":
            return CodeAgentResult(
                files={"README.md": "# Пакет"},
                targets=("react", "astro"),
                manifest={"incomplete": False, "missing_components": []},
                incomplete=False,
                missing_components=(),
                issues=("react/components/Button.tsx: несбалансированные скобки",),
            )
        return CodeAgentResult(
            files={"../evil.txt": "x"},
            targets=("react", "astro"),
            manifest={"incomplete": False, "missing_components": []},
            incomplete=False,
            missing_components=(),
            issues=(),
        )


async def test_export_incomplete_build_failure_and_traversal(tmp_path: Path) -> None:
    agent = FakeCodeAgent()
    async with pipeline_app(
        tmp_path,
        unused_llm_handler,
        extra_ports={CodeAgentPort: agent},
    ) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        await _apply_preset(account, project["id"])
        url = f"/api/v1/projects/{project['id']}/exports"

        incomplete = await account.client.post(url, headers=account.headers())
        assert incomplete.status_code == 201, incomplete.text
        data = incomplete.json()["data"]
        assert data["incomplete"] is True
        assert data["missing_components"] == ["react/Button"]
        assert data["manifest"]["incomplete"] is True
        download = await account.client.get(
            f"{url}/{data['id']}/download", headers=account.headers()
        )
        assert download.status_code == 200

        agent.mode = "issues"
        failed = await account.client.post(url, headers=account.headers())
        assert failed.status_code == 422
        assert error_code(failed) == "build_failed"

        agent.mode = "traversal"
        traversal = await account.client.post(url, headers=account.headers())
        assert traversal.status_code == 422
        assert error_code(traversal) == "build_failed"


async def test_export_requires_spec(tmp_path: Path) -> None:
    async with pipeline_app(
        tmp_path,
        unused_llm_handler,
    ) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        response = await account.client.post(
            f"/api/v1/projects/{project['id']}/exports", headers=account.headers()
        )
    assert response.status_code == 404
    assert error_code(response) == "not_found"


async def test_export_package_contains_generation_reports(tmp_path: Path) -> None:
    text = json.dumps(openspec_payload(), ensure_ascii=False)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=chat_completion(text))

    async with pipeline_app(tmp_path, handler) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        started = await account.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай тёмный SaaS"},
            headers=account.headers(),
        )
        assert started.status_code == 202, started.text
        run = await wait_run(
            account,
            project_id,
            started.json()["data"]["id"],
            {"succeeded", "partial", "failed"},
        )
        assert run["status"] == "succeeded"
        built = await account.client.post(
            f"/api/v1/projects/{project_id}/exports", headers=account.headers()
        )
        assert built.status_code == 201, built.text
        data = built.json()["data"]
        assert data["manifest"]["reports"] == ["assets-report.json", "checklist-report.json"]
        download = await account.client.get(
            f"/api/v1/projects/{project_id}/exports/{data['id']}/download",
            headers=account.headers(),
        )
        assert download.status_code == 200
        with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
            names = set(archive.namelist())
            assert {
                "checklist-report.json",
                "assets-report.json",
                "react/lib/motion.tsx",
                "astro/lib/motion.ts",
                "package.json",
                "react/demo/DemoPage.tsx",
                "astro/pages/demo.astro",
            } <= names
            assert json.loads(archive.read("checklist-report.json")) == run["checklist_report"]
            assert json.loads(archive.read("assets-report.json")) == run["assets_report"]
            readme = archive.read("README.md").decode("utf-8")
            assert "checklist-report.json" in readme
            assert "needs_manual_work" in readme
