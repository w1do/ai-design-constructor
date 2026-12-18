from collections.abc import Mapping
from enum import StrEnum

from app.core.contracts import MembershipRole


class Permission(StrEnum):
    WORKSPACE_READ = "workspace.read"
    WORKSPACE_MANAGE = "workspace.manage"
    MEMBERS_READ = "members.read"
    MEMBERS_MANAGE = "members.manage"
    BRANDING_READ = "branding.read"
    BRANDING_MANAGE = "branding.manage"
    API_KEYS_MANAGE = "api_keys.manage"
    PROJECT_READ = "project.read"
    PROJECT_WRITE = "project.write"
    PRESET_READ = "preset.read"
    PRESET_WRITE = "preset.write"
    EXPORT_CREATE = "export.create"
    BILLING_READ = "billing.read"
    BILLING_MANAGE = "billing.manage"


ALL_PERMISSIONS: frozenset[Permission] = frozenset(Permission)

ROLE_PERMISSIONS: Mapping[MembershipRole, frozenset[Permission]] = {
    MembershipRole.ADMIN: ALL_PERMISSIONS,
    MembershipRole.EDITOR: frozenset(
        {
            Permission.WORKSPACE_READ,
            Permission.MEMBERS_READ,
            Permission.BRANDING_READ,
            Permission.PROJECT_READ,
            Permission.PROJECT_WRITE,
            Permission.PRESET_READ,
            Permission.PRESET_WRITE,
            Permission.EXPORT_CREATE,
            Permission.BILLING_READ,
        }
    ),
    MembershipRole.VIEWER: frozenset(
        {
            Permission.WORKSPACE_READ,
            Permission.MEMBERS_READ,
            Permission.BRANDING_READ,
            Permission.PROJECT_READ,
            Permission.PRESET_READ,
            Permission.BILLING_READ,
        }
    ),
}


def role_has_permission(role: MembershipRole, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS[role]
