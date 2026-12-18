import sqlalchemy as sa
from alembic import op

revision = "0004_pipeline_reports"
down_revision = "0003_billing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("generation_run") as batch:
        batch.add_column(sa.Column("assets_report", sa.JSON(), nullable=True))
        batch.add_column(sa.Column("checklist_report", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("generation_run") as batch:
        batch.drop_column("checklist_report")
        batch.drop_column("assets_report")
