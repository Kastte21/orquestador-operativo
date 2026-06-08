# config/settings.py
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')

DATA_DIR = BASE_DIR / 'data'
RAW_DATA_DIR = DATA_DIR / 'raw'
PROCESSED_DATA_DIR = DATA_DIR / 'processed'
SQL_DIR = BASE_DIR / 'sql'
LOG_DIR = BASE_DIR / 'logs'


for directory in [DATA_DIR, RAW_DATA_DIR, PROCESSED_DATA_DIR, SQL_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

DB_CONFIG_SQLSERVER = {
    "DRIVER": os.getenv("SQL_DRIVER", "ODBC Driver 17 for SQL Server"),
    "SERVER": os.getenv("SQL_SERVER"),
    "UID": os.getenv("SQL_USERNAME"),
    "PWD": os.getenv("SQL_PASSWORD"),
}

SQLSERVER_DATABASES = {
    "REPORTERIA": "Reporteria",
    "REPORTES": "Reportes_Excel_Cobranza",
    "BCP": "bcp",
    "SGBPO": "sgbpo"
}

# Configuración PostgreSQL para estrategia
DB_CONFIG_PG = {
    "host": os.getenv("PG_HOST"),
    "port": int(os.getenv("PG_PORT")),
    "dbname": os.getenv("PG_DBNAME"),
    "user": os.getenv("PG_USER"),
    "password": os.getenv("PG_PASSWORD"),
}

# Configuración de logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE = LOG_DIR / "bot_execution.log"

# Configuración de estilos para Excel
STYLE_CONFIG = {
    "HEADER_COLOR": "E97132",
    "HEADER_COLOR_2": "4472C4",
    "HEADER_COLOR_3": "305496",
    "FONT_COLOR": "FFFFFF",
    "FONT_SIZE": 11
}
