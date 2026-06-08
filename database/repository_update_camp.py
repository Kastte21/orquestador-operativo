# database/repository_update_camp.py
import pandas as pd
from pathlib import Path
from datetime import date, datetime
from typing import Any
from sqlalchemy.sql import text

from .connection import get_db_connection
from config import settings
from utils.logger_setup import get_logger

logger = get_logger("RepositoryCampañas")

def load_sql_file(filename:str) -> str:
    path = settings.SQL_DIR / "update" / filename
    logger.info("-" * 60)
    logger.info(f"Cargando archivo SQL: {filename}")
    if not path.exists():
        logger.error(f"El archivo {filename} no existe en {path.parent}")
        raise FileNotFoundError(f"El archivo {filename} no existe en {path.parent}")
    logger.info(f"Archivo SQL {filename} cargado desde {path.parent}")
    logger.info("=" * 60)
    return path.read_text(encoding="utf-8")


# =====================================================
# ACTUALIZACIONES 1 VEZ AL MES
# =====================================================

# ---- ACTUALIZAR TABLA CAMPAÑAS ----

def get_campanias(codmes: str, codmes_ant: str) -> pd.DataFrame:
    sql = load_sql_file("[INSERT]_[Campanias]_campanias_ca.sql")

    codmes_str = str(codmes).strip()
    codmes_ant_str = str(codmes_ant).strip()

    codmes_sql = "NULL" if codmes_str == "" else f"'{codmes_str}'"
    codmes_ant_sql = "NULL" if codmes_ant_str == "" else f"'{codmes_ant_str}'"

    sql_rendered = (
        sql.replace(":codmes_ant", codmes_ant_sql)
           .replace(":codmes", codmes_sql)
    )
    with get_db_connection("BCP") as conn:
        raw_conn = conn.connection.connection
        cursor = raw_conn.cursor()

        cursor.execute(sql_rendered)
        raw_conn.commit()

        cursor.execute("SELECT * FROM sgbpo.dbo.Campanias")
        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchall()
        df = pd.DataFrame.from_records(rows, columns=columns)
        return df


def get_max_mes_asignacion() -> str:
    with get_db_connection("BCP") as conn:
        raw_conn = conn.connection.connection
        cursor = raw_conn.cursor()
        cursor.execute(
            "SELECT CONVERT(varchar(6), MAX(MES_ASIGNACION)) FROM bcp.dbo.asignacion WITH (NOLOCK)"
        )
        row = cursor.fetchone()
        if not row or row[0] is None:
            raise RuntimeError("No se pudo obtener MAX(MES_ASIGNACION) desde bcp.dbo.asignacion")
        return str(row[0]).strip()