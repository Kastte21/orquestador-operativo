import argparse
import sys
from datetime import datetime, date

from logic.noc_process import process_noc
from logic.orchestrator_bi import run_inicio, run_fin, run_campanias, run_hc, run_estrategia
from logic.carga_virtuales import load_virtuales_interactive
from logic.carga_canales_alternos import load_canales_alternos_interactive
from logic.carga_ivr import load_ivr_interactive
from logic.carga_masiva import load_all_interactive
from logic.carga_pagos_bcp import load_pagos_bcp_interactive
from logic.carga_campanias import load_campanias_interactive
from logic.carga_meta import load_meta_interactive
from logic.etl_info_adicional import process_info_adicional, process_search
from logic.etl_inhibiciones import process_inhibiciones
from logic.etl_sms import process_sms
from logic.etl_enrique import process_enriq
from logic.generacion_cef import process_cef
from database.repository_migrar_psql_mssql import migrar_resultados_listas_del_mes
from utils.logger_setup import get_logger

logger = get_logger("Main")


def validar_fecha(fecha_str: str) -> str:
    """Valida que la fecha esté en formato YYYY-MM-DD"""
    try:
        datetime.strptime(fecha_str, "%Y-%m-%d")
        return fecha_str
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"Fecha inválida: '{fecha_str}'. Use formato YYYY-MM-DD"
        )


def ejecutar_noc(fecha: str, no_presentes: bool, modo: str, manual: bool) -> int:
    """Ejecuta el proceso NOC"""
    logger.info("=" * 80)
    logger.info("INICIANDO PROCESO RPA NOC")
    logger.info(f"Fecha: {fecha}")
    logger.info(f"Modo: {modo}")
    logger.info(f"Generar no presentes: {no_presentes}")
    logger.info(f"Modo no presentes manual: {manual}")
    logger.info("=" * 80)

    try:
        resultado = process_noc(
            fecha=fecha,
            generar_no_presentes=no_presentes,
            modo_distribucion=modo,
            modo_no_presentes="seleccion_manual" if manual else "default"
        )

        logger.info("=" * 80)
        logger.info("RESUMEN DE EJECUCIÓN")
        logger.info("=" * 80)
        logger.info(f"Fecha procesada: {resultado['fecha']}")
        logger.info(f"Archivos generados: {len(resultado['archivos_generados'])}")

        for i, archivo in enumerate(resultado['archivos_generados'], 1):
            logger.info(f"  {i}. {archivo}")

        if resultado['estadisticas']:
            logger.info("Estadísticas:")
            for clave, valor in resultado['estadisticas'].items():
                if clave not in ['distribucion', 'equipos_hc', 'distribucion_horaria']:
                    logger.info(f"  - {clave}: {valor}")

        if resultado['errores']:
            logger.warning(f"Errores encontrados: {len(resultado['errores'])}")
            for error in resultado['errores']:
                logger.warning(f"  - {error}")
        else:
            logger.info("Proceso completado sin errores")

        logger.info("=" * 80)

        return 0

    except Exception as e:
        logger.error(f" Error crítico en la ejecución: {str(e)}", exc_info=True)
        return 1


