import pandas as pd
import time
from sqlalchemy import text
from .connection import get_db_connection
from utils.logger_setup import get_logger

logger = get_logger("RepositoryCargaDatos")


def delete_management_virtuales_por_fecha(fecha: str) -> None:
    """Borra registros de management_virtuales para una fecha específica (idempotencia)"""
    if not fecha or not str(fecha).strip():
        raise ValueError("fecha vacía para borrado idempotente")
    
    fecha_str = str(fecha).strip()

    with get_db_connection("REPORTES") as conn:
        conn.execute(text("DELETE FROM Reportes_Excel_Cobranza.dbo.management_virtuales WHERE CAST(Fecha AS DATE) = :fecha"), {"fecha": fecha_str})
        conn.commit()
    
    logger.info(f"Borrado completado para fecha={fecha_str} en management_virtuales")


def delete_dim_gestion_canales_alternos_por_fecha(fecha: str) -> None:
    """Borra registros de dim_gestion_canales_alternos para una fecha específica (idempotencia)"""
    if not fecha or not str(fecha).strip():
        raise ValueError("fecha vacía para borrado idempotente")
    
    fecha_str = str(fecha).strip()
    
    with get_db_connection("REPORTES") as conn:
        conn.execute(text("DELETE FROM Reportes_Excel_Cobranza.dbo.dim_gestion_canales_alternos WHERE CAST(fecha AS DATE) = :fecha"), {"fecha": fecha_str})
        conn.commit()
    
    logger.info(f"Borrado completado para fecha={fecha_str} en dim_gestion_canales_alternos")


def delete_ivr_por_fecha(fecha: str) -> None:
    """Borra registros de ivr para una fecha específica (extrae date de fechahora timestamp)"""
    if not fecha or not str(fecha).strip():
        raise ValueError("fecha vacía para borrado idempotente")
    
    fecha_str = str(fecha).strip()
    
    with get_db_connection("BCP") as conn:
        conn.execute(text("DELETE FROM bcp.dbo.ivr WHERE CAST(fechahora AS DATE) = :fecha"), {"fecha": fecha_str})
        conn.commit()
    
    logger.info(f"Borrado completado para fecha={fecha_str} en ivr")


def delete_tbl_resultado_generador_por_fecha(fecha: str) -> None:
    """Borra registros de TBL_RESULTADO_GENERADOR_2024 para una fecha específica (extrae date de fecha_mudo timestamp)"""
    if not fecha or not str(fecha).strip():
        raise ValueError("fecha vacía para borrado idempotente")
    
    fecha_str = str(fecha).strip()
    
    with get_db_connection("REPORTERIA") as conn:
        conn.execute(text("DELETE FROM Reporteria.dbo.TBL_RESULTADO_GENERADOR_2024 WHERE CAST(fecha_mudo AS DATE) = :fecha"), {"fecha": fecha_str})
        conn.commit()
    
    logger.info(f"Borrado completado para fecha={fecha_str} en TBL_RESULTADO_GENERADOR_2024")


def insert_management_virtuales(df: pd.DataFrame) -> int:
    """Inserta registros en sgbpo.dbo.management_virtuales"""
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada")
        return 0
    
    cols = [
        "IdGestion", "IdCliente", "IdUsuario", "Gestion", "Fecha", "Hora",
        "TipoTel", "CodIndicador", "IdIndicador", "telefono", "documento",
        "cartera", "anexo", "respast"
    ]
    
    faltantes = [c for c in cols if c not in df.columns]
    if faltantes:
        raise ValueError(f"Faltan columnas requeridas para management_virtuales: {faltantes}")

    df_insert = df[cols].copy()

    # Para volúmenes grandes (500k-1M), suele funcionar mejor:
    # - fast_executemany=True (configurado en create_engine)
    # - executemany estándar (sin method="multi")
    # - chunksize alto
    chunksize = 10000
    inicio = time.time()
    total_filas = len(df_insert)
    total_chunks = (total_filas + chunksize - 1) // chunksize
    logger.info(
        f"Insert masivo management_virtuales: filas={total_filas} chunksize={chunksize} chunks={total_chunks}"
    )

    with get_db_connection("REPORTES") as conn:
        with conn.begin():
            df_insert.to_sql(
                name="management_virtuales",
                schema="dbo",
                con=conn,
                if_exists="append",
                index=False,
                chunksize=chunksize,
            )

    duracion = time.time() - inicio
    logger.info(f"Insertadas {len(df_insert)} filas en management_virtuales en {duracion:.2f}s")
    return len(df_insert)


