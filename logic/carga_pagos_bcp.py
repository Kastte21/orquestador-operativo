from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pandas as pd

from config import settings
from database.repository_pagos_bcp import (
    delete_pagos_bcp_por_codmes,
    get_pago_bcp,
    insert_pago_bcp,
    insert_pagos_estudio_martinez,
)
from utils.logger_setup import get_logger

logger = get_logger("CargaPagosBCP")


EXPECTED_HEADERS = [
    "codmes",
    "codmonedacta",
    "moneda",
    "desproductorbm",
    "canal",
    "desgrupofuncionalactual",
    "fecdia",
    "destipformacobranza",
    "mtopagosol",
    "mtopagodol",
    "codcuentacobranza",
    "idccliente",
]


@dataclass(frozen=True)
class PagosBCPResult:
    codmes: str
    archivos_procesados: int
    total_filas: int
    delete_ok: bool
    insertadas_pago_bcp: int
    insertadas_pagos_estudio: int


def _validate_headers_required(df: pd.DataFrame) -> None:
    headers = [str(c) for c in df.columns.tolist()]
    expected = EXPECTED_HEADERS

    missing = [c for c in expected if c not in headers]
    extra = [c for c in headers if c not in expected]

    logger.info(
        "Validando encabezados del archivo: "
        f"total_columnas={len(headers)} requeridas={len(expected)}"
    )

    # Solo error si faltan columnas requeridas. Las extra se ignoran.
    if missing:
        raise ValueError(
            f"Faltan columnas requeridas. missing={missing} headers_encontrados={headers}"
        )
    
    if extra:
        logger.info(f"Se ignorarán columnas extra: {extra}")
    
    logger.info(f"Validación de encabezados OK. Columnas usadas: {expected}")


def _read_file(file_path: Path) -> pd.DataFrame:
    if not file_path.exists() or not file_path.is_file():
        raise ValueError(f"Archivo no existe: {file_path}")

    logger.info(f"Leyendo archivo de pagos BCP: {file_path}")
    suffix = file_path.suffix.lower()
    if suffix in {".xlsx", ".xls"}:
        df = pd.read_excel(file_path, dtype=str)
    elif suffix in {".csv", ".txt"}:
        df = pd.read_csv(file_path, dtype=str)
    else:
        raise ValueError(f"Formato no soportado: {file_path.name}. Use .xlsx/.csv")

    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.lower()
        .str.replace("\u00a0", " ")
    )

    _validate_headers_required(df)
    logger.info(
        "Archivo leído correctamente: "
        f"filas={len(df)} columnas={len(df.columns)} formato={suffix}"
    )
    return df


def _get_unique_codmes(df: pd.DataFrame) -> list[str]:
    if "codmes" not in df.columns:
        raise ValueError("No existe columna codmes")

    codmes_values = df["codmes"].dropna().astype(str).str.strip().tolist()
    codmes_values = [c for c in codmes_values if c]
    unique_codmes = list(dict.fromkeys(codmes_values))

    if not unique_codmes:
        raise ValueError("No se encontró codmes en el archivo")

    logger.info(
        "Codmes detectados en el archivo: "
        f"total={len(unique_codmes)} valores={unique_codmes}"
    )
    return unique_codmes


def _ensure_single_codmes(df: pd.DataFrame) -> str:
    codmes_values = _get_unique_codmes(df)
    if len(codmes_values) != 1:
        raise ValueError(
            f"Se esperaba un solo codmes por archivo y se encontraron: {codmes_values}"
        )
    logger.info(f"Codmes único validado para archivo: {codmes_values[0]}")
    return codmes_values[0]


def _group_by_codmes_and_process(df: pd.DataFrame) -> list:
    """Agrupa datos por codmes y devuelve lista de (codmes, df_grupo) para procesar individualmente"""
    if "codmes" not in df.columns:
        raise ValueError("No existe columna codmes")

    codmes_values = df["codmes"].dropna().astype(str).str.strip().unique().tolist()
    codmes_values = [c for c in codmes_values if c]

    if not codmes_values:
        raise ValueError("No se encontró codmes en el archivo")
    
    logger.info(f"Se detectaron {len(codmes_values)} codmes únicos: {codmes_values}")
    
    grupos = []
    for codmes in codmes_values:
        # Filtrar datos para este codmes
        df_codmes = df[df["codmes"] == codmes].copy()
        
        grupos.append((codmes, df_codmes))
        logger.info(f"Grupo creado para codmes {codmes}: {len(df_codmes)} filas")
    
    return grupos


