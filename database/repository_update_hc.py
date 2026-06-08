# database/repository_update_hc.py
import pandas as pd
from pathlib import Path
from datetime import date, datetime
from typing import Any
from sqlalchemy.sql import text

from .connection import get_db_connection
from config import settings
from utils.logger_setup import get_logger

logger = get_logger("RepositoryHC")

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

def get_users_ucm() -> pd.DataFrame:
    sql = load_sql_file("[INSERT]_[HC_hist]_asesores_hc.sql")
    try:
        with get_db_connection("REPORTES") as conn:
            df = pd.read_sql(text(sql), conn)
        return df
    except Exception as e:
        logger.info(f"[ERROR] Fallo al obtener users: {e}")
        raise


def _prepare_hc_hist_rows(input_df: pd.DataFrame):
    cols = [
        "nombre_archivo",
        "fecha_hc",
        "fecha_ingreso",
        "estado_asesor",
        "gestion",
        "jefatura",
        "supervisor",
        "tipo_gestor",
        "dni",
        "nombre",
        "nombre_ant",
        "usuario_ucm",
    ]

    def _to_py(value: Any, force_str: bool) -> Any:
        if value is None:
            return None

        if pd.isna(value):
            return None

        if isinstance(value, pd.Timestamp):
            if pd.isna(value):
                return None
            value = value.to_pydatetime()

        if isinstance(value, datetime):
            return value.date()

        if isinstance(value, date):
            return value

        if force_str:
            s = str(value).strip()
            return None if s == "" else s

        if isinstance(value, (int, float)):
            try:
                if 1 <= float(value) <= 60000:
                    ts = pd.to_datetime(float(value), unit="D", origin="1899-12-30", errors="coerce")
                    if pd.isna(ts):
                        return None
                    return ts.date()
            except Exception:
                return None

        try:
            ts = pd.to_datetime(value, errors="coerce")
            if pd.isna(ts):
                return None
            if isinstance(ts, pd.Timestamp):
                return ts.date()
        except Exception:
            return None

        return None

    missing = [c for c in cols if c not in input_df.columns]
    if missing:
        raise ValueError(f"DataFrame no contiene columnas requeridas para HC_hist: {missing}")

    df2 = input_df[cols].copy().astype(object)
    df2 = df2.where(pd.notna(df2), None)

    for c in ["fecha_hc", "fecha_ingreso"]:
        df2[c] = df2[c].apply(lambda v: _to_py(v, force_str=False))

    for c in [
        "nombre_archivo",
        "estado_asesor",
        "gestion",
        "jefatura",
        "supervisor",
        "tipo_gestor",
        "dni",
        "nombre",
        "nombre_ant",
        "usuario_ucm",
    ]:
        df2[c] = df2[c].apply(lambda v: _to_py(v, force_str=True))

    df2 = df2.astype(object).where(pd.notna(df2), None)

    raw_rows = df2.values.tolist()
    
    rows = []
    for r in raw_rows:
        clean_row = tuple(None if pd.isna(v) or str(v).lower() == 'nan' else v for v in r)
        rows.append(clean_row)

    return cols, df2, rows


def insert_hc_hist(df: pd.DataFrame) -> int:
    cols, df_sanitized, rows = _prepare_hc_hist_rows(df)

    insert_sql = """
    INSERT INTO sgbpo.dbo.HC_hist (
        nombre_archivo, fecha_hc, fecha_ingreso, estado_asesor, gestion, jefatura,
        supervisor, tipo_gestor, dni, nombre, nombre_ant, usuario_ucm
    )
    VALUES (
        CAST(? AS varchar(50)),
        CAST(? AS date),
        CAST(? AS date),
        CAST(? AS varchar(10)),
        CAST(? AS varchar(20)),
        CAST(? AS varchar(50)),
        CAST(? AS varchar(50)),
        CAST(? AS varchar(20)),
        CAST(? AS varchar(20)),
        CAST(? AS varchar(150)),
        CAST(? AS varchar(150)),
        CAST(? AS varchar(50))
    )
    """

    with get_db_connection("SGBPO") as conn:
        raw_conn = conn.connection.connection
        cursor = raw_conn.cursor()
        total_inserted = 0
        total_omitidas = 0

        def _exec_many(batch_rows, use_fast: bool) -> int:
            cursor.fast_executemany = bool(use_fast)
            cursor.executemany(insert_sql, batch_rows)
            raw_conn.commit()
            batch_rowcount = int(cursor.rowcount)
            # Si rowcount es -1, asumimos que todas las filas del batch fueron omitidas por duplicados
            if batch_rowcount == -1:
                batch_omitidas = len(batch_rows)
                batch_insertadas = 0
            else:
                batch_insertadas = batch_rowcount
                batch_omitidas = len(batch_rows) - batch_rowcount
            return batch_insertadas, batch_omitidas

        batch_size = 2000
        for i in range(0, len(rows), batch_size):
            batch = rows[i : i + batch_size]
            try:
                ins, om = _exec_many(batch, use_fast=True)
                total_inserted += ins
                total_omitidas += om
            except Exception:
                ins, om = _exec_many(batch, use_fast=False)
                total_inserted += ins
                total_omitidas += om

        if total_omitidas > 0:
            logger.info(f"[INFO] Insert HC: insertadas={total_inserted}, omitidas por duplicado={total_omitidas}")
        else:
            logger.info(f"[INFO] Insert HC: insertadas={total_inserted}, omitidas=0")

        return total_inserted


def debug_insert_hc_hist(df: pd.DataFrame) -> None:
    """Inserta fila por fila para ubicar exactamente qué fila/valor genera error de pyodbc."""
    try:
        insert_hc_hist(df)
        logger.info("[OK] Insert exitoso (sin necesidad de debug)")
        return
    except Exception as e:
        logger.info(f"[WARNING] Insert masivo falló, iniciando diagnóstico fila por fila: {e}")

    cols, df_sanitized, rows = _prepare_hc_hist_rows(df)

    with get_db_connection("SGBPO") as conn:
        raw_conn = conn.connection.connection
        cursor = raw_conn.cursor()

        insert_sql = """
        INSERT INTO sgbpo.dbo.HC_hist (
            nombre_archivo, fecha_hc, fecha_ingreso, estado_asesor, gestion, jefatura,
            supervisor, tipo_gestor, dni, nombre, nombre_ant, usuario_ucm
        )
        VALUES (
            CAST(? AS varchar(50)),
            CAST(? AS date),
            CAST(? AS date),
            CAST(? AS varchar(10)),
            CAST(? AS varchar(20)),
            CAST(? AS varchar(50)),
            CAST(? AS varchar(50)),
            CAST(? AS varchar(20)),
            CAST(? AS varchar(20)),
            CAST(? AS varchar(150)),
            CAST(? AS varchar(150)),
            CAST(? AS varchar(50))
        )
        """

        for idx, row in enumerate(rows):
            try:
                cursor.execute(insert_sql, row)
                raw_conn.commit()
            except Exception as e:
                logger.info(f"[ERROR] Falla en fila idx={idx} (0-based): {e}")
                logger.info("[ERROR] Valores:")
                for c, v in zip(cols, row):
                    v_repr = repr(v)
                    v_type = type(v)
                    v_len = len(v) if isinstance(v, str) else None
                    logger.info(f"- {c}: type={v_type} len={v_len} value={v_repr}")
                raise