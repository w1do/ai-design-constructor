from dataclasses import dataclass

from app.modules.workspaces.models import Membership


@dataclass(frozen=True)
class MemberView:
    membership: Membership
    email: str
    display_name: str
