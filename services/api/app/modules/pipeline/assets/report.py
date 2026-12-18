from pydantic import BaseModel, ConfigDict, Field


class DegradationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    component: str
    kind: str
    reason: str
    fallback: str


class AssetsReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requested: int = 0
    resolved: int = 0
    degraded: list[DegradationRecord] = Field(default_factory=list)
    mcp_available: bool = False
