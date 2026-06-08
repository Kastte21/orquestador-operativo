import pandas as pd
import random
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List, Tuple

from database.repository_noc import get_gest_today, get_hc_today, get_hc_completo, get_telefonos_asignacion
from config import settings
from utils.logger_setup import get_logger
from scripts.noc.motor_noc import MotorNOC
from scripts.noc.config_equipos import get_equipos_validos, get_carteras_equipo, get_segmentaciones_equipo_cartera, USUARIOS_NO_PRESENTES_SELECCIONADOS, PRIORIDAD_CONTACTO_ASIGNACION

logger = get_logger("NOC_Process")


def process_noc(fecha: str, generar_no_presentes: bool = False, 
                modo_distribucion: str = "hora",
                modo_no_presentes: str = "default") -> Dict[str, any]:
    logger.info("=" * 80)
    logger.info(f"INICIANDO PROCESO NOC - Fecha: {fecha}")
    logger.info(f"Modo: {modo_distribucion} | Generar no presentes: {generar_no_presentes}")
    logger.info(f"Modo no presentes: {modo_no_presentes}")
    logger.info("=" * 80)
    
    resultado = {
        "fecha": fecha,
        "archivos_generados": [],
        "estadisticas": {},
        "errores": []
    }
    
    try:
        logger.info("PASO 1: Descargando datos desde SQL Server...")
        df_gestiones = get_gest_today(fecha)
        
        if df_gestiones.empty:
            logger.warning(f"No se encontraron gestiones para la fecha {fecha}")
            resultado["errores"].append("No hay datos para procesar")
            return resultado
        
        logger.info(f"Datos descargados: {len(df_gestiones)} registros")
        resultado["estadisticas"]["total_registros"] = len(df_gestiones)
        
        archivo_raw = _guardar_datos_raw(df_gestiones, fecha)
        resultado["archivos_generados"].append(archivo_raw)
        
        logger.info("PASO 2: Validando distribución de gestiones...")
        validacion_dist = _validar_distribucion_gestiones(df_gestiones)
        resultado["estadisticas"]["distribucion"] = validacion_dist
        
        archivo_dist = _guardar_analisis_distribucion_consolidado(
            validacion_dist["tabla_hora"],
            validacion_dist["tabla_asesor"],
            df_gestiones,
            fecha
        )
        resultado["archivos_generados"].append(archivo_dist)
        
        logger.info("PASO 3: Verificando equipos HC...")
        df_hc = get_hc_today(fecha)
        df_hc_no_presentes = get_hc_completo(fecha) if modo_no_presentes == "seleccion_manual" else df_hc
        df_asignacion_telf = get_telefonos_asignacion()
        validacion_hc = _verificar_equipos_hc(df_gestiones, df_hc)
        resultado["estadisticas"]["equipos_hc"] = validacion_hc
        
        archivo_hc = _guardar_validacion_hc(validacion_hc["detalle_comparacion"], fecha)
        resultado["archivos_generados"].append(archivo_hc)

        df_gestiones = _corregir_equipos_desde_hc(df_gestiones, df_hc)
        
        logger.info("PASO 4: Generando distribución por hora y por asesor...")
        df_pivot = _generar_tabla_dinamica_hora_consolidado(df_gestiones)
        resultado["estadisticas"]["distribucion_horaria"] = df_pivot.to_dict()
        
        logger.info("PASO 5: Ejecutando motor de generación de gestiones NOC...")
        modo_motor = "por_horas" if modo_distribucion == "hora" else "meta_global"
        motor = MotorNOC(modo=modo_motor)
        
        fecha_dt = datetime.strptime(fecha, "%Y-%m-%d")
        dia = fecha_dt.day
        mes = fecha_dt.month
        anio = fecha_dt.year
        
        equipos_validos = get_equipos_validos()
        df_gestiones_filtrado = df_gestiones[df_gestiones["EQUIPO"].isin(equipos_validos)].copy()
        logger.info(f"Gestiones filtradas por equipos válidos: {len(df_gestiones_filtrado)} de {len(df_gestiones)}")
        
        df_noc, df_deficit, stats_noc = motor.ejecutar(
            df_gestiones=df_gestiones_filtrado,
            dia=dia,
            mes=mes,
            anio=anio,
        )
        
        resultado["estadisticas"]["motor_noc"] = stats_noc
        
        if not df_noc.empty:
            df_noc = _asignar_clientes_a_gestiones(df_noc, df_asignacion_telf)

            docs_usados_normal: set[str] = set()
            if "documento" in df_noc.columns:
                docs_usados_normal = {
                    str(x).strip()
                    for x in df_noc["documento"].dropna().tolist()
                    if str(x).strip() != ""
                }
                logger.info(f"Clientes asignados en NOC normal: {len(docs_usados_normal)}")

            archivo_noc = _guardar_gestiones_noc(df_noc, df_gestiones_filtrado, fecha, df_hc)
            resultado["archivos_generados"].append(archivo_noc)
            logger.info(f"Gestiones NOC generadas: {len(df_noc)}")
        else:
            logger.info("No se generaron gestiones NOC (todos los asesores cumplen meta)")
        
        if generar_no_presentes and not df_hc_no_presentes.empty:
            logger.info("PASO 6: Generando gestiones para asesores no presentes...")
            asesores_faltantes = _identificar_asesores_faltantes(df_gestiones_filtrado, df_hc_no_presentes, modo_no_presentes)
            
            if not asesores_faltantes.empty:
                motor_faltantes = MotorNOC(modo="faltantes")
                
                df_noc_faltantes, _, stats_faltantes = motor_faltantes.ejecutar(
                    df_gestiones=df_gestiones_filtrado,
                    dia=dia,
                    mes=mes,
                    anio=anio,
                    asesores_faltantes=asesores_faltantes,
                )
                
                resultado["estadisticas"]["motor_noc_faltantes"] = stats_faltantes
                
                if not df_noc_faltantes.empty:
                    df_pool_faltantes = df_asignacion_telf
                    if "documento" in df_pool_faltantes.columns and "docs_usados_normal" in locals() and docs_usados_normal:
                        before = len(df_pool_faltantes)
                        pool_docs = df_pool_faltantes["documento"].astype(str).str.strip()
                        df_pool_faltantes = df_pool_faltantes[~pool_docs.isin(docs_usados_normal)].copy()
                        logger.info(
                            "Pool remanente para faltantes aplicado. "
                            f"excluidos={before - len(df_pool_faltantes)} pool_before={before} pool_after={len(df_pool_faltantes)}"
                        )

                    df_noc_faltantes = _asignar_clientes_a_gestiones(df_noc_faltantes, df_pool_faltantes)

                    if "documento" in df_noc_faltantes.columns and "docs_usados_normal" in locals() and docs_usados_normal:
                        docs_faltantes = {
                            str(x).strip()
                            for x in df_noc_faltantes["documento"].dropna().tolist()
                            if str(x).strip() != ""
                        }
                        inter = docs_usados_normal.intersection(docs_faltantes)
                        if inter:
                            logger.warning(f"Aún hay cruce de documentos entre NOC normal y faltantes: {len(inter)}")
                        else:
                            logger.info("Validación OK: no hay cruce de documentos entre NOC normal y faltantes")

                    archivo_faltantes = _guardar_gestiones_faltantes(df_noc_faltantes, fecha)
                    resultado["archivos_generados"].append(archivo_faltantes)
                    logger.info(f"Gestiones NOC faltantes generadas: {len(df_noc_faltantes)}")
            else:
                logger.info("Todos los asesores del HC están presentes en las gestiones")
        
        logger.info("=" * 80)
        logger.info("PROCESO NOC COMPLETADO")
        logger.info(f"Archivos generados: {len(resultado['archivos_generados'])}")
        logger.info("=" * 80)
        
        return resultado
        
    except Exception as e:
        logger.error(f"Error crítico en proceso NOC: {str(e)}", exc_info=True)
        resultado["errores"].append(str(e))
        raise


