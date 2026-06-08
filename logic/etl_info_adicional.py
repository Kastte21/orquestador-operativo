from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd

from config import settings
from database import repository_info_adicional as repo
from utils.logger_setup import get_logger

logger = get_logger("ETLInfoAdicional")


_MESES_ES: dict[int, str] = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}


@dataclass(frozen=True)
class InfoAdicionalResult:
    codmes: str
    archivo_excel: str
    archivos_detectados: dict[str, str | None]
    filas: dict[str, int]
    insertadas: dict[str, int]


@dataclass(frozen=True)
class SearchResult:
    periodo: str
    archivos_detectados: dict[str, str | None]
    filas: dict[str, int]
    insertadas: dict[str, int]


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
    return files


def _find_first_by_keywords(files: list[Path], keywords: list[str]) -> Path | None:
    for p in files:
        name = p.name.lower()
        if all(k.lower() in name for k in keywords):
            return p
    return None


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df2 = df.copy()
    df2.columns = [str(c).strip().lower() for c in df2.columns]
    return df2


def _force_str_cols(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    df2 = df.copy()
    for c in cols:
        if c in df2.columns:
            df2[c] = df2[c].astype("string")
    return df2


def _clean_id_like_series(s: pd.Series) -> pd.Series:
    s2 = s.astype("string")
    s2 = s2.str.strip()
    s2 = s2.str.replace(r"\\.0$", "", regex=True)
    return s2


def _clean_common_id_cols(df: pd.DataFrame) -> pd.DataFrame:
    df2 = df.copy()
    for c in [
        "idccliente",
        "telefono",
        "coddoccliente",
        "dni",
        "documento",
    ]:
        if c in df2.columns:
            df2[c] = _clean_id_like_series(df2[c])
    return df2


def _read_excel_strict(path: Path) -> pd.DataFrame:
    df = pd.read_excel(path, dtype=str)
    df = _normalize_columns(df)
    df = _force_str_cols(df, ["idccliente", "telefono", "coddoccliente"])
    df = _clean_common_id_cols(df)
    return df


def _melt_ranking(df: pd.DataFrame, value_prefix: str, value_name: str) -> pd.DataFrame:
    if "canal" not in df.columns or "idccliente" not in df.columns:
        raise ValueError(f"Columnas requeridas faltantes para melt: canal/idccliente ({value_prefix})")

    ranking_cols = [c for c in df.columns if c.startswith(f"{value_prefix}_ranking_")]
    if not ranking_cols:
        raise ValueError(f"No se encontraron columnas {value_prefix}_ranking_N")

    melted = df.melt(
        id_vars=["canal", "idccliente"],
        value_vars=ranking_cols,
        var_name="_ranking_col",
        value_name=value_name,
    )

    melted["ranking"] = (
        melted["_ranking_col"].astype("string").str.extract(r"ranking_(\d+)", expand=False).astype("Int64")
    )

    melted = melted.drop(columns=["_ranking_col"])

    melted[value_name] = melted[value_name].astype("string").str.strip()
    melted = melted[melted[value_name].notna() & (melted[value_name] != "")]

    return melted[["canal", "idccliente", value_name, "ranking"]]


def _ensure_cols(df: pd.DataFrame, required: list[str], dataset_name: str) -> None:
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Faltan columnas en {dataset_name}: {missing}")


def process_info_adicional(execution_dt: datetime | None = None, folder_path: str | None = None) -> InfoAdicionalResult:
    dt = execution_dt or datetime.now()
    codmes = dt.strftime("%Y%m")

    folder = Path(folder_path) if folder_path else (settings.DATA_DIR / "input" / "info_adicional")
    files = _list_excel_files(folder)

    p_correos = _find_first_by_keywords(files, ["correo"])
    p_rcc = _find_first_by_keywords(files, ["rcc"])
    p_rel = _find_first_by_keywords(files, ["relacionados"])
    p_ruc = _find_first_by_keywords(files, ["ruc"])
    p_telefonos = _find_first_by_keywords(files, ["telefono"]) or _find_first_by_keywords(files, ["teléfono"])
    p_segmentos = _find_first_by_keywords(files, ["segmentos"])

    detected = {
        "CORREOS": str(p_correos) if p_correos else None,
        "RCC": str(p_rcc) if p_rcc else None,
        "RELACIONADOS": str(p_rel) if p_rel else None,
        "RUC": str(p_ruc) if p_ruc else None,
        "TELEFONOS": str(p_telefonos) if p_telefonos else None,
        "SEGMENTOS": str(p_segmentos) if p_segmentos else None,
    }

    # Verificar si hay al menos un archivo disponible
    archivos_disponibles = [k for k, v in detected.items() if v is not None]
    if not archivos_disponibles:
        raise FileNotFoundError(f"No se encontraron archivos válidos en {folder}")

    logger.info(f"Leyendo archivos info_adicional desde: {folder}")
    logger.info(f"Archivos detectados: {archivos_disponibles}")

    # Leer solo los archivos disponibles
    df_correos_raw = _read_excel_strict(p_correos) if p_correos else pd.DataFrame()
    df_telefonos_raw = _read_excel_strict(p_telefonos) if p_telefonos else pd.DataFrame()
    df_rcc_raw = _read_excel_strict(p_rcc) if p_rcc else pd.DataFrame()
    df_ruc_raw = _read_excel_strict(p_ruc) if p_ruc else pd.DataFrame()
    df_rel_raw = _read_excel_strict(p_rel) if p_rel else pd.DataFrame()
    df_segmentos_raw = _read_excel_strict(p_segmentos) if p_segmentos else pd.DataFrame()

    # Procesar solo si los DataFrames no están vacíos
    df_correos = _melt_ranking(df_correos_raw, value_prefix="correo", value_name="correo") if not df_correos_raw.empty else pd.DataFrame()
    df_telefonos = _melt_ranking(df_telefonos_raw, value_prefix="telefono", value_name="telefono") if not df_telefonos_raw.empty else pd.DataFrame()

    df_rcc = df_rcc_raw.copy()
    df_ruc = df_ruc_raw.copy()
    df_rel = df_rel_raw.copy()
    df_segmentos = df_segmentos_raw.copy()

    # Validar columnas solo si los DataFrames no están vacíos
    if not df_rcc.empty:
        _ensure_cols(df_rcc, ["idccliente"], "RCC")
    if not df_ruc.empty:
        _ensure_cols(df_ruc, ["idccliente"], "RUC")

    if not df_segmentos.empty:
        if "idccliente" not in df_segmentos.columns:
            for cand in ["idccliente", "idc", "documento", "dni", "coddoccliente"]:
                if cand in df_segmentos.columns:
                    df_segmentos = df_segmentos.rename(columns={cand: "idccliente"})
                    break

        if "desgrupofuncional" not in df_segmentos.columns:
            for cand in ["desgrupofuncional", "grupo_funcional", "grupo", "segmento", "segmentos", "des_grupo_funcional"]:
                if cand in df_segmentos.columns:
                    df_segmentos = df_segmentos.rename(columns={cand: "desgrupofuncional"})
                    break

        if "codmes" not in df_segmentos.columns:
            df_segmentos["codmes"] = codmes

        _ensure_cols(df_segmentos, ["codmes", "idccliente", "desgrupofuncional"], "SEGMENTOS")

    # Preparar DataFrames de RUC antes del Excel
    df_ruc_db = df_ruc.copy()
    df_ruc_db["codmes"] = codmes

    # Procesar RUC solo si no está vacío
    if not df_ruc_db.empty:
        # Renombrar ruc si viene con otro nombre
        if "ruc" not in df_ruc_db.columns:
            for cand in ["ruc", "nroruc", "numero_ruc"]:
                if cand in df_ruc_db.columns:
                    df_ruc_db = df_ruc_db.rename(columns={cand: "ruc"})
                    break

        # Agregar desnomcliente como NULL si no existe (para SQL), pero no incluirla en el Excel final
        if "desnomcliente" not in df_ruc_db.columns:
            df_ruc_db["desnomcliente"] = None

        _ensure_cols(df_ruc_db, ["idccliente", "ruc"], "RUC")
        # Para SQL: incluir desnomcliente (puede ser NULL)
        df_ruc_db_sql = df_ruc_db[["codmes", "idccliente", "desnomcliente", "ruc"]]
        # Para Excel: solo columnas que existen en el archivo original
        df_ruc_excel = df_ruc_db[["codmes", "idccliente", "ruc"]]
    else:
        # DataFrames vacíos si no hay datos RUC
        df_ruc_db_sql = pd.DataFrame()
        df_ruc_excel = pd.DataFrame()

    # Procesar RELACIONADOS: formatear feciniciorel a YYYY-MM-DD
    if "feciniciorel" in df_rel.columns:
        df_rel["feciniciorel"] = pd.to_datetime(df_rel["feciniciorel"], errors="coerce").dt.strftime("%Y-%m-%d")

    mes_letras = _MESES_ES.get(dt.month, str(dt.month))
    archivo_excel = settings.PROCESSED_DATA_DIR / f"informacion_adicional_{mes_letras}_{dt.year}.xlsx"

    has_visible_sheet = any(
        [
            not df_telefonos.empty,
            not df_correos.empty,
            not df_rcc.empty,
            not df_ruc_excel.empty,
            not df_rel.empty,
        ]
    )

    with pd.ExcelWriter(archivo_excel, engine="openpyxl") as writer:
        if not has_visible_sheet:
            pd.DataFrame({"_": []}).to_excel(writer, sheet_name="RESUMEN", index=False)

        # Escribir solo las hojas con datos
        if not df_telefonos.empty:
            df_telefonos.to_excel(writer, sheet_name="TELEFONOS", index=False)
        if not df_correos.empty:
            df_correos.to_excel(writer, sheet_name="CORREOS", index=False)
        if not df_rcc.empty:
            df_rcc.to_excel(writer, sheet_name="RCC", index=False)
        if not df_ruc_excel.empty:
            df_ruc_excel.to_excel(writer, sheet_name="RUC", index=False)  # Usar df_ruc_excel sin desnomcliente
        if not df_rel.empty:
            df_rel.to_excel(writer, sheet_name="RELACIONADOS", index=False)

    logger.info(f"Reporte consolidado guardado: {archivo_excel}")

    # Preparar DataFrames para base de datos (solo si no están vacíos)
    df_correos_db = pd.DataFrame()
    if not df_correos.empty:
        df_correos_db = df_correos.rename(columns={"idccliente": "idccliente", "ranking": "ranking"}).copy()
        df_correos_db["codmes"] = codmes
        df_correos_db = df_correos_db[["codmes", "idccliente", "correo", "ranking"]]
        df_correos_db["ranking"] = df_correos_db["ranking"].astype("Int64")

    df_telefonos_db = pd.DataFrame()
    if not df_telefonos.empty:
        df_telefonos_db = df_telefonos.rename(columns={"canal": "estudio"}).copy()
        df_telefonos_db["codmes"] = codmes
        df_telefonos_db = df_telefonos_db[["codmes", "estudio", "idccliente", "telefono", "ranking"]]
        df_telefonos_db["ranking"] = df_telefonos_db["ranking"].astype("Int64")

    df_rcc_db = pd.DataFrame()
    if not df_rcc.empty:
        df_rcc_db = df_rcc.copy()
        df_rcc_db["codmes"] = codmes

    # Detectar y renombrar columna de fecha de nacimiento (solo si RCC no está vacío)
    if not df_rcc_db.empty:
        if "fechanacimiento" not in df_rcc_db.columns:
            for cand in ["fechanacimiento", "fecnacimiento", "fecha_nacimiento", "nacimiento"]:
                if cand in df_rcc_db.columns:
                    df_rcc_db = df_rcc_db.rename(columns={cand: "fechanacimiento"})
                    break
        if "rcc" not in df_rcc_db.columns:
            for cand in ["rcc", "score", "riesgo"]:
                if cand in df_rcc_db.columns:
                    df_rcc_db = df_rcc_db.rename(columns={cand: "rcc"})
                    break

        _ensure_cols(df_rcc_db, ["idccliente", "fechanacimiento", "rcc"], "RCC")
        df_rcc_db["rcc"] = pd.to_numeric(df_rcc_db["rcc"], errors="coerce").astype("Int64")
        df_rcc_db = df_rcc_db[["codmes", "idccliente", "fechanacimiento", "rcc"]]

    # Borrar e insertar solo para los archivos disponibles
    if not df_correos_db.empty:
        repo.delete_infor_adicional_correo_por_codmes(codmes)
    if not df_telefonos_db.empty:
        repo.delete_infor_adicional_telefonos_por_codmes(codmes)
    if not df_ruc_db_sql.empty:
        repo.delete_infor_adicional_ruc_por_codmes(codmes)
    if not df_rcc_db.empty:
        repo.delete_infor_adicional_rcc_por_codmes(codmes)

    df_segmentos_db = pd.DataFrame()
    if not df_segmentos.empty:
        df_segmentos_db = df_segmentos[["codmes", "idccliente", "desgrupofuncional"]].copy()
        repo.truncate_infor_adicional_segmentos()

    insertadas = {}
    if not df_correos_db.empty:
        insertadas["CORREOS"] = repo.insert_infor_adicional_correo(df_correos_db)
    if not df_telefonos_db.empty:
        insertadas["TELEFONOS"] = repo.insert_infor_adicional_telefonos(df_telefonos_db)
    if not df_ruc_db_sql.empty:
        insertadas["RUC"] = repo.insert_infor_adicional_ruc(df_ruc_db_sql)  # Usar df_ruc_db_sql con desnomcliente (puede ser NULL)

        try:
            idcs_esperados = (
                df_ruc_db_sql["idccliente"].astype("string").str.strip().dropna().unique().tolist()
            )
            idcs_en_bd = repo.get_infor_adicional_ruc_idccliente_por_codmes(codmes)
            faltantes = [i for i in idcs_esperados if i and i not in idcs_en_bd]

            if faltantes:
                logger.warning(
                    f"RUC: se detectaron idccliente faltantes post-insert. codmes={codmes} faltantes={len(faltantes)}"
                )

                df_faltantes = df_ruc_db_sql[
                    df_ruc_db_sql["idccliente"].astype("string").str.strip().isin(faltantes)
                ].copy()

                faltantes_path = settings.PROCESSED_DATA_DIR / f"ruc_faltantes_{codmes}_{dt.strftime('%Y%m%d_%H%M%S')}.xlsx"
                df_faltantes.to_excel(faltantes_path, index=False)
                logger.info(f"RUC: reporte faltantes generado: {faltantes_path}")

                reinsertadas = repo.insert_infor_adicional_ruc(df_faltantes)
                insertadas["RUC_REINTENTO"] = int(reinsertadas)

        except Exception as e:
            logger.error(f"RUC: falló validación/reintento post-carga: {e}", exc_info=True)
    if not df_rcc_db.empty:
        insertadas["RCC"] = repo.insert_infor_adicional_rcc(df_rcc_db)

    if not df_segmentos_db.empty:
        insertadas["SEGMENTOS"] = repo.insert_infor_adicional_segmentos(df_segmentos_db)

    filas = {
        "CORREOS": len(df_correos),
        "TELEFONOS": len(df_telefonos),
        "RUC": len(df_ruc),
        "RCC": len(df_rcc),
        "RELACIONADOS": len(df_rel),
        "SEGMENTOS": len(df_segmentos),
    }

    return InfoAdicionalResult(
        codmes=codmes,
        archivo_excel=str(archivo_excel),
        archivos_detectados=detected,
        filas=filas,
        insertadas=insertadas,
    )


def process_search(execution_dt: datetime | None = None, folder_path: str | None = None, codmes: str | None = None) -> SearchResult:
    dt = execution_dt or datetime.now()
    periodo = codmes if codmes else dt.strftime("%Y%m")
    
    # Validar formato YYYYMM si se proporciona codmes
    if codmes and not (codmes.isdigit() and len(codmes) == 6):
        raise ValueError(f"codmes debe tener formato YYYYMM (6 dígitos). Se recibió: '{codmes}'")

    folder = Path(folder_path) if folder_path else (settings.DATA_DIR / "input" / "search")
    files = _list_excel_files(folder)

    p_rcc = _find_first_by_keywords(files, ["rcc"])
    p_tel = _find_first_by_keywords(files, ["telefonos"]) or _find_first_by_keywords(files, ["telefono"]) or _find_first_by_keywords(files, ["teléfonos"])
    p_essalud = _find_first_by_keywords(files, ["essalud"]) or _find_first_by_keywords(files, ["es_salud"])
    p_cor = _find_first_by_keywords(files, ["correos", "search"]) or _find_first_by_keywords(files, ["correos_search"]) or _find_first_by_keywords(files, ["correo", "search"])

    detected = {
        "RCC_SEARCH": str(p_rcc) if p_rcc else None,
        "TELEFONOS_SEARCH": str(p_tel) if p_tel else None,
        "ESSALUD": str(p_essalud) if p_essalud else None,
        "CORREOS_SEARCH": str(p_cor) if p_cor else None,
    }

    if not p_rcc and not p_tel and not p_essalud and not p_cor:
        raise FileNotFoundError(f"No se detectaron archivos RCC/telefonos/essalud/correos en {folder}")

    insertadas: dict[str, int] = {}
    filas: dict[str, int] = {}

    if p_rcc:
        df_rcc_raw = _read_excel_strict(p_rcc)
        if "dni" not in df_rcc_raw.columns:
            for cand in ["dni", "documento", "doc", "nrodocumento"]:
                if cand in df_rcc_raw.columns:
                    df_rcc_raw = df_rcc_raw.rename(columns={cand: "dni"})
                    break
        if "fechanacimiento" not in df_rcc_raw.columns:
            for cand in ["fechanacimiento", "fecha_nacimiento", "fecnac", "nacimiento"]:
                if cand in df_rcc_raw.columns:
                    df_rcc_raw = df_rcc_raw.rename(columns={cand: "fechanacimiento"})
                    break
        if "rcc" not in df_rcc_raw.columns:
            for cand in ["rcc", "score", "riesgo"]:
                if cand in df_rcc_raw.columns:
                    df_rcc_raw = df_rcc_raw.rename(columns={cand: "rcc"})
                    break

        _ensure_cols(df_rcc_raw, ["dni", "fechanacimiento", "rcc"], "RCC_SEARCH")

        df_rcc_search = pd.DataFrame(
            {
                "periodo": periodo,
                "documento": df_rcc_raw["dni"].astype("string"),
                "fechanacimiento": pd.to_datetime(df_rcc_raw["fechanacimiento"], errors="coerce").dt.date,
                "rcc": pd.to_numeric(df_rcc_raw["rcc"], errors="coerce").astype("Int64"),
            }
        )

        repo.delete_infor_adicional_rcc_search(periodo)
        insertadas["RCC_SEARCH"] = repo.insert_infor_adicional_rcc_search(df_rcc_search)
        filas["RCC_SEARCH"] = len(df_rcc_search)

    if p_tel:
        df_tel_raw = _read_excel_strict(p_tel)
        if "telefono" not in df_tel_raw.columns:
            for cand in ["telefono", "telefonos", "teléfono", "tel"]:
                if cand in df_tel_raw.columns:
                    df_tel_raw = df_tel_raw.rename(columns={cand: "telefono"})
                    break
        if "dni" not in df_tel_raw.columns:
            for cand in ["dni", "documento", "doc", "nrodocumento", "idc"]:
                if cand in df_tel_raw.columns:
                    df_tel_raw = df_tel_raw.rename(columns={cand: "dni"})
                    break
        if "anio" not in df_tel_raw.columns:
            for cand in ["anio", "año", "fecha", "periodo", "fecha_actualización"]:
                if cand in df_tel_raw.columns:
                    df_tel_raw = df_tel_raw.rename(columns={cand: "anio"})
                    break
        if "info1" not in df_tel_raw.columns:
            for cand in ["info1", "origen", "fuente", "obs"]:
                if cand in df_tel_raw.columns:
                    df_tel_raw = df_tel_raw.rename(columns={cand: "info1"})
                    break

        _ensure_cols(df_tel_raw, ["telefono", "dni", "anio", "info1"], "TELEFONOS_SEARCH")

        df_tel_search = pd.DataFrame(
            {
                "telefono": df_tel_raw["telefono"].astype("string"),
                "documento": df_tel_raw["dni"].astype("string"),
                "fecha": df_tel_raw["anio"].astype("string"),
                "origen": df_tel_raw["info1"].astype("string"),
                "fecha_carga": dt,
            }
        )

        insertadas["TELEFONOS_SEARCH"] = repo.insert_telefonos_search(df_tel_search)
        filas["TELEFONOS_SEARCH"] = len(df_tel_search)

    if p_essalud:
        df_ess_raw = _read_excel_strict(p_essalud)

        # Normalizar nombres de columnas a los esperados
        ren = {}
        if "documento" not in df_ess_raw.columns:
            for cand in ["documento", "dni", "doc", "nrodocumento", "num_documento"]:
                if cand in df_ess_raw.columns:
                    ren[cand] = "documento"
                    break
        if "fecha" not in df_ess_raw.columns:
            for cand in ["fecha", "fec", "fechareporte"]:
                if cand in df_ess_raw.columns:
                    ren[cand] = "fecha"
                    break
        if "ruc" not in df_ess_raw.columns:
            for cand in ["ruc", "numero_ruc", "nroruc"]:
                if cand in df_ess_raw.columns:
                    ren[cand] = "ruc"
                    break
        if "sueldo" not in df_ess_raw.columns:
            for cand in ["sueldo", "remuneracion", "remuneración", "ingreso"]:
                if cand in df_ess_raw.columns:
                    ren[cand] = "sueldo"
                    break
        if "situacion" not in df_ess_raw.columns:
            for cand in ["situacion", "situación", "estado", "condicion", "condición"]:
                if cand in df_ess_raw.columns:
                    ren[cand] = "situacion"
                    break
        if "ano" not in df_ess_raw.columns:
            for cand in ["ano", "año", "anio"]:
                if cand in df_ess_raw.columns:
                    ren[cand] = "ano"
                    break
        if "mes" not in df_ess_raw.columns:
            for cand in ["mes", "month"]:
                if cand in df_ess_raw.columns:
                    ren[cand] = "mes"
                    break

        if ren:
            df_ess_raw = df_ess_raw.rename(columns=ren)

        required = ["documento", "fecha", "ruc", "sueldo", "situacion"]
        _ensure_cols(df_ess_raw, required, "ESSALUD")

        df_ess_raw["situacion"] = df_ess_raw["situacion"].astype("string").str.strip()

        df_ess = pd.DataFrame(
            {
                "codmes": periodo,  # Igual que RCC: usar periodo de ejecución
                "documento": df_ess_raw["documento"].astype("string"),
                "fecha": pd.to_datetime(df_ess_raw["fecha"], errors="coerce").dt.date,
                "ruc": df_ess_raw["ruc"].astype("string"),
                "sueldo": df_ess_raw["sueldo"].astype("string"),
                "situacion": df_ess_raw["situacion"].astype("string"),
                "ano": pd.to_numeric(df_ess_raw.get("ano", pd.NA), errors="coerce").astype("Int64") if "ano" in df_ess_raw.columns else pd.Series([pd.NA] * len(df_ess_raw), dtype="Int64"),
                "mes": pd.to_numeric(df_ess_raw.get("mes", pd.NA), errors="coerce").astype("Int64") if "mes" in df_ess_raw.columns else pd.Series([pd.NA] * len(df_ess_raw), dtype="Int64"),
            }
        )

        # Idempotencia: borrar por periodo (único)
        repo.delete_infor_adicional_essalud_por_codmes(periodo)
        insertadas["ESSALUD"] = repo.insert_infor_adicional_essalud_search(df_ess)
        filas["ESSALUD"] = len(df_ess)

    if p_cor:
        df_cor_raw = _read_excel_strict(p_cor)

        ren = {}
        if "idccliente" not in df_cor_raw.columns:
            for cand in ["idccliente", "idc", "idc_cliente", "id_cccliente", "idc cliente", "idccliente "]:
                if cand in df_cor_raw.columns:
                    ren[cand] = "idccliente"
                    break

        if "email" not in df_cor_raw.columns:
            for cand in ["email", "correo", "mail"]:
                if cand in df_cor_raw.columns:
                    ren[cand] = "email"
                    break

        if "codmes" not in df_cor_raw.columns:
            for cand in ["codmes", "periodo", "mes"]:
                if cand in df_cor_raw.columns:
                    ren[cand] = "codmes"
                    break

        if ren:
            df_cor_raw = df_cor_raw.rename(columns=ren)

        _ensure_cols(df_cor_raw, ["idccliente", "email", "codmes"], "CORREOS_SEARCH")

        df_cor = pd.DataFrame(
            {
                "idccliente": _clean_id_like_series(df_cor_raw["idccliente"]),
                "email": df_cor_raw["email"].astype("string").str.strip(),
                "codmes": df_cor_raw["codmes"].astype("string").str.strip(),
            }
        )

        df_cor = df_cor[df_cor["idccliente"].notna() & (df_cor["idccliente"] != "")].copy()
        df_cor = df_cor[df_cor["email"].notna() & (df_cor["email"] != "")].copy()
        df_cor = df_cor[df_cor["codmes"].notna() & (df_cor["codmes"] != "")].copy()

        repo.truncate_correos_search()
        insertadas["CORREOS_SEARCH"] = repo.insert_correos_search(df_cor)
        filas["CORREOS_SEARCH"] = len(df_cor)

    return SearchResult(periodo=periodo, archivos_detectados=detected, filas=filas, insertadas=insertadas)
