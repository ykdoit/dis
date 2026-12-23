"""数据库连接与基础会话。开发期默认 SQLite，生产切到 PostgreSQL + PostGIS。"""
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


_connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=_connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db() -> None:
    from app.models import civic, entities  # noqa: F401  确保模型已注册

    Base.metadata.create_all(bind=engine)
    _ensure_dev_columns()


def _ensure_dev_columns() -> None:
    """轻量增量迁移：为既有 SQLite 开发库补齐新增列。"""
    if not settings.database_url.startswith("sqlite"):
        return
    inspector = inspect(engine)
    if not inspector.has_table("civic_place"):
        return
    columns = {column["name"] for column in inspector.get_columns("civic_place")}
    if "operation_status" not in columns:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE civic_place ADD COLUMN operation_status VARCHAR(16) DEFAULT 'open' NOT NULL"))
    if inspector.has_table("civic_place_category"):
        cat_columns = {column["name"] for column in inspector.get_columns("civic_place_category")}
        with engine.begin() as conn:
            if "capacity" not in cat_columns:
                conn.execute(text("ALTER TABLE civic_place_category ADD COLUMN capacity INTEGER DEFAULT 0 NOT NULL"))
            if "level" not in cat_columns:
                conn.execute(text("ALTER TABLE civic_place_category ADD COLUMN level VARCHAR(32) DEFAULT '' NOT NULL"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
