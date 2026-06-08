import pandas as pd
from sqlalchemy import text, String, Integer, Date, DateTime

from .connection import get_db_connection
from utils.logger_setup import get_logger

logger = get_logger("RepositoryInfoAdicional")


def _ensure_non_empty_codmes(codmes: str) -> str:
    if not codmes or not str(codmes).strip():
        raise ValueError("codmes vacío")
    return str(codmes).strip()


def delete_infor_adicional_correo_por_codmes(codmes: str) -> None:
    codmes_str = _ensure_non_empty_codmes(codmes)
    #with get_db_connection("SGBPO") as conn:
    with get_db_connection("BCP") as conn:
        conn.execute(
            #text("DELETE FROM sgbpo.dbo.infor_adicional_correo WHERE codmes = :codmes"),
            text("DELETE FROM bcp.dbo.infor_adicional_correo WHERE codmes = :codmes"),
            {"codmes": codmes_str},
        )
        conn.commit()
    logger.info(f"Borrado completado para codmes={codmes_str} en infor_adicional_correo")


def delete_infor_adicional_telefonos_por_codmes(codmes: str) -> None:
    codmes_str = _ensure_non_empty_codmes(codmes)
    #with get_db_connection("SGBPO") as conn:
    with get_db_connection("BCP") as conn:
        conn.execute(
            #text("DELETE FROM sgbpo.dbo.infor_adicional_telefonos WHERE codmes = :codmes"),
            text("DELETE FROM bcp.dbo.infor_adicional_telefonos WHERE codmes = :codmes"),
            {"codmes": codmes_str},
        )
        conn.commit()
    logger.info(f"Borrado completado para codmes={codmes_str} en infor_adicional_telefonos")


def delete_infor_adicional_ruc_por_codmes(codmes: str) -> None:
    codmes_str = _ensure_non_empty_codmes(codmes)
    #with get_db_connection("SGBPO") as conn:
    with get_db_connection("BCP") as conn:
        conn.execute(
            #text("DELETE FROM sgbpo.dbo.infor_adicional_ruc WHERE codmes = :codmes"),
            text("DELETE FROM bcp.dbo.infor_adicional_ruc WHERE codmes = :codmes"),
            {"codmes": codmes_str},
        )
        conn.commit()
    logger.info(f"Borrado completado para codmes={codmes_str} en infor_adicional_ruc")


def delete_infor_adicional_rcc_por_codmes(codmes: str) -> None:
    codmes_str = _ensure_non_empty_codmes(codmes)
    #with get_db_connection("SGBPO") as conn:
    with get_db_connection("BCP") as conn:
        conn.execute(
            #text("DELETE FROM sgbpo.dbo.infor_adicional_rcc WHERE codmes = :codmes"),
            text("DELETE FROM bcp.dbo.infor_adicional_rcc WHERE codmes = :codmes"),
            {"codmes": codmes_str},
        )
        conn.commit()
    logger.info(f"Borrado completado para codmes={codmes_str} en infor_adicional_rcc")

def truncate_infor_adicional_segmentos(codmes: str) -> None:
    codmes_str = _ensure_non_empty_codmes(codmes)
    with get_db_connection("BCP") as conn:
        conn.execute(
            text("TRUNCATE TABLE bcp.dbo.infor_adicional_segmentos"),
            {"codmes": codmes_str},
        )
        conn.commit()
    logger.info("Tabla infor_adicional_segmentos truncada")

def insert_infor_adicional_correo(df: pd.DataFrame) -> int:
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada")
        return 0

    cols = ["codmes", "idccliente", "correo", "ranking"]
    df_insert = df[cols].copy()

    #with get_db_connection("SGBPO") as conn:
    with get_db_connection("BCP") as conn:
        df_insert.to_sql(
            name="infor_adicional_correo",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=2000,
        )

    logger.info(f"Insertadas {len(df_insert)} filas en infor_adicional_correo")
    return len(df_insert)


