from alembic import context

from app import models  # noqa: F401  (registers the tables)
from app.config import settings
from app.db import Base, make_engine

url = context.config.attributes.get("url", settings.database_url)
options = {"target_metadata": Base.metadata, "render_as_batch": url.startswith("sqlite")}

if context.is_offline_mode():  # alembic upgrade head --sql
    context.configure(url=url, literal_binds=True, **options)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = make_engine(url)
    with engine.connect() as connection:
        context.configure(connection=connection, **options)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