def insert_dim_gestion_canales_alternos(df: pd.DataFrame) -> int:
    """Inserta registros en sgbpo.dbo.dim_gestion_canales_alternos"""
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada")
        return 0
    
    cols = ["base", "idcliente", "telefono", "fecha", "canal", "cartera"]
    
    df_insert = df[cols].copy()
    
    with get_db_connection("REPORTES") as conn:
        df_insert.to_sql(
            name="dim_gestion_canales_alternos",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=1000
        )
    
    logger.info(f"Insertadas {len(df_insert)} filas en dim_gestion_canales_alternos")
    return len(df_insert)


def insert_ivr(df: pd.DataFrame) -> int:
    """Inserta registros en sgbpo.dbo.ivr"""
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada")
        return 0
    
    cols = ["fechahora", "telefono", "resultado"]
    
    df_insert = df[cols].copy()
    
    with get_db_connection("BCP") as conn:
        df_insert.to_sql(
            name="ivr",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=2000
        )
    
    logger.info(f"Insertadas {len(df_insert)} filas en ivr")
    return len(df_insert)


def insert_tbl_resultado_generador(df: pd.DataFrame) -> int:
    """Inserta registros en Reporteria.dbo.TBL_RESULTADO_GENERADOR_2024"""
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada")
        return 0
    
    cols = ["fecha_mudo", "Telefono", "Descripcion"]
    
    faltantes = [c for c in cols if c not in df.columns]
    if faltantes:
        raise ValueError(f"Faltan columnas requeridas para TBL_RESULTADO_GENERADOR_2024: {faltantes}")

    df_insert = df[cols].copy()

    # Normalizar Telefono a numérico (la tabla destino suele tener tipo numérico)
    # - remover caracteres no numéricos
    # - convertir a Int64 (nullable)
    tel_raw = df_insert["Telefono"].astype("string")
    tel_digits = tel_raw.str.replace(r"\D+", "", regex=True)
    df_insert["Telefono"] = pd.to_numeric(tel_digits, errors="coerce").astype("Int64")

    invalidos = int(df_insert["Telefono"].isna().sum())
    if invalidos:
        logger.warning(
            f"TBL_RESULTADO_GENERADOR_2024: se descartarán {invalidos} filas por Telefono inválido/no numérico"
        )
        df_insert = df_insert[df_insert["Telefono"].notna()].copy()

    if df_insert.empty:
        logger.warning("TBL_RESULTADO_GENERADOR_2024: luego de limpiar Telefono no quedan filas para insertar")
        return 0

    chunksize = 10000
    inicio = time.time()
    logger.info(
        f"Insert masivo TBL_RESULTADO_GENERADOR_2024: filas={len(df_insert)} chunksize={chunksize}"
    )

    with get_db_connection("REPORTERIA") as conn:
        with conn.begin():
            df_insert.to_sql(
                name="TBL_RESULTADO_GENERADOR_2024",
                schema="dbo",
                con=conn,
                if_exists="append",
                index=False,
                chunksize=chunksize,
            )

    duracion = time.time() - inicio
    logger.info(
        f"Insertadas {len(df_insert)} filas en Reporteria.dbo.TBL_RESULTADO_GENERADOR_2024 en {duracion:.2f}s"
    )
    return len(df_insert)
