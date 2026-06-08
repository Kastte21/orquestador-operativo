# database/repository_noc.py
import pandas as pd
from sqlalchemy.sql import text
from datetime import datetime
from sqlalchemy.engine import Connection

from .connection import get_db_connection
from config import settings
from utils.logger_setup import get_logger

logger = get_logger("RepositorySQL")

def load_sql_file(filename:str) -> str:
    path = settings.SQL_DIR / "gest_noc" / filename
    logger.info("-" * 60)
    logger.info(f"Cargando archivo SQL: {filename}")
    if not path.exists():
        logger.error(f"El archivo {filename} no existe en {path.parent}")
        raise FileNotFoundError(f"El archivo {filename} no existe en {path.parent}")
    logger.info(f"Archivo SQL {filename} cargado desde {path.parent}")
    logger.info("=" * 60)
    return path.read_text(encoding="utf-8")

# ---- GESTIONES HOY ----
def get_gest_today(fecha:str) -> pd.DataFrame:
    """
    Obtiene las gestiones del día.
    Usa el SQL: [GET]_[gestion]_gestiones_hoy.sql
    """
    from scripts.noc.config_equipos import USUARIOS_NO_SE_AGREGAN_GESTIONES
    
    sql = load_sql_file("[GET]_[gestion]_gestiones_hoy.sql")
    
    logger.info(f"Iniciando extracción de gestiones para la fecha: {fecha}")
    try:
        with get_db_connection("REPORTES") as conn:
            # Crear tabla temporal con usuarios excluidos si hay configuración
            if USUARIOS_NO_SE_AGREGAN_GESTIONES:
                logger.info(f"Usuarios excluidos de gestiones: {len(USUARIOS_NO_SE_AGREGAN_GESTIONES)}")
                logger.debug(f"Lista de excluidos: {USUARIOS_NO_SE_AGREGAN_GESTIONES}")
                
                # Crear tabla temporal
                temp_table_sql = """
                CREATE TABLE #usuarios_excluidos_gestiones (
                    nombre NVARCHAR(255)
                );
                """
                conn.execute(text(temp_table_sql))
                
                # Insertar usuarios excluidos
                for usuario in USUARIOS_NO_SE_AGREGAN_GESTIONES:
                    insert_sql = "INSERT INTO #usuarios_excluidos_gestiones (nombre) VALUES (:usuario)"
                    conn.execute(text(insert_sql), {"usuario": usuario})
                
                # Modificar el SQL para usar la tabla temporal
                sql = sql.replace(
                    "SELECT nombre FROM usuarios_excluidos_gestiones",
                    "SELECT nombre FROM #usuarios_excluidos_gestiones"
                )
            
            df = pd.read_sql(text(sql), conn, params={"fecha": fecha})
            
            # Limpiar tabla temporal si se creó
            if USUARIOS_NO_SE_AGREGAN_GESTIONES:
                conn.execute(text("DROP TABLE #usuarios_excluidos_gestiones"))
                
        logger.info(f"Extracción completada. Filas obtenidas: {len(df)}")
        logger.info("=" * 60)
        return df
    except Exception as e:
        logger.error(f"Error crítico al obtener gestiones: {str(e)}", exc_info=True)
        raise
        
# ---- HC HOY ----
def get_hc_today(fecha:str) -> pd.DataFrame:
    """Obtiene el HC ACTIVO del día y su total de gestiones por IdUsuario.
    Usa el SQL: [GET]_[HC_hist]_get_asesor_hc_dia.sql
    """
    sql = load_sql_file("[GET]_[HC_hist]_get_asesor_hc_dia.sql")
    
    fecha_sql = datetime.strptime(fecha, "%Y-%m-%d").strftime("%Y-%m-%d")
    logger.info(f"Iniciando extracción de HC para la fecha: {fecha_sql}")
    
    try:
        with get_db_connection("SGBPO") as conn:
            df = pd.read_sql(text(sql), conn, params={"fecha": fecha_sql})
        logger.info(f"Extracción HC completada. Filas obtenidas: {len(df)}")
        logger.info("=" * 60)
        return df
    except Exception as e:
        logger.error(f"Error crítico al obtener HC del día: {str(e)}", exc_info=True)
        raise

# ---- HC COMPLETO CON GESTIONES DE HOY ----
def get_hc_completo(fecha:str) -> pd.DataFrame:
    """Obtiene el HC ACTIVO del día y su total de gestiones por IdUsuario.
    Usa el SQL: [GET]_[HC_hist]_get_asesor_hc_completo.sql
    """
    sql = load_sql_file("[GET]_[HC_hist]_get_asesor_hc_completo.sql")
    
    fecha_sql = datetime.strptime(fecha, "%Y-%m-%d").strftime("%Y-%m-%d")
    logger.info(f"Iniciando extracción de HC para la fecha: {fecha_sql}")
    
    try:
        with get_db_connection("SGBPO") as conn:
            df = pd.read_sql(text(sql), conn, params={"fecha": fecha_sql})
        logger.info(f"Extracción HC completada. Filas obtenidas: {len(df)}")
        logger.info("=" * 60)
        return df
    except Exception as e:
        logger.error(f"Error crítico al obtener HC del día: {str(e)}", exc_info=True)
        raise

# ---- TELEFONOS ASIGNACION ----
def get_telefonos_asignacion() -> pd.DataFrame:
    """Obtiene los teléfonos de asignación.
    Usa el SQL: [GET]_[asignacion]_telf_cob.sql
    """
    sql = load_sql_file("[GET]_[asignacion]_telf_cob.sql")
    
    logger.info("Iniciando extracción de teléfonos de asignación")
    
    try:
        with get_db_connection("BCP") as conn:
            df = _read_sql_multistatement(conn, sql)
        logger.info(f"Extracción de teléfonos de asignación completada. Filas obtenidas: {len(df)}")
        logger.info("=" * 60)
        return df
    except Exception as e:
        logger.error(f"Error crítico al obtener teléfonos de asignación: {str(e)}", exc_info=True)
        raise


def _read_sql_multistatement(conn: Connection, sql: str) -> pd.DataFrame:
    """Ejecuta un SQL multi-statement y retorna el último result set con filas."""
    raw_conn = conn.connection
    cursor = raw_conn.cursor()

    try:
        cursor.execute(sql)

        columnas = None
        filas = None

        while True:
            if cursor.description is not None:
                columnas = [col[0] for col in cursor.description]
                filas = cursor.fetchall()

            if not cursor.nextset():
                break

        if columnas is None:
            return pd.DataFrame()

        return pd.DataFrame.from_records(filas, columns=columnas)
    finally:
        cursor.close()