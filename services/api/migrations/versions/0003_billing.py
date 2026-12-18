import sqlalchemy as sa
from alembic import op

revision = "0003_billing"
down_revision = "0002_pipeline"
branch_labels = None
depends_on = None


def timestamp() -> sa.DateTime:
    return sa.DateTime(timezone=True)


def uid() -> sa.Uuid:
    return sa.Uuid()


def upgrade() -> None:
    op.create_table(
        "billing_plan",
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("price_minor", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("max_projects", sa.Integer(), nullable=False),
        sa.Column("max_generations_per_month", sa.Integer(), nullable=False),
        sa.Column("max_presets", sa.Integer(), nullable=False),
        sa.Column("max_members", sa.Integer(), nullable=False),
        sa.Column("white_label", sa.Boolean(), nullable=False),
        sa.CheckConstraint("price_minor >= 0", name="ck_billing_plan_price"),
        sa.CheckConstraint("max_projects >= 0", name="ck_billing_plan_max_projects"),
        sa.CheckConstraint(
            "max_generations_per_month >= 0", name="ck_billing_plan_max_generations"
        ),
        sa.CheckConstraint("max_presets >= 0", name="ck_billing_plan_max_presets"),
        sa.CheckConstraint("max_members >= 0", name="ck_billing_plan_max_members"),
        sa.PrimaryKeyConstraint("code", name="pk_billing_plan"),
    )

    op.create_table(
        "payment",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("plan_code", sa.String(length=16), nullable=False),
        sa.Column("amount_minor", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("provider_payment_id", sa.String(length=128), nullable=True),
        sa.Column("checkout_url", sa.String(length=512), nullable=True),
        sa.Column("failure_reason", sa.String(length=255), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("paid_at", timestamp(), nullable=True),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.Column("updated_at", timestamp(), nullable=False),
        sa.CheckConstraint("status IN ('pending','succeeded','failed')", name="ck_payment_status"),
        sa.CheckConstraint("amount_minor >= 0", name="ck_payment_amount"),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_payment_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["plan_code"],
            ["billing_plan.code"],
            name="fk_payment_plan_code_billing_plan",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_payment"),
        sa.UniqueConstraint(
            "workspace_id", "idempotency_key", name="uq_payment_workspace_idempotency"
        ),
        sa.UniqueConstraint("provider", "provider_payment_id", name="uq_payment_provider_payment"),
    )
    op.create_index("ix_payment_workspace_id", "payment", ["workspace_id"])
    op.create_index("ix_payment_workspace_created", "payment", ["workspace_id", "created_at"])

    op.create_table(
        "usage_counter",
        sa.Column("id", uid(), nullable=False),
        sa.Column("workspace_id", uid(), nullable=False),
        sa.Column("resource", sa.String(length=32), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("created_at", timestamp(), nullable=False),
        sa.Column("updated_at", timestamp(), nullable=False),
        sa.CheckConstraint("resource IN ('generations')", name="ck_usage_counter_resource"),
        sa.CheckConstraint("count >= 0", name="ck_usage_counter_count"),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name="fk_usage_counter_workspace_id_workspace",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_usage_counter"),
        sa.UniqueConstraint(
            "workspace_id",
            "resource",
            "period_start",
            name="uq_usage_counter_scope",
        ),
    )
    op.create_index("ix_usage_counter_workspace_id", "usage_counter", ["workspace_id"])


def downgrade() -> None:
    op.drop_index("ix_usage_counter_workspace_id", table_name="usage_counter")
    op.drop_table("usage_counter")
    op.drop_index("ix_payment_workspace_created", table_name="payment")
    op.drop_index("ix_payment_workspace_id", table_name="payment")
    op.drop_table("payment")
    op.drop_table("billing_plan")
