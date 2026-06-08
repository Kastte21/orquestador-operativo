from pathlib import Path
import pandas as pd

from config import settings
from database.repository_carga_datos import insert_management_virtuales, delete_management_virtuales_por_fecha
from utils.logger_setup import get_logger

logger = get_logger("CargaVirtuales")


def _group_by_fecha_and_process(df: pd.DataFrame) -> list:
    """Agrupa datos por fecha y devuelve lista de (fecha, df_grupo) para procesar individualmente"""
    if "Fecha" not in df.columns:
        raise ValueError("No se encontró columna 'Fecha' para agrupar por fecha")
    
    # Obtener fechas únicas no nulas
    fechas_unicas = df["Fecha"].dropna().unique()
    
    if len(fechas_unicas) == 0:
        raise ValueError("No se encontraron fechas válidas en los datos")
    
    logger.info(f"Se detectaron {len(fechas_unicas)} fechas únicas: {fechas_unicas}")
    
    grupos = []
    for fecha in fechas_unicas:
        # Filtrar datos para esta fecha
        df_fecha = df[df["Fecha"] == fecha].copy()
        
        # Convertir fecha a string YYYY-MM-DD
        if hasattr(fecha, 'strftime'):
            fecha_str = fecha.strftime("%Y-%m-%d")
        else:
            fecha_str = str(fecha)
        
        grupos.append((fecha_str, df_fecha))
        logger.info(f"Grupo creado para fecha {fecha_str}: {len(df_fecha)} filas")
    
    return grupos


def load_virtuales_from_folder(folder_path: str, skip_delete: bool = False) -> dict:
    """
    Carga archivos Excel desde una carpeta a management_virtuales.
    Detecta automáticamente todos los .xlsx en la carpeta.
    """
    folder = Path(folder_path)
    if not folder.exists() or not folder.is_dir():
        raise ValueError(f"La ruta no es una carpeta válida: {folder}")
    
    files = sorted(folder.glob("*.xlsx"))
    files = [p for p in files if not p.name.startswith("~$")]
    
    if not files:
        raise ValueError(f"No se encontraron archivos .xlsx en: {folder}")
    
    logger.info(f"Encontrados {len(files)} archivos Excel en {folder}")
    
    dfs = []
    for file_path in files:
        try:
            logger.info(f"Leyendo: {file_path.name}")
            df = pd.read_excel(file_path, dtype=str)
            
            # Normalizar nombres de columnas
            df.columns = (
                df.columns.astype(str)
                .str.strip()
                .str.lower()
                .str.replace("\u00a0", " ")
            )
            
            # Mapeo de columnas esperadas (según Excel real)
            expected_cols = {
                "codindicador": "CodIndicador",
                "fecha": "Fecha",
                "gestion": "Gestion",
                "hora": "Hora",
                "idcliente": "IdCliente",
                "idgestion": "IdGestion",
                "idindicador": "IdIndicador",
                "idusuario": "IdUsuario",
                "tipotel": "TipoTel",
                "anexo": "anexo",
                "documento": "documento",
                "respast": "respast",
                "telefono": "telefono",
                # Usado para campo cartera en tabla destino
                "label_cartera": "cartera",
                "cartera": "cartera",
            }
            
            df.rename(columns=expected_cols, inplace=True)

            required = [
                "IdGestion",
                "IdCliente",
                "IdUsuario",
                "Gestion",
                "Fecha",
                "Hora",
                "TipoTel",
                "CodIndicador",
                "IdIndicador",
                "telefono",
                "documento",
                "cartera",
                "anexo",
                "respast",
            ]
            missing = [c for c in required if c not in df.columns]
            if missing:
                raise ValueError(
                    f"Faltan columnas requeridas {missing} en {file_path.name}. Columnas encontradas={list(df.columns)}"
                )
            
            # Convertir tipos
            if "Fecha" in df.columns:
                df["Fecha"] = pd.to_datetime(df["Fecha"], errors="coerce").dt.date
            if "Hora" in df.columns:
                df["Hora"] = pd.to_datetime(df["Hora"], format="%H:%M:%S", errors="coerce").dt.time
            
            dfs.append(df)
            logger.info(f"Leídas {len(df)} filas de {file_path.name}")
        except Exception as e:
            logger.error(f"Error leyendo {file_path.name}: {e}")
            continue
    
    if not dfs:
        raise ValueError("No se pudo leer ningún archivo correctamente")
    
    df_all = pd.concat(dfs, ignore_index=True)
    logger.info(f"Total concatenado: {len(df_all)} filas de {len(dfs)} archivos")
    
    # Agrupar por fecha y procesar cada grupo
    grupos_fecha = _group_by_fecha_and_process(df_all)
    
    total_insertadas = 0
    fechas_procesadas = []
    
    for fecha_str, df_fecha in grupos_fecha:
        logger.info(f"Procesando fecha {fecha_str}: {len(df_fecha)} filas")
        
        # Borrar registros existentes para esta fecha (idempotencia) - solo si no se solicita skip_delete
        if not skip_delete:
            delete_management_virtuales_por_fecha(fecha_str)
            logger.info(f"Borrado completado para fecha {fecha_str}")
        else:
            logger.info(f"SKIP DELETE: omitiendo borrado para fecha {fecha_str}")
        
        # Insertar en base de datos
        insertadas_grupo = insert_management_virtuales(df_fecha)
        total_insertadas += insertadas_grupo
        fechas_procesadas.append(fecha_str)
        
        logger.info(f"Fecha {fecha_str} completada: {insertadas_grupo} filas insertadas")
    
    logger.info(f"Proceso completado. Total insertadas: {total_insertadas} para fechas: {fechas_procesadas}")
    
    return {
        "fechas_procesadas": fechas_procesadas,
        "cantidad_fechas": len(fechas_procesadas),
        "archivos_procesados": len(dfs),
        "total_filas": len(df_all),
        "insertadas": total_insertadas
    }


def load_virtuales_interactive(skip_delete: bool = False) -> dict:
    """Carga desde data/input/noc por defecto."""
    ruta = str(settings.DATA_DIR / "input" / "noc")
    return load_virtuales_from_folder(ruta, skip_delete=skip_delete)
