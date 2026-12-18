import hashlib
import json
from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, UTCDateTime, utc_now
from app.core.errors import AppError, ErrorCode


class IdempotencyKey(Base):
    __tablename__ = "idempotency_key"
    __table_args__ = (
        UniqueConstraint("workspace_id", "action", "key", name="uq_idempotency_key_scope"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspace.id", ondelete="CASCADE"), nullable=False, index=True
    )
    key: Mapped[str] = mapped_column(String(128), nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


def request_fingerprint(request: Mapping[str, Any]) -> str:
    serialized = json.dumps(request, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


class IdempotencyService:
    def __init__(self, ttl_seconds: int = 86400) -> None:
        self._ttl = timedelta(seconds=ttl_seconds)

    async def replay(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        action: str,
        key: str,
        request: Mapping[str, Any],
    ) -> dict[str, Any] | None:
        statement = select(IdempotencyKey).where(
            IdempotencyKey.workspace_id == workspace_id,
            IdempotencyKey.action == action,
            IdempotencyKey.key == key,
        )
        record = (await session.execute(statement)).scalar_one_or_none()
        if record is None:
            return None
        if record.expires_at <= utc_now():
            await session.delete(record)
            await session.flush()
            return None
        if record.request_hash != request_fingerprint(request):
            raise AppError(
                ErrorCode.IDEMPOTENCY_CONFLICT,
                "Ключ идемпотентности уже использован с другими аргументами",
                details={"idempotency_key": key},
            )
        return record.response or {}

    async def remember(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        action: str,
        key: str,
        request: Mapping[str, Any],
        response: Mapping[str, Any],
    ) -> None:
        session.add(
            IdempotencyKey(
                workspace_id=workspace_id,
                key=key,
                action=action,
                request_hash=request_fingerprint(request),
                response=dict(response),
                expires_at=utc_now() + self._ttl,
            )
        )
        await session.flush()
