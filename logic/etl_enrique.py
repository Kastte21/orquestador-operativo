from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd

from config import settings
from database import repository_enrique as repo
from utils.logger_setup import get_logger

logger = get_logger("ETLEnrique")


@dataclass(frozen=True)
class EnriqueResult:
    modo: str
    archivo_excel: str
    carpeta_salida: str
    filas: int
    archivos_csv: list[str]


def _clean_str_series(s: pd.Series) -> pd.Series:
    s2 = s.astype("string").str.strip()
    s2 = s2.str.replace(r"\.0$", "", regex=True)
    return s2


def _export_doc_chunks_to_csv(
    doc_series: pd.Series,
    output_dir: Path,
    chunk_size: int = 20000,
    prefix: str = "dni_",
) -> list[str]:
    output_dir.mkdir(parents=True, exist_ok=True)

    doc = _clean_str_series(doc_series)
    doc = doc[doc.notna() & (doc != "")]

    archivos: list[str] = []
    total = int(len(doc))
    if total == 0:
        return archivos

    for start in range(0, total, chunk_size):
        end = min(start + chunk_size, total)
        chunk = doc.iloc[start:end]

        idx = start // chunk_size + 1
        nombre = f"{prefix}{idx:03d}.csv"
        path = output_dir / nombre

        # Sin encabezado, una sola columna
        chunk.to_frame().to_csv(path, index=False, header=False, encoding="utf-8-sig")
        archivos.append(str(path))

    return archivos


def process_enriq(modo: str) -> EnriqueResult:
    modo_key = str(modo or "").strip().lower()
    if modo_key not in {"inicio", "semanal"}:
        raise ValueError("modo inválido. Use 'inicio' o 'semanal'")

    logger.info("=" * 80)
    logger.info(f"INICIANDO ENRIQUECIMIENTO: modo={modo_key}")
    logger.info("=" * 80)

    if modo_key == "inicio":
        df = repo.get_enriq_inicio_mes()
    else:
        df = repo.get_enriq_semanal()

    if df is None or df.empty:
        raise RuntimeError(f"Consulta enriq ({modo_key}) no devolvió filas")

    # Forzar tipos de texto
    for c in ["dni", "doc", "codmes"]:
        if c in df.columns:
            df[c] = _clean_str_series(df[c])

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = settings.PROCESSED_DATA_DIR / "enriq" / modo_key
    output_dir.mkdir(parents=True, exist_ok=True)

    archivo_excel = output_dir / f"enriq_{modo_key}_{ts}.xlsx"
    df.to_excel(archivo_excel, index=False, sheet_name="data")
    logger.info(f"Excel generado: {archivo_excel}")

    if "doc" not in df.columns:
        raise ValueError("No existe la columna 'doc' en el resultado para generar CSV")

    archivos_csv = _export_doc_chunks_to_csv(df["doc"], output_dir=output_dir)
    logger.info(f"CSV generados: {len(archivos_csv)}")

    return EnriqueResult(
        modo=modo_key,
        archivo_excel=str(archivo_excel),
        carpeta_salida=str(output_dir),
        filas=int(len(df)),
        archivos_csv=archivos_csv,
    )
