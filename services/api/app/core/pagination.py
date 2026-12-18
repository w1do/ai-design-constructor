import base64
import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.core.errors import AppError, ErrorCode


@dataclass(frozen=True)
class CursorPosition:
    created_at: datetime
    id: UUID


def encode_cursor(position: CursorPosition) -> str:
    payload = {
        "created_at": position.created_at.isoformat(),
        "id": str(position.id),
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(cursor: str | None) -> CursorPosition | None:
    if cursor is None or cursor == "":
        return None
    try:
        padding = "=" * (-len(cursor) % 4)
        raw = base64.urlsafe_b64decode(cursor + padding)
        payload = json.loads(raw)
        return CursorPosition(
            created_at=datetime.fromisoformat(str(payload["created_at"])),
            id=UUID(str(payload["id"])),
        )
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise AppError(ErrorCode.VALIDATION_FAILED, "Некорректный курсор пагинации") from exc
