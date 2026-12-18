from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.contracts import ActorContext, MembershipRole
from app.core.csrf import verify_csrf
from app.core.dependencies import (
    AuthRateLimitDep,
    ContainerDep,
    CurrentUserDep,
    SessionDep,
    SettingsDep,
    WorkspaceAccess,
    require_role,
)
from app.core.errors import AppError, ErrorCode
from app.core.schemas import DataResponse, ListResponse
from app.core.settings import Settings
from app.modules.identity.schemas import (
    ApiKeyCreatedResponse,
    ApiKeyCreateRequest,
    ApiKeyResponse,
    LoginRequest,
    LogoutResponse,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
    UserResponse,
)
from app.modules.identity.service import ApiKeyService, AuthService, AuthSession

auth_router = APIRouter(prefix="/auth", tags=["auth"])
api_keys_router = APIRouter(prefix="/api-keys", tags=["api-keys"])


def _set_session_cookies(response: Response, session: AuthSession, settings: Settings) -> None:
    security = settings.security
    auth_path = f"{settings.api.prefix}/auth"
    response.set_cookie(
        key=security.session_cookie_name,
        value=session.refresh_token,
        max_age=security.refresh_token_ttl_seconds,
        httponly=True,
        secure=security.cookie_secure,
        samesite=security.cookie_samesite,
        domain=security.cookie_domain,
        path=auth_path,
    )
    response.set_cookie(
        key=security.csrf_cookie_name,
        value=session.csrf_token,
        max_age=security.refresh_token_ttl_seconds,
        httponly=False,
        secure=security.cookie_secure,
        samesite=security.cookie_samesite,
        domain=security.cookie_domain,
        path="/",
    )


def _clear_session_cookies(response: Response, settings: Settings) -> None:
    security = settings.security
    response.delete_cookie(
        key=security.session_cookie_name,
        domain=security.cookie_domain,
        path=f"{settings.api.prefix}/auth",
        secure=security.cookie_secure,
        httponly=True,
        samesite=security.cookie_samesite,
    )
    response.delete_cookie(
        key=security.csrf_cookie_name,
        domain=security.cookie_domain,
        path="/",
        secure=security.cookie_secure,
        samesite=security.cookie_samesite,
    )


def _token_response(session: AuthSession, settings: Settings) -> TokenResponse:
    return TokenResponse(
        access_token=session.access_token,
        expires_in=settings.security.access_token_ttl_seconds,
        expires_at=session.access_expires_at,
        csrf_token=session.csrf_token,
    )


@auth_router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=DataResponse[RegisterResponse],
)
async def register(
    payload: RegisterRequest,
    session: SessionDep,
    container: ContainerDep,
    _: AuthRateLimitDep,
) -> DataResponse[RegisterResponse]:
    await AuthService(session, container).register(
        email=str(payload.email),
        password=payload.password.get_secret_value(),
        display_name=payload.display_name,
    )
    return DataResponse(data=RegisterResponse())


@auth_router.post("/login", response_model=DataResponse[TokenResponse])
async def login(
    payload: LoginRequest,
    response: Response,
    session: SessionDep,
    container: ContainerDep,
    settings: SettingsDep,
    _: AuthRateLimitDep,
) -> DataResponse[TokenResponse]:
    auth_session = await AuthService(session, container).login(
        email=str(payload.email),
        password=payload.password.get_secret_value(),
    )
    _set_session_cookies(response, auth_session, settings)
    return DataResponse(data=_token_response(auth_session, settings))


@auth_router.post(
    "/refresh",
    response_model=DataResponse[TokenResponse],
    dependencies=[Depends(verify_csrf)],
)
async def refresh(
    request: Request,
    response: Response,
    session: SessionDep,
    container: ContainerDep,
    settings: SettingsDep,
    _: AuthRateLimitDep,
) -> DataResponse[TokenResponse]:
    raw_refresh_token = request.cookies.get(settings.security.session_cookie_name)
    if not raw_refresh_token:
        raise AppError(ErrorCode.INVALID_REFRESH_TOKEN, "Refresh-токен отсутствует")
    auth_session = await AuthService(session, container).refresh(raw_refresh_token)
    _set_session_cookies(response, auth_session, settings)
    return DataResponse(data=_token_response(auth_session, settings))


@auth_router.post(
    "/logout",
    response_model=DataResponse[LogoutResponse],
    dependencies=[Depends(verify_csrf)],
)
async def logout(
    request: Request,
    response: Response,
    session: SessionDep,
    container: ContainerDep,
    settings: SettingsDep,
) -> DataResponse[LogoutResponse]:
    raw_refresh_token = request.cookies.get(settings.security.session_cookie_name)
    await AuthService(session, container).logout(raw_refresh_token)
    _clear_session_cookies(response, settings)
    return DataResponse(data=LogoutResponse())


@auth_router.get("/me", response_model=DataResponse[UserResponse])
async def me(user: CurrentUserDep) -> DataResponse[UserResponse]:
    return DataResponse(
        data=UserResponse(id=user.id, email=user.email, display_name=user.display_name)
    )


@api_keys_router.get("", response_model=DataResponse[ListResponse[ApiKeyResponse]])
async def list_api_keys(
    session: SessionDep,
    container: ContainerDep,
    access: Annotated[WorkspaceAccess, Depends(require_role(MembershipRole.ADMIN))],
    cursor: str | None = None,
    limit: int = 30,
) -> DataResponse[ListResponse[ApiKeyResponse]]:
    rows, next_cursor = await ApiKeyService(session, container).list(
        workspace_id=access.workspace_id,
        cursor=cursor,
        limit=max(1, min(limit, 100)),
    )
    items = [ApiKeyResponse.model_validate(row) for row in rows]
    return DataResponse(data=ListResponse(data=items, next_cursor=next_cursor))


@api_keys_router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=DataResponse[ApiKeyCreatedResponse],
)
async def create_api_key(
    payload: ApiKeyCreateRequest,
    session: SessionDep,
    container: ContainerDep,
    access: Annotated[WorkspaceAccess, Depends(require_role(MembershipRole.ADMIN))],
) -> DataResponse[ApiKeyCreatedResponse]:
    actor = ActorContext.human(access.user.id)
    api_key, raw_key = await ApiKeyService(session, container).create(
        workspace_id=access.workspace_id,
        actor=actor,
        name=payload.name,
        scopes=[scope.value for scope in payload.scopes],
    )
    response = ApiKeyCreatedResponse(
        **ApiKeyResponse.model_validate(api_key).model_dump(),
        key=raw_key,
    )
    return DataResponse(data=response)


@api_keys_router.delete(
    "/{api_key_id}",
    response_model=DataResponse[ApiKeyResponse],
)
async def revoke_api_key(
    api_key_id: UUID,
    session: SessionDep,
    container: ContainerDep,
    access: Annotated[WorkspaceAccess, Depends(require_role(MembershipRole.ADMIN))],
) -> DataResponse[ApiKeyResponse]:
    actor = ActorContext.human(access.user.id)
    api_key = await ApiKeyService(session, container).revoke(
        workspace_id=access.workspace_id,
        actor=actor,
        api_key_id=api_key_id,
    )
    return DataResponse(data=ApiKeyResponse.model_validate(api_key))
