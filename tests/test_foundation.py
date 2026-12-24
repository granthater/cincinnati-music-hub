import io

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from app.config import load_settings
from app.db import Base, make_engine, migration_config, run_migrations
from app.models import BandProfile, OpenDate, User, VenueProfile
from app.seed import SEED_PASSWORD, seed
from app.web import today

PRODUCTION = {
    "APP_ENV": "production",
    "SECRET_KEY": "x" * 32,
    "DATABASE_URL": "postgres://u:p@host/db",
    "EMAIL_BACKEND": "log",
}


def test_migrations_match_the_models(tmp_path):
    url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    run_migrations(url)
    run_migrations(url)  # running again changes nothing
    engine = make_engine(url)
    with engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
    engine.dispose()


def test_migrations_produce_postgres_sql():
    """No server needed: this renders the SQL that Postgres would be sent."""
    config = migration_config("postgresql+psycopg://user@localhost/none")
    config.output_buffer = io.StringIO()
    command.upgrade(config, "head", sql=True)
    sql = config.output_buffer.getvalue()
    for table in Base.metadata.tables:
        assert f"CREATE TABLE {table} (" in sql
    assert "id SERIAL NOT NULL" in sql


def test_development_settings_need_nothing():
    settings = load_settings({})
    assert not settings.production
    assert settings.database_url.startswith("sqlite")


def test_production_settings():
    settings = load_settings(PRODUCTION)
    assert settings.production
    assert settings.database_url == "postgresql+psycopg://u:p@host/db"


@pytest.mark.parametrize(
    "change", [{"SECRET_KEY": ""}, {"SECRET_KEY": "short"}, {"DATABASE_URL": ""}, {"EMAIL_BACKEND": ""}, {"APP_ENV": "prod"}]
)
def test_production_refuses_incomplete_settings(change):
    with pytest.raises(RuntimeError):
        load_settings(PRODUCTION | change)


def test_seed_adds_fake_data_once(db):
    assert seed(db)
    assert not seed(db)
    assert db.query(VenueProfile).count() == 3
    assert db.query(BandProfile).count() == 5
    assert db.query(OpenDate).count() == 10
    assert all(d.date > today() for d in db.query(OpenDate))
    assert db.query(User).filter_by(role="admin").count() == 1


def test_seeded_users_can_log_in(client, db):
    seed(db)
    data = {"email": "band1@example.com", "password": SEED_PASSWORD}
    assert client.post("/login", data=data).url.path == "/dashboard"
