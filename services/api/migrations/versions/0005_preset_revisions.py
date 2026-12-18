import sqlalchemy as sa
from alembic import op

revision = "0005_preset_revisions"
down_revision = "0004_pipeline_reports"
branch_labels = None
depends_on = None


def timestamp() -> sa.DateTime:
    return sa.DateTime(timezone=True)


def uid() -> sa.Uuid:
    return sa.Uuid()


def upgrade() -> None:
    op.create_table(
        "preset_revisions",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("preset_key", sa.String(length=128), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("checklist_report", sa.JSON(), nullable=True),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.CheckConstraint("revision >= 1", name="ck_preset_revisions_revision"),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_preset_revisions_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_preset_revisions"),
        sa.UniqueConstraint(
            "workspace_id",
            "preset_key",
            "revision",
            name="uq_preset_revisions_workspace_key_revision",
        ),
    )
    op.create_index("ix_preset_revisions_workspace_id", "preset_revisions", ["workspace_id"])
    op.create_index(
        "ix_preset_revisions_workspace_key",
        "preset_revisions",
        ["workspace_id", "preset_key"],
    )


def downgrade() -> None:
    op.drop_index("ix_preset_revisions_workspace_key", table_name="preset_revisions")
    op.drop_index("ix_preset_revisions_workspace_id", table_name="preset_revisions")
    op.drop_table("preset_revisions")