def insert_infor_adicional_telefonos(df: pd.DataFrame) -> int:
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada")
        return 0

    cols = ["codmes", "estudio", "idccliente", "telefono", "ranking"]
    df_insert = df[cols].copy()

    #with get_db_connection("SGBPO") as conn:
    with get_db_connection("BCP") as conn:
        df_insert.to_sql(
            name="infor_adicional_telefonos",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=2000,
        )

    logger.info(f"Insertadas {len(df_insert)} filas en infor_adicional_telefonos")
    return len(df_insert)


def insert_infor_adicional_ruc(df: pd.DataFrame) -> int:
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada")
        return 0

    cols = ["codmes", "idccliente", "desnomcliente", "ruc"]
    df_insert = df[cols].copy()
    #with get_db_connection("SGBPO") as conn:
    with get_db_connection("BCP") as conn:
        df_insert.to_sql(
            name="infor_adicional_ruc",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=2000,
            dtype={
                "codmes": String,
                "idccliente": String,
                "desnomcliente": String,
                "ruc": String,
            }
        )

    logger.info(f"Insertadas {len(df_insert)} filas en infor_adicional_ruc")
    return len(df_insert)


def get_infor_adicional_ruc_idccliente_por_codmes(codmes: str) -> set[str]:
    codmes_str = _ensure_non_empty_codmes(codmes)

    sql = "SELECT DISTINCT idccliente FROM bcp.dbo.infor_adicional_ruc WITH(NOLOCK) WHERE codmes = :codmes"
    with get_db_connection("BCP") as conn:
        df = pd.read_sql(text(sql), conn, params={"codmes": codmes_str})

    if df.empty or "idccliente" not in df.columns:
        return set()

    return set(df["idccliente"].astype("string").str.strip().dropna().tolist())


def insert_infor_adicional_rcc(df: pd.DataFrame) -> int:
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada")
        return 0

    cols = ["codmes", "idccliente", "fechanacimiento", "rcc"]
    df_insert = df[cols].copy()

    #with get_db_connection("SGBPO") as conn:
    with get_db_connection("BCP") as conn:
        df_insert.to_sql(
            name="infor_adicional_rcc",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=2000,
        )

    logger.info(f"Insertadas {len(df_insert)} filas en infor_adicional_rcc")
    return len(df_insert)


def truncate_infor_adicional_segmentos() -> None:
    with get_db_connection("BCP") as conn:
        conn.execute(text("TRUNCATE TABLE bcp.dbo.infor_adicional_segmentos"))
        conn.commit()
    logger.info("TRUNCATE completado en infor_adicional_segmentos")

def insert_infor_adicional_segmentos(df: pd.DataFrame) -> int:
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada")
        return 0

    cols = ["codmes", "idccliente", "desgrupofuncional"]
    df_insert = df[cols].copy()

    #with get_db_connection("SGBPO") as conn:
    with get_db_connection("BCP") as conn:
        df_insert.to_sql(
            name="infor_adicional_segmentos",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=2000,
        )

    logger.info(f"Insertadas {len(df_insert)} filas en infor_adicional_segmentos")
    return len(df_insert)

# ====================================================================
#  SEARCH 
# ====================================================================
def delete_infor_adicional_rcc_search(codmes: str) -> None:
    codmes_str = _ensure_non_empty_codmes(codmes)
    #with get_db_connection("SGBPO") as conn:
    with get_db_connection("BCP") as conn:
        conn.execute(
            #text("DELETE FROM sgbpo.dbo.infor_adicional_rcc WHERE codmes = :codmes"),
            text("DELETE FROM bcp.dbo.infor_adicional_rcc_search WHERE periodo = :periodo"),
            {"periodo": codmes_str},
        )
        conn.commit()
    logger.info(f"Borrado completado para codmes={codmes_str} en infor_adicional_rcc_search")

