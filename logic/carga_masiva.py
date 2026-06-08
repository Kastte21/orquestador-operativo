from logic.carga_canales_alternos import load_canales_alternos_from_folder
from logic.carga_virtuales import load_virtuales_from_folder
from logic.carga_ivr import load_ivr_from_folder
from config import settings
from utils.logger_setup import get_logger

logger = get_logger("CargaMasiva")


def load_all_interactive() -> dict:
    """Carga masiva usando carpetas por defecto en data/input."""
    carpeta_consolidado = str(settings.DATA_DIR / "input" / "consolidado")
    carpeta_noc = str(settings.DATA_DIR / "input" / "noc")
    carpeta_ivr = str(settings.DATA_DIR / "input" / "ivr")

    logger.info("Iniciando carga consolidado...")
    res_consolidado = load_canales_alternos_from_folder(carpeta_consolidado)

    logger.info("Iniciando carga virtuales (NOC)...")
    res_virtuales = load_virtuales_from_folder(carpeta_noc)

    logger.info("Iniciando carga IVR (a ivr y TBL_RESULTADO_GENERADOR_2024)...")
    res_ivr = load_ivr_from_folder(carpeta_ivr, load_to_both=True)

    return {
        "consolidado": res_consolidado,
        "virtuales": res_virtuales,
        "ivr": res_ivr,
    }
