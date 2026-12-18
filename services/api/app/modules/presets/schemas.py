from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PresetCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120, description="Название пресета")
    description: str | None = Field(default=None, max_length=2000, description="Описание")
    tags: list[str] = Field(default_factory=list, max_length=20, description="Теги пресета")
    content: dict[str, Any] = Field(description="JSON-спека дизайн-системы")


class PresetApplyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preset_id: str = Field(min_length=1, max_length=64, description="Идентификатор пресета")


class PresetRollbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    revision: int = Field(ge=1, description="Номер ревизии, к которой откатить пресет")


class PresetSummaryResponse(BaseModel):
    id: str
    source: str
    name: str
    description: str | None
    project_type: str
    tags: list[str]
    created_at: datetime | None


class PresetResponse(PresetSummaryResponse):
    content: dict[str, Any]


class PresetRevisionResponse(BaseModel):
    preset_key: str
    revision: int
    content: dict[str, Any]
    checklist_report: dict[str, Any] | None
    created_at: datetime
    reason: str
    is_active: bool


class PresetApplyResponse(BaseModel):
    id: UUID
    project_id: UUID
    version: int
    content: dict[str, Any]
    openspec: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime
