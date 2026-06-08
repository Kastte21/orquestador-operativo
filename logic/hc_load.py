from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from database.repository_update_hc import get_users_ucm, insert_hc_hist, debug_insert_hc_hist
from utils.logger_setup import get_logger

logger = get_logger("HC_Load")

_NAME_REPLACEMENTS = {
    "AGUILAR APAZA EVELYN DINA": "EVELYN DINA AGUILAR APAZA",
    "MILAGROS ZEGARRA ZAMALLOA": "MILAGROS YSELA ZEGARRA ZAMALLOA",
    "LEANDRO CCAHUANTICO OROCHE": "LEANDRO HUMBERTO CCAHUANTICO OROCHE",
    "MERITXELL ROBERTINA SAICO RODRÍGUEZ": "MERITXELL ROBERTINA SAICO RODRIGUEZ",
    "ASTRID FORTUNÍC VILCA": "PRISCILA ASTRID FORTUNÍC VILCA",
}

_NAME_SUPERVISOR = {
    "MARIA MANSILLA": "MARIA JOSE MANSILLA BERNAL",
    "KAJOL ALQUEYHUAMAN": "KAJOL SOFIA ALQUEYHUAMAN PEÑA",
    "EYMIE JANICCE BEGAZO CONDORI": "EYMIE BEGAZO",
    "FABIOLA ROJAS ANDIA": "FABIOLA ROJAS",
    "MARIA JOSE MANSILLA BERNAL": "MARIA JOSE MANSILLA",
    "EDWARD JOEL VILLANUEVA CASTRO": "EDWARD VILLANUEVA",
    "KAJOL SOFIA ALQUEYHUAMAN PEÑA": "SOFIA PEÑA",
    "BARBARA ISABEL MEJIAS ORAMAS": "BARBARA MEJIAS",
    "KARLA VANESSA MONTESINOS JARA": "KARLA MONTESINOS",
    "ARTURO ARCE LOPEZ": "ARTURO ARCE",
    "CAMILA ROSADO COLQUE": "CAMILA ROSADO",
}


