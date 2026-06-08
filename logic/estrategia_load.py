from __future__ import annotations

import re
from datetime import datetime

import polars as pl
from sqlalchemy.sql import text

from database.connection import get_db_connection
from database.repository_estrategia import bulk_upsert_clientes, get_clientes_by_dni_polars, compare_dataframes_polars
from config import settings
from utils.logger_setup import get_logger

logger = get_logger("EstrategiaLoad")


def _normalize_estrategia_tsql(sql_text: str) -> str:
    sql = str(sql_text)

    sql = re.sub(
        r"^\s*DECLARE\s+@codmes\s+varchar\(6\)\s*;?\s*\n?",
        "",
        sql,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    sql = re.sub(
        r"^\s*SELECT\s+@codmes\s*=\s*MAX\(MES_ASIGNACION\)\s+FROM\s+bcp\.dbo\.asignacion\s+WITH\s*\(NOLOCK\)\s*;*\s*\n?",
        "",
        sql,
        flags=re.IGNORECASE | re.MULTILINE,
    )

    max_codmes_expr = "(SELECT MAX(MES_ASIGNACION) FROM bcp.dbo.asignacion WITH(NOLOCK))"
    sql = sql.replace("@codmes", max_codmes_expr)

    sql = sql.replace("AS campaña", "AS campania")
    sql = sql.replace("AS rango_añocastigo", "AS rango_aniocastigo")
    sql = sql.replace("AS añocastigo", "AS aniocastigo")

    sql = sql.replace("AS SEGMENTACION", "AS segmentacion")
    sql = sql.replace("AS COBERTURADOHUMANO", "AS coberturadohumano")
    sql = sql.replace("AS CAJAS_MEDICION", "AS cajas_medicion")

    return sql.strip()


def extract_clientes_estrategia_from_sqlserver(
    sql_filename: str = "[GET]_[asignacion_gestion_resultado]_estrategia_psql.sql",
) -> pl.DataFrame:
    # Construir la ruta completa al archivo SQL en el subdirectorio update
    sql_path = settings.SQL_DIR / "update" / sql_filename
    
    with open(sql_path, 'r', encoding='utf-8') as f:
        sql_raw = f.read()
    
    sql = _normalize_estrategia_tsql(sql_raw)

    with get_db_connection("BCP") as conn:
        df = pl.read_database(sql, conn)

    return df


def load_clientes_pg_from_sqlserver_estrategia() -> dict:
    """
    Carga estrategia desde SQL Server a PostgreSQL usando UPSERT.
    Usa Polars para mayor eficiencia y la misma lógica que Carga_CANALES_ALTERNOS.
    """
    inicio = datetime.now()
    
    logger.info("=" * 60)
    logger.info("CARGA DE ESTRATEGIA - INICIO (POLARS)")
    logger.info("=" * 60)
    
    # Extraer datos de SQL Server (deudacampania viene con decimal(18,2) del SQL)
    df_sqlserver = extract_clientes_estrategia_from_sqlserver()
    logger.info(f"Estrategia extraída desde SQL Server. filas={len(df_sqlserver)}")
    logger.info("Usando deudacampania directamente desde SQL con formato decimal(18,2)")
    
    # Obtener DNIs de SQL Server
    dnis_sqlserver = df_sqlserver.get_column('dni').to_list()
    
    # Obtener datos actuales de PostgreSQL
    logger.info(f"Obteniendo {len(dnis_sqlserver)} clientes de PostgreSQL para comparación...")
    df_postgres = get_clientes_by_dni_polars(dnis_sqlserver)
    
    # Comparar datos usando la lógica de Carga_CANALES_ALTERNOS
    logger.info("Comparando datos para detectar cambios...")
    df_nuevos, df_actualizados, df_sin_cambios = compare_dataframes_polars(df_sqlserver, df_postgres)
    
    # Calcular sin cambios como la diferencia para que los numeros sumen
    total_procesado = len(df_sqlserver)
    cambios_reales = len(df_nuevos) + len(df_actualizados)
    df_sin_cambios_ajustado = df_sqlserver.filter(~pl.col('dni').is_in(
        pl.concat([df_nuevos, df_actualizados]).get_column('dni').to_list()
    )) if cambios_reales > 0 else df_sqlserver
    
    logger.info(f"→ Detectados: {len(df_nuevos)} nuevos, {len(df_actualizados)} actualizados, {len(df_sin_cambios_ajustado)} sin cambios.")
    
    # Aplicar cambios (solo nuevos y actualizados)
    if not df_nuevos.is_empty() or not df_actualizados.is_empty():
        logger.info("Aplicando cambios en la base de datos...")
        df_upsert = pl.concat([df_nuevos, df_actualizados])
        
        # Convertir a Pandas para bulk_upsert_clientes (que usa psycopg2)
        df_upsert_pandas = df_upsert.to_pandas()
        upserted = bulk_upsert_clientes(df_upsert_pandas)
        logger.info(f"→ {upserted} clientes insertados/actualizados.")
    else:
        logger.info("✓ No se detectaron cambios. La base de datos ya está actualizada.")
        upserted = 0
    
    # Resumen final
    fin = datetime.now()
    duracion = fin - inicio
    
    logger.info("=" * 60)
    logger.info("RESUMEN DE CARGA DE ESTRATEGIA")
    logger.info("=" * 60)
    logger.info(f"→ Nuevos clientes detectados:     {len(df_nuevos)}")
    logger.info(f"→ Clientes actualizados:          {len(df_actualizados)}")
    logger.info(f"→ Clientes sin cambios:           {len(df_sin_cambios_ajustado)}")
    logger.info(f"→ Total procesado:                {len(df_sqlserver)}")
    logger.info(f"→ Duración total:                 {str(duracion)}")
    logger.info(f"→ Finalización:                   {fin.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)
    
    return {
        "nuevos": len(df_nuevos),
        "actualizados": len(df_actualizados),
        "sin_cambios": len(df_sin_cambios_ajustado),
        "total": len(df_sqlserver),
        "upserted": upserted,
        "duracion": str(duracion),
        "fin": fin.strftime('%Y-%m-%d %H:%M:%S'),
    }
