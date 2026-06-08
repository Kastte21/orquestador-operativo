from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from config import settings
from database.repository_reports_BI import (
    get_gest_diarias,
    get_gest,
    get_ios,
    get_gest_today,
    run_sp_inicio,
)
from utils.logger_setup import get_logger
from utils.excel_formatter import apply_excel_formatting, apply_excel_formatting_header2

logger = get_logger("BI_Reports")

# Mapeo de columnas para gestiones diarias (igual que Automatizacion_queries_BI)
COLUMN_MAPPING_GEST_DIARIAS = {
    "supervisor": "SUPERVISOR",
    "Fecha": "fecha",
    "Gestion": "gestion",
    "telefono": "telefono",
    "tipocontacto": "TipoContacto",
    "documento": "dni",
    "cliente": "NombreCliente",
    "TipoTel": "tipotel",
    "tipooperador": "tipooperador",
    "subcartera": "NomCartera",
    "dni": "usuario",
    "nombres": "nom_usu_gest",
    "respast": "respast",
    "IdIndicador": "IdIndicador",
    "CodIndicador": "CodIndicador",
    "tasacierre": "TASACIERRE",
    "qpago": "Qpago",
    "qpdp": "QPDP"
}

# Mapeo de columnas para gestiones generales (igual que Automatizacion_queries_BI)
COLUMN_MAPPING_GEST_GENERALES = {
    "origen": "OUTSOURCING",
    "codmes": "CODMES",
    "dni": "IDC",
    "Q_cuentas": "CANTIDAD DE CUENTAS DEL CLIENTE",
    "cef": "CONTACTO DIRECTO",
    "intensidad_total_humana": "INTENTO CALL",
    "intensidad_total": "INTENTOS TOTAL",
    "q_promesa": "PDP",
    "monto_compromiso": "MONTO DE PDP",
    "fecha_compromiso": "FECHA DE PDP",
    "intensidad_directa": "INTENSIDAD DIRECTA"
}

# Mapeo de columnas para IO (igual que Automatizacion_queries_BI)
COLUMN_MAPPING_IO = {
    "cajita_3": "CAJITAS",
    "Q_Clientes": "Q Clientes",
    "DTA_Acumulado": "DTA Acumulado",
    "Ticket_Deuda": "Ticket Deuda",
    "Porcentaje_Cobertura_Total": "% Cobertura Total",
    "Porcentaje_Cobertura_Asesor": "% Cobertura Asesor",
    "Int_Total": "Int.Total",
    "Intensidad_Total": "Intensidad Total",
    "Int_Asesor": "int Asesor",
    "Intensidad_Asesor": "Intensidad Asesor",
    "Int_Directa": "Int. Directa",
    "Gestiones_Directa": "Gestiones Directa",
    "Porcentaje_CD": "% CD",
    "Q_Clientes_CD": "Q Clientes CD",
    "CD_Dinero": "CD Dinero",
    "Porcentaje_TC": "% TC",
    "Q_pdp": "Q pdp",
    "monto_compromiso": "monto_compromiso",
    "Ticket_pdp": "Ticket  pdp",
    "Porcentaje_Calidad": "% Calidad",
    "Q_Pagos": "Q Pagos",
    "Pagos": "Pagos",
    "Ticket_pagos": "Ticket pagos",
    "efectividad": "efectividad",
}

_MONTHS_ES = {
    1: "ENERO",
    2: "FEBRERO",
    3: "MARZO",
    4: "ABRIL",
    5: "MAYO",
    6: "JUNIO",
    7: "JULIO",
    8: "AGOSTO",
    9: "SEPTIEMBRE",
    10: "OCTUBRE",
    11: "NOVIEMBRE",
    12: "DICIEMBRE",
}


def _get_codmes(fecha_str: str) -> str:
    dt = datetime.strptime(fecha_str, "%Y-%m-%d")
    return dt.strftime("%Y%m")


def generar_gestiones_diarias_excel(fecha_str: str) -> Path:
    df = get_gest_diarias(fecha_str)
    if df.empty:
        raise RuntimeError(f"No se encontraron datos para gestiones diarias. fecha={fecha_str}")

    # Formatear columnas de texto
    text_columns = ['documento', 'telefono', 'dni']
    for col in text_columns:
        if col in df.columns:
            df[col] = df[col].astype(str)

    # Formatear fecha a DD/MM/YYYY
    if "Fecha" in df.columns:
        df["Fecha"] = pd.to_datetime(df["Fecha"], errors="coerce").dt.strftime("%d/%m/%Y")

    # Aplicar mapeo de columnas
    df = df.rename(columns=COLUMN_MAPPING_GEST_DIARIAS)
    
    # Ordenar columnas según el mapeo
    desired_columns = list(COLUMN_MAPPING_GEST_DIARIAS.values())
    existing_columns = [col for col in desired_columns if col in df.columns]
    df = df[existing_columns]

    output_path = settings.PROCESSED_DATA_DIR / f"gestiones_{fecha_str}.xlsx"

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Hoja1", index=False)
        # Aplicar formato
        worksheet = writer.sheets["Hoja1"]
        apply_excel_formatting(worksheet)

    logger.info(f"Reporte gestiones diarias generado: {output_path} filas={len(df)}")
    return output_path


