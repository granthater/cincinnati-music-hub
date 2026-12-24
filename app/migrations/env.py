from alembic import context

from app import models  # noqa: F401  (registers the tables)
from app.config import settings
from app.db import Base, make_engine

engine = make_engine(context.config.attributes.get("url", settings.database_url))
with engine.connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=connection.dialect.name == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
