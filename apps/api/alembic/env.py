"""Runs migrations as the owner role. The app uses a role that cannot change the schema."""

from alembic import context
from sqlalchemy import create_engine, pool

from divimart import models
from divimart.core.config import get_settings


def include_name(name: str | None, type_: str, _parents: object) -> bool:
    return not (type_ == "table" and name is not None and name.startswith("procrastinate_"))


url = context.config.attributes.get("url") or (
    get_settings().database_migration_url.get_secret_value()
)
engine = create_engine(url, poolclass=pool.NullPool)
with engine.connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=models.metadata,
        include_name=include_name,
        transaction_per_migration=True,
    )
    with context.begin_transaction():
        context.run_migrations()
