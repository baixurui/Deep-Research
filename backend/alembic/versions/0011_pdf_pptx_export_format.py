from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0011_pdf_pptx_export_format"
down_revision = "0010_docx_export_format"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TYPE export_format ADD VALUE IF NOT EXISTS 'pdf_zip'")
        op.execute("ALTER TYPE export_format ADD VALUE IF NOT EXISTS 'pptx_zip'")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute("UPDATE export_records SET export_format = 'markdown_zip' WHERE export_format IN ('pdf_zip', 'pptx_zip')")
    op.execute("ALTER TYPE export_format RENAME TO export_format_old")
    export_format = postgresql.ENUM("markdown_zip", "docx_zip", name="export_format", create_type=False)
    export_format.create(bind, checkfirst=True)
    op.execute(
        "ALTER TABLE export_records "
        "ALTER COLUMN export_format TYPE export_format "
        "USING export_format::text::export_format"
    )
    op.execute("DROP TYPE export_format_old")
