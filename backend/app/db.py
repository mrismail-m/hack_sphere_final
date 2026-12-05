"""SQLite engine with WAL pragmas, session helpers and BEGIN IMMEDIATE transactions (arch §3, D-005)."""
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from backend.app.config import get_settings

# Append-only audit log: the DB itself refuses edits (arch §3, audit_log row).
_AUDIT_TRIGGERS = [
    """CREATE TRIGGER IF NOT EXISTS audit_log_no_update BEFORE UPDATE ON audit_log
       BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END""",
    """CREATE TRIGGER IF NOT EXISTS audit_log_no_delete BEFORE DELETE ON audit_log
       BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END""",
]


def _make_engine() -> Engine:
    db_file = get_settings().db_file
    db_file.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_conn, _record):
        # Let SQLAlchemy emit BEGIN itself so we can choose BEGIN IMMEDIATE.
        dbapi_conn.isolation_level = None
        cur = dbapi_conn.cursor()
        for pragma in ("journal_mode=WAL", "synchronous=NORMAL", "foreign_keys=ON", "busy_timeout=5000"):
            cur.execute(f"PRAGMA {pragma}")
        cur.close()

    @event.listens_for(engine, "begin")
    def _on_begin(conn):
        conn.exec_driver_sql("BEGIN IMMEDIATE" if conn.info.pop("immediate", False) else "BEGIN")

    return engine


@lru_cache
def get_engine() -> Engine:
    return _make_engine()


def init_db() -> None:
    import backend.app.models  # noqa: F401  registers every table on SQLModel.metadata

    engine = get_engine()
    SQLModel.metadata.create_all(engine)
    with engine.begin() as conn:
        for ddl in _AUDIT_TRIGGERS:
            conn.execute(text(ddl))


def get_session() -> Iterator[Session]:
    """FastAPI dependency."""
    with Session(get_engine()) as session:
        yield session


@contextmanager
def immediate_session() -> Iterator[Session]:
    """One write transaction taken with BEGIN IMMEDIATE (confirmation and edits, D-005).

    Commits on success, rolls back on any exception.
    """
    engine = get_engine()
    with engine.connect() as conn:
        conn.info["immediate"] = True
        with conn.begin():
            with Session(bind=conn) as session:
                yield session
                session.flush()


def db_ok() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
