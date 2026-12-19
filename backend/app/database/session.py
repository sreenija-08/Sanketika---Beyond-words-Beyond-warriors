import importlib.util
from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker, Session
from app.core.config import settings
from app.core.logging import logger

db_url = settings.DATABASE_URL.strip()
# Handle postgres:// vs postgresql:// compatibility
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)

# SQLAlchemy 2.1+ defaults plain `postgresql://` to psycopg (v3);
# route to psycopg2 automatically when psycopg2-binary is installed.
if db_url.startswith("postgresql://") and importlib.util.find_spec("psycopg") is None and importlib.util.find_spec("psycopg2") is not None:
    db_url = db_url.replace("postgresql://", "postgresql+psycopg2://", 1)

parsed_url = make_url(db_url)
masked_db_url = parsed_url.render_as_string(hide_password=True)

connect_args = {}
if "sqlite" in parsed_url.drivername:
    connect_args["check_same_thread"] = False
elif "postgresql" in parsed_url.drivername:
    # Ensure SSL is required for Supabase / cloud PostgreSQL connections
    if "sslmode" not in parsed_url.query:
        connect_args["sslmode"] = "require"
    # Fail fast when the network or DNS is down instead of hanging a request for 10-40 s.
    if "connect_timeout" not in parsed_url.query:
        connect_args["connect_timeout"] = 5

engine_kwargs = {
    "pool_pre_ping": True,
    "connect_args": connect_args,
}
if "sqlite" not in parsed_url.drivername:
    engine_kwargs["pool_size"] = 10
    engine_kwargs["max_overflow"] = 20

try:
    engine = create_engine(db_url, **engine_kwargs)
except Exception as e:
    logger.error(f"Failed to initialize PostgreSQL engine for {masked_db_url}: {e}")
    raise

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Dependency that yields a database session for each request and closes it after completion."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_connection() -> bool:
    """Verifies PostgreSQL / Supabase database connectivity on startup."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Successfully connected to database.")
        return True
    except Exception as e:
        logger.error(f"Database connection error: {e}")
        return False
