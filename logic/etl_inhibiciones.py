from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd

from config import settings
from database import repository_inhibiciones as repo
from utils.logger_setup import get_logger

logger = get_logger("ETLInhibiciones")


@dataclass(frozen=True)
class InhibicionesResult:
    archivos_detectados: dict[str, list[str]]
    filas: dict[str, int]
    archivo_excel_no_coinciden: str | None
    update_rowcount: int


def _list_files(folder: Path) -> tuple[list[Path], list[Path]]:
    if not folder.exists() or not folder.is_dir():
        return [], []

    excels = sorted(folder.glob("ReporteInhibiciones_*.xlsx"))
    csvs = sorted(folder.glob("BlackList_*.csv"))

    # Ignorar temporales de Excel
    excels = [p for p in excels if p.is_file() and not p.name.startswith("~$")]
    csvs = [p for p in csvs if p.is_file()]

    return excels, csvs


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df2 = df.copy()
    df2.columns = [str(c).strip().lower() for c in df2.columns]
    return df2


def _clean_id_like_series(s: pd.Series) -> pd.Series:
    s2 = s.astype("string")
    s2 = s2.str.strip()
    s2 = s2.str.replace(r"\\.0$", "", regex=True)
    return s2


def _read_inhibiciones_excel(path: Path) -> pd.DataFrame:
    df = pd.read_excel(path, dtype=str)
    df = _normalize_columns(df)

    # Columnas esperadas: NUMERO / IDCCLIENTE
    if "numero" not in df.columns:
        for cand in ["número", "telefono", "teléfono", "num"]:
            if cand in df.columns:
                df = df.rename(columns={cand: "numero"})
                break

    if "idccliente" not in df.columns:
        for cand in ["idc", "documento", "dni"]:
            if cand in df.columns:
                df = df.rename(columns={cand: "idccliente"})
                break

    missing = [c for c in ["numero", "idccliente"] if c not in df.columns]
    if missing:
        raise ValueError(f"Faltan columnas en {path.name}: {missing}. Columnas={df.columns.tolist()}")

    out = df[["numero", "idccliente"]].copy()
    out["numero"] = _clean_id_like_series(out["numero"])
    out["idccliente"] = _clean_id_like_series(out["idccliente"])

    out = out[out["numero"].notna() & (out["numero"] != "")]
    out = out[out["idccliente"].notna() & (out["idccliente"] != "")]

    return out


def _read_blacklist_csv(path: Path) -> pd.DataFrame:
    try:
        df = pd.read_csv(path, sep=",", dtype=str)
    except Exception:
        df = pd.read_csv(path, sep=";", dtype=str)
    df = _normalize_columns(df)

    # Caso 1: Columna única "telefono/documento" (o similar)
    key_col = None
    for cand in ["telefono/documento", "telefono_documento", "telefono doc", "telefono-doc", "teléfono/documento"]:
        if cand in df.columns:
            key_col = cand
            break

    if key_col:
        s = df[key_col].astype("string").str.strip()

        # Si el archivo viene como una sola columna pero sin '/', se interpreta como solo teléfono.
        has_slash = s.str.contains("/", na=False).any()
        if has_slash:
            parts = s.str.split("/", n=1, expand=True)
            out = pd.DataFrame({"telefono": parts[0], "documento": parts[1]})
        else:
            out = pd.DataFrame({"telefono": s, "documento": pd.NA})
    else:
        # Caso 2: columnas separadas
        tel_col = None
        doc_col = None
        for cand in ["telefono", "teléfono", "numero", "número"]:
            if cand in df.columns:
                tel_col = cand
                break
        for cand in ["documento", "dni", "idccliente", "idc"]:
            if cand in df.columns:
                doc_col = cand
                break

        if not tel_col:
            raise ValueError(f"No se encontró columna telefono en {path.name}. Columnas={df.columns.tolist()}")

        out = pd.DataFrame({"telefono": df[tel_col].astype("string")})
        if doc_col:
            out["documento"] = df[doc_col].astype("string")
        else:
            out["documento"] = pd.NA

    out["telefono"] = _clean_id_like_series(out["telefono"])
    out["documento"] = _clean_id_like_series(out["documento"]) if "documento" in out.columns else pd.NA

    out = out[out["telefono"].notna() & (out["telefono"] != "")]
    out = out.drop_duplicates(subset=["telefono"], keep="first")

    return out[["telefono", "documento"]]


def process_inhibiciones(execution_dt: datetime | None = None, folder_path: str | None = None) -> InhibicionesResult:
    dt = execution_dt or datetime.now()

    folder = Path(folder_path) if folder_path else (settings.DATA_DIR / "input" / "inhibiciones")
    folder.mkdir(parents=True, exist_ok=True)
    excels, csvs = _list_files(folder)

    detected = {
        "ReporteInhibiciones": [str(p) for p in excels],
        "BlackList": [str(p) for p in csvs],
    }

    if not excels:
        raise FileNotFoundError(f"No se encontraron archivos ReporteInhibiciones_*.xlsx en {folder}")

    logger.info(f"Leyendo inhibiciones desde: {folder}")
    logger.info(f"Archivos ReporteInhibiciones encontrados: {len(excels)}")
    logger.info(f"Archivos BlackList encontrados: {len(csvs)}")

    dfs_inhib: list[pd.DataFrame] = []
    for p in excels:
        logger.info(f"Leyendo: {p.name}")
        dfs_inhib.append(_read_inhibiciones_excel(p))

    df_inhib = pd.concat(dfs_inhib, ignore_index=True).drop_duplicates(subset=["numero", "idccliente"], keep="first")

    df_black = pd.DataFrame(columns=["telefono", "documento"])
    if csvs:
        dfs_black: list[pd.DataFrame] = []
        for p in csvs:
            logger.info(f"Leyendo: {p.name}")
            dfs_black.append(_read_blacklist_csv(p))
        df_black = pd.concat(dfs_black, ignore_index=True).drop_duplicates(subset=["telefono"], keep="first")

    filas = {
        "inhibiciones": int(len(df_inhib)),
        "blacklist": int(len(df_black)),
    }

    archivo_excel_no_coinciden = None
    if not df_black.empty:
        blacklist_tel = set(df_black["telefono"].dropna().astype(str).str.strip().tolist())
        df_no_coinciden = df_inhib[~df_inhib["numero"].astype(str).isin(blacklist_tel)].copy()

        archivo_excel_no_coinciden_path = settings.PROCESSED_DATA_DIR / f"inhibiciones_no_coinciden_blacklist_{dt.strftime('%Y%m%d_%H%M%S')}.xlsx"
        df_no_coinciden.to_excel(archivo_excel_no_coinciden_path, index=False)
        archivo_excel_no_coinciden = str(archivo_excel_no_coinciden_path)

        filas["no_coinciden"] = int(len(df_no_coinciden))
        logger.info(f"Cruce completado. no_coinciden={len(df_no_coinciden)} excel={archivo_excel_no_coinciden}")
    else:
        filas["no_coinciden"] = int(len(df_inhib))
        logger.info("No se detectó BlackList. Se omite cruce y se generará UPDATE con todas las inhibiciones")

    df_update = pd.DataFrame(
        {
            "telefono": df_inhib["numero"].astype("string"),
            "IDCCLIENTE": df_inhib["idccliente"].astype("string"),
        }
    )

    update_rowcount = repo.update_telefonos_bcp_castigo_estado_reporte(df_update)

    return InhibicionesResult(
        archivos_detectados=detected,
        filas=filas,
        archivo_excel_no_coinciden=archivo_excel_no_coinciden,
        update_rowcount=update_rowcount,
    )
