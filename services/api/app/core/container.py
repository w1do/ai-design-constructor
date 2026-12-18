from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, TypeVar, cast

from app.core.contracts import (
    ApiKeyAuthPort,
    AuditPort,
    EntitlementsPort,
    MembershipsPort,
    UsersPort,
)
from app.core.idempotency import IdempotencyService
from app.core.passwords import PasswordService
from app.core.rate_limit import RateLimiter
from app.core.settings import Settings
from app.core.tokens import TokenService

PortT = TypeVar("PortT")


@dataclass(frozen=True)
class Container:
    settings: Settings
    tokens: TokenService
    rate_limiter: RateLimiter
    audit: AuditPort
    users: UsersPort
    memberships: MembershipsPort
    entitlements: EntitlementsPort
    api_keys: ApiKeyAuthPort
    idempotency: IdempotencyService
    passwords: PasswordService
    ports: Mapping[type[Any], object]

    def resolve(self, port_type: type[PortT]) -> PortT:
        implementation = self.ports.get(port_type)
        if implementation is None:
            raise KeyError(f"Порт {port_type.__name__} не зарегистрирован")
        return cast(PortT, implementation)
