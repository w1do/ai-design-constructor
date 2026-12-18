from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container
from app.core.contracts import MembershipRole
from app.core.db import request_session
from app.core.errors import AppError, ErrorCode
from app.core.settings import Settings

WORKSPACE_HEADER = "X-Workspace-Id"


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    session_factory = request.app.state.session_factory
    async with session_factory() as session, session.begin():
        token = request_session.set(session)
        try:
            yield session
        finally:
            request_session.reset(token)


def get_container(request: Request) -> Container:
    container: Container = request.app.state.container
    return container


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


SessionDep = Annotated[AsyncSession, Depends(get_session)]
ContainerDep = Annotated[Container, Depends(get_container)]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]


@dataclass(frozen=True)
class AuthenticatedUser:
    id: UUID
    email: str
    display_name: str


@dataclass(frozen=True)
class WorkspaceAccess:
    workspace_id: UUID
    user: AuthenticatedUser
    role: MembershipRole


async def get_current_user(
    request: Request,
    session: SessionDep,
    container: ContainerDep,
) -> AuthenticatedUser:
    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise AppError(ErrorCode.UNAUTHORIZED, "Требуется авторизация")
    user_id = container.tokens.decode_access_token(token.strip())
    user = await container.users.get_user(session, user_id)
    if user is None or not user.is_active:
        raise AppError(ErrorCode.UNAUTHORIZED, "Пользователь не найден или неактивен")
    return AuthenticatedUser(id=user.id, email=user.email, display_name=user.display_name)


CurrentUserDep = Annotated[AuthenticatedUser, Depends(get_current_user)]


async def get_workspace_access(
    request: Request,
    user: CurrentUserDep,
    session: SessionDep,
    container: ContainerDep,
) -> WorkspaceAccess:
    raw_workspace_id = request.headers.get(WORKSPACE_HEADER)
    if not raw_workspace_id:
        raise AppError(
            ErrorCode.WORKSPACE_REQUIRED,
            f"Передайте заголовок {WORKSPACE_HEADER}",
        )
    try:
        workspace_id = UUID(raw_workspace_id)
    except ValueError as exc:
        raise AppError(
            ErrorCode.VALIDATION_FAILED,
            f"Некорректный идентификатор workspace в заголовке {WORKSPACE_HEADER}",
        ) from exc
    membership = await container.memberships.get_membership(session, workspace_id, user.id)
    if membership is None:
        raise AppError(ErrorCode.NOT_FOUND, "Workspace не найден")
    return WorkspaceAccess(workspace_id=workspace_id, user=user, role=membership.role)


WorkspaceAccessDep = Annotated[WorkspaceAccess, Depends(get_workspace_access)]


def require_role(*roles: MembershipRole) -> Callable[..., Awaitable[WorkspaceAccess]]:
    allowed = frozenset(roles)

    async def dependency(access: WorkspaceAccessDep) -> WorkspaceAccess:
        if access.role not in allowed:
            raise AppError(ErrorCode.FORBIDDEN, "Недостаточно прав для этого действия")
        return access

    return dependency


async def auth_rate_limit(request: Request) -> None:
    settings: Settings = request.app.state.settings
    limiter = request.app.state.rate_limiter
    client = request.client.host if request.client else "unknown"
    result = await limiter.check(
        f"auth:{client}",
        limit=settings.security.rate_limit.auth_attempts_per_minute,
        window_seconds=settings.security.rate_limit.window_seconds,
    )
    if not result.allowed:
        raise AppError(
            ErrorCode.RATE_LIMITED,
            "Слишком много попыток, повторите позже",
            details={"retry_after_seconds": result.retry_after_seconds},
            headers={"Retry-After": str(result.retry_after_seconds)},
        )


AuthRateLimitDep = Annotated[None, Depends(auth_rate_limit)]
