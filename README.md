# orquestador-operativo

Repositorio de automatización en Python para procesos operativos de cobranza, reportes y cargas de datos.

El proyecto centraliza varios flujos de trabajo que antes se ejecutaban por separado:

- generación de gestiones NOC
- generación CEF
- reportes de inicio y fin de día
- actualización de campañas
- carga de HC
- carga de estrategia
- cargas masivas y procesos auxiliares de datos
- ETL de info adicional, inhibiciones, SMS y enriquecimiento
- migración de resultados entre PostgreSQL y SQL Server

## Requisitos

- Python 3.12 o superior
- Acceso a las bases de datos y rutas de archivos que usa cada proceso
- Driver ODBC para SQL Server
- Dependencias instaladas con `uv` o con `pip`

## Instalación

```bash
uv sync
```

Si no usas `uv`, puedes instalar las dependencias desde `pyproject.toml` con tu gestor habitual.

## Configuración

El proyecto carga variables desde `.env` y usa `config/settings.py` como punto central de configuración.

Variables comunes:

- `SQL_DRIVER`
- `SQL_SERVER`
- `SQL_USERNAME`
- `SQL_PASSWORD`
- `PG_HOST`
- `PG_PORT`
- `PG_DBNAME`
- `PG_USER`
- `PG_PASSWORD`
- `LOG_LEVEL`

Rutas importantes que se crean o usan automáticamente:

- `data/raw`
- `data/processed`
- `sql`
- `logs`

## Estructura del proyecto

```text
main.py                 Punto de entrada y orquestador de comandos
config/                 Configuración general del proyecto
database/               Repositorios y acceso a datos
logic/                  Lógica de negocio de cada proceso
scripts/noc/            Motor y reglas de generación NOC
sql/                    Consultas SQL usadas por los procesos
utils/                  Utilidades comunes
data/                   Archivos de entrada y salida
docs/                   Documentación operativa
```

## Uso

El punto de entrada es `main.py`. Debes indicar al menos una acción.

### NOC

```bash
python main.py -noc
python main.py -noc --fecha 2026-03-05
python main.py -noc --no-presentes
python main.py -noc --no-presentes --manual --fecha 2026-05-18
python main.py -noc --no-presentes --modo distribucion
```

### CEF

```bash
python main.py --cef
python main.py --cef --fecha-inicio 2026-03-01
```

### Reportes BI

```bash
python main.py -i
python main.py -i --fecha 2026-03-05
python main.py -f
python main.py -f --fecha 2026-03-05
```

### Campañas, HC y estrategia

```bash
python main.py -c
python main.py -c --codmes_camp 202603
python main.py -u
python main.py -u --hc_file "data/raw/HC.xlsx"
python main.py -u --hc_dir "data/raw/"
python main.py -u --hc_debug
python main.py -est
```

### Cargas de datos

```bash
python main.py --carga-virtuales
python main.py --carga-virtuales --skip-delete
python main.py --carga-canales
python main.py --carga-ivr
python main.py --carga-pagos-bcp
python main.py --carga-pagos-bcp --pagos-bcp-file "ruta.xlsx"
python main.py --carga-pagos-bcp --pagos-bcp-dir "ruta"
python main.py --carga-campania
python main.py --carga-campania --codmes 202606
python main.py --carga-meta
python main.py --carga-meta --codmes 202605
```

### ETL y utilidades

```bash
python main.py --info-adicional
python main.py --info-search
python main.py --info-search --codmes 202605
python main.py --inhibiciones
python main.py -e --modo-enriq inicio
python main.py -e --modo-enriq semanal
python main.py --migrar-resultados-listas
```

## Entrada esperada

Dependiendo del proceso, el proyecto trabaja con archivos en `data/raw`, archivos ya consolidados en `data/processed` y consultas SQL guardadas en `sql`.

Algunos procesos esperan archivos Excel, CSV o TXT con nombres y formatos específicos. Revisa el comando correspondiente en `COMANDOS.md` o la lógica de cada módulo antes de ejecutar.

## Salida

La salida habitual de los procesos incluye:

- archivos Excel generados o consolidados
- logs de ejecución en `logs/bot_execution.log`
- inserciones o actualizaciones en SQL Server y PostgreSQL

## Notas operativas

- El proyecto usa logging centralizado.
- Si no se pasa ninguna bandera a `main.py`, se muestra la ayuda.
- Algunos procesos son interactivos y pueden pedir rutas o parámetros por consola.
- La configuración de NOC vive en `scripts/noc/config_equipos.py`.

## Documentación adicional

- [docs/COMANDOS.md](docs/COMANDOS.md)
- [docs/guia_config_equipos.md](docs/guia_config_equipos.md)