def _name_key(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    s = str(value)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = " ".join(s.strip().split())
    if s == "":
        return None
    return s.upper()


_NAME_REPLACEMENTS_KEYED = {
    _name_key(k): v for k, v in _NAME_REPLACEMENTS.items() if _name_key(k) is not None
}

_NAME_SUPERVISOR_KEYED = {
    _name_key(k): v for k, v in _NAME_SUPERVISOR.items() if _name_key(k) is not None
}


def _norm_spaces(value: str) -> str:
    return " ".join(str(value).strip().split())


def _safe_str(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, float) and pd.isna(value):
        return None
    s = str(value)
    if s.strip() == "" or s.strip().lower() == "nan":
        return None
    return s


def _extract_fecha_hc_from_filename(nombre_archivo: str):
    s = Path(str(nombre_archivo)).name
    m = re.search(r"(\d{2})_(\d{2})_(\d{4})", s)
    if not m:
        return None
    dd, mm, yyyy = m.group(1), m.group(2), m.group(3)
    try:
        return datetime.strptime(f"{yyyy}-{mm}-{dd}", "%Y-%m-%d").date()
    except ValueError:
        return None


def _standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    normalized = {}
    for c in df.columns:
        key = unicodedata.normalize("NFKC", str(c)).strip().lower()
        key = " ".join(key.split())
        normalized[key] = c

    def pick(*candidates: str):
        for cand in candidates:
            cand_key = " ".join(cand.strip().lower().split())
            if cand_key in normalized:
                return normalized[cand_key]
        return None

    colmap = {
        "nombre_archivo": pick("nombre_archivo", "nombre archivo", "archivo", "nombre de archivo"),
        "fecha_ingreso": pick("fecha de ingreso", "fecha_ingreso"),
        "estado_asesor": pick("estado asesor", "estado_asesor"),
        "gestion": pick("gestión", "gestion"),
        "jefatura": pick("jefatura"),
        "supervisor": pick("supervisor"),
        "tipo_gestor": pick("tipo de gestor", "tipo_gestor"),
        "dni": pick("dni"),
        "nombre": pick("nombre"),
        "nombre_ant": pick("nombre anterior", "nombre_ant"),
        "usuario_ucm": pick("usuario ucm", "usuario_ucm"),
    }

    missing = [
        k
        for k, v in colmap.items()
        if v is None and k not in {"usuario_ucm", "nombre_ant", "nombre_archivo"}
    ]
    if missing:
        raise ValueError(
            f"Faltan columnas requeridas en el Excel: {missing}. Columnas encontradas: {list(df.columns)}"
        )

    out = pd.DataFrame()
    for target, source in colmap.items():
        if source is None:
            out[target] = None
        else:
            out[target] = df[source]

    return out


def _process_hc_dataframe(df: pd.DataFrame, debug: bool = False) -> dict:
    if "fecha_hc" not in df.columns:
        df["fecha_hc"] = None
    if "nombre_archivo" in df.columns:
        df["fecha_hc"] = df["nombre_archivo"].apply(_extract_fecha_hc_from_filename)

    for col in [
        "dni",
        "nombre",
        "nombre_ant",
        "estado_asesor",
        "gestion",
        "jefatura",
        "supervisor",
        "tipo_gestor",
    ]:
        if col in df.columns:
            df[col] = df[col].apply(_safe_str)

    if "usuario_ucm" in df.columns:
        df["usuario_ucm"] = df["usuario_ucm"].apply(_safe_str)

    for col in ["nombre", "nombre_ant"]:
        df[col] = df[col].apply(lambda x: _norm_spaces(x) if x is not None else None)

    df["nombre"] = df["nombre"].apply(
        lambda x: _NAME_REPLACEMENTS_KEYED.get(_name_key(x), x) if x is not None else None
    )

    if "supervisor" in df.columns:
        df["supervisor"] = df["supervisor"].apply(
            lambda x: _NAME_SUPERVISOR_KEYED.get(_name_key(x), x) if x is not None else None
        )

    if "fecha_ingreso" in df.columns:
        df["fecha_ingreso"] = pd.to_datetime(df["fecha_ingreso"], errors="coerce").dt.date

    users = get_users_ucm()
    users = users.dropna(subset=["nombtrim"]).copy()
    users["nombtrim"] = users["nombtrim"].apply(_norm_spaces)

    df = df.merge(users, how="left", left_on="nombre", right_on="nombtrim")

    df["usuario_ucm"] = df["Usuario"].combine_first(df["usuario_ucm"])
    df["usuario_ucm"] = df["usuario_ucm"].apply(_safe_str)

    df_final = df[
        [
            "nombre_archivo",
            "fecha_hc",
            "fecha_ingreso",
            "estado_asesor",
            "gestion",
            "jefatura",
            "supervisor",
            "tipo_gestor",
            "dni",
            "nombre",
            "nombre_ant",
            "usuario_ucm",
        ]
    ].copy()

    df_final = df_final.astype(object).where(pd.notnull(df_final), None)

    try:
        inserted = insert_hc_hist(df_final)
    except Exception as e:
        if debug:
            logger.warning(f"Insert falló, ejecutando diagnóstico fila por fila. error={e}")
            debug_insert_hc_hist(df_final)
            inserted = 0
        else:
            raise

    total = len(df_final)
    con_usuario = int(df_final["usuario_ucm"].notna().sum())

    logger.info(
        f"HC cargado a sgbpo.dbo.HC_hist. filas={total}, con_usuario_ucm={con_usuario}, insertadas={inserted}"
    )

    return {
        "filas": total,
        "con_usuario_ucm": con_usuario,
        "insertadas": int(inserted),
    }


def load_hc_excel_to_db(excel_path: str, debug: bool = False) -> dict:
    excel_path = str(excel_path)
    nombre_archivo_fisico = Path(excel_path).name

    df_raw = pd.read_excel(excel_path, dtype=object)
    df = _standardize_columns(df_raw)

    if "nombre_archivo" not in df.columns:
        df["nombre_archivo"] = nombre_archivo_fisico
    else:
        df["nombre_archivo"] = df["nombre_archivo"].apply(_safe_str)
        df["nombre_archivo"] = df["nombre_archivo"].apply(
            lambda x: Path(x).name if x is not None else None
        )
        df["nombre_archivo"] = df["nombre_archivo"].fillna(nombre_archivo_fisico)

    df["fecha_hc"] = df["nombre_archivo"].apply(_extract_fecha_hc_from_filename)

    return _process_hc_dataframe(df, debug=debug)


def load_hc_interactive(debug: bool = False) -> dict:
    """Modo interactivo para HC: pide la ruta al usuario y carga archivo o carpeta."""
    ruta = input("Ingresa la ruta del archivo .xlsx o carpeta: ").strip().strip('"')
    if ruta == "":
        raise ValueError("Ruta vacía")

    p = Path(ruta)
    if p.is_dir():
        return load_hc_folder_to_db(str(p), debug=debug)
    elif p.is_file() and p.suffix.lower() == '.xlsx':
        return load_hc_excel_to_db(str(p), debug=debug)
    else:
        raise ValueError(f"La ruta '{ruta}' no es un archivo .xlsx válido ni una carpeta")


def load_hc_folder_to_db(folder_path: str, debug: bool = False) -> dict:
    folder = Path(str(folder_path))
    if not folder.exists() or not folder.is_dir():
        raise ValueError(f"La ruta no es una carpeta válida: {folder}")

    files = sorted(folder.glob("*.xlsx"))
    files = [p for p in files if not p.name.startswith("~$")]

    if not files:
        raise ValueError(f"No se encontraron .xlsx en: {folder}")

    dfs = []
    for p in files:
        df_raw = pd.read_excel(p, dtype=object)
        df_std = _standardize_columns(df_raw)

        if "nombre_archivo" not in df_std.columns:
            df_std["nombre_archivo"] = p.name
        else:
            df_std["nombre_archivo"] = df_std["nombre_archivo"].apply(_safe_str)
            df_std["nombre_archivo"] = df_std["nombre_archivo"].apply(
                lambda x: Path(x).name if x is not None else None
            )
            df_std["nombre_archivo"] = df_std["nombre_archivo"].fillna(p.name)

        df_std["fecha_hc"] = df_std["nombre_archivo"].apply(_extract_fecha_hc_from_filename)
        dfs.append(df_std)

    df_all = pd.concat(dfs, ignore_index=True)
    return _process_hc_dataframe(df_all, debug=debug)


def load_hc_interactive(debug: bool = False) -> dict:
    """Modo interactivo para HC: pide la ruta al usuario y carga archivo o carpeta."""
    ruta = input("Ingresa la ruta del archivo .xlsx o carpeta: ").strip().strip('"')
    if ruta == "":
        raise ValueError("Ruta vacía")

    p = Path(ruta)
    if p.is_dir():
        return load_hc_folder_to_db(str(p), debug=debug)
    elif p.is_file() and p.suffix.lower() == '.xlsx':
        return load_hc_excel_to_db(str(p), debug=debug)
    else:
        raise ValueError(f"La ruta '{ruta}' no es un archivo .xlsx válido ni una carpeta")
