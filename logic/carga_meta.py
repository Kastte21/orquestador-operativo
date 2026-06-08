from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from config import settings
from database.repository_meta import delete_metas_timing_por_periodo, insert_metas_timing
from utils.logger_setup import get_logger

logger = get_logger("CargaMeta")


TABLE_COLUMNS = [
    "periodo",
    "Dia",
    "Día",
    "semana",
    "Timing_Pago",
    "Pago_esperado",
    "TimingCD",
    "CD_esperado",
    "TimingCoberturaHumana",
    "CobHum_esperado",
    "TimingIntensidadHumana",
    "IntHum_esperado",
    "Timingcierre",
    "TimingTicket",
    "TimmingCalidad",
]

COLUMN_ALIASES = {
    "periodo": "periodo",
    "dia": "Dia",
    "día": "Día",
    "semana": "semana",
    "timing_pago": "Timing_Pago",
    "pago_esperado": "Pago_esperado",
    "timingcd": "TimingCD",
    "cd_esperado": "CD_esperado",
    "timingcoberturahumana": "TimingCoberturaHumana",
    "cobhum_esperado": "CobHum_esperado",
    "timingintensidadhumana": "TimingIntensidadHumana",
    "inthum_esperado": "IntHum_esperado",
    "timingcierre": "Timingcierre",
    "timingticket": "TimingTicket",
    "timmingcalidad": "TimmingCalidad",
}

DECIMAL_COLUMNS = [
    "Timing_Pago",
    "Pago_esperado",
    "TimingCD",
    "CD_esperado",
    "TimingCoberturaHumana",
    "CobHum_esperado",
    "TimingIntensidadHumana",
    "IntHum_esperado",
    "Timingcierre",
    "TimingTicket",
    "TimmingCalidad",
]
INT_COLUMNS = ["Dia"]


@dataclass(frozen=True)
class CargaMetaResult:
    periodo: str
    archivos_procesados: int
    total_filas: int
    insertadas: int


def resolve_periodo(periodo: str | None = None, fecha: str | None = None) -> str:
    if periodo is not None and str(periodo).strip():
        periodo_str = str(periodo).strip()
        if len(periodo_str) != 6 or not periodo_str.isdigit():
            raise ValueError(f"Periodo invalido: {periodo_str}. Use formato YYYYMM")
        month = int(periodo_str[4:6])
        if not 1 <= month <= 12:
            raise ValueError(f"Mes invalido en periodo={periodo_str}")
        return periodo_str

    if fecha is not None and str(fecha).strip():
        dt = datetime.strptime(str(fecha).strip(), "%Y-%m-%d").date()
    else:
        dt = date.today()

    return dt.strftime("%Y%m")


def _normalize_header(value: object) -> str:
    return str(value).strip().replace("\u00a0", " ").lower()


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    rename_map = {}
    for col in df.columns:
        normalized = _normalize_header(col)
        if normalized in COLUMN_ALIASES:
            rename_map[col] = COLUMN_ALIASES[normalized]
    return df.rename(columns=rename_map)


def _prepare_df(df: pd.DataFrame, periodo: str, file_name: str) -> pd.DataFrame:
    df = _normalize_columns(df)

    missing = [c for c in TABLE_COLUMNS if c != "periodo" and c not in df.columns]
    if missing:
        logger.info(f"{file_name}: columnas faltantes se cargaran como NULL: {missing}")

    extra = [c for c in df.columns if c not in TABLE_COLUMNS]
    if extra:
        logger.info(f"{file_name}: se ignoraran columnas extra: {extra}")

    for col in TABLE_COLUMNS:
        if col not in df.columns:
            df[col] = None

    df["periodo"] = periodo

    for col in DECIMAL_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    for col in INT_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    df = df[TABLE_COLUMNS].astype(object)
    return df.where(pd.notna(df), None)


def _find_timing_files(folder: Path) -> list[Path]:
    files = sorted(folder.glob("timing*.xlsx"))
    return [p for p in files if p.is_file() and not p.name.startswith("~$")]


def load_meta_from_folder(
    folder_path: str | Path,
    periodo: str | None = None,
    fecha: str | None = None,
) -> CargaMetaResult:
    folder = Path(folder_path)
    if not folder.exists() or not folder.is_dir():
        raise ValueError(f"La ruta no es una carpeta valida: {folder}")

    periodo_str = resolve_periodo(periodo=periodo, fecha=fecha)
    files = _find_timing_files(folder)

    logger.info(f"Archivos timing detectados: periodo={periodo_str} archivos={len(files)}")

    dfs = []
    for file_path in files:
        logger.info(f"Leyendo archivo de meta: {file_path.name}")
        df_raw = pd.read_excel(file_path, dtype=str)
        df = _prepare_df(df_raw, periodo=periodo_str, file_name=file_path.name)
        dfs.append(df)
        logger.info(f"Leidas {len(df)} filas de {file_path.name}")

    if not dfs:
        logger.info("No se encontraron archivos timing*.xlsx; no se carga meta_avance_IO")
        return CargaMetaResult(periodo=periodo_str, archivos_procesados=0, total_filas=0, insertadas=0)

    df_all = pd.concat(dfs, ignore_index=True)
    delete_metas_timing_por_periodo(periodo_str)
    insertadas = insert_metas_timing(df_all)

    return CargaMetaResult(
        periodo=periodo_str,
        archivos_procesados=len(files),
        total_filas=int(len(df_all)),
        insertadas=int(insertadas),
    )


def load_meta_interactive(periodo: str | None = None, fecha: str | None = None) -> CargaMetaResult:
    ruta = settings.DATA_DIR / "input" / "meta"
    return load_meta_from_folder(ruta, periodo=periodo, fecha=fecha)
