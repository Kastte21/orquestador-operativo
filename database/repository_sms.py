import pandas as pd
from sqlalchemy import text
from sqlalchemy.types import DateTime, String

from .connection import get_db_connection
from utils.logger_setup import get_logger

logger = get_logger("RepositorySMS")


def truncate_sms() -> None:
    with get_db_connection("SGBPO") as conn:
        conn.execute(text("TRUNCATE TABLE sgbpo.dbo.sms"))
        conn.commit()

    logger.info("Truncate completado para sgbpo.dbo.sms")


def insert_sms(df: pd.DataFrame) -> int:
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada en sms")
        return 0

    cols = ["telefono", "fecha_envio", "estado", "operador"]
    faltantes = [c for c in cols if c not in df.columns]
    if faltantes:
        raise ValueError(f"Faltan columnas requeridas para sms: {faltantes}")

    df_insert = df[cols].copy()

    with get_db_connection("SGBPO") as conn:
        df_insert.to_sql(
            name="sms",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=5000,
            dtype={
                "telefono": String(length=10),
                "fecha_envio": DateTime(),
                "estado": String(length=50),
                "operador": String(length=50),
            },
        )

    logger.info(f"Insertadas {len(df_insert)} filas en sgbpo.dbo.sms")
    return len(df_insert)
