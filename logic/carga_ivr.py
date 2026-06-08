from pathlib import Path
import pandas as pd

from config import settings
from database.repository_carga_datos import insert_ivr, insert_tbl_resultado_generador, delete_ivr_por_fecha, delete_tbl_resultado_generador_por_fecha
from utils.logger_setup import get_logger

logger = get_logger("CargaIVR")


def _group_by_fecha_from_fechahora_and_process(df: pd.DataFrame) -> list:
    """Agrupa datos por fecha (extraída de fechahora timestamp) y devuelve lista de (fecha, df_grupo)"""
    if "fechahora" not in df.columns:
        raise ValueError("No se encontró columna 'fechahora' para agrupar por fecha")
    
    # Convertir a datetime si no lo es ya
    df["fechahora"] = pd.to_datetime(df["fechahora"], errors="coerce")
    
    # Extraer solo la fecha (sin hora)
    df["fecha_solo"] = df["fechahora"].dt.date
    
    # Obtener fechas únicas no nulas
    fechas_unicas = df["fecha_solo"].dropna().unique()
    
    if len(fechas_unicas) == 0:
        raise ValueError("No se encontraron fechas válidas en los datos")
    
    logger.info(f"Se detectaron {len(fechas_unicas)} fechas únicas de fechahora: {fechas_unicas}")
    
    grupos = []
    for fecha in fechas_unicas:
        # Filtrar datos para esta fecha
        df_fecha = df[df["fecha_solo"] == fecha].copy()
        df_fecha = df_fecha.drop(columns=["fecha_solo"])  # Eliminar columna temporal
        
        # Convertir fecha a string YYYY-MM-DD
        if hasattr(fecha, 'strftime'):
            fecha_str = fecha.strftime("%Y-%m-%d")
        else:
            fecha_str = str(fecha)
        
        grupos.append((fecha_str, df_fecha))
        logger.info(f"Grupo creado para fecha {fecha_str}: {len(df_fecha)} filas")
    
    return grupos


def _read_txt_pipe(file_path: Path) -> pd.DataFrame:
    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        first_line = f.readline().strip("\n")

    has_header = first_line.lower().startswith("documento|")

    if has_header:
        df = pd.read_csv(
            file_path,
            sep="|",
            dtype=str,
            encoding="utf-8",
            on_bad_lines="skip",
        )
        df.columns = (
            df.columns.astype(str)
            .str.strip()
            .str.lower()
            .str.replace("\u00a0", " ")
        )
        return df

    return pd.read_csv(
        file_path,
        sep="|",
        header=None,
        names=["documento", "telefono", "start", "estado", "obs", "dia", "mes"],
        dtype=str,
        encoding="utf-8",
        on_bad_lines="skip",
    )