def generar_gestiones_generales_castigo_excel(codmes: str, fecha_str: str) -> Path:
    df = get_gest(codmes)
    if df.empty:
        raise RuntimeError(f"No se encontraron datos para gestiones generales. codmes={codmes}")

    # Formatear columnas específicas como en el original
    if "monto_compromiso" in df.columns:
        df["monto_compromiso"] = df["monto_compromiso"].fillna("")

    if "fecha_compromiso" in df.columns:
        df["fecha_compromiso"] = pd.to_datetime(df["fecha_compromiso"], errors="coerce")
        df["fecha_compromiso"] = df["fecha_compromiso"].dt.strftime("%d/%m/%Y").fillna("")

    # Formatear otras columnas (no las de fecha/monto)
    for col in df.columns:
        if col not in ["monto_compromiso", "fecha_compromiso"]:
            df[col] = df[col].fillna(0)

    # Aplicar mapeo de columnas
    df = df.rename(columns=COLUMN_MAPPING_GEST_GENERALES)

    if "CODMES" in df.columns:
        df["CODMES"] = df["CODMES"].astype(str)
    
    # Ordenar columnas según el mapeo
    desired_columns = list(COLUMN_MAPPING_GEST_GENERALES.values())
    existing_columns = [col for col in desired_columns if col in df.columns]
    df = df[existing_columns]

    output_path = settings.PROCESSED_DATA_DIR / f"Archivo-de-gestiones-generales-Castigo_{fecha_str}.xlsx"

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Hoja1", index=False)
        # Aplicar formato
        worksheet = writer.sheets["Hoja1"]
        apply_excel_formatting_header2(worksheet)

    logger.info(f"Reporte gestiones generales generado: {output_path} filas={len(df)}")
    return output_path


def generar_io_mensual_excel(codmes: str, fecha_str: str) -> Path:
    dt = datetime.strptime(fecha_str, "%Y-%m-%d")
    dia = int(dt.strftime("%d"))

    df = get_ios(codmes=codmes, dia=dia)
    if df.empty:
        raise RuntimeError(f"No se encontraron datos para IO. codmes={codmes} dia={dia}")

    month_name = _MONTHS_ES[dt.month]
    output_path = settings.PROCESSED_DATA_DIR / f"reporte_IO_{month_name} {dt.year}.xlsx"
    sheet_name = str(dt.day)

    # Formatear columnas
    df["cajita_3"] = df["cajita_3"].astype(str)

    # Aplicar mapeo de columnas
    df = df.rename(columns=COLUMN_MAPPING_IO)
    
    # Ordenar columnas según el mapeo
    desired_columns = list(COLUMN_MAPPING_IO.values())
    existing_columns = [col for col in desired_columns if col in df.columns]
    df = df[existing_columns]

    if output_path.exists():
        with pd.ExcelWriter(output_path, engine="openpyxl", mode="a", if_sheet_exists="replace") as writer:
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            # Aplicar formato
            worksheet = writer.sheets[sheet_name]
            apply_excel_formatting(worksheet)
    else:
        with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            # Aplicar formato
            worksheet = writer.sheets[sheet_name]
            apply_excel_formatting(worksheet)

    logger.info(f"Reporte IO generado/actualizado: {output_path} sheet={sheet_name} filas={len(df)}")
    return output_path


def generar_gestiones_hoy_excel(fecha_str: str) -> Path:
    df = get_gest_today(fecha_str)
    if df.empty:
        raise RuntimeError(f"No se encontraron datos para gestiones hoy. fecha={fecha_str}")

    # Formatear columnas de texto
    text_columns = ['documento', 'telefono', 'docasesor']
    for col in text_columns:
        if col in df.columns:
            df[col] = df[col].astype(str)

    # Formatear fecha a DD/MM/YYYY
    if "Fecha" in df.columns:
        df["Fecha"] = pd.to_datetime(df["Fecha"], errors="coerce").dt.strftime("%d/%m/%Y")

    output_path = settings.PROCESSED_DATA_DIR / f"gestiones_noc_hoy_{fecha_str}.xlsx"

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Hoja1", index=False)
        # Aplicar formato
        worksheet = writer.sheets["Hoja1"]
        apply_excel_formatting(worksheet)

    logger.info(f"Reporte gestiones hoy generado: {output_path} filas={len(df)}")
    return output_path


def process_inicio_dia(fecha_str: str) -> dict:
    codmes = _get_codmes(fecha_str)

    logger.info(f"Inicio del día: fecha={fecha_str} codmes={codmes}")

    archivos = []
    logger.info("Ejecutando SP de inicio del día antes de generar reportes")
    sentencias_ejecutadas = run_sp_inicio(codmes)
    logger.info(
        "SP de inicio del día ejecutado correctamente "
        f"sentencias_ejecutadas={sentencias_ejecutadas}"
    )
    archivos.append(generar_gestiones_diarias_excel(fecha_str))
    archivos.append(generar_gestiones_generales_castigo_excel(codmes, fecha_str))
    archivos.append(generar_io_mensual_excel(codmes, fecha_str))

    return {
        "fecha": fecha_str,
        "codmes": codmes,
        "archivos": [str(p) for p in archivos],
    }


def process_fin_dia(fecha_str: str) -> dict:
    logger.info(f"Fin del día: fecha={fecha_str}")
    archivo = generar_gestiones_hoy_excel(fecha_str)
    return {"fecha": fecha_str, "archivos": [str(archivo)]}
