"""Initialize PostgreSQL tables and verify connectivity."""

from __future__ import annotations

from sqlalchemy import inspect, text

from src.db import models  # noqa: F401 - register all ORM models on Base.metadata
from src.db.base import Base
from src.db.session import engine


def init_database() -> list[str]:
    """Create all canonical schema tables if they do not exist and return table names."""
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))

    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    return sorted(inspector.get_table_names())


if __name__ == "__main__":
    tables = init_database()
    print(f"[OK] PostgreSQL schema initialized ({len(tables)} tables):")
    for table_name in tables:
        print(f"  - {table_name}")
