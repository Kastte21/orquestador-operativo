from __future__ import annotations

from database.repository_update_camp import get_campanias, get_max_mes_asignacion
from utils.logger_setup import get_logger

logger = get_logger("CampaniasUpdate")


def _mes_anterior_yyyymm(codmes_yyyymm: str) -> str:
    codmes_yyyymm = str(codmes_yyyymm).strip()
    if len(codmes_yyyymm) != 6 or not codmes_yyyymm.isdigit():
        raise ValueError(f"codmes inválido (se espera YYYYMM): {codmes_yyyymm}")

    year = int(codmes_yyyymm[:4])
    month = int(codmes_yyyymm[4:6])
    if not 1 <= month <= 12:
        raise ValueError(f"Mes inválido en codmes={codmes_yyyymm}")

    if month == 1:
        year -= 1
        month = 12
    else:
        month -= 1

    return f"{year:04d}{month:02d}"


def process_campanias(codmes_camp: str | None = None) -> dict:
    codmes_str = str(codmes_camp).strip() if codmes_camp is not None else ""

    if codmes_str == "":
        codmes_str = get_max_mes_asignacion()

    codmes_ant_str = _mes_anterior_yyyymm(codmes_str)

    logger.info(f"Actualizando campañas. codmes={codmes_str} codmes_ant={codmes_ant_str}")
    df = get_campanias(codmes_str, codmes_ant_str)

    return {
        "codmes": codmes_str,
        "codmes_ant": codmes_ant_str,
        "filas": int(len(df)),
    }
