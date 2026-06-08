from __future__ import annotations

from datetime import datetime, timedelta

from logic.bi_reports import process_inicio_dia, process_fin_dia
from logic.campanias_update import process_campanias
from logic.hc_load import load_hc_excel_to_db, load_hc_folder_to_db, load_hc_interactive
from logic.estrategia_load import load_clientes_pg_from_sqlserver_estrategia
from utils.logger_setup import get_logger

logger = get_logger("OrchestratorBI")


def default_fecha_inicio_dia() -> str:
    return (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")


def default_fecha_fin_dia() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def run_inicio(fecha: str | None) -> dict:
    fecha_proceso = fecha or default_fecha_inicio_dia()
    return process_inicio_dia(fecha_proceso)


def run_fin(fecha: str | None) -> dict:
    fecha_proceso = fecha or default_fecha_fin_dia()
    return process_fin_dia(fecha_proceso)


def run_campanias(codmes_camp: str | None) -> dict:
    return process_campanias(codmes_camp)


def run_hc(hc_file: str | None, hc_dir: str | None, hc_debug: bool) -> dict:
    if hc_file:
        return load_hc_excel_to_db(hc_file, debug=hc_debug)
    if hc_dir:
        return load_hc_folder_to_db(hc_dir, debug=hc_debug)
    
    return load_hc_interactive(debug=hc_debug)


def run_estrategia() -> dict:
    return load_clientes_pg_from_sqlserver_estrategia()