def _guardar_datos_raw(df: pd.DataFrame, fecha: str) -> str:
    fecha_archivo = datetime.strptime(fecha, "%Y-%m-%d").strftime("%Y%m%d")
    archivo = settings.RAW_DATA_DIR / f"gestiones_noc_raw_{fecha_archivo}.xlsx"

    df.to_excel(archivo, index=False, sheet_name="Gestiones NOC")
    logger.info(f"Datos crudos guardados en: {archivo}")

    return str(archivo)


def _guardar_analisis_distribucion_consolidado(tabla_hora: pd.DataFrame, tabla_asesor: pd.DataFrame, df_gestiones: pd.DataFrame, fecha: str) -> str:
    fecha_archivo = datetime.strptime(fecha, "%Y-%m-%d").strftime("%Y%m%d")
    archivo = settings.PROCESSED_DATA_DIR / f"analisis_distribucion_{fecha_archivo}.xlsx"

    df_pivot = _generar_tabla_dinamica_hora_consolidado(df_gestiones)
    
    top_3_mas = tabla_asesor.nlargest(3, 'Cantidad Gestiones')
    top_3_menos = tabla_asesor.nsmallest(3, 'Cantidad Gestiones')

    with pd.ExcelWriter(archivo, engine="openpyxl") as writer:
        tabla_hora.to_excel(writer, sheet_name="Distribucion por Hora", index=False)
        tabla_asesor.to_excel(writer, sheet_name="Distribucion por Asesor", index=False)
        df_pivot.to_excel(writer, sheet_name="Pivot Hora Asesor", index=True)

        resumen = pd.DataFrame({
            "Metrica": [
                "Total Gestiones",
                "Total Asesores",
                "Promedio por Asesor",
                "Asesor con mas gestiones",
                "Asesor con menos gestiones",
                "Top 3 - Mas gestiones",
                "Top 3 - Menos gestiones"
            ],
            "Valor": [
                tabla_hora[tabla_hora["Hora"] == "Total general"]["Cantidad Gestiones"].iloc[0],
                len(tabla_asesor),
                round(tabla_asesor["Cantidad Gestiones"].mean(), 2),
                f"{tabla_asesor.iloc[-1]['Asesor']} ({tabla_asesor.iloc[-1]['Cantidad Gestiones']})",
                f"{tabla_asesor.iloc[0]['Asesor']} ({tabla_asesor.iloc[0]['Cantidad Gestiones']})",
                f"{top_3_mas.iloc[0]['Asesor']} ({top_3_mas.iloc[0]['Cantidad Gestiones']}), {top_3_mas.iloc[1]['Asesor']} ({top_3_mas.iloc[1]['Cantidad Gestiones']}), {top_3_mas.iloc[2]['Asesor']} ({top_3_mas.iloc[2]['Cantidad Gestiones']})",
                f"{top_3_menos.iloc[0]['Asesor']} ({top_3_menos.iloc[0]['Cantidad Gestiones']}), {top_3_menos.iloc[1]['Asesor']} ({top_3_menos.iloc[1]['Cantidad Gestiones']}), {top_3_menos.iloc[2]['Asesor']} ({top_3_menos.iloc[2]['Cantidad Gestiones']})"
            ]
        })
        resumen.to_excel(writer, sheet_name="Resumen", index=False)
        
        top_3_mas.to_excel(writer, sheet_name="Top 3 Mas Gestiones", index=False)
        top_3_menos.to_excel(writer, sheet_name="Top 3 Menos Gestiones", index=False)

    logger.info(f"Análisis de distribución consolidado guardado en: {archivo}")

    return str(archivo)


