from collections.abc import Generator, Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlmodel import Session, create_engine

from . import models as _models
from .config import app_settings

engine = create_engine(app_settings.DATABASE_URL, echo=app_settings.DEBUG)


def init_db() -> None:
    database = engine.url.database
    if 'DATABASE_URL' not in app_settings.model_fields_set and database is not None:
        # SQLite creates the file but not a fresh per-user data dir. An explicit
        # DATABASE_URL is left alone so a mistyped path fails instead.
        Path(database).parent.mkdir(parents=True, exist_ok=True)
    _models.SQLModel.metadata.create_all(engine)
    with Session(engine) as session:

        def session_factory() -> Iterator[Session]:
            return iter((session,))

        # Imported here to avoid circular imports during model metadata setup.
        from src.core.profile.service import ProfileService

        ProfileService(session_factory).ensure_single_profile()


def get_session() -> Generator[Session]:
    with Session(engine) as session:
        yield session


@contextmanager
def session_scope() -> Iterator[Session]:
    """Yield one session and return its connection to the pool."""
    gen = get_session()
    session = next(gen)
    try:
        yield session
    finally:
        close = getattr(gen, 'close', None)
        if close is not None:
            close()