def delete_infor_adicional_essalud_por_codmes(codmes: str) -> None:
    codmes_str = _ensure_non_empty_codmes(codmes)
    with get_db_connection("BCP") as conn:
        conn.execute(
            text("DELETE FROM bcp.dbo.infor_adicional_essalud WHERE codmes = :codmes"),
            {"codmes": codmes_str},
        )
        conn.commit()
    logger.info(f"Borrado completado para codmes={codmes_str} en infor_adicional_essalud")

def truncate_correos_search() -> None:
    with get_db_connection("SGBPO") as conn:
        conn.execute(text("TRUNCATE TABLE sgbpo.dbo.correos_search"))
        conn.commit()
    logger.info("TRUNCATE completado en correo_search")

def insert_infor_adicional_rcc_search(df: pd.DataFrame) -> int:
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada")
        return 0

    cols = ["periodo", "documento", "fechanacimiento", "rcc"]
    df_insert = df[cols].copy()

    with get_db_connection("BCP") as conn:
        df_insert.to_sql(
            name="infor_adicional_rcc_search",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=2000,
        )

    logger.info(f"Insertadas {len(df_insert)} filas en infor_adicional_rcc_search")
    return len(df_insert)

def insert_infor_adicional_essalud_search(df: pd.DataFrame) -> int:
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada")
        return 0

    cols = ["codmes", "documento", "fecha", "ruc", "sueldo", "situacion", "ano", "mes"]
    df_insert = df[cols].copy()

    with get_db_connection("BCP") as conn:
        df_insert.to_sql(
            name="infor_adicional_essalud",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=2000,
            dtype={
                "codmes": String,
                "documento": String,
                "fecha": Date,
                "ruc": String,
                "sueldo": String,
                "situacion": String,
                "ano": Integer,
                "mes": Integer,
            },
        )

    logger.info(f"Insertadas {len(df_insert)} filas en infor_adicional_essalud")
    return len(df_insert)


def insert_telefonos_search(df: pd.DataFrame) -> int:
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada")
        return 0

    cols = ["telefono", "documento", "fecha", "origen", "fecha_carga"]
    faltantes = [c for c in cols if c not in df.columns]
    if faltantes:
        raise ValueError(f"Faltan columnas requeridas para telefonos_search: {faltantes}")

    df_insert = df[cols].copy()

    merge_query = """
    MERGE bcp.dbo.telefonos_search AS T
    USING #temp_telefonos_search AS S
        ON (T.documento = S.documento AND T.telefono = S.telefono)
    WHEN MATCHED THEN
        UPDATE SET
            T.origen = S.origen,
            T.fecha = S.fecha,
            T.fecha_carga = GETDATE()
    WHEN NOT MATCHED THEN
        INSERT (telefono, documento, fecha, origen, fecha_carga)
        VALUES (S.telefono, S.documento, S.fecha, S.origen, GETDATE());
    """

    logger.info(f"telefonos_search UPSERT (MERGE): filas_entrada={len(df_insert)}")

    with get_db_connection("BCP") as conn:
        with conn.begin():
            df_insert.to_sql(
                name="#temp_telefonos_search",
                con=conn,
                if_exists="replace",
                index=False,
                chunksize=2000,
                dtype={
                    "telefono": String,
                    "documento": String,
                    "fecha": String,
                    "origen": String,
                    "fecha_carga": DateTime,
                },
            )
            conn.execute(text(merge_query))

    logger.info(f"Proceso MERGE completado para {len(df_insert)} registros en bcp.dbo.telefonos_search")
    return len(df_insert)

def insert_correos_search(df: pd.DataFrame) -> int:
    if df.empty:
        logger.warning("DataFrame vacío, no se insertará nada")
        return 0

    cols = ["idccliente", "email", "codmes"]
    df_insert = df[cols].copy()

    with get_db_connection("SGBPO") as conn:
        df_insert.to_sql(
            name="correos_search",
            schema="dbo",
            con=conn,
            if_exists="append",
            index=False,
            chunksize=2000,
        )

    logger.info(f"Insertadas {len(df_insert)} filas en correos_search")
    return len(df_insert)
