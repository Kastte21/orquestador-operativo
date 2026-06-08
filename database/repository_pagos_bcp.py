import pandas as pd
from sqlalchemy import text

from .connection import get_db_connection
from utils.logger_setup import get_logger
from config import settings

logger = get_logger("RepositoryPagosBCP")

def load_sql_file(filename: str) -> str:
    path = settings.SQL_DIR / "pagos_banco" / filename
    logger.info("-" * 60)
    logger.info(f"Cargando archivo SQL: {filename}")
    if not path.exists():
        logger.error(f"El archivo {filename} no existe en {path.parent}")
        raise FileNotFoundError(f"El archivo {filename} no existe en {path.parent}")
    logger.info(f"Archivo SQL {filename} cargado desde {path.parent}")
    logger.info("=" * 60)
    return path.read_text(encoding="utf-8")


def delete_pagos_bcp_por_codmes(codmes: str) -> None:
    if not codmes or not str(codmes).strip():
        raise ValueError("codmes vacío para borrado idempotente")

    codmes_str = str(codmes).strip()

    # Borrar de tabla pago_bcp en base BCP
    with get_db_connection("BCP") as conn:
        conn.execute(text("DELETE FROM bcp.dbo.pago_bcp WHERE codmes = :codmes"), {"codmes": codmes_str})
        conn.commit()
    
    # Borrar de tabla PAGOS_ESTUDIO_MARTINEZ en base REPORTERIA
    with get_db_connection("REPORTERIA") as conn:
        conn.execute(text("DELETE FROM Reporteria.dbo.PAGOS_ESTUDIO_MARTINEZ WHERE COD_MES = :codmes"), {"codmes": codmes_str})
        conn.commit()

    logger.info(f"Borrado completado para codmes={codmes_str} en pago_bcp (BCP) y PAGOS_ESTUDIO_MARTINEZ (REPORTERIA)")


def insert_pago_bcp(df: pd.DataFrame, chunksize: int = 1000) -> int:
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada en pago_bcp")
        return 0

    chunksize = int(chunksize) if chunksize and int(chunksize) > 0 else 500

    #with get_db_connection("SGBPO") as conn:
    with get_db_connection("BCP") as conn:
        df.to_sql(
            name="pago_bcp",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=chunksize,
        )

    logger.info(f"Insertadas {len(df)} filas en bcp.dbo.pago_bcp")
    return len(df)


def insert_pagos_estudio_martinez(df: pd.DataFrame, chunksize: int = 1000) -> int:
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada en PAGOS_ESTUDIO_MARTINEZ")
        return 0

    chunksize = int(chunksize) if chunksize and int(chunksize) > 0 else 500

    #with get_db_connection("SGBPO") as conn:
    with get_db_connection("REPORTERIA") as conn:
        df.to_sql(
            name="PAGOS_ESTUDIO_MARTINEZ",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=chunksize,
        )

    logger.info(f"Insertadas {len(df)} filas en Reporteria.dbo.PAGOS_ESTUDIO_MARTINEZ")
    return len(df)


def get_pago_bcp(codmes:str) -> pd.DataFrame:
    sql = load_sql_file("[UPDATE-GET]_[pagos_banco]_actualizar_pagos_banco.sql")
    try:
        codmes_str = str(codmes).strip()
        select_stmt = sql.strip()

        with get_db_connection("SGBPO") as conn:
            exec_stmt = "EXEC sgbpo.dbo.sp_Actualizar_pagos_banco_reporte;"
            logger.info(
                "Ejecutando actualización previa de pagos banco: "
                f"codmes={codmes_str} sql={exec_stmt}"
            )
            result = conn.exec_driver_sql(exec_stmt)
            result.close()
            conn.commit()

            select_rendered = select_stmt.replace(":codmes", codmes_str)
            logger.info(
                "Leyendo pagos banco después de la actualización: "
                f"codmes={codmes_str}"
            )
            df = pd.read_sql(text(select_rendered), conn)
            conn.commit()

            logger.info(
                "Actualización de pagos banco completada: "
                f"codmes={codmes_str} filas={len(df)} columnas={len(df.columns)}"
            )
        return df
    except Exception as e:
        logger.error(f"Fallo al obtener pagos banco: {e}")
        raise
