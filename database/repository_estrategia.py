from io import StringIO

import pandas as pd
import polars as pl
from psycopg2.extras import execute_values

from .connection import get_pg_connection


def bulk_upsert_clientes(df: pd.DataFrame) -> int:
    """
    Inserta o actualiza clientes en PostgreSQL usando UPSERT (ON CONFLICT DO UPDATE).
    Más eficiente y seguro que TRUNCATE + INSERT.
    """
    if df is None or df.empty:
        return 0

    cols = [
        "dni",
        "cliente",
        "moneda",
        "deudatotal",
        "deudatotalsoles",
        "deudatotalacumulado",
        "campania",
        "estado",
        "subcartera",
        "tipo_contacto",
        "contacto_dinamico",
        "rango_antiguedad",
        "segmentacion",
        "deudacampania",
        "clientesnuevos",
        "coberturadohumano",
        "cajas_medicion",
        "estado_cliente",
        "situacion_laboral",
        "rango_deuda_cliente",
        "rango_aniocastigo",
        "aniocastigo",
    ]

    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"Faltan columnas para cargar a Postgres.clientes: {missing}. Columnas recibidas: {list(df.columns)}")

    df2 = df[cols].copy()
    
    # Crear la cláusula UPDATE para ON CONFLICT
    update_cols_sql = ", ".join([f"{col} = EXCLUDED.{col}" for col in cols if col != 'dni'])
    
    query = f"""
        INSERT INTO clientes ({', '.join(cols)})
        VALUES %s
        ON CONFLICT (dni) DO UPDATE SET {update_cols_sql};
    """
    
    data_tuples = [tuple(row) for row in df2.values]
    
    with get_pg_connection(commit=True) as cur:
        execute_values(cur, query, data_tuples, page_size=2000)
        return len(data_tuples)


def get_clientes_by_dni_polars(dnis: list) -> pl.DataFrame:
    """
    Obtiene clientes de PostgreSQL por lista de DNIs usando Polars.
    """
    if not dnis:
        return pl.DataFrame()
    
    with get_pg_connection() as cur:
        query = "SELECT * FROM clientes WHERE dni = ANY(%s)"
        cur.execute(query, (dnis,))
        
        if cur.rowcount == 0:
            return pl.DataFrame()
        
        column_names = [desc[0] for desc in cur.description]
        return pl.DataFrame(cur.fetchall(), schema=column_names, orient="row")


def compare_dataframes_polars(df_new: pl.DataFrame, df_db: pl.DataFrame) -> tuple:
    """
    Compara dos DataFrames de Polars usando la misma lógica que Carga_CANALES_ALTERNOS.
    Retorna (df_nuevos, df_actualizados, df_sin_cambios).
    """
    empty_new_schema = df_new.head(0)

    if df_db.is_empty():
        return df_new, empty_new_schema, empty_new_schema
    
    # Obtener DNIs de ambas bases
    dnis_new = set(df_new['dni'].to_list())
    dnis_db = set(df_db['dni'].to_list())
    
    # Identificar nuevos clientes
    dnis_nuevos = dnis_new - dnis_db
    dnis_existentes = dnis_new & dnis_db
    
    # Crear DataFrames resultantes
    df_nuevos = df_new.filter(pl.col('dni').is_in(list(dnis_nuevos))) if dnis_nuevos else empty_new_schema
    
    if not dnis_existentes:
        return df_nuevos, empty_new_schema, empty_new_schema
    
    # Para clientes existentes, comparar cambios
    df_new_existentes = df_new.filter(pl.col('dni').is_in(list(dnis_existentes)))
    df_db_existentes = df_db.filter(pl.col('dni').is_in(list(dnis_existentes)))
    
    # Renombrar columnas de la BD para comparación
    df_db_renamed = df_db_existentes.rename({col: f"{col}_db" for col in df_db_existentes.columns if col != 'dni'})
    
    # Unir por DNI
    df_merged = df_new_existentes.join(df_db_renamed, on='dni', how='left')
    
    # Detectar cambios
    mask = pl.lit(False)
    compare_cols = [c for c in df_new.columns if c in df_db.columns and c != 'dni']
    
    for col in compare_cols:
        new_norm = normalize_column(pl.col(col))
        old_norm = normalize_column(pl.col(f"{col}_db"))
        mask = mask | (new_norm != old_norm)
    
    df_actualizados = df_merged.filter(mask).select(df_new.columns)
    df_sin_cambios = df_merged.filter(~mask).select(df_new.columns)
    
    return df_nuevos, df_actualizados, df_sin_cambios


def normalize_column(expr: pl.Expr) -> pl.Expr:
    """
    Normaliza columnas para comparación robusta (igual que Carga_CANALES_ALTERNOS)
    """
    numeric_expr = expr.cast(pl.Float64, strict=False)

    string_expr = (
        expr.cast(pl.Utf8)
        .str.strip_chars()
        .str.to_lowercase()
        .fill_null("")
    )

    return (
        pl.when(expr.is_null())
        .then(pl.lit(None))
        .when(numeric_expr.is_not_null())
        .then(numeric_expr)
        .otherwise(string_expr)
    )
