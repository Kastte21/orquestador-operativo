# database/connection.py
import psycopg2
from sqlalchemy import create_engine
from urllib.parse import quote_plus
from contextlib import contextmanager

from config import settings
from utils.logger_setup import get_logger

logger = get_logger("DB_Connection")

@contextmanager
def get_db_connection(database_name: str = "master"):
    engine = None
    connection = None
    try:
        driver = settings.DB_CONFIG_SQLSERVER["DRIVER"]
        server = settings.DB_CONFIG_SQLSERVER["SERVER"]
        uid = settings.DB_CONFIG_SQLSERVER["UID"]
        pwd = settings.DB_CONFIG_SQLSERVER["PWD"]
        
        db_real = settings.SQLSERVER_DATABASES.get(database_name, database_name)

        if not all([driver, server, uid, pwd]):
            raise ValueError(f"Credenciales incompletas: driver={driver}, server={server}, uid={uid}, pwd={'***' if pwd else None}")
        conn_str = (
            f"mssql+pyodbc://{uid}:{quote_plus(pwd)}@"
            f"{server}/{db_real}?driver={quote_plus(driver)}&TrustServerCertificate=yes&timeout=60"
        )

        engine = create_engine(conn_str, pool_pre_ping=True, fast_executemany=True)
        connection = engine.connect()
        logger.info(f"Conectado exitosamente a {db_real}")
        yield connection
    except Exception as e:
        logger.error(f"Error conectando a {database_name}: {e}")
        raise
    finally:
        if connection: connection.close()
        if engine: engine.dispose()

@contextmanager
def get_pg_connection(commit: bool = False):
    conn = None
    try:
        cfg = settings.DB_CONFIG_PG
        if not all([cfg.get("host"), cfg.get("port"), cfg.get("dbname"), cfg.get("user"), cfg.get("password")]):
            raise ValueError(
                "Credenciales Postgres incompletas: "
                f"host={cfg.get('host')}, port={cfg.get('port')}, dbname={cfg.get('dbname')}, user={cfg.get('user')}, password={'***' if cfg.get('password') else None}"
            )

        conn = psycopg2.connect(**cfg)
        cur = conn.cursor()
        logger.info(f"Conectado a Postgres {cfg.get('dbname')}")
        yield cur
        if commit:
            conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        logger.error(f"Error conectando a Postgres: {e}")
        raise
    finally:
        if conn:
            conn.close()