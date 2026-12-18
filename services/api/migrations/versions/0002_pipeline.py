import sqlalchemy as sa
from alembic import op

revision = "0002_pipeline"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def timestamp() -> sa.DateTime:
    return sa.DateTime(timezone=True)


def uid() -> sa.Uuid:
    return sa.Uuid()


def upgrade() -> None:
    op.add_column("design_system_spec", sa.Column("openspec", sa.JSON(), nullable=True))

    with op.batch_alter_table("generation_run") as batch:
        batch.add_column(sa.Column("stage", sa.String(length=32), nullable=True))
        batch.add_column(sa.Column("reference_ids", sa.JSON(), nullable=True))
        batch.add_column(
            sa.Column("references_count", sa.Integer(), nullable=False, server_default="0")
        )
        batch.add_column(sa.Column("references_analysis", sa.JSON(), nullable=True))
        batch.add_column(sa.Column("spec_version", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("attempt", sa.Integer(), nullable=False, server_default="1"))
        batch.add_column(sa.Column("parent_run_id", uid(), nullable=True))
        batch.add_column(sa.Column("created_by_user_id", uid(), nullable=True))
        batch.add_column(sa.Column("started_at", timestamp(), nullable=True))
        batch.create_foreign_key(
            "fk_generation_run_parent_run_id_generation_run",
            "generation_run",
            ["parent_run_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_foreign_key(
            "fk_generation_run_created_by_user_id_user",
            "user",
            ["created_by_user_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "generation_artifact",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("generation_run_id", uid(), nullable=False),
        sa.Column("path", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=255), nullable=False),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_generation_artifact_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["generation_run_id"],
            ["generation_run.id"],
            name="fk_generation_artifact_generation_run_id_generation_run",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_generation_artifact"),
    )
    op.create_index(
        "ix_generation_artifact_workspace_id",
        "generation_artifact",
        ["workspace_id"],
    )
    op.create_index(
        "ix_generation_artifact_generation_run_id",
        "generation_artifact",
        ["generation_run_id"],
    )
    op.create_index(
        "ix_generation_artifact_workspace_run",
        "generation_artifact",
        ["workspace_id", "generation_run_id"],
    )

    op.create_table(
        "export_package",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("project_id", uid(), nullable=False),
        sa.Column("spec_id", uid(), nullable=True),
        sa.Column("spec_version", sa.Integer(), nullable=False),
        sa.Column("manifest", sa.JSON(), nullable=False),
        sa.Column("incomplete", sa.Boolean(), nullable=False),
        sa.Column("missing_components", sa.JSON(), nullable=False),
        sa.Column("issues", sa.JSON(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=255), nullable=False),
        sa.Column("created_by_user_id", uid(), nullable=True),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_export_package_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["project.id"],
            name="fk_export_package_project_id_project",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["spec_id"],
            ["design_system_spec.id"],
            name="fk_export_package_spec_id_design_system_spec",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["user.id"],
            name="fk_export_package_created_by_user_id_user",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_export_package"),
    )
    op.create_index("ix_export_package_workspace_id", "export_package", ["workspace_id"])
    op.create_index("ix_export_package_project_id", "export_package", ["project_id"])
    op.create_index(
        "ix_export_package_workspace_project",
        "export_package",
        ["workspace_id", "project_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_export_package_workspace_project", table_name="export_package")
    op.drop_index("ix_export_package_project_id", table_name="export_package")
    op.drop_index("ix_export_package_workspace_id", table_name="export_package")
    op.drop_table("export_package")
    op.drop_index("ix_generation_artifact_workspace_run", table_name="generation_artifact")
    op.drop_index("ix_generation_artifact_generation_run_id", table_name="generation_artifact")
    op.drop_index("ix_generation_artifact_workspace_id", table_name="generation_artifact")
    op.drop_table("generation_artifact")
    with op.batch_alter_table("generation_run") as batch:
        batch.drop_constraint("fk_generation_run_created_by_user_id_user", type_="foreignkey")
        batch.drop_constraint("fk_generation_run_parent_run_id_generation_run", type_="foreignkey")
        batch.drop_column("started_at")
        batch.drop_column("created_by_user_id")
        batch.drop_column("parent_run_id")
        batch.drop_column("attempt")
        batch.drop_column("spec_version")
        batch.drop_column("references_analysis")
        batch.drop_column("references_count")
        batch.drop_column("reference_ids")
        batch.drop_column("stage")
    op.drop_column("design_system_spec", "openspec")