def _save_source_file(file_path: Path, df: pd.DataFrame) -> Path:
    suffix = file_path.suffix.lower()
    output_path = file_path

    if suffix in {".xlsx", ".xls"}:
        if suffix == ".xls":
            output_path = file_path.with_suffix(".xlsx")
            logger.warning(
                f"El archivo {file_path.name} es .xls y se guardará como {output_path.name}"
            )
        df.to_excel(output_path, index=False)
    elif suffix in {".csv", ".txt"}:
        df.to_csv(output_path, index=False, encoding="utf-8-sig")
    else:
        raise ValueError(f"Formato no soportado para guardar: {file_path.name}")

    logger.info(
        "Archivo fuente actualizado con datos enriquecidos: "
        f"ruta={output_path} filas={len(df)} columnas={len(df.columns)}"
    )
    return output_path


def _get_reporte_pagos_bcp_asesor(codmes_values: list[str]) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for codmes in codmes_values:
        logger.info(f"Consultando reporte de pagos banco para codmes={codmes}")
        df_reporte = get_pago_bcp(codmes)
        logger.info(
            "Resultado del reporte de pagos banco: "
            f"codmes={codmes} filas={len(df_reporte)} columnas={len(df_reporte.columns)}"
        )
        if df_reporte.empty:
            logger.warning(f"No se encontraron datos de reporte para codmes={codmes}")
            continue
        frames.append(df_reporte)

    if not frames:
        return pd.DataFrame()

    reporte = pd.concat(frames, ignore_index=True)
    reporte = reporte.copy()

    required_cols = [
        "codmes",
        "cuenta",
        "CARTERA",
        "rcc",
        "producto_asignacion",
        "Nombre_asesor",
        "Supervisor",
        "Jefatura",
        "reclutamiento",
    ]
    missing = [c for c in required_cols if c not in reporte.columns]
    if missing:
        raise ValueError(f"Faltan columnas en el reporte de pagos banco: {missing}")

    reporte["codmes"] = reporte["codmes"].astype(str).str.strip()
    reporte["cuenta"] = reporte["cuenta"].astype(str).str.strip()
    reporte = reporte.drop_duplicates(subset=["codmes", "cuenta"], keep="last")
    logger.info(
        "Reporte consolidado de pagos banco preparado para cruce: "
        f"filas={len(reporte)} codmeses={codmes_values}"
    )

    reporte = reporte.rename(
        columns={
            "producto_asignacion": "PRODUCTORBP",
            "Nombre_asesor": "asesor_pdp",
            "Supervisor": "supervisor",
            "Jefatura": "jefatura",
            "reclutamiento": "RECLUTAMIENTO",
        }
    )

    return reporte[
        [
            "codmes",
            "cuenta",
            "CARTERA",
            "rcc",
            "PRODUCTORBP",
            "asesor_pdp",
            "supervisor",
            "jefatura",
            "RECLUTAMIENTO",
        ]
    ]


def _enrich_source_df(df: pd.DataFrame) -> pd.DataFrame:
    df_out = df.copy()
    codmes_values = _get_unique_codmes(df_out)
    reporte = _get_reporte_pagos_bcp_asesor(codmes_values)

    if reporte.empty:
        logger.warning("No hubo datos del reporte para enriquecer el archivo fuente")
        for col in [
            "CARTERA",
            "rcc",
            "PRODUCTORBP",
            "asesor_pdp",
            "supervisor",
            "jefatura",
            "RECLUTAMIENTO",
        ]:
            if col not in df_out.columns:
                df_out[col] = pd.NA
        return df_out

    logger.info(
        "Iniciando cruce para enriquecer archivo fuente: "
        f"filas_origen={len(df_out)} filas_reporte={len(reporte)}"
    )
    df_out["codmes"] = df_out["codmes"].astype(str).str.strip()
    df_out["codcuentacobranza"] = df_out["codcuentacobranza"].astype(str).str.strip()

    merged = df_out.merge(
        reporte,
        how="left",
        left_on=["codmes", "codcuentacobranza"],
        right_on=["codmes", "cuenta"],
    )

    merged = merged.drop(columns=["cuenta"])
    matched_rows = int(merged["CARTERA"].notna().sum()) if "CARTERA" in merged.columns else 0
    logger.info(
        "Cruce finalizado: "
        f"filas_resultado={len(merged)} filas_con_match={matched_rows} "
        f"filas_sin_match={len(merged) - matched_rows}"
    )
    return merged


