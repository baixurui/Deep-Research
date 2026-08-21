from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles


class SQLiteFriendlyJSONB(JSONB):
    """JSONB that compiles to JSON on SQLite while keeping JSONB semantics on PostgreSQL."""


@compiles(SQLiteFriendlyJSONB, "sqlite")
def compile_sqlite_jsonb(type_, compiler, **kw):
    return "JSON"