def load_ivr_from_folder(folder_path: str, load_to_both: bool = True) -> dict:
    """
    Carga archivos TXT (separados por |) desde una carpeta a ivr o TBL_RESULTADO_GENERADOR_2024.
    
    Args:
        folder_path: Ruta de la carpeta con archivos .txt
        tabla: "ivr" o "generador" para seleccionar tabla destino
    """
    folder = Path(folder_path)
    if not folder.exists() or not folder.is_dir():
        raise ValueError(f"La ruta no es una carpeta válida: {folder}")
    
    files = sorted(folder.glob("*.txt"))
    
    if not files:
        raise ValueError(f"No se encontraron archivos .txt en: {folder}")
    
    logger.info(f"Encontrados {len(files)} archivos TXT en {folder}")
    
    dfs = []
    for file_path in files:
        try:
            logger.info(f"Leyendo: {file_path.name}")

            df = _read_txt_pipe(file_path)

            # Normalizar nombres de columnas
            df.columns = (
                df.columns.astype(str)
                .str.strip()
                .str.lower()
                .str.replace("\u00a0", " ")
            )

            # Mapear al esquema destino
            # start = fecha/hora ; estado = resultado
            rename_map = {
                "start": "fechahora",
                "estado": "resultado",
            }
            df.rename(columns=rename_map, inplace=True)

            required = ["fechahora", "telefono", "resultado"]
            missing = [c for c in required if c not in df.columns]
            if missing:
                raise ValueError(
                    f"Faltan columnas requeridas {missing} en {file_path.name}. Columnas encontradas={list(df.columns)}"
                )

            df = df[required].copy()

            df["fechahora"] = pd.to_datetime(df["fechahora"], errors="coerce")
            
            dfs.append(df)
            logger.info(f"Leídas {len(df)} filas de {file_path.name}")
        except Exception as e:
            logger.error(f"Error leyendo {file_path.name}: {e}")
            continue
    
    if not dfs:
        raise ValueError("No se pudo leer ningún archivo correctamente")
    
    df_all = pd.concat(dfs, ignore_index=True)
    logger.info(f"Total concatenado: {len(df_all)} filas de {len(dfs)} archivos")
    
    # Agrupar por fecha (extraída de fechahora) y procesar cada grupo
    grupos_fecha = _group_by_fecha_from_fechahora_and_process(df_all)
    
    total_insertadas_ivr = 0
    total_insertadas_generador = 0
    fechas_procesadas = []
    
    # Preparar DataFrame para ivr (usa fechahora)
    df_ivr = df_all.copy()
    
    # Preparar DataFrame para TBL_RESULTADO_GENERADOR_2024 (usa fecha_mudo, Telefono, Descripcion)
    df_generador = df_all.copy()
    df_generador = df_generador.rename(columns={
        "fechahora": "fecha_mudo",
        "telefono": "Telefono", 
        "resultado": "Descripcion"
    })
    
    for fecha_str, df_fecha in grupos_fecha:
        logger.info(f"Procesando fecha {fecha_str}: {len(df_fecha)} filas")
        
        # Borrar registros existentes para esta fecha (idempotencia)
        delete_ivr_por_fecha(fecha_str)
        if load_to_both:
            delete_tbl_resultado_generador_por_fecha(fecha_str)
        
        # Filtrar datos para esta fecha
        df_fecha_ivr = df_ivr[df_ivr["fecha_solo"] == pd.to_datetime(fecha_str).date()].copy()
        df_fecha_generador = df_generador[df_generador["fecha_solo"] == pd.to_datetime(fecha_str).date()].copy()
        
        # Eliminar columna temporal
        df_fecha_ivr = df_fecha_ivr.drop(columns=["fecha_solo"])
        df_fecha_generador = df_fecha_generador.drop(columns=["fecha_solo"])
        
        # Insertar en base de datos
        insertadas_ivr_grupo = insert_ivr(df_fecha_ivr)
        total_insertadas_ivr += insertadas_ivr_grupo
        
        insertadas_generador_grupo = 0
        if load_to_both:
            insertadas_generador_grupo = insert_tbl_resultado_generador(df_fecha_generador)
            total_insertadas_generador += insertadas_generador_grupo
        
        fechas_procesadas.append(fecha_str)
        
        logger.info(f"Fecha {fecha_str} completada: IVR={insertadas_ivr_grupo}, Generador={insertadas_generador_grupo} filas insertadas")
    
    logger.info(f"Proceso completado. Total insertadas: IVR={total_insertadas_ivr}, Generador={total_insertadas_generador} para fechas: {fechas_procesadas}")
    
    return {
        "fechas_procesadas": fechas_procesadas,
        "cantidad_fechas": len(fechas_procesadas),
        "tabla": "ivr+TBL_RESULTADO_GENERADOR_2024" if load_to_both else "ivr",
        "archivos_procesados": len(dfs),
        "total_filas": len(df_all),
        "insertadas_ivr": total_insertadas_ivr,
        "insertadas_generador": total_insertadas_generador,
    }


def load_ivr_interactive() -> dict:
    """Carga desde data/input/ivr por defecto y carga a ambas tablas."""
    ruta = str(settings.DATA_DIR / "input" / "ivr")
    return load_ivr_from_folder(ruta, load_to_both=True)
