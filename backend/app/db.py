from collections.abc import Generator
from pathlib import Path

from sqlmodel import Session, SQLModel, create_engine

from app.config import settings

# Register models with SQLModel metadata before create_all
from app.models import Case, Document  # noqa: F401

_engine = None


def get_engine():
    global _engine
    if _engine is None:
        data = Path(settings.data_dir)
        data.mkdir(parents=True, exist_ok=True)
        db_file = data / "taxchecker.db"
        _engine = create_engine(
            f"sqlite:///{db_file.resolve()}",
            connect_args={"check_same_thread": False},
        )
        SQLModel.metadata.create_all(_engine)
    return _engine


def get_session() -> Generator[Session, None, None]:
    with Session(get_engine()) as session:
        yield session
