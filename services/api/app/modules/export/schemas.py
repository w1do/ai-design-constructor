from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ExportResponse(BaseModel):
    id: UUID
    project_id: UUID
    spec_id: UUID | None
    spec_version: int
    incomplete: bool
    missing_components: list[str]
    issues: list[str]
    manifest: dict[str, Any]
    size_bytes: int
    sha256: str
    created_at: datetime
    download_url: str


class ExportBuildRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