def _validar_distribucion_gestiones(df: pd.DataFrame) -> Dict:
    logger.info("Analizando distribucion de gestiones...")

    tabla_hora = df.groupby("hor")["tipocontacto"].count().reset_index()
    tabla_hora.columns = ["Hora", "Cantidad Gestiones"]
    tabla_hora = tabla_hora.sort_values("Hora")

    total_hora = pd.DataFrame({
        "Hora": ["Total general"],
        "Cantidad Gestiones": [tabla_hora["Cantidad Gestiones"].sum()]
    })
    tabla_hora = pd.concat([tabla_hora, total_hora], ignore_index=True)

    tabla_asesor = df.groupby(["IdUsuario", "nombre"])["tipocontacto"].count().reset_index()
    tabla_asesor.columns = ["IdUsuario", "Asesor", "Cantidad Gestiones"]
    tabla_asesor = tabla_asesor.sort_values(["Cantidad Gestiones", "Asesor"], ascending=[True, True])

    promedio_gestiones = tabla_asesor["Cantidad Gestiones"].mean()
    asesores_pocas = tabla_asesor[tabla_asesor["Cantidad Gestiones"] < promedio_gestiones].copy()

    logger.info("Distribucion por hora calculada correctamente")
    logger.info(f"Promedio de gestiones por asesor: {promedio_gestiones:.2f}")
    logger.info(f"Asesores con menos gestiones que el promedio: {len(asesores_pocas)}")

    return {
        "por_hora": df.groupby("hor").size().to_dict(),
        "por_asesor": df.groupby("nombre").size().to_dict(),
        "total_asesores": df["nombre"].nunique(),
        "horas_activas": sorted(df["hor"].dropna().unique().tolist()),
        "tabla_hora": tabla_hora,
        "tabla_asesor": tabla_asesor,
        "promedio_gestiones_asesor": round(promedio_gestiones, 2),
        "asesores_pocas_gestiones": len(asesores_pocas)
    }


def _verificar_equipos_hc(df_gestiones: pd.DataFrame, df_hc: pd.DataFrame) -> Dict:
    logger.info("Comparando EQUIPO de gestiones vs supervisor de HC...")
    
    logger.info(f"Total gestiones originales: {len(df_gestiones)}")
    logger.info(f"Total HC originales: {len(df_hc)}")

    columnas_gestiones = ["IdUsuario", "nombre", "EQUIPO"]
    df_gest = df_gestiones[columnas_gestiones].dropna(subset=["IdUsuario"]).drop_duplicates()
    logger.info(f"Gestiones después de limpiar: {len(df_gest)}")
    
    # Mantener IdUsuario como texto, limpiar espacios y convertir a mayúsculas
    df_gest["IdUsuario"] = df_gest["IdUsuario"].astype(str).str.strip().str.upper()
    logger.info(f"Gestiones después de limpiar IdUsuario: {len(df_gest)}")

    columnas_hc = ["IdUsuario", "nombre", "supervisor", "usuario_ucm", "totalGest"]
    columnas_hc_existentes = [col for col in columnas_hc if col in df_hc.columns]
    
    df_hc_validacion = df_hc[columnas_hc_existentes].dropna(subset=["IdUsuario"]).drop_duplicates()
    logger.info(f"HC después de limpiar: {len(df_hc_validacion)}")
    
    # Mantener IdUsuario como texto, limpiar espacios y convertir a mayúsculas
    df_hc_validacion["IdUsuario"] = df_hc_validacion["IdUsuario"].astype(str).str.strip().str.upper()
    logger.info(f"HC después de limpiar IdUsuario: {len(df_hc_validacion)}")

    comparacion = df_gest.merge(
        df_hc_validacion,
        on="IdUsuario",
        how="left",
        suffixes=("_gestion", "_hc")
    )
    
    logger.info(f"Registros después del merge: {len(comparacion)}")

    comparacion["coincide_equipo"] = comparacion["EQUIPO"].fillna("").astype(str).str.strip().str.upper() == comparacion["supervisor"].fillna("").astype(str).str.strip().str.upper()
    comparacion["tiene_hc"] = comparacion["supervisor"].notna()

    total_comparados = len(comparacion)
    total_con_hc = int(comparacion["tiene_hc"].sum())
    total_coinciden = int(comparacion["coincide_equipo"].sum())
    total_no_coinciden = int(((comparacion["tiene_hc"]) & (~comparacion["coincide_equipo"])).sum())
    total_sin_hc = int((~comparacion["tiene_hc"]).sum())

    logger.info(f"Registros comparados: {total_comparados}")
    logger.info(f"Registros con HC: {total_con_hc}")
    logger.info(f"Coincidencias equipo/supervisor: {total_coinciden}")
    logger.info(f"No coinciden: {total_no_coinciden}")
    logger.info(f"Sin HC: {total_sin_hc}")

    return {
        "total_comparados": total_comparados,
        "total_con_hc": total_con_hc,
        "total_coinciden": total_coinciden,
        "total_no_coinciden": total_no_coinciden,
        "total_sin_hc": total_sin_hc,
        "detalle_comparacion": comparacion.sort_values(["coincide_equipo", "nombre_gestion"], ascending=[True, True])
    }


