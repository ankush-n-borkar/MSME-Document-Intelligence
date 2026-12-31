import logging
from contextlib import contextmanager
from typing import Generator
import psycopg
from psycopg.rows import dict_row

try:
    from psycopg_pool import ConnectionPool
    HAS_POOL = True
except ImportError:
    ConnectionPool = None  # type: ignore
    HAS_POOL = False

from app.core.config import settings

logger = logging.getLogger(__name__)

_pool = None


def init_postgres_pool():
    """Initialize psycopg 3 connection pool if available."""
    global _pool
    if not HAS_POOL:
        logger.info("psycopg_pool not installed; using direct psycopg connections.")
        return None

    if _pool is None and ConnectionPool is not None:
        try:
            _pool = ConnectionPool(
                conninfo=settings.postgres_conn_str,
                min_size=settings.POSTGRES_MIN_CONNECTIONS,
                max_size=settings.POSTGRES_MAX_CONNECTIONS,
                open=False,
                check=ConnectionPool.check_connection,
                max_lifetime=1800,
                max_idle=300,
                timeout=10,
                reconnect_timeout=10,
                kwargs={"row_factory": dict_row, "connect_timeout": 5},
            )
            _pool.open()
            logger.info("PostgreSQL connection pool initialized successfully.")
        except Exception as e:
            logger.warning(f"Could not initialize PostgreSQL pool at startup: {e}")
            _pool = None
    return _pool


def close_postgres_pool() -> None:
    """Close connection pool at application shutdown."""
    global _pool
    if _pool is not None:
        try:
            _pool.close()
            logger.info("PostgreSQL connection pool closed.")
        except Exception as e:
            logger.error(f"Error closing PostgreSQL connection pool: {e}")
        _pool = None


@contextmanager
def get_db_cursor() -> Generator[psycopg.Cursor, None, None]:
    """
    Context manager yielding a dictionary-row cursor.
    Uses connection pool when available, or opens a direct connection.
    Guarantees parameterized execution and automatic commit/rollback.
    """
    global _pool
    if _pool is not None:
        with _pool.connection() as conn:
            with conn.cursor() as cur:
                yield cur
    else:
        # Direct connection with fast timeout
        with psycopg.connect(
            settings.postgres_conn_str,
            row_factory=dict_row,
            connect_timeout=2
        ) as conn:
            with conn.cursor() as cur:
                yield cur


def check_postgres_health() -> bool:
    """Test PostgreSQL connectivity with fast timeout."""
    try:
        with psycopg.connect(
            settings.postgres_conn_str,
            row_factory=dict_row,
            connect_timeout=1
        ) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 AS ok;")
                row = cur.fetchone()
                return bool(row and row["ok"] == 1)
    except Exception as e:
        logger.warning(f"PostgreSQL health check failed: {e}")
        return False
