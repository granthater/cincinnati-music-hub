"""Settings, read once from environment variables."""
import os
from dataclasses import dataclass

DEV_SECRET_KEY = "dev-only-secret-key"
DEV_DATABASE_URL = "sqlite:///./musichub.db"


@dataclass(frozen=True)
class Settings:
    production: bool
    secret_key: str
    database_url: str
    email_backend: str


def normalize_database_url(url: str) -> str:
    """Hosts hand out postgres:// or postgresql:// URLs; SQLAlchemy needs the driver named."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def load_settings(env=os.environ) -> Settings:
    app_env = env.get("APP_ENV") or "development"
    if app_env not in ("development", "production"):
        raise RuntimeError("APP_ENV must be 'development' or 'production'")
    production = app_env == "production"
    if production:
        missing = [k for k in ("SECRET_KEY", "DATABASE_URL", "EMAIL_BACKEND") if not env.get(k)]
        if missing:
            raise RuntimeError(f"Production needs these environment variables: {', '.join(missing)}")
        if len(env["SECRET_KEY"]) < 32:
            raise RuntimeError("SECRET_KEY must be at least 32 characters in production")
    return Settings(
        production=production,
        secret_key=env.get("SECRET_KEY") or DEV_SECRET_KEY,
        database_url=normalize_database_url(env.get("DATABASE_URL") or DEV_DATABASE_URL),
        email_backend=env.get("EMAIL_BACKEND") or "log",
    )


settings = load_settings()
