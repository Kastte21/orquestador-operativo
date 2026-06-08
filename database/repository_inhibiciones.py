import pandas as pd
from sqlalchemy import String, text

from .connection import get_db_connection
from utils.logger_setup import get_logger

logger = get_logger("RepositoryInhibiciones")


def update_telefonos_bcp_castigo_estado_reporte(df_telefonos: pd.DataFrame) -> int:
    if df_telefonos.empty:
        logger.warning("DataFrame vacío, no se ejecutará UPDATE")
        return 0

    required = ["telefono", "IDCCLIENTE"]
    faltantes = [c for c in required if c not in df_telefonos.columns]
    if faltantes:
        raise ValueError(f"Faltan columnas requeridas para update_telefonos_bcp_castigo_estado_reporte: {faltantes}")

    df_tmp = df_telefonos[required].copy()

    update_query = """
    UPDATE t
    SET t.estado = 'R'
    FROM Reportes_Excel_Cobranza.dbo.telefonos_bcp_castigo t
    INNER JOIN #tmpTelefonos tmp
        ON t.telefono = tmp.telefono
       AND t.documento = tmp.IDCCLIENTE;
    """

    logger.info(f"telefonos_bcp_castigo UPDATE: filas_entrada={len(df_tmp)}")

    with get_db_connection("REPORTES") as conn:
        with conn.begin():
            df_tmp.to_sql(
                name="#tmpTelefonos",
                con=conn,
                if_exists="replace",
                index=False,
                chunksize=5000,
                dtype={
                    "telefono": String(20),
                    "IDCCLIENTE": String(20),
                },
            )
            res = conn.execute(text(update_query))

    # rowcount en UPDATE con JOIN puede ser -1 dependiendo del driver
    rowcount = int(res.rowcount) if getattr(res, "rowcount", None) is not None else -1
    logger.info(f"UPDATE completado en telefonos_bcp_castigo. rowcount={rowcount}")
    return rowcount