def _guardar_validacion_hc(df_comparacion: pd.DataFrame, fecha: str) -> str:
    fecha_archivo = datetime.strptime(fecha, "%Y-%m-%d").strftime("%Y%m%d")
    archivo = settings.PROCESSED_DATA_DIR / f"validacion_hc_{fecha_archivo}.xlsx"

    with pd.ExcelWriter(archivo, engine="openpyxl") as writer:
        df_comparacion.to_excel(writer, sheet_name="Comparacion HC", index=False)
        df_comparacion[df_comparacion["coincide_equipo"] == False].to_excel(writer, sheet_name="No Coinciden", index=False)
        df_comparacion[df_comparacion["tiene_hc"] == False].to_excel(writer, sheet_name="Sin HC", index=False)

    logger.info(f"Validacion HC guardada en: {archivo}")

    return str(archivo)


def _corregir_equipos_desde_hc(df_gestiones: pd.DataFrame, df_hc: pd.DataFrame) -> pd.DataFrame:
    if df_gestiones.empty or df_hc.empty or "IdUsuario" not in df_gestiones.columns or "IdUsuario" not in df_hc.columns or "supervisor" not in df_hc.columns:
        return df_gestiones

    df_resultado = df_gestiones.copy()

    hc_equipos = df_hc[["IdUsuario", "supervisor"]].copy()
    hc_equipos = hc_equipos.dropna(subset=["IdUsuario", "supervisor"]).drop_duplicates(subset=["IdUsuario"], keep="first")
    hc_equipos["IdUsuario_key"] = hc_equipos["IdUsuario"].astype(str).str.strip().str.upper()
    hc_equipos["supervisor_hc"] = hc_equipos["supervisor"].astype(str).str.strip()

    df_resultado["IdUsuario_key"] = df_resultado["IdUsuario"].astype(str).str.strip().str.upper()
    df_resultado = df_resultado.merge(
        hc_equipos[["IdUsuario_key", "supervisor_hc"]],
        on="IdUsuario_key",
        how="left"
    )

    equipo_actual = df_resultado["EQUIPO"].fillna("").astype(str).str.strip().str.upper()
    supervisor_hc = df_resultado["supervisor_hc"].fillna("").astype(str).str.strip().str.upper()
    mascara_corregir = supervisor_hc.ne("") & equipo_actual.ne(supervisor_hc)
    total_corregidos = int(mascara_corregir.sum())

    if total_corregidos > 0:
        df_resultado.loc[mascara_corregir, "EQUIPO"] = df_resultado.loc[mascara_corregir, "supervisor_hc"]
        logger.info(f"Gestiones corregidas desde HC: {total_corregidos}")
    else:
        logger.info("Gestiones corregidas desde HC: 0")

    return df_resultado.drop(columns=["IdUsuario_key", "supervisor_hc"], errors="ignore")


