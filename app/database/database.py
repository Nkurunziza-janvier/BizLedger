"""SQLite database lifecycle for BizLedger."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.constants import DEFAULT_EXPENSE_CATEGORIES, DEFAULT_PRODUCT_CATEGORIES
from app.models import Base, Category

logger = logging.getLogger(__name__)


class Database:
    """Owns the SQLAlchemy engine and produces short-lived sessions.

    Using a session per service operation keeps the UI from holding stale data
    and makes database transactions explicit.
    """

    def __init__(self, db_path: str | Path | None = None, *, echo: bool = False) -> None:
        self.db_path = Path(db_path) if db_path is not None else None
        url, kwargs = self._engine_config(self.db_path)
        self.engine: Engine = create_engine(url, echo=echo, **kwargs)
        self._configure_sqlite(self.engine)
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            class_=Session,
            expire_on_commit=False,
            autoflush=False,
        )

    @staticmethod
    def _engine_config(db_path: Path | None) -> tuple[str, dict]:
        if db_path is None:
            return (
                "sqlite://",
                {
                    "connect_args": {"check_same_thread": False},
                    "poolclass": StaticPool,
                },
            )
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return (
            f"sqlite:///{db_path.as_posix()}",
            {"connect_args": {"check_same_thread": False, "timeout": 15}},
        )

    @staticmethod
    def _configure_sqlite(engine: Engine) -> None:
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection, _connection_record):  # noqa: ANN001
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA busy_timeout=5000")
                cursor.execute("PRAGMA synchronous=NORMAL")
                # WAL is ignored for in-memory databases and harmless otherwise.
                cursor.execute("PRAGMA journal_mode=WAL")
            finally:
                cursor.close()

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self.SessionLocal()
        try:
            yield session
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    @contextmanager
    def transaction(self) -> Iterator[Session]:
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def initialize(self) -> None:
        """Create tables and seed reference categories exactly once."""
        Base.metadata.create_all(self.engine)
        with self.transaction() as session:
            existing = set(
                session.execute(select(Category.category_type, Category.name)).all()
            )
            for name in DEFAULT_PRODUCT_CATEGORIES:
                if ("product", name) not in existing:
                    session.add(Category(name=name, category_type="product"))
            for name in DEFAULT_EXPENSE_CATEGORIES:
                if ("expense", name) not in existing:
                    session.add(Category(name=name, category_type="expense"))
        logger.info("Database ready at %s", self.db_path or "in-memory")

    def dispose(self) -> None:
        self.engine.dispose()

    def checkpoint(self) -> None:
        if self.db_path is None:
            return
        with self.engine.connect() as connection:
            connection.execute(text("PRAGMA wal_checkpoint(TRUNCATE)"))
            connection.commit()
