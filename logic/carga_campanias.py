from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
import unicodedata

import pandas as pd

from config import settings
from database.repository_campanias import (
    delete_campanias_especial_por_periodo,
    delete_campanias_por_periodo,
    insert_campanias,
    insert_campanias_especial,
)
from utils.logger_setup import get_logger

logger = get_logger("CargaCampanias")


TABLE_COLUMNS = [
    "PERIODO",
    "IDCCLIENTE",
    "CLIENTE",
    "CODCUENTACOBRANZA",
    "PRODUCTO",
    "MESES_CASTIGO_CLI",
    "DEUDATOTALSOL",
    "TIPO_CLI_2",
    "CAJAS",
    "GRUPO",
    "DCTO_REG",
    "PLAZO_REG",
    "DCTO_SUB",
    "DCTO_GER",
]

DECIMAL_COLUMNS = ["DEUDATOTALSOL", "DCTO_REG", "DCTO_SUB", "DCTO_GER"]
INT_COLUMNS = ["PLAZO_REG"]


@dataclass(frozen=True)
class CargaCampaniasResult:
    periodo: str
    archivos_normales: int
    archivos_especiales: int
    filas_normales: int
    filas_especiales: int
    insertadas_normales: int
    insertadas_especiales: int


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


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.upper()
        .str.replace("\u00a0", " ", regex=False)
    )
    return df


def _validate_columns(df: pd.DataFrame, file_name: str) -> None:
    missing = [c for c in TABLE_COLUMNS if c != "PERIODO" and c not in df.columns]
    if missing:
        logger.info(f"{file_name}: columnas faltantes se cargaran como NULL: {missing}")

    extra = [c for c in df.columns if c not in TABLE_COLUMNS]
    if extra:
        logger.info(f"{file_name}: se ignoraran columnas extra: {extra}")


def _prepare_df(df: pd.DataFrame, periodo: str, file_name: str) -> pd.DataFrame:
    df = _normalize_columns(df)
    _validate_columns(df, file_name)

    for col in TABLE_COLUMNS:
        if col not in df.columns:
            df[col] = None

    df["PERIODO"] = periodo

    for col in DECIMAL_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    for col in INT_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    df = df[TABLE_COLUMNS].astype(object)
    return df.where(pd.notna(df), None)


def _read_campaign_files(files: list[Path], periodo: str) -> pd.DataFrame:
    dfs = []
    for file_path in files:
        logger.info(f"Leyendo archivo de campania: {file_path.name}")
        df_raw = pd.read_excel(file_path, dtype=str)
        df = _prepare_df(df_raw, periodo=periodo, file_name=file_path.name)
        dfs.append(df)
        logger.info(f"Leidas {len(df)} filas de {file_path.name}")

    if not dfs:
        return pd.DataFrame(columns=TABLE_COLUMNS)

    return pd.concat(dfs, ignore_index=True)


def _normalize_file_name(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch)).lower()


def _find_campaign_files(folder: Path, campaign_type: str) -> list[Path]:
    expected_prefix = f"basecampana{campaign_type.lower()}"
    files = []
    for path in folder.glob("*.xlsx"):
        if not path.is_file() or path.name.startswith("~$"):
            continue
        if _normalize_file_name(path.name).startswith(expected_prefix):
            files.append(path)
    return sorted(files)


def load_campanias_from_folder(
    folder_path: str | Path,
    periodo: str | None = None,
    fecha: str | None = None,
) -> CargaCampaniasResult:
    folder = Path(folder_path)
    if not folder.exists() or not folder.is_dir():
        raise ValueError(f"La ruta no es una carpeta valida: {folder}")

    periodo_str = resolve_periodo(periodo=periodo, fecha=fecha)
    normal_files = _find_campaign_files(folder, "normal")
    special_files = _find_campaign_files(folder, "especial")

    logger.info(
        "Archivos de campania detectados: "
        f"periodo={periodo_str} normales={len(normal_files)} especiales={len(special_files)}"
    )

    df_normal = _read_campaign_files(normal_files, periodo_str)
    df_special = _read_campaign_files(special_files, periodo_str)

    insertadas_normales = 0
    insertadas_especiales = 0

    if not df_normal.empty:
        delete_campanias_por_periodo(periodo_str)
        insertadas_normales = insert_campanias(df_normal)
    else:
        logger.info("No se encontraron archivos BaseCampañaNormal*.xlsx; no se carga campania")

    if not df_special.empty:
        delete_campanias_especial_por_periodo(periodo_str)
        insertadas_especiales = insert_campanias_especial(df_special)
    else:
        logger.info("No se encontraron archivos BaseCampañaEspecial*.xlsx; no se carga campania_actualizada")

    return CargaCampaniasResult(
        periodo=periodo_str,
        archivos_normales=len(normal_files),
        archivos_especiales=len(special_files),
        filas_normales=int(len(df_normal)),
        filas_especiales=int(len(df_special)),
        insertadas_normales=int(insertadas_normales),
        insertadas_especiales=int(insertadas_especiales),
    )


def load_campanias_interactive(periodo: str | None = None, fecha: str | None = None) -> CargaCampaniasResult:
    ruta = settings.DATA_DIR / "input" / "campanias"
    return load_campanias_from_folder(ruta, periodo=periodo, fecha=fecha)
