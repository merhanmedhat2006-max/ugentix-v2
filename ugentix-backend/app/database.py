from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

_is_sqlite = settings.database_url.startswith("sqlite")
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False, "timeout": 30} if _is_sqlite else {},
    pool_pre_ping=not _is_sqlite,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from . import models  # noqa: F401  (registers the tables)
    Base.metadata.create_all(bind=engine)
    _add_missing_columns()


#: Columns added after a table first shipped. create_all() never alters an existing table, so each new column is
#: added here once, by name. Keep the list append-only: it is the whole migration story of this project.
ADDED_COLUMNS = (
    ("simulations", "report_summary", "JSON"),
    ("simulations", "agent_events", "JSON"),
    ("simulations", "persona_comparison", "JSON"),
    ("issues", "related_agents", "JSON"),
    ("issues", "code", "VARCHAR(60)"),
    ("issues", "params", "JSON"),
    ("issues", "recommendation", "TEXT"),
    ("issues", "evidence", "JSON"),
)


def _add_missing_columns() -> None:
    """Tiny migration: adds the columns a database created by an older version does not have yet."""
    from sqlalchemy import inspect, text
    inspector = inspect(engine)
    existing = {table: {c["name"] for c in inspector.get_columns(table)} for table in ("simulations", "issues")}
    with engine.begin() as conn:
        for table, column, ddl in ADDED_COLUMNS:
            if column not in existing.get(table, set()):
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