def main():
    parser = argparse.ArgumentParser(
        description="Procesos RPA - Sistema de Automatización",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos de uso:
  python main.py -noc                                    # NOC con fecha de hoy
  python main.py -noc --fecha "2026-03-05"              # NOC con fecha específica
  python main.py -noc --no-presentes --modo distribucion # NOC con opciones

  python main.py --inicio                                # Reportes inicio del día (ayer por defecto)
  python main.py --inicio --fecha 2026-03-05             # Reportes inicio del día para fecha
  python main.py --fin                                   # Reportes fin del día (hoy por defecto)
  python main.py --campania --codmes_camp 202603         # Actualización campañas
  python main.py --hc --hc_file data/raw/HC.xlsx         # Carga HC desde Excel
  python main.py --hc --hc_dir data/raw/                 # Carga HC desde carpeta
  python main.py --carga-campania                        # Carga BaseCampañaNormal/Especial con periodo actual
  python main.py --carga-campania --codmes 202606        # Carga campaÃ±as con periodo especÃ­fico
  python main.py --carga-meta --codmes 202605            # Carga timing*.xlsx a meta_avance_IO

  python main.py --inicio --fin --campania --codmes_camp 202603
        """,
    )

    parser.add_argument(
        "--fecha",
        type=validar_fecha,
        default=None,
        help="Fecha de proceso (YYYY-MM-DD). Si se omite, cada proceso usa su defecto."
    )

    # NOC (se mantiene como opción separada)
    parser.add_argument("-noc", action="store_true", help="Ejecutar proceso NOC")
    parser.add_argument("--no-presentes", action="store_true", help="Generar NOC para asesores no presentes")
    parser.add_argument("--manual", action="store_true", help="Selección manual para no presentes")
    parser.add_argument(
        "--modo",
        choices=["hora", "distribucion"],
        default="hora",
        help="Modo de generación de gestiones NOC",
    )

    # Enriq
    parser.add_argument("-e", "--enriq", action="store_true", help="Ejecutar proceso Enriquecimiento")
    parser.add_argument(
        "--modo-enriq",
        dest="modo_enriq",
        choices=["inicio", "semanal"],
        default=None,
        help="Modo Enriq: inicio o semanal",
    )

    # CEF
    parser.add_argument("--cef", action="store_true", help="Ejecutar proceso CEF")
    parser.add_argument(
        "--fecha-inicio",
        dest="fecha_inicio",
        type=validar_fecha,
        default=None,
        help="Fecha de inicio extracción para CEF (YYYY-MM-DD). Si se omite, usa el primer día del mes de la fecha_proceso.",
    )

    # Flags estilo Automatizacion_queries_BI
    parser.add_argument("-i", "--inicio", action="store_true", help="Ejecutar reportes de Inicio de Día")
    parser.add_argument("-f", "--fin", action="store_true", help="Ejecutar reportes de Fin de Día")
    parser.add_argument("-c", "--campania", action="store_true", help="Ejecutar actualización de Campañas")
    parser.add_argument("-u", "--hc", action="store_true", help="Cargar HC desde Excel a HC_hist")
    parser.add_argument("-est", "--estrategia", action="store_true", help="Carga estrategia desde SQL Server a PostgreSQL")
    parser.add_argument(
        "--migrar-resultados-listas",
        action="store_true",
        help="Migra resultados_listas del mes desde PostgreSQL a sgbpo.dbo.resultados_listas (TRUNCATE + INSERT)",
    )
    
    # Procesos de carga de datos
    parser.add_argument("--carga-virtuales", action="store_true", help="Cargar Excel a management_virtuales")
    parser.add_argument("--skip-delete", action="store_true", help="Omitir borrado previo en carga-virtuales (solo insertar)")
    parser.add_argument("--carga-canales", action="store_true", help="Cargar Excel a dim_gestion_canales_alternos")
    parser.add_argument("--carga-ivr", action="store_true", help="Cargar TXT a ivr o TBL_RESULTADO_GENERADOR_2024")
    parser.add_argument("--carga-masiva", action="store_true", help="Carga masiva: pide 3 carpetas (consolidado/noc/ivr)")
    parser.add_argument("--carga-pagos-bcp", action="store_true", help="Cargar pagos BCP a pago_bcp y PAGOS_ESTUDIO_MARTINEZ")
    parser.add_argument("--carga-campania", action="store_true", help="Cargar BaseCampañaNormal/Especial a campania/campania_actualizada")
    parser.add_argument("--carga-meta", action="store_true", help="Cargar timing*.xlsx a meta_avance_IO")

    parser.add_argument(
        "--info-adicional",
        action="store_true",
        help="ETL info_adicional: genera Excel consolidado y carga a SQL Server (sin Relacionados)",
    )
    parser.add_argument(
        "--info-search",
        action="store_true",
        help="ETL search: carga RCC_search (TRUNCATE+INSERT) y telefonos_search directo a SQL Server",
    )
    parser.add_argument(
        "--codmes",
        type=str,
        default=None,
        help="Código de mes para ETL search (YYYYMM). Por defecto usa periodo actual.",
    )

    parser.add_argument(
        "--inhibiciones",
        action="store_true",
        help="ETL inhibiciones: consolida ReporteInhibiciones_*.xlsx, cruza con BlackList_*.csv y actualiza telefonos_bcp_castigo (estado='R')",
    )

    parser.add_argument(
        "--sms",
        action="store_true",
        help="ETL sms: carga Excels de data/input/sms hacia sgbpo.dbo.sms (delete por rango fecha_envio + insert)",
    )

    parser.add_argument("--pagos-bcp-file", type=str, help="Ruta del archivo de pagos BCP (.xlsx/.csv)")
    parser.add_argument("--pagos-bcp-dir", type=str, help="Ruta de carpeta con archivos de pagos BCP")

    parser.add_argument("--codmes_camp", type=str, help="Código de mes para campañas (Ej: 202603)")
    parser.add_argument("--hc_file", type=str, help="Ruta del Excel HC")
    parser.add_argument("--hc_dir", type=str, help="Ruta de carpeta con Excels HC")
    parser.add_argument("--hc_debug", action="store_true", help="Activar diagnóstico fila por fila para HC")

    args = parser.parse_args()

    # Si no se envía ninguna bandera, mostrar ayuda
    if not (
        args.noc
        or args.enriq
        or args.cef
        or args.inicio
        or args.fin
        or args.campania
        or args.hc
        or args.estrategia
        or args.migrar_resultados_listas
        or args.carga_virtuales
        or args.carga_canales
        or args.carga_ivr
        or args.carga_masiva
        or args.carga_pagos_bcp
        or args.carga_campania
        or args.carga_meta
        or args.info_adicional
        or args.info_search
        or args.inhibiciones
        or args.sms
    ):
        parser.print_help()
        logger.info("Debes especificar al menos una acción")
        return 1

    try:
        # NOC
        if args.noc:
            return ejecutar_noc(
                fecha=args.fecha or date.today().strftime("%Y-%m-%d"),
                no_presentes=args.no_presentes,
                modo=args.modo,
                manual=args.manual,
            )

        # Enriq
        if args.enriq:
            if not args.modo_enriq:
                raise ValueError("Para -e/--enriq debes indicar --modo-enriq inicio|semanal")
            res = process_enriq(args.modo_enriq)
            logger.info(
                "Proceso Enriq completado. "
                f"modo={res.modo} filas={res.filas} excel={res.archivo_excel} csvs={len(res.archivos_csv)} carpeta={res.carpeta_salida}"
            )
            return 0

        # CEF
        if args.cef:
            res = process_cef(fecha=args.fecha, fecha_inicio=args.fecha_inicio)
            logger.info(
                "Proceso CEF completado. "
                f"fecha_proceso={res.fecha_proceso} fecha_inicio={res.fecha_inicio} "
                f"excel={res.archivo_excel} filas={res.filas}"
            )
            return 0

        # BI Inicio
        if args.inicio:
            res = run_inicio(args.fecha)
            logger.info(f"Inicio del día completado. archivos={len(res.get('archivos', []))}")

        # BI Fin
        if args.fin:
            res = run_fin(args.fecha)
            logger.info(f"Fin del día completado. archivos={len(res.get('archivos', []))}")

        # Campañas
        if args.campania:
            res = run_campanias(args.codmes_camp)
            logger.info(
                f"Campañas actualizadas. codmes={res.get('codmes')} codmes_ant={res.get('codmes_ant')} filas={res.get('filas')}"
            )

        # HC
        if args.hc:
            res = run_hc(args.hc_file, args.hc_dir, args.hc_debug)
            logger.info(
                f"HC cargado. filas={res.get('filas')} con_usuario_ucm={res.get('con_usuario_ucm')} insertadas={res.get('insertadas')}"
            )

        # Estrategia
        if args.estrategia:
            res = run_estrategia()
            logger.info(
                f"Estrategia cargada. nuevos={res.get('nuevos')} actualizados={res.get('actualizados')} upserted={res.get('upserted')}"
            )

        # Migración resultados_listas (Postgres -> SQL Server)
        if args.migrar_resultados_listas:
            filas = migrar_resultados_listas_del_mes()
            logger.info(f"Migración resultados_listas completada. filas_insertadas={filas}")

        # Carga Virtuales
        if args.carga_virtuales:
            res = load_virtuales_interactive(skip_delete=args.skip_delete)
            logger.info(
                f"Virtuales cargadas. archivos={res.get('archivos_procesados')} filas={res.get('total_filas')} insertadas={res.get('insertadas')} skip_delete={args.skip_delete}"
            )

        # Carga Canales Alternos
        if args.carga_canales:
            res = load_canales_alternos_interactive()
            logger.info(
                f"Canales alternos cargados. archivos={res.get('archivos_procesados')} filas={res.get('total_filas')} insertadas={res.get('insertadas')}"
            )

        # Carga IVR
        if args.carga_ivr:
            res = load_ivr_interactive()
            logger.info(
                f"IVR cargado a {res.get('tabla')}. archivos={res.get('archivos_procesados')} filas={res.get('total_filas')} insertadas_ivr={res.get('insertadas_ivr')} insertadas_generador={res.get('insertadas_generador')}"
            )

        # Carga Masiva (3 carpetas)
        if args.carga_masiva:
            res = load_all_interactive()
            logger.info(
                "Carga masiva completada. "
                f"consolidado_insertadas={res.get('consolidado', {}).get('insertadas')} "
                f"virtuales_insertadas={res.get('virtuales', {}).get('insertadas')} "
                f"ivr_insertadas_ivr={res.get('ivr', {}).get('insertadas_ivr')} "
                f"ivr_insertadas_generador={res.get('ivr', {}).get('insertadas_generador')}"
            )

        # Carga Pagos BCP
        if args.carga_pagos_bcp:
            res = load_pagos_bcp_interactive(file_path=args.pagos_bcp_file, folder_path=args.pagos_bcp_dir)
            logger.info(
                "Pagos BCP cargados. "
                f"codmes={res.codmes} archivos={res.archivos_procesados} filas={res.total_filas} "
                f"insert_pago_bcp={res.insertadas_pago_bcp} insert_pagos_estudio={res.insertadas_pagos_estudio}"
            )

        # Carga Campañas BCP
        if args.carga_campania:
            res = load_campanias_interactive(periodo=args.codmes, fecha=args.fecha)
            logger.info(
                "Campañas cargadas. "
                f"periodo={res.periodo} archivos_normales={res.archivos_normales} "
                f"archivos_especiales={res.archivos_especiales} filas_normales={res.filas_normales} "
                f"filas_especiales={res.filas_especiales} insertadas_normales={res.insertadas_normales} "
                f"insertadas_especiales={res.insertadas_especiales}"
            )

        # Carga Meta Timing
        if args.carga_meta:
            res = load_meta_interactive(periodo=args.codmes, fecha=args.fecha)
            logger.info(
                "Meta timing cargada. "
                f"periodo={res.periodo} archivos={res.archivos_procesados} "
                f"filas={res.total_filas} insertadas={res.insertadas}"
            )

        # ETL Info Adicional
        if args.info_adicional:
            res = process_info_adicional()
            logger.info(
                "ETL info_adicional completado. "
                f"codmes={res.codmes} excel={res.archivo_excel} "
                f"filas={res.filas} insertadas={res.insertadas}"
            )

        # ETL Search
        if args.info_search:
            res = process_search(codmes=args.codmes)
            logger.info(
                "ETL search completado. "
                f"periodo={res.periodo} filas={res.filas} insertadas={res.insertadas}"
            )

        # ETL Inhibiciones
        if args.inhibiciones:
            res = process_inhibiciones()
            logger.info(
                "ETL inhibiciones completado. "
                f"filas={res.filas} excel_no_coinciden={res.archivo_excel_no_coinciden} update_rowcount={res.update_rowcount}"
            )

        # ETL SMS
        if args.sms:
            res = process_sms()
            logger.info(
                "ETL sms completado. "
                f"archivos={len(res.archivos)} filas={res.filas} insertadas={res.insertadas} rango=[{res.fecha_inicio}, {res.fecha_fin}]"
            )

        return 0
    except Exception as e:
        logger.error(f"Error inesperado en el orquestador: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    exit(main())
