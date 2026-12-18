from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProjectCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=160, description="Название проекта")
    description: str | None = Field(default=None, max_length=4000, description="Описание проекта")

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Название проекта не может быть пустым")
        return cleaned


class ProjectUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Название проекта не может быть пустым")
        return cleaned


class ProjectResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    name: str
    description: str | None
    created_by_user_id: UUID | None
    created_at: datetime
    updated_at: datetime


class SpecPatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1, description="Ожидаемая текущая версия спеки")
    patch: list[dict[str, Any]] = Field(
        min_length=1, max_length=100, description="Операции JSON Patch"
    )


class SpecResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    project_id: UUID
    version: int
    content: dict[str, Any]
    openspec: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class ReferenceResponse(BaseModel):
    id: UUID
    project_id: UUID
    filename: str
    content_type: str
    size_bytes: int
    sha256: str
    created_at: datetime


class GenerationRunResponse(BaseModel):
    id: UUID
    project_id: UUID
    status: str
    stage: str | None
    prompt: str | None
    reference_ids: list[str]
    references_count: int
    references_analysis: dict[str, Any] | None
    assets_report: dict[str, Any] | None = None
    checklist_report: dict[str, Any] | None = None
    spec_version: int | None
    attempt: int
    parent_run_id: UUID | None
    error_code: str | None
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class LlmCheckResponse(BaseModel):
    ok: bool
    model: str
    base_url: str
    timeout_seconds: float
