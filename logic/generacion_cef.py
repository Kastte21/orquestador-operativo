import random
from dataclasses import dataclass
from datetime import datetime, date

import pandas as pd

from config import settings
from utils.logger_setup import get_logger
from database.repository_cef import get_gest_cef
from scripts.noc.config_equipos import USUARIO_PARA_CEF, RANGO_CEF

logger = get_logger("CEF_Process")


@dataclass
class CEFResult:
    fecha_proceso: str
    fecha_inicio: str
    archivo_excel: str
    limites: dict
    filas: dict


def _first_day_of_month(fecha_str: str) -> str:
    dt = datetime.strptime(fecha_str, "%Y-%m-%d")
    return dt.replace(day=1).strftime("%Y-%m-%d")


def process_cef(fecha: str | None = None, fecha_inicio: str | None = None) -> CEFResult:
    fecha_proceso = fecha or date.today().strftime("%Y-%m-%d")
    fecha_inicio = fecha_inicio or _first_day_of_month(fecha_proceso)

    logger.info("=" * 80)
    logger.info("INICIANDO PROCESO RPA CEF")
    logger.info(f"Fecha proceso: {fecha_proceso}")
    logger.info(f"Fecha inicio extracción: {fecha_inicio}")
    logger.info("=" * 80)

    usuarios = list(USUARIO_PARA_CEF)
    if not usuarios:
        raise ValueError("USUARIO_PARA_CEF está vacío. Configura usuarios en scripts/noc/config_equipos.py")

    rango_min = int(RANGO_CEF.get("rango_min"))
    rango_max = int(RANGO_CEF.get("rango_max"))
    if rango_min > rango_max:
        raise ValueError(f"RANGO_CEF inválido: rango_min={rango_min} > rango_max={rango_max}")

    limites = {u: random.randint(rango_min, rango_max) for u in usuarios}

    df_raw = get_gest_cef(fecha_inicio=fecha_inicio, usuarios_cef=usuarios)
    if df_raw.empty:
        logger.warning("No se encontraron gestiones CEF para el rango")

    # Filtrar por tope asignado por asesor
    if not df_raw.empty:
        df_raw["limite"] = df_raw["agente_registro"].map(limites)
        df_filtrado = df_raw[df_raw["rn"] <= df_raw["limite"]].copy()
        
        # Formatear Fecha y Hora para ambas hojas
        logger.info("Formateando columnas Fecha y Hora para Excel")
        
        # Formatear en df_raw (hoja Raw)
        if "Fecha" in df_raw.columns:
            df_raw["Fecha"] = pd.to_datetime(df_raw["Fecha"], errors='coerce').dt.strftime("%Y-%m-%d")
        if "Hora" in df_raw.columns:
            df_raw["Hora"] = pd.to_datetime(df_raw["Hora"], errors='coerce').dt.strftime("%H:%M:%S")
            
        # Formatear en df_filtrado (hoja Agentes)
        if "Fecha" in df_filtrado.columns:
            df_filtrado["Fecha"] = pd.to_datetime(df_filtrado["Fecha"], errors='coerce').dt.strftime("%Y-%m-%d")
        if "Hora" in df_filtrado.columns:
            df_filtrado["Hora"] = pd.to_datetime(df_filtrado["Hora"], errors='coerce').dt.strftime("%H:%M:%S")
            
        logger.info(f"Formateadas {len(df_raw)} filas en Raw y {len(df_filtrado)} filas en Agentes")
        
        # Mostrar ejemplos para verificar
        if not df_filtrado.empty:
            logger.info(f"Ejemplo Fecha: {df_filtrado['Fecha'].iloc[0]}")
            logger.info(f"Ejemplo Hora: {df_filtrado['Hora'].iloc[0]}")
    else:
        df_filtrado = pd.DataFrame()

    fecha_archivo = datetime.strptime(fecha_proceso, "%Y-%m-%d").strftime("%Y%m%d")
    archivo_excel = settings.PROCESSED_DATA_DIR / f"gestiones_cef_{fecha_archivo}.xlsx"

    df_limites = pd.DataFrame({"usuario": list(limites.keys()), "limite": list(limites.values())}).sort_values("usuario")

    with pd.ExcelWriter(archivo_excel, engine="openpyxl") as writer:
        df_limites.to_excel(writer, sheet_name="Limites", index=False)
        df_raw.to_excel(writer, sheet_name="Raw", index=False)
        df_filtrado.to_excel(writer, sheet_name="Agentes", index=False)
        
        # Aplicar formato de fecha y hora a la hoja Agentes como en NOC
        worksheet = writer.sheets["Agentes"]
        from openpyxl.styles import NamedStyle
        
        # Crear estilos para fecha y hora
        fecha_style = NamedStyle(name="fecha_style")
        fecha_style.number_format = "YYYY-MM-DD"
        
        hora_style = NamedStyle(name="hora_style")
        hora_style.number_format = "HH:MM:SS"
        
        # Aplicar estilos a las columnas correspondientes
        if "Fecha" in df_filtrado.columns:
            fecha_col = df_filtrado.columns.get_loc("Fecha") + 1
            for row in range(2, len(df_filtrado) + 2):
                worksheet.cell(row=row, column=fecha_col).style = fecha_style
        
        if "Hora" in df_filtrado.columns:
            hora_col = df_filtrado.columns.get_loc("Hora") + 1
            for row in range(2, len(df_filtrado) + 2):
                worksheet.cell(row=row, column=hora_col).style = hora_style
        
        logger.info("Aplicados estilos de fecha y hora a la hoja Agentes")

    logger.info(f"Reporte CEF guardado: {archivo_excel}")
    logger.info(f"Filas raw={len(df_raw)} filtrado={len(df_filtrado)}")

    return CEFResult(
        fecha_proceso=fecha_proceso,
        fecha_inicio=fecha_inicio,
        archivo_excel=str(archivo_excel),
        limites=limites,
        filas={"raw": int(len(df_raw)), "filtrado": int(len(df_filtrado))},
    )