def _transform_pago_bcp(df_in: pd.DataFrame) -> pd.DataFrame:
    df = df_in.copy()

    df["fecdia"] = pd.to_datetime(df["fecdia"], errors="coerce")

    out = pd.DataFrame(
        {
            "codmes": df["codmes"].astype(str),
            "codcuentacobranza": df["codcuentacobranza"],
            "tipocartera": "Castigo",
            "dessubtipo": "Normal",
            "canalgestion": "Castigo Externo BCP",
            "desproductorbp": df["desproductorbm"],
            "desgrupoproductorbp": pd.NA,
            "codclavecic": pd.NA,
            "idccliente": df["idccliente"],
            "desnomcliente": pd.NA,
            "desdistrito": pd.NA,
            "desmatriz": pd.NA,
            "fecdiapago": df["fecdia"].dt.date,
            "moneda": df["moneda"],
            "desregion": pd.NA,
            "desoutsourcing": pd.NA,
            "antiguedad": pd.NA,
            "desrangdt": pd.NA,
            "mtopagefescsol": df["mtopagosol"],
            "mtopagefescdol": df["mtopagodol"],
            "dia": df["fecdia"].dt.day,
            "playbook": df["desgrupofuncionalactual"],
        }
    )

    return out


def _transform_pagos_estudio(df_in: pd.DataFrame) -> pd.DataFrame:
    df = df_in.copy()
    df["fecdia"] = pd.to_datetime(df["fecdia"], errors="coerce")

    out = pd.DataFrame(
        {
            "COD_MES": df["codmes"].astype(str),
            "DIA": df["fecdia"].dt.day,
            "FECHADIAPAGO": df["fecdia"].dt.date,
            "EMPRESA": "BCP",
            "TIPO_CARTERA": "Castigo",
            "CARTERA": "PERSONAS",
            "TIPO_CANAL": "PERSONAS",
            "DNI": df["idccliente"],
            "CUENTA": df["codcuentacobranza"],
            "MONEDA": df["moneda"],
            "PAGO_SOL": df["mtopagosol"],
            "PAGO_DOL": df["mtopagodol"],
            "idcartera": pd.NA,
            "idcliente": pd.NA,
            "PAGO_SOL_TOTAL": pd.NA,
            "PAGO_DOL_TOTAL": pd.NA,
        }
    )

    return out


def load_pagos_bcp_from_file(file_path: str | Path) -> PagosBCPResult:
    file_path = Path(file_path)
    logger.info(f"Iniciando carga individual de pagos BCP: {file_path}")
    df = _read_file(file_path)

    codmes = _ensure_single_codmes(df)
    logger.info(
        "Preparando transformaciones e inserción: "
        f"archivo={file_path.name} codmes={codmes} filas={len(df)}"
    )

    df_pago_bcp = _transform_pago_bcp(df)
    df_estudio = _transform_pagos_estudio(df)

    logger.info(
        "Eliminando datos previos para garantizar idempotencia: "
        f"codmes={codmes}"
    )
    delete_pagos_bcp_por_codmes(codmes)

    logger.info(
        "Insertando data transformada en base de datos: "
        f"pago_bcp_filas={len(df_pago_bcp)} estudio_filas={len(df_estudio)}"
    )
    ins1 = insert_pago_bcp(df_pago_bcp)
    ins2 = insert_pagos_estudio_martinez(df_estudio)
    logger.info(
        "Inserciones completadas: "
        f"pago_bcp_insertadas={ins1} estudio_insertadas={ins2}"
    )

    df_enriquecido = _enrich_source_df(df)
    logger.info(
        "Guardando archivo original enriquecido luego de la inserción: "
        f"archivo={file_path.name}"
    )
    _save_source_file(file_path, df_enriquecido)
    logger.info(
        "Carga individual finalizada correctamente: "
        f"archivo={file_path.name} codmes={codmes}"
    )

    return PagosBCPResult(
        codmes=codmes,
        archivos_procesados=1,
        total_filas=len(df_enriquecido),
        delete_ok=True,
        insertadas_pago_bcp=ins1,
        insertadas_pagos_estudio=ins2,
    )


