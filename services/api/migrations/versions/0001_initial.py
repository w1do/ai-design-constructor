import sqlalchemy as sa
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def timestamp() -> sa.DateTime:
    return sa.DateTime(timezone=True)


def uid() -> sa.Uuid:
    return sa.Uuid()


def upgrade() -> None:
    op.create_table(
        "user",
        sa.Column("id", uid(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.Column("updated_at", timestamp(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_user"),
    )
    op.create_index("ix_user_email", "user", ["email"], unique=True)

    op.create_table(
        "workspace",
        sa.Column("id", uid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("created_by_user_id", uid(), nullable=False),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.Column("updated_at", timestamp(), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["user.id"],
            name="fk_workspace_created_by_user_id_user",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_workspace"),
    )
    op.create_index("ix_workspace_slug", "workspace", ["slug"], unique=True)
    op.create_index("ix_workspace_created_by_user_id", "workspace", ["created_by_user_id"])

    op.create_table(
        "membership",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("user_id", uid(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.Column("updated_at", timestamp(), nullable=False),
        sa.CheckConstraint("role IN ('admin','editor','viewer')", name="ck_membership_role"),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_membership_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user.id"],
            name="fk_membership_user_id_user",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_membership"),
        sa.UniqueConstraint("workspace_id", "user_id", name="uq_membership_workspace_user"),
    )
    op.create_index("ix_membership_workspace_id", "membership", ["workspace_id"])
    op.create_index("ix_membership_user_id", "membership", ["user_id"])
    op.create_index(
        "ix_membership_workspace_created",
        "membership",
        ["workspace_id", "created_at"],
    )

    op.create_table(
        "invitation",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("invited_by_user_id", uid(), nullable=False),
        sa.Column("expires_at", timestamp(), nullable=False),
        sa.Column("accepted_at", timestamp(), nullable=True),
        sa.Column("accepted_by_user_id", uid(), nullable=True),
        sa.Column("revoked_at", timestamp(), nullable=True),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.CheckConstraint("role IN ('admin','editor','viewer')", name="ck_invitation_role"),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_invitation_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["invited_by_user_id"],
            ["user.id"],
            name="fk_invitation_invited_by_user_id_user",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["accepted_by_user_id"],
            ["user.id"],
            name="fk_invitation_accepted_by_user_id_user",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_invitation"),
    )
    op.create_index("ix_invitation_workspace_id", "invitation", ["workspace_id"])
    op.create_index("ix_invitation_token_hash", "invitation", ["token_hash"], unique=True)
    op.create_index("ix_invitation_workspace_email", "invitation", ["workspace_id", "email"])

    op.create_table(
        "branding",
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=True),
        sa.Column("theme", sa.JSON(), nullable=True),
        sa.Column("logo_content_type", sa.String(length=64), nullable=True),
        sa.Column("logo_data", sa.LargeBinary(), nullable=True),
        sa.Column("logo_size_bytes", sa.Integer(), nullable=True),
        sa.Column("logo_sha256", sa.String(length=64), nullable=True),
        sa.Column("logo_updated_at", timestamp(), nullable=True),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.Column("updated_at", timestamp(), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_branding_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("workspace_id", name="pk_branding"),
    )

    op.create_table(
        "refresh_token",
        sa.Column("id", uid(), nullable=False),
        sa.Column("user_id", uid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("family_id", uid(), nullable=False),
        sa.Column("expires_at", timestamp(), nullable=False),
        sa.Column("revoked_at", timestamp(), nullable=True),
        sa.Column("replaced_by_id", uid(), nullable=True),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user.id"],
            name="fk_refresh_token_user_id_user",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_refresh_token"),
    )
    op.create_index("ix_refresh_token_user_id", "refresh_token", ["user_id"])
    op.create_index("ix_refresh_token_token_hash", "refresh_token", ["token_hash"], unique=True)
    op.create_index("ix_refresh_token_family_id", "refresh_token", ["family_id"])
    op.create_index("ix_refresh_token_user_revoked", "refresh_token", ["user_id", "revoked_at"])

    op.create_table(
        "api_key",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("created_by_user_id", uid(), nullable=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("prefix", sa.String(length=24), nullable=False),
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("scopes", sa.JSON(), nullable=False),
        sa.Column("last_used_at", timestamp(), nullable=True),
        sa.Column("revoked_at", timestamp(), nullable=True),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_api_key_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["user.id"],
            name="fk_api_key_created_by_user_id_user",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_api_key"),
    )
    op.create_index("ix_api_key_workspace_id", "api_key", ["workspace_id"])
    op.create_index("ix_api_key_prefix", "api_key", ["prefix"])
    op.create_index("ix_api_key_key_hash", "api_key", ["key_hash"], unique=True)
    op.create_index("ix_api_key_workspace_created", "api_key", ["workspace_id", "created_at"])

    op.create_table(
        "project",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", uid(), nullable=True),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.Column("updated_at", timestamp(), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_project_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["user.id"],
            name="fk_project_created_by_user_id_user",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_project"),
    )
    op.create_index("ix_project_workspace_id", "project", ["workspace_id"])
    op.create_index("ix_project_workspace_created", "project", ["workspace_id", "created_at"])

    op.create_table(
        "design_system_spec",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("project_id", uid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.Column("updated_at", timestamp(), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_design_system_spec_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["project.id"],
            name="fk_design_system_spec_project_id_project",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_design_system_spec"),
        sa.UniqueConstraint("project_id", "version", name="uq_design_system_spec_project_version"),
    )
    op.create_index("ix_design_system_spec_workspace_id", "design_system_spec", ["workspace_id"])
    op.create_index("ix_design_system_spec_project_id", "design_system_spec", ["project_id"])

    op.create_table(
        "generation_run",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("project_id", uid(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("finished_at", timestamp(), nullable=True),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.Column("updated_at", timestamp(), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_generation_run_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["project.id"],
            name="fk_generation_run_project_id_project",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_generation_run"),
    )
    op.create_index("ix_generation_run_workspace_id", "generation_run", ["workspace_id"])
    op.create_index("ix_generation_run_project_id", "generation_run", ["project_id"])
    op.create_index(
        "ix_generation_run_workspace_created",
        "generation_run",
        ["workspace_id", "created_at"],
    )

    op.create_table(
        "reference_asset",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("project_id", uid(), nullable=True),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=255), nullable=False),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_reference_asset_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["project.id"],
            name="fk_reference_asset_project_id_project",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_reference_asset"),
    )
    op.create_index("ix_reference_asset_workspace_id", "reference_asset", ["workspace_id"])
    op.create_index("ix_reference_asset_project_id", "reference_asset", ["project_id"])
    op.create_index(
        "ix_reference_asset_workspace_created",
        "reference_asset",
        ["workspace_id", "created_at"],
    )

    op.create_table(
        "preset",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.Column("updated_at", timestamp(), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_preset_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_preset"),
    )
    op.create_index("ix_preset_workspace_id", "preset", ["workspace_id"])
    op.create_index("ix_preset_workspace_created", "preset", ["workspace_id", "created_at"])

    op.create_table(
        "subscription",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("plan", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=True),
        sa.Column("provider_subscription_id", sa.String(length=128), nullable=True),
        sa.Column("current_period_end", timestamp(), nullable=True),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.Column("updated_at", timestamp(), nullable=False),
        sa.CheckConstraint("plan IN ('free','pro','studio')", name="ck_subscription_plan"),
        sa.CheckConstraint(
            "status IN ('active','canceled','past_due','expired','pending')",
            name="ck_subscription_status",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_subscription_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_subscription"),
    )
    op.create_index("ix_subscription_workspace_id", "subscription", ["workspace_id"], unique=True)

    op.create_table(
        "audit_log",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=True),
        sa.Column("user_id", uid(), nullable=True),
        sa.Column("actor", sa.String(length=16), nullable=False),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("entity", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=True),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.CheckConstraint("actor IN ('admin','agent','system')", name="ck_audit_log_actor"),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_audit_log_workspace_id_workspace",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user.id"],
            name="fk_audit_log_user_id_user",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_audit_log"),
    )
    op.create_index("ix_audit_log_workspace_id", "audit_log", ["workspace_id"])
    op.create_index("ix_audit_log_workspace_created", "audit_log", ["workspace_id", "created_at"])

    op.create_table(
        "idempotency_key",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("request_hash", sa.String(length=64), nullable=False),
        sa.Column("response", sa.JSON(), nullable=True),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.Column("expires_at", timestamp(), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_idempotency_key_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_idempotency_key"),
        sa.UniqueConstraint("workspace_id", "action", "key", name="uq_idempotency_key_scope"),
    )
    op.create_index("ix_idempotency_key_workspace_id", "idempotency_key", ["workspace_id"])


def downgrade() -> None:
    op.drop_table("idempotency_key")
    op.drop_table("audit_log")
    op.drop_table("subscription")
    op.drop_table("preset")
    op.drop_table("reference_asset")
    op.drop_table("generation_run")
    op.drop_table("design_system_spec")
    op.drop_table("project")
    op.drop_table("api_key")
    op.drop_table("refresh_token")
    op.drop_table("branding")
    op.drop_table("invitation")
    op.drop_table("membership")
    op.drop_table("workspace")
    op.drop_table("user")
