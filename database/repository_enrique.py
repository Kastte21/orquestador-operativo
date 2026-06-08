import pandas as pd
from pathlib import Path
from datetime import date, datetime
from typing import Any
from sqlalchemy.sql import text

from .connection import get_db_connection
from config import settings
from utils.logger_setup import get_logger

logger = get_logger("RepositoryEnriquecimiento")

def load_sql_file(filename:str) -> str:
    path = settings.SQL_DIR / "enriq" / filename
    logger.info("-" * 60)
    logger.info(f"Cargando archivo SQL: {filename}")
    if not path.exists():
        logger.error(f"El archivo {filename} no existe en {path.parent}")
        raise FileNotFoundError(f"El archivo {filename} no existe en {path.parent}")
    logger.info(f"Archivo SQL {filename} cargado desde {path.parent}")
    logger.info("=" * 60)
    return path.read_text(encoding="utf-8")

def get_enriq_inicio_mes() -> pd.DataFrame:
    sql = load_sql_file("[GET]_[fuente]_inicio_mes.sql")

    try:
        with get_db_connection("BCP") as conn:
            df = pd.read_sql(text(sql), conn)
        return df
    except Exception as e:
        logger.info(f"[ERROR] Fallo al obtener Clientes: {e}")
        raise

def get_enriq_semanal() -> pd.DataFrame:
    sql = load_sql_file("[GET]_[fuente]_semanal.sql")

    try:
        with get_db_connection("BCP") as conn:
            df = pd.read_sql(text(sql), conn)
        return df
    except Exception as e:
        logger.info(f"[ERROR] Fallo al obtener Clientes: {e}")
        raise