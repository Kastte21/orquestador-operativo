from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd

from config import settings
from database import repository_sms as repo
from utils.logger_setup import get_logger

logger = get_logger("ETLSMS")


@dataclass(frozen=True)
class SMSResult:
    folder: str
    archivos: list[str]
    filas: int
    insertadas: int
    fecha_inicio: str | None
    fecha_fin: str | None


def _list_excel_files(folder: Path) -> list[Path]:
    if not folder.exists():
        return []

    files: list[Path] = []
    for p in folder.iterdir():
        if not p.is_file():
            continue
        if p.name.startswith("~$"):
            continue
        if p.suffix.lower() not in {".xlsx", ".xls"}:
            continue
        files.append(p)
    return sorted(files)


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df2 = df.copy()
    df2.columns = [str(c).strip().lower() for c in df2.columns]
    return df2

#NOTE: mapear más adelante
def _map_operador(value: str | None) -> str:
    s = str(value or "").strip().upper()

    if "MOVISTAR" in s:
        return "movistar"
    if "CLARO" in s:
        return "claro"
    if "ENTEL" in s:
        return "entel"
    if "INCACEL" in s:
        return "incacel"
    if "GUINEA MOBILE" in s:
        return "guinea"
    if s == "UNDEFINED" or s == "":
        return "indefinido"
    return "indefinido"


def _clean_telefono(series: pd.Series) -> pd.Series:
    s = series.astype("string").str.strip()
    s = s.str.replace(r"\D+", "", regex=True)
    s = s.str[-9:]
    return s


def _parse_fecha_envio(series: pd.Series) -> pd.Series:
    s = series.astype("string").str.strip()

    # Caso 1: serial Excel (días desde 1899-12-30)
    num = pd.to_numeric(s, errors="coerce")
    mask_excel = num.notna() & (num > 20000) & (num < 90000)

    out = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")

    if mask_excel.any():
        out.loc[mask_excel] = pd.to_datetime(num.loc[mask_excel], unit="D", origin="1899-12-30", errors="coerce")

    # Caso 2: fechas como texto. Usamos dayfirst=True para formato típico en ES (dd/mm/yyyy).
    mask_text = ~mask_excel
    if mask_text.any():
        out.loc[mask_text] = pd.to_datetime(
            s.loc[mask_text],
            errors="coerce",
            dayfirst=True,
        )

    return out


def process_sms(folder_path: str | None = None) -> SMSResult:
    folder = Path(folder_path) if folder_path else (settings.DATA_DIR / "input" / "sms")
    files = _list_excel_files(folder)

    if not files:
        raise FileNotFoundError(f"No se detectaron archivos Excel en {folder}")

    logger.info(f"Leyendo archivos SMS desde: {folder}")

    dfs: list[pd.DataFrame] = []
    archivos_ok: list[Path] = []
    archivos_error: list[tuple[Path, str]] = []
    for p in files:
        logger.info(f"Leyendo: {p.name}")
        try:
            df_raw = pd.read_excel(p, dtype=str)
            df_raw = _normalize_columns(df_raw)
            dfs.append(df_raw)
            archivos_ok.append(p)
        except KeyError as e:
            msg = str(e)
            archivos_error.append((p, msg))
            logger.error(
                f"No se pudo leer Excel '{p.name}': {msg}. "
                "Sugerencia: abrir el archivo en Excel y 'Guardar como' .xlsx nuevamente, o re-descargarlo."
            )
            continue
        except Exception as e:
            msg = f"{type(e).__name__}: {e}"
            archivos_error.append((p, msg))
            logger.error(f"No se pudo leer Excel '{p.name}': {msg}")
            continue

    if not dfs:
        detalle = "; ".join([f"{p.name} -> {err}" for p, err in archivos_error])
        raise ValueError(f"No se pudo leer ningún Excel de SMS en {folder}. Detalle: {detalle}")

    df_all = pd.concat(dfs, ignore_index=True) if dfs else pd.DataFrame()
    if df_all.empty:
        return SMSResult(
            folder=str(folder),
            archivos=[str(p) for p in archivos_ok],
            filas=0,
            insertadas=0,
            fecha_inicio=None,
            fecha_fin=None,
        )

    # Columnas de interés según el usuario
    ren = {}
    if "telefono" not in df_all.columns:
        for cand in ["celular", "telefono", "teléfono"]:
            if cand in df_all.columns:
                ren[cand] = "telefono"
                break

    if "fecha_envio" not in df_all.columns:
        for cand in ["fecha envío", "fecha envio", "fecha_envio", "fecha de envío", "fecha de envio"]:
            if cand in df_all.columns:
                ren[cand] = "fecha_envio"
                break

    if "estado" not in df_all.columns:
        for cand in ["estado"]:
            if cand in df_all.columns:
                ren[cand] = "estado"
                break

    if "operador" not in df_all.columns:
        for cand in ["operador"]:
            if cand in df_all.columns:
                ren[cand] = "operador"
                break

    if ren:
        df_all = df_all.rename(columns=ren)

    required = ["telefono", "fecha_envio", "estado", "operador"]
    missing = [c for c in required if c not in df_all.columns]
    if missing:
        raise ValueError(f"Faltan columnas en SMS: {missing}. Columnas detectadas: {list(df_all.columns)}")

    df = pd.DataFrame(
        {
            "telefono": _clean_telefono(df_all["telefono"]),
            "fecha_envio": _parse_fecha_envio(df_all["fecha_envio"]),
            "estado": df_all["estado"].astype("string").str.strip(),
            "operador": df_all["operador"].apply(_map_operador).astype("string"),
        }
    )

    # Limpiar filas inválidas
    df = df[df["telefono"].notna() & (df["telefono"] != "")].copy()
    df = df[df["telefono"].astype("string").str.len() == 9].copy()
    df = df[df["fecha_envio"].notna()].copy()

    if df.empty:
        logger.warning("SMS: luego de limpiar teléfono/fecha_envio no quedan filas")
        return SMSResult(
            folder=str(folder),
            archivos=[str(p) for p in archivos_ok],
            filas=0,
            insertadas=0,
            fecha_inicio=None,
            fecha_fin=None,
        )

    # Normalizar longitud telefono a 9 dígitos (RIGHT(telefono, 9))
    df["telefono"] = df["telefono"].astype("string").str[-9:]

    # Idempotencia: borrar por rango de fecha_envio a cargar
    fecha_inicio = df["fecha_envio"].min()
    fecha_fin = df["fecha_envio"].max()

    fecha_inicio_str = fecha_inicio.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(fecha_inicio) else None
    fecha_fin_str = fecha_fin.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(fecha_fin) else None

    repo.truncate_sms()

    insertadas = repo.insert_sms(df)

    return SMSResult(
        folder=str(folder),
        archivos=[str(p) for p in archivos_ok],
        filas=int(len(df)),
        insertadas=int(insertadas),
        fecha_inicio=fecha_inicio_str,
        fecha_fin=fecha_fin_str,
    )
