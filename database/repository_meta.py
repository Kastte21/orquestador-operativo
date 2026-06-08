import pandas as pd
from sqlalchemy import text

from .connection import get_db_connection
from utils.logger_setup import get_logger

logger = get_logger("RepositoryMetaBCP")


def delete_metas_timing_por_periodo(periodo: str) -> None:
    if not periodo or not str(periodo).strip():
        raise ValueError("periodo vacio para borrado idempotente")

    periodo_str = str(periodo).strip()

    with get_db_connection("SGBPO") as conn:
        conn.execute(
            text("DELETE FROM sgbpo.dbo.meta_avance_IO WHERE periodo = :periodo"),
            {"periodo": periodo_str},
        )
        conn.commit()

    logger.info(f"Borrado completado para periodo={periodo_str} en meta_avance_IO (BCP)")


def insert_metas_timing(df: pd.DataFrame, chunksize: int = 1000) -> int:
    if df.empty:
        logger.warning("DataFrame vacio, no se insertara nada en meta_avance_IO")
        return 0

    chunksize = int(chunksize) if chunksize and int(chunksize) > 0 else 500

    with get_db_connection("SGBPO") as conn:
        df.to_sql(
            name="meta_avance_IO",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=chunksize,
        )

    logger.info(f"Insertadas {len(df)} filas en sgbpo.dbo.meta_avance_IO")
    return len(df)
