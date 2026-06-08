import pandas as pd
from sqlalchemy import text

from config import settings
from .connection import get_db_connection, get_pg_connection
from utils.logger_setup import get_logger

logger = get_logger("RepositoryMigrarPsqlMssql")


def load_sql_file(filename: str) -> str:
    path = settings.SQL_DIR / "migrar" / filename
    logger.info("-" * 60)
    logger.info(f"Cargando archivo SQL: {filename}")
    if not path.exists():
        logger.error(f"El archivo {filename} no existe en {path.parent}")
        raise FileNotFoundError(f"El archivo {filename} no existe en {path.parent}")
    logger.info(f"Archivo SQL {filename} cargado desde {path.parent}")
    logger.info("=" * 60)
    return path.read_text(encoding="utf-8")


def get_resultados_listas_del_mes_pg() -> pd.DataFrame:
    sql = load_sql_file("[GET]_[resultados_listas]_resultados_listas_del_mes.sql")

    try:
        with get_pg_connection() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
        return pd.DataFrame(rows, columns=columns)
    except Exception as e:
        logger.error(f"[ERROR] Fallo al obtener resultados_listas desde Postgres: {e}")
        raise


def migrar_resultados_listas_del_mes() -> int:
    cols = [
        "anexo",
        "campana",
        "canal",
        "cartera",
        "causa",
        "corta",
        "dia",
        "disposition",
        "documento",
        "duration",
        "estado",
        "gestion",
        "idcliente",
        "mes",
        "obs",
        "start",
        "subcartera",
        "supervisor",
        "telefono",
    ]

    df = get_resultados_listas_del_mes_pg()
    if df.empty:
        logger.warning("No hay datos de resultados_listas para el mes actual en Postgres")
        with get_db_connection("SGBPO") as conn:
            conn.execute(text("TRUNCATE TABLE sgbpo.dbo.resultados_listas"))
            conn.commit()
        logger.info("Se truncó sgbpo.dbo.resultados_listas y no se insertaron filas (origen vacío)")
        return 0

    faltantes = [c for c in cols if c not in df.columns]
    if faltantes:
        raise ValueError(f"Faltan columnas requeridas en origen Postgres: {faltantes}")

    df_insert = df[cols].copy()
    df_insert = df_insert.where(pd.notna(df_insert), None)

    with get_db_connection("SGBPO") as conn:
        conn.execute(text("TRUNCATE TABLE sgbpo.dbo.resultados_listas"))
        conn.commit()

        df_insert.to_sql(
            name="resultados_listas",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=5000,
        )
        conn.commit()

    logger.info(f"Migración completada: {len(df_insert)} filas insertadas en sgbpo.dbo.resultados_listas")
    return len(df_insert)
