from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0012_report_template_key"
down_revision = "0011_pdf_pptx_export_format"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        report_template_key = postgresql.ENUM(
            "industry_entry",
            "competitive_scan",
            "policy_impact",
            name="report_template_key",
            create_type=False,
        )
        report_template_key.create(bind, checkfirst=True)
        column_type = report_template_key
    else:
        column_type = sa.String(length=64)

    op.add_column(
        "research_tasks",
        sa.Column("report_template", column_type, nullable=False, server_default="industry_entry"),
    )
    if bind.dialect.name == "postgresql":
        op.alter_column("research_tasks", "report_template", server_default=None)


def downgrade() -> None:
    bind = op.get_bind()
    op.drop_column("research_tasks", "report_template")
    if bind.dialect.name == "postgresql":
        postgresql.ENUM(name="report_template_key").drop(bind, checkfirst=True)
