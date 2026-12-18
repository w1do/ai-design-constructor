from contextvars import ContextVar
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container
from app.core.contracts import ApiKeyPrincipal
from app.core.errors import AppError, ErrorCode

mcp_principal_var: ContextVar[ApiKeyPrincipal | None] = ContextVar("mcp_principal", default=None)


@dataclass
class ToolContext:
    principal: ApiKeyPrincipal
    session: AsyncSession
    container: Container


def get_mcp_principal() -> ApiKeyPrincipal:
    principal = mcp_principal_var.get()
    if principal is None:
        raise AppError(ErrorCode.UNAUTHORIZED, "Ключ агента не передан или недействителен")
    return principal
