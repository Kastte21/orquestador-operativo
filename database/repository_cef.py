import pandas as pd
from sqlalchemy.sql import text

from .connection import get_db_connection
from config import settings
from utils.logger_setup import get_logger

logger = get_logger("RepositoryCEF")


def load_sql_file_cef(filename: str) -> str:
    path = settings.SQL_DIR / "gest_cef" / filename
    logger.info("-" * 60)
    logger.info(f"Cargando archivo SQL: {filename}")
    if not path.exists():
        logger.error(f"El archivo {filename} no existe en {path.parent}")
        raise FileNotFoundError(f"El archivo {filename} no existe en {path.parent}")
    logger.info(f"Archivo SQL {filename} cargado desde {path.parent}")
    logger.info("=" * 60)
    return path.read_text(encoding="utf-8")


def get_gest_cef(fecha_inicio: str, usuarios_cef: list[str]) -> pd.DataFrame:
    sql = load_sql_file_cef("[GET]_[gestion]_gestiones_cef.sql")

    logger.info(f"Iniciando extracción CEF desde fecha_inicio={fecha_inicio}")
    try:
        with get_db_connection("REPORTES") as conn:
            if usuarios_cef:
                temp_table_sql = """
                CREATE TABLE #usuarios_cef (
                    usuario NVARCHAR(64)
                );
                """
                conn.execute(text(temp_table_sql))

                for usuario in usuarios_cef:
                    conn.execute(
                        text("INSERT INTO #usuarios_cef (usuario) VALUES (:usuario)"),
                        {"usuario": usuario},
                    )

                sql = sql.replace("usuarios_cef", "#usuarios_cef")

            df = pd.read_sql(text(sql), conn, params={"fecha_inicio": fecha_inicio})

            if usuarios_cef:
                conn.execute(text("DROP TABLE #usuarios_cef"))

        logger.info(f"Extracción CEF completada. Filas obtenidas: {len(df)}")
        logger.info("=" * 60)
        return df
    except Exception as e:
        logger.error(f"Error crítico al obtener gestiones CEF: {str(e)}", exc_info=True)
        raise
