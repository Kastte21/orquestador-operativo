import pandas as pd
from sqlalchemy import text
from .connection import get_db_connection
from utils.logger_setup import get_logger

logger = get_logger("RepositoryCargaCampaniasBCP")

def delete_campanias_por_periodo(periodo: str) -> None:
    if not periodo or not str(periodo).strip():
        raise ValueError("periodo vacío para borrado idempotente")

    periodo_str = str(periodo).strip()

    with get_db_connection("BCP") as conn:
        conn.execute(
            text("DELETE FROM bcp.dbo.campania WHERE PERIODO = :periodo"),
            {"periodo": periodo_str},
        )
        conn.commit()
    
    logger.info(f"Borrado completado para periodo={periodo_str} en campania")

def delete_campanias_especial_por_periodo(periodo: str) -> None:
    if not periodo or not str(periodo).strip():
        raise ValueError("periodo vacío para borrado idempotente")

    periodo_str = str(periodo).strip()

    with get_db_connection("BCP") as conn:
        conn.execute(
            text("DELETE FROM bcp.dbo.campania_actualizada WHERE PERIODO = :periodo"),
            {"periodo": periodo_str},
        )
        conn.commit()
    
    logger.info(f"Borrado completado para periodo={periodo_str} en campanias_actualizada")


def insert_campanias(df: pd.DataFrame, chunksize: int = 1000) -> int:
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada en campania")
        return 0

    chunksize = int(chunksize) if chunksize and int(chunksize) > 0 else 500

    with get_db_connection("BCP") as conn:
        df.to_sql(
            name="campania",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=chunksize,
        )

    logger.info(f"Insertadas {len(df)} filas en bcp.dbo.campania")
    return len(df)


def insert_campanias_especial(df: pd.DataFrame, chunksize: int = 1000) -> int:
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada en campania_actualizada")
        return 0

    chunksize = int(chunksize) if chunksize and int(chunksize) > 0 else 500

    with get_db_connection("BCP") as conn:
        df.to_sql(
            name="campania_actualizada",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=chunksize,
        )

    logger.info(f"Insertadas {len(df)} filas en bcp.dbo.campania_actualizada")
    return len(df)
