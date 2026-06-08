# database/repository_reports_BI.py
import pandas as pd
from pathlib import Path
from datetime import date, datetime
from typing import Any
from sqlalchemy.sql import text

from .connection import get_db_connection
from config import settings
from utils.logger_setup import get_logger

logger = get_logger("RepositorySQL")

def load_sql_file(filename: str) -> str:
    path = settings.SQL_DIR / "reports_bi" / filename
    logger.info("-" * 60)
    logger.info(f"Cargando archivo SQL: {filename}")
    if not path.exists():
        logger.error(f"El archivo {filename} no existe en {path.parent}")
        raise FileNotFoundError(f"El archivo {filename} no existe en {path.parent}")
    logger.info(f"Archivo SQL {filename} cargado desde {path.parent}")
    logger.info("=" * 60)
    return path.read_text(encoding="utf-8")

# =====================================================
# REPORTES DE INICIO DEL DIA 
# =====================================================
# ---- PROCEDIMINETOS INICIO DIA ----
def run_sp_inicio(codmes: str) -> int:
    try:
        codmes_str = str(codmes).strip()
        statements = [
            "EXEC sgbpo.dbo.sp_Procesar_Reporte_Gestiones_Generales;",
            "EXEC sgbpo.dbo.sp_Procesar_Productividad;",
            "EXEC bcp.dbo.avance_Timing_IO;",
            "EXEC sgbpo.dbo.avance_Timing_IO_banco;",
        ]

        with get_db_connection("SGBPO") as conn:
            logger.info(
                "Ejecutando SP de inicio del día por lotes: "
                f"codmes={codmes_str} sentencias={len(statements)}"
            )

            for idx, stmt in enumerate(statements, start=1):
                stmt_rendered = stmt.replace(":codmes", codmes_str)
                preview = " ".join(stmt_rendered.split())
                logger.info(
                    "Ejecutando sentencia de inicio del día: "
                    f"{idx}/{len(statements)} sql={preview[:160]}"
                )
                result = conn.exec_driver_sql(stmt_rendered)
                result.close()

            conn.commit()
            logger.info(
                "SP de inicio del día confirmado en BD: "
                f"codmes={codmes_str} sentencias_ejecutadas={len(statements)}"
            )
            return len(statements)
    except Exception as e:
        logger.error(f"Fallo al ejecutar los procedimientos almacenados: {e}")
        raise


# ---- GESTIONES DIARIAS ----
def get_gest_diarias(fecha:str) -> pd.DataFrame:
    sql = load_sql_file("gestiones.sql")
    try:
        with get_db_connection("REPORTES") as conn:
            df = pd.read_sql(text(sql), conn, params={"fecha": fecha})
        return df
    except Exception as e:
        logger.error(f"Fallo al obtener gestiones diarias: {e}")
        raise

# ---- GESTIONES GENERALES ----
def get_gest(codmes:str) -> pd.DataFrame:
    sql = load_sql_file("gestiones_generales_castigo.sql")
    try:
        with get_db_connection("SGBPO") as conn:
            df = pd.read_sql(text(sql), conn, params={"codmes": codmes})
        return df
    except Exception as e:
        logger.error(f"Fallo al obtener gestiones generales: {e}")
        raise

# ---- IO ---- SI TIENE VARIOS SELECT EN EL SQL
def get_ios(codmes: str, dia: int) -> pd.DataFrame:
    sql = load_sql_file("query_ios.sql")
    try:
        codmes_int = int(codmes)
        dia_int = int(dia)

        sql_rendered = (
            sql.replace(":codmes", str(codmes_int))
               .replace(":dia", str(dia_int))
        )

        with get_db_connection("REPORTERIA") as conn:
            raw_conn = conn.connection
            cursor = raw_conn.cursor()

            cursor.execute(sql_rendered)

            while True:
                if cursor.description is not None:
                    columns = [col[0] for col in cursor.description]
                    rows = cursor.fetchall()
                    df = pd.DataFrame.from_records(rows, columns=columns)
                    return df

                has_next = cursor.nextset()
                if not has_next:
                    break

            raise RuntimeError("El script de IO se ejecutó pero no devolvió un resultset final.")
    except Exception as e:
        logger.error(f"Fallo al obtener reporte IO: {e}")
        raise

# =====================================================
# REPORTES DE FIN DEL DIA 
# =====================================================

# ---- GESTIONES HOY ----
def get_gest_today(fecha:str) -> pd.DataFrame:
    sql = (settings.SQL_DIR / "gest_noc" / "[GET]_[gestion]_gestiones_hoy.sql").read_text(encoding="utf-8")
    try:
        with get_db_connection("REPORTES") as conn:
            df = pd.read_sql(text(sql), conn, params={"fecha": fecha})
        return df
    except Exception as e:
        logger.error(f"Fallo al obtener gestiones de hoy: {e}")
        raise