def _generar_tabla_dinamica_hora_consolidado(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("Generando tabla dinamica por hora y asesor...")

    df_pivot = pd.pivot_table(
        df,
        values="IdGestion",
        index=["nombre"],
        columns="hor",
        aggfunc="count",
        fill_value=0,
        margins=True,
        margins_name="Total"
    )

    logger.info(f"Tabla dinamica generada con dimensiones: {df_pivot.shape}")

    return df_pivot


def _guardar_gestiones_noc(df_noc: pd.DataFrame, df_original: pd.DataFrame, fecha: str, df_hc: pd.DataFrame = None) -> str:
    fecha_archivo = datetime.strptime(fecha, "%Y-%m-%d").strftime("%Y%m%d")
    archivo = settings.PROCESSED_DATA_DIR / f"gestiones_noc_generadas_{fecha_archivo}.xlsx"

    if df_hc is not None and not df_noc.empty:
        df_noc_enriquecido = df_noc.copy()
        
        df_hc_cruce = df_hc[["IdUsuario", "usuario_ucm"]].copy()
        df_hc_cruce["IdUsuario"] = df_hc_cruce["IdUsuario"].astype(str).str.strip().str.upper()
        
        df_noc_enriquecido["IdUsuario_key"] = df_noc_enriquecido["IdUsuario"].astype(str).str.strip().str.upper()
        
        df_noc_enriquecido = df_noc_enriquecido.merge(
            df_hc_cruce,
            left_on="IdUsuario_key",
            right_on="IdUsuario",
            how="left",
            suffixes=("", "_hc")
        )
        
        df_noc_enriquecido["usuario"] = df_noc_enriquecido["usuario_ucm"].fillna("")
        
        df_noc_enriquecido = df_noc_enriquecido.drop(columns=["IdUsuario_key", "IdUsuario_hc", "usuario_ucm"], errors="ignore")
        
        df_noc = df_noc_enriquecido

    columnas_finales = [
        "documento", "Fecha", "hora", "nombre", "usuario", "IdCliente", "IdGestion",
        "IdUsuario", "EQUIPO", "CodIndicador", "tipocontacto", "Gestion", "telefono",
        "dia", "hor", "jefetura", "supervisor"
    ]
    
    for col in columnas_finales:
        if col not in df_noc.columns:
            df_noc[col] = ""
    
    df_noc_final = df_noc[columnas_finales].copy()
    df_combinado = pd.concat([df_original, df_noc_final], ignore_index=True)

    df_agentes_base = df_noc.copy()
    for col in ["Fecha", "hora", "Gestion", "IdUsuario", "documento", "cartera", "telefono"]:
        if col not in df_agentes_base.columns:
            df_agentes_base[col] = ""

    df_agentes_base_formateado = df_agentes_base.copy()
    
    if "Fecha" in df_agentes_base_formateado.columns:
        for fmt in ["%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"]:
            try:
                df_agentes_base_formateado["Fecha"] = pd.to_datetime(df_agentes_base_formateado["Fecha"], format=fmt, errors="raise").dt.strftime("%Y-%m-%d")
                logger.info(f"Formato de fecha exitoso: {fmt}")
                break
            except:
                continue
        else:
            df_agentes_base_formateado["Fecha"] = pd.to_datetime(df_agentes_base_formateado["Fecha"], errors="coerce").dt.strftime("%Y-%m-%d")
            logger.warning("Usando inferencia de fecha (puede haber valores nulos)")
    
    if "hora" in df_agentes_base_formateado.columns:
        for fmt in ["%H:%M:%S", "%H:%M", "%I:%M:%S %p", "%I:%M %p"]:
            try:
                df_agentes_base_formateado["hora"] = pd.to_datetime(df_agentes_base_formateado["hora"], format=fmt, errors="raise").dt.strftime("%H:%M:%S")
                logger.info(f"Formato de hora exitoso: {fmt}")
                break
            except:
                continue
        else:

            df_agentes_base_formateado["hora"] = pd.to_datetime(df_agentes_base_formateado["hora"], errors="coerce").dt.strftime("%H:%M:%S")
            logger.warning("Usando inferencia de hora (puede haber valores nulos)")

    df_agentes = pd.DataFrame({
        "CodIndicador": "NOC",
        "Fecha": df_agentes_base_formateado["Fecha"],
        "Gestion": df_agentes_base_formateado["Gestion"],
        "Hora": df_agentes_base_formateado["hora"],
        "IdCliente": "67ebfd3fe3f436dc86323fd4",
        "IdGestion": "6894feaea54e82f8452d2088",
        "IdIndicador": "67a4010547b7e742f4ef9a00",
        "IdUsuario": df_agentes_base_formateado["IdUsuario"],
        "TipoTel": "TELEFONIA",
        "agente_registro": "",
        "anexo": "",
        "documento": df_agentes_base_formateado["documento"],
        "id_cartera": "",
        "cartera": df_agentes_base_formateado["cartera"],
        "nombres": "",
        "respast": "Predictivo",
        "telefono": df_agentes_base_formateado["telefono"],
    })

    with pd.ExcelWriter(archivo, engine="openpyxl") as writer:
        df_combinado.to_excel(writer, sheet_name="Gestiones Combinadas", index=False)
        df_noc_final.to_excel(writer, sheet_name="Solo NOC Generadas", index=False)
        df_agentes.to_excel(writer, sheet_name="Agentes", index=False)
        
        worksheet = writer.sheets["Agentes"]
        from openpyxl.styles import NamedStyle
        
        fecha_style = NamedStyle(name="fecha_style")
        fecha_style.number_format = "YYYY-MM-DD"
        
        hora_style = NamedStyle(name="hora_style") 
        hora_style.number_format = "HH:MM:SS"
        
        fecha_col = None
        hora_col = None
        
        for col_idx, cell in enumerate(worksheet[1], 1):
            if cell.value == "Fecha":
                fecha_col = col_idx
            elif cell.value == "Hora":
                hora_col = col_idx
        
        if fecha_col:
            for row in range(2, worksheet.max_row + 1):
                cell = worksheet.cell(row=row, column=fecha_col)
                if cell.value:
                    cell.style = fecha_style
        
        if hora_col:
            for row in range(2, worksheet.max_row + 1):
                cell = worksheet.cell(row=row, column=hora_col)
                if cell.value:
                    cell.style = hora_style

        resumen = df_noc_final.groupby(["EQUIPO", "nombre"]).size().reset_index(name="Gestiones NOC")
        resumen = resumen.sort_values(["EQUIPO", "Gestiones NOC"], ascending=[True, False])
        resumen.to_excel(writer, sheet_name="Resumen por Asesor", index=False)

        resumen_hora = df_noc_final.groupby("hor").size().reset_index(name="Gestiones NOC")
        resumen_hora.columns = ["Hora", "Gestiones NOC"]
        resumen_hora.to_excel(writer, sheet_name="Resumen por Hora", index=False)

    logger.info(f"Gestiones NOC guardadas en: {archivo}")
    logger.info(f"  Originales: {len(df_original)} | NOC generadas: {len(df_noc_final)} | Total: {len(df_combinado)}")

    return str(archivo)


def _guardar_gestiones_faltantes(df_faltantes: pd.DataFrame, fecha: str) -> str:
    fecha_archivo = datetime.strptime(fecha, "%Y-%m-%d").strftime("%Y%m%d")
    archivo = settings.PROCESSED_DATA_DIR / f"gestiones_noc_faltantes_{fecha_archivo}.xlsx"

    # Generar hoja Agentes similar a la del archivo generado
    df_agentes_base = df_faltantes.copy()
    for col in ["Fecha", "hora", "Gestion", "IdUsuario", "documento", "cartera", "telefono"]:
        if col not in df_agentes_base.columns:
            df_agentes_base[col] = ""

    # Formatear fecha y hora para la hoja Agentes
    df_agentes_base_formateado = df_agentes_base.copy()
    
    # Asegurar que la fecha esté en formato YYYY-MM-DD
    if "Fecha" in df_agentes_base_formateado.columns:
        df_agentes_base_formateado["Fecha"] = pd.to_datetime(df_agentes_base_formateado["Fecha"], errors="coerce").dt.strftime("%Y-%m-%d")
    
    # Asegurar que la hora esté en formato hora (HH:MM:SS)
    if "hora" in df_agentes_base_formateado.columns:
        df_agentes_base_formateado["hora"] = pd.to_datetime(df_agentes_base_formateado["hora"], errors="coerce").dt.strftime("%H:%M:%S")

    # Crear DataFrame de Agentes
    df_agentes = pd.DataFrame({
        "CodIndicador": "NOC",
        "Fecha": df_agentes_base_formateado["Fecha"],
        "Gestion": df_agentes_base_formateado["Gestion"],
        "Hora": df_agentes_base_formateado["hora"],
        "IdCliente": "67ebfd3fe3f436dc86323fd4",
        "IdGestion": "6894feaea54e82f8452d2088",
        "IdIndicador": "67a4010547b7e742f4ef9a00",
        "IdUsuario": df_agentes_base_formateado["IdUsuario"],
        "TipoTel": "TELEFONIA",
        "agente_registro": "",
        "anexo": "",
        "documento": df_agentes_base_formateado["documento"],
        "id_cartera": "",
        "cartera": df_agentes_base_formateado["cartera"],
        "nombres": "",
        "respast": "Predictivo",
        "telefono": df_agentes_base_formateado["telefono"],
    })

    # Para faltantes, agrupar por nombre y añadir usuario_ucm
    if "usuario_ucm" in df_faltantes.columns:
        resumen = df_faltantes.groupby(["nombre", "usuario_ucm"]).size().reset_index(name="Gestiones NOC")
    else:
        resumen = df_faltantes.groupby("nombre").size().reset_index(name="Gestiones NOC")
        resumen["usuario_ucm"] = ""
    
    resumen = resumen.sort_values("Gestiones NOC", ascending=False)

    with pd.ExcelWriter(archivo, engine="openpyxl") as writer:
        df_faltantes.to_excel(writer, sheet_name="Gestiones Faltantes", index=False)
        df_agentes.to_excel(writer, sheet_name="Agentes", index=False)
        resumen.to_excel(writer, sheet_name="Resumen", index=False)
        
        # Aplicar formato de fecha y hora a la hoja Agentes
        worksheet = writer.sheets["Agentes"]
        from openpyxl.styles import NamedStyle
        
        # Crear estilos para fecha y hora
        fecha_style = NamedStyle(name="fecha_style")
        fecha_style.number_format = "YYYY-MM-DD"
        
        hora_style = NamedStyle(name="hora_style")
        hora_style.number_format = "HH:MM:SS"
        
        # Aplicar estilos a las columnas correspondientes
        for col_idx, col_cell in enumerate(worksheet[1], 1):
            if col_cell.value == "Fecha":
                for row in range(2, worksheet.max_row + 1):
                    cell = worksheet.cell(row=row, column=col_idx)
                    if cell.value:
                        cell.style = fecha_style
            elif col_cell.value == "Hora":
                for row in range(2, worksheet.max_row + 1):
                    cell = worksheet.cell(row=row, column=col_idx)
                    if cell.value:
                        cell.style = hora_style

    logger.info(f"Gestiones de asesores faltantes guardadas en: {archivo}")

    return str(archivo)


def _identificar_asesores_faltantes(df_gestiones: pd.DataFrame, df_hc: pd.DataFrame, modo_no_presentes: str = "default") -> pd.DataFrame:
    """
    Identifica asesores del HC que no tienen gestiones en el día.
    Usa totalGest IS NULL del HC para identificarlos.
    Retorna: dni, nombre, IdUsuario, supervisor (como EQUIPO)
    """
    from scripts.noc.config_equipos import get_equipos_validos

    equipos_validos = get_equipos_validos()

    # Filtrar HC: solo equipos válidos y sin gestiones (totalGest IS NULL)
    df_hc_filtrado = df_hc.copy()
    df_hc_filtrado = df_hc_filtrado[df_hc_filtrado["supervisor"].isin(equipos_validos)]
    
    # Asesores sin gestiones del día (totalGest es NULL o NaN)
    faltantes = df_hc_filtrado[df_hc_filtrado["totalGest"].isna()].copy()

    if modo_no_presentes == "seleccion_manual":
        usuarios_seleccionados = {str(u).strip().upper() for u in USUARIOS_NO_PRESENTES_SELECCIONADOS if str(u).strip()}
        logger.info(f"Modo selección manual - Usuarios seleccionados: {usuarios_seleccionados}")
        logger.info(f"Total faltantes antes de filtrar: {len(faltantes)}")
        
        # Mostrar usuario_ucm disponibles en faltantes para debugging
        if not faltantes.empty and "usuario_ucm" in faltantes.columns:
            # Convertir a string y manejar NaN de forma robusta
            usuarios_ucm_series = faltantes["usuario_ucm"].fillna("").astype(str).str.strip().str.upper()
            usuarios_ucm_disponibles = set(usuarios_ucm_series.unique())
            # Filtrar valores vacíos
            usuarios_ucm_disponibles = {u for u in usuarios_ucm_disponibles if u and u != ''}
            logger.info(f"usuario_ucm disponibles en faltantes: {sorted(list(usuarios_ucm_disponibles))}")
            logger.info(f"Coincidencias: {usuarios_seleccionados.intersection(usuarios_ucm_disponibles)}")
        elif not faltantes.empty and "IdUsuario" in faltantes.columns:
            # Fallback a IdUsuario si no existe usuario_ucm
            ids_series = faltantes["IdUsuario"].fillna("").astype(str).str.strip().str.upper()
            ids_disponibles = set(ids_series.unique())
            # Filtrar valores vacíos
            ids_disponibles = {i for i in ids_disponibles if i and i != ''}
            logger.info(f"IdUsuario disponibles en faltantes (fallback): {sorted(list(ids_disponibles))}")
            logger.info(f"Coincidencias: {usuarios_seleccionados.intersection(ids_disponibles)}")
        
        if usuarios_seleccionados:
            # Priorizar usuario_ucm, fallback a IdUsuario
            if "usuario_ucm" in faltantes.columns:
                faltantes = faltantes[
                    faltantes["usuario_ucm"].fillna("").astype(str).str.strip().str.upper().isin(usuarios_seleccionados)
                ].copy()
            elif "IdUsuario" in faltantes.columns:
                faltantes = faltantes[
                    faltantes["IdUsuario"].fillna("").astype(str).str.strip().str.upper().isin(usuarios_seleccionados)
                ].copy()
            else:
                logger.warning("No se encontraron columnas usuario_ucm ni IdUsuario para filtrar")
                return pd.DataFrame(columns=["dni", "nombre", "IdUsuario", "EQUIPO", "usuario_ucm"])
            
            logger.info(f"Total faltantes después de filtrar: {len(faltantes)}")
        else:
            logger.warning("No hay usuarios seleccionados en USUARIOS_NO_PRESENTES_SELECCIONADOS")
            return pd.DataFrame(columns=["dni", "nombre", "IdUsuario", "EQUIPO", "usuario_ucm"])

    if faltantes.empty:
        return pd.DataFrame(columns=["dni", "nombre", "IdUsuario", "EQUIPO", "usuario_ucm"])

    # Seleccionar columnas requeridas
    columnas_necesarias = ["dni", "nombre", "IdUsuario", "supervisor", "usuario_ucm"]
    columnas_disponibles = [col for col in columnas_necesarias if col in faltantes.columns]
    
    resultado = faltantes[columnas_disponibles]
    
    # Para faltantes, consolidar por nombre para evitar duplicados pero preservar usuario_ucm
    if "nombre" in resultado.columns:
        # Agrupar por nombre y tomar el primer registro no nulo de usuario_ucm
        def aggregar_grupo(grupo):
            # Tomar el primer valor no nulo de cada columna
            result = {}
            for col in grupo.columns:
                if col == "usuario_ucm":
                    # Buscar el primer valor no nulo de usuario_ucm
                    valores_ucm = grupo[col].dropna()
                    result[col] = valores_ucm.iloc[0] if not valores_ucm.empty else ""
                else:
                    # Para otras columnas, tomar el primer valor no nulo
                    valores = grupo[col].dropna()
                    result[col] = valores.iloc[0] if not valores.empty else grupo[col].iloc[0]
            return pd.Series(result)
        
        resultado = resultado.groupby("nombre", as_index=False).apply(aggregar_grupo)
    
    resultado = resultado.rename(columns={"supervisor": "EQUIPO"})

    logger.info(f"Asesores faltantes identificados (sin gestiones del día): {len(resultado)}")
    for _, row in resultado.iterrows():
        logger.info(f"  - {row['nombre']} ({row['EQUIPO']}) - DNI: {row.get('dni', 'N/A')}")

    return resultado


def _asignar_clientes_a_gestiones(df_noc: pd.DataFrame, df_asignacion_telf: pd.DataFrame) -> pd.DataFrame:
    if df_noc.empty or df_asignacion_telf is None or df_asignacion_telf.empty:
        return df_noc

    logger.info(f"Asignando clientes y teléfonos a {len(df_noc)} gestiones NOC...")

    df_resultado = df_noc.copy()
    df_pool = df_asignacion_telf.copy()

    for col in ["contacto_mjgest_hist", "cartera", "segmentacion", "documento", "telefono", "cliente"]:
        if col not in df_pool.columns:
            df_pool[col] = ""

    df_pool["contacto_prioridad"] = df_pool["contacto_mjgest_hist"].astype(str).str.strip().str.upper().map(
        {valor: idx for idx, valor in enumerate(PRIORIDAD_CONTACTO_ASIGNACION)}
    )
    df_pool["contacto_prioridad"] = df_pool["contacto_prioridad"].fillna(len(PRIORIDAD_CONTACTO_ASIGNACION))
    df_pool["cartera"] = df_pool["cartera"].astype(str).str.strip().str.upper()
    df_pool["segmentacion"] = df_pool["segmentacion"].astype(str).str.strip().str.upper()
    df_pool = df_pool.sort_values(["contacto_prioridad", "deudatotalacumulado"], ascending=[True, False], na_position="last")

    pools_por_cartera: Dict[str, List[dict]] = {}
    for cartera, grupo in df_pool.groupby("cartera", sort=False):
        pools_por_cartera[cartera] = grupo.to_dict("records")

    usados_por_equipo: Dict[str, set] = {}
    usados_globales: set = set()
    puntero_por_equipo: Dict[str, int] = {}
    cache_registros_equipo: Dict[str, List[dict]] = {}

    def _obtener_registros_equipo(equipo: str) -> List[dict]:
        if equipo in cache_registros_equipo:
            return cache_registros_equipo[equipo]

        carteras_permitidas = [c.upper() for c in get_carteras_equipo(equipo)]
        registros = []
        for cartera in carteras_permitidas:
            pool_cartera = pools_por_cartera.get(cartera, [])
            segmentos_permitidos = [s.upper() for s in get_segmentaciones_equipo_cartera(equipo, cartera)]
            if segmentos_permitidos:
                pool_filtrado = [r for r in pool_cartera if str(r.get("segmentacion", "")).strip().upper() in segmentos_permitidos]
                logger.info(
                    f"Pool equipo={equipo} cartera={cartera}: segmentos={segmentos_permitidos} filas={len(pool_filtrado)}/{len(pool_cartera)}"
                )
                registros.extend(pool_filtrado)
            else:
                logger.info(
                    f"Pool equipo={equipo} cartera={cartera}: sin segmentación configurada, filas={len(pool_cartera)}"
                )
                registros.extend(pool_cartera)

        random.shuffle(registros)

        cache_registros_equipo[equipo] = registros
        return registros

    for idx, fila in df_resultado.iterrows():
        equipo = str(fila.get("EQUIPO", "")).strip().upper()
        registros_equipo = _obtener_registros_equipo(equipo)
        if not registros_equipo:
            continue

        usados = usados_por_equipo.setdefault(equipo, set())
        posicion_inicial = puntero_por_equipo.get(equipo, 0)
        elegido = None

        for desplazamiento in range(len(registros_equipo)):
            posicion = (posicion_inicial + desplazamiento) % len(registros_equipo)
            candidato = registros_equipo[posicion]
            documento_candidato = str(candidato.get("documento", "")).strip()
            if documento_candidato and documento_candidato not in usados and documento_candidato not in usados_globales:
                elegido = candidato
                puntero_por_equipo[equipo] = (posicion + 1) % len(registros_equipo)
                break

        if elegido is None:
            usados.clear()
            for desplazamiento in range(len(registros_equipo)):
                posicion = (posicion_inicial + desplazamiento) % len(registros_equipo)
                candidato = registros_equipo[posicion]
                documento_candidato = str(candidato.get("documento", "")).strip()
                if documento_candidato and documento_candidato not in usados_globales:
                    elegido = candidato
                    puntero_por_equipo[equipo] = (posicion + 1) % len(registros_equipo)
                    break

        if elegido is None:
            continue

        documento = str(elegido.get("documento", "")).strip()
        telefono = str(elegido.get("telefono", "")).strip()
        cliente = str(elegido.get("cliente", "")).strip()
        cartera = str(elegido.get("cartera", "")).strip()

        df_resultado.at[idx, "documento"] = documento
        df_resultado.at[idx, "telefono"] = telefono
        df_resultado.at[idx, "cartera"] = cartera
        if not str(df_resultado.at[idx, "IdCliente"]).strip():
            df_resultado.at[idx, "IdCliente"] = documento
        if not str(df_resultado.at[idx, "nombre"]).strip() and cliente:
            df_resultado.at[idx, "nombre"] = cliente

        if documento:
            usados.add(documento)
            usados_globales.add(documento)

    logger.info("Asignación de clientes y teléfonos completada")

    return df_resultado