def load_pagos_bcp_from_folder(folder_path: str | Path) -> PagosBCPResult:
    folder = Path(folder_path)
    if not folder.exists() or not folder.is_dir():
        raise ValueError(f"La ruta no es una carpeta válida: {folder}")

    logger.info(f"Iniciando carga masiva de pagos BCP en carpeta: {folder}")
    files: list[Path] = []
    for ext in ("*.xlsx", "*.xls", "*.csv", "*.txt"):
        files.extend(sorted(folder.glob(ext)))

    # Remover temporales y duplicados manteniendo orden
    seen: set[str] = set()
    filtered: list[Path] = []
    for p in files:
        if p.name.startswith("~$"):
            continue
        key = str(p.resolve()).lower()
        if key in seen:
            continue
        seen.add(key)
        filtered.append(p)
    files = filtered
    if not files:
        raise ValueError(f"No se encontraron archivos de pagos BCP en: {folder}")

    logger.info(f"Encontrados {len(files)} archivos en {folder}")

    files_data: list[tuple[Path, pd.DataFrame]] = []
    for file_path in files:
        try:
            logger.info(f"Leyendo: {file_path.name}")
            df = _read_file(file_path)
            files_data.append((file_path, df))
        except Exception as e:
            logger.error(f"Error leyendo {file_path.name}: {e}")
            continue

    if not files_data:
        raise ValueError("No se pudo leer ningún archivo correctamente")

    dfs = [df for _, df in files_data]
    df_all = pd.concat(dfs, ignore_index=True)
    logger.info(
        "Concatenación completada: "
        f"archivos={len(dfs)} filas_totales={len(df_all)} columnas={len(df_all.columns)}"
    )
    
    # Agrupar por codmes y procesar cada grupo
    grupos_codmes = _group_by_codmes_and_process(df_all)
    
    total_insertadas_pago_bcp = 0
    total_insertadas_estudio = 0
    codmes_procesados = []
    
    for codmes, df_codmes in grupos_codmes:
        logger.info(
            "Procesando grupo de codmes: "
            f"codmes={codmes} filas={len(df_codmes)}"
        )
        
        # Transformar datos para este codmes
        df_pago_bcp = _transform_pago_bcp(df_codmes)
        df_estudio = _transform_pagos_estudio(df_codmes)
        
        # Borrar registros existentes para este codmes (idempotencia)
        delete_pagos_bcp_por_codmes(codmes)
        
        # Insertar en base de datos
        insertadas_pago_bcp_grupo = insert_pago_bcp(df_pago_bcp)
        insertadas_estudio_grupo = insert_pagos_estudio_martinez(df_estudio)
        
        total_insertadas_pago_bcp += insertadas_pago_bcp_grupo
        total_insertadas_estudio += insertadas_estudio_grupo
        codmes_procesados.append(codmes)
        
        logger.info(
            "Codmes completado: "
            f"codmes={codmes} pago_bcp_insertadas={insertadas_pago_bcp_grupo} "
            f"estudio_insertadas={insertadas_estudio_grupo}"
        )

    for file_path, df_original in files_data:
        try:
            logger.info(
                "Enriqueciendo y actualizando archivo fuente luego de inserciones: "
                f"archivo={file_path.name} filas={len(df_original)}"
            )
            df_enriquecido = _enrich_source_df(df_original)
            _save_source_file(file_path, df_enriquecido)
        except Exception as e:
            logger.error(f"No se pudo actualizar el archivo fuente {file_path.name}: {e}")
            raise
    
    logger.info(
        "Proceso masivo completado: "
        f"codmeses={codmes_procesados} "
        f"pago_bcp_insertadas={total_insertadas_pago_bcp} "
        f"estudio_insertadas={total_insertadas_estudio} "
        f"archivos_procesados={len(files_data)}"
    )
    
    return PagosBCPResult(
        codmes=",".join(codmes_procesados),  # Múltiples codmes separados por coma
        archivos_procesados=len(files_data),
        total_filas=len(df_all),
        delete_ok=True,
        insertadas_pago_bcp=total_insertadas_pago_bcp,
        insertadas_pagos_estudio=total_insertadas_estudio,
    )


def load_pagos_bcp_interactive(file_path: str | None = None, folder_path: str | None = None) -> PagosBCPResult:
    if file_path:
        return load_pagos_bcp_from_file(file_path)

    if folder_path:
        return load_pagos_bcp_from_folder(folder_path)

    default_folder = settings.DATA_DIR / "input" / "pagos_bcp"
    return load_pagos_bcp_from_folder(default_folder)
