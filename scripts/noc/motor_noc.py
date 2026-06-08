# motor_noc.py
# Motor unificado de generación de gestiones NOC
# Reemplaza: generar_gestiones_noc_meta_global_dia.py, generar_gestiones_noc_por_horas.py, generar_gestiones_faltan.py

import pandas as pd
import numpy as np
import random
from datetime import datetime, time
from typing import Optional, Dict, List, Tuple

from .config_equipos import EQUIPOS_NOC, MENSAJES_NOC, get_equipo_config, get_equipos_validos, HORAS_BLOQUEADAS_GLOBALES, HORA_LIMITE_GENERACION


class MotorNOC:
    """
    Motor unificado para generación de gestiones NOC.
    
    Modos de operación:
        - "por_horas":    Evalúa cada hora individualmente y rellena las que estén bajo meta.
        - "meta_global":  Evalúa el promedio global del asesor y rellena solo si está bajo meta.
        - "faltantes":    Genera gestiones completas para asesores ausentes/nuevos.
    """

    def __init__(self, modo: str = "por_horas"):
        if modo not in ("por_horas", "meta_global", "faltantes"):
            raise ValueError(f"Modo inválido: {modo}. Usar: por_horas, meta_global, faltantes")
        self.modo = modo

    # ------------------------------------------------------------------ #
    #  1. DISTRIBUCIÓN HORARIA DESDE EXCEL                                #
    # ------------------------------------------------------------------ #

    @staticmethod
    def cargar_distribucion_desde_excel(df_gestiones: pd.DataFrame, dia: int) -> Dict[str, float]:
        """
        Construye la distribución horaria a partir del Excel de gestiones del día.
        Retorna dict {hora_str: probabilidad} basado en la proporción real de gestiones.
        """
        df_dia = df_gestiones[df_gestiones["dia"] == dia].copy()
        if df_dia.empty:
            return {}

        conteo = df_dia.groupby("hor").size()
        total = conteo.sum()

        distribucion = {}
        for hora, cantidad in conteo.items():
            hora_str = f"{int(hora):02d}"
            distribucion[hora_str] = cantidad / total

        return distribucion

    @staticmethod
    def obtener_horas_validas(distribucion: Dict[str, float], umbral_minimo: float = 0.01) -> List[str]:
        """
        Retorna las horas con gestiones reales (horas válidas para generar).
        Excluye horas con distribución menor al umbral (default: 1%).
        """
        return sorted([
            hora for hora, prob in distribucion.items()
            if prob >= umbral_minimo and hora not in HORAS_BLOQUEADAS_GLOBALES
        ])

    # ------------------------------------------------------------------ #
    #  2. ANÁLISIS DE GESTIONES ACTUALES                                  #
    # ------------------------------------------------------------------ #

    @staticmethod
    def analizar_gestiones_por_hora(df: pd.DataFrame, dia: int) -> pd.DataFrame:
        """
        Retorna un DataFrame con columnas: nombre, EQUIPO, IdUsuario, hor, gestiones_actuales
        para el día indicado.
        """
        df_dia = df[df["dia"] == dia].copy()
        if df_dia.empty:
            return pd.DataFrame(columns=["nombre", "EQUIPO", "IdUsuario", "hor", "gestiones_actuales"])

        resumen = (
            df_dia.groupby(["nombre", "EQUIPO", "IdUsuario", "hor"])
            .size()
            .reset_index(name="gestiones_actuales")
        )
        return resumen

    # ------------------------------------------------------------------ #
    #  3. IDENTIFICAR DÉFICIT                                             #
    # ------------------------------------------------------------------ #

    def calcular_deficit(
        self,
        df: pd.DataFrame,
        dia: int,
        distribucion: Dict[str, float],
        asesores_faltantes: Optional[pd.DataFrame] = None,
        restricciones_hora: Optional[Dict[str, List[str]]] = None,
    ) -> pd.DataFrame:
        """
        Calcula el déficit de gestiones por asesor y hora.

        Args:
            df: DataFrame con gestiones actuales del día.
            dia: Día a procesar.
            distribucion: Dict {hora_str: probabilidad} (cargado desde Excel).
            asesores_faltantes: DataFrame con columnas [nombre, IdUsuario, EQUIPO] para modo faltantes.
            restricciones_hora: Dict {equipo: [horas_excluidas]} para excluir horas por equipo.

        Returns:
            DataFrame con columnas: nombre, EQUIPO, IdUsuario, hora, gestiones_actuales, objetivo, deficit
        """
        horas_validas = self.obtener_horas_validas(distribucion)
        restricciones = restricciones_hora or {}

        if self.modo == "faltantes":
            return self._deficit_faltantes(asesores_faltantes, dia, horas_validas, restricciones)

        resumen = self.analizar_gestiones_por_hora(df, dia)
        asesores = df[df["dia"] == dia][["nombre", "EQUIPO", "IdUsuario"]].drop_duplicates()

        filas = []
        for _, asesor in asesores.iterrows():
            nombre = asesor["nombre"]
            equipo = asesor["EQUIPO"]
            id_usuario = asesor["IdUsuario"]
            cfg = get_equipo_config(equipo)
            rango_min = cfg["rango_min"]
            rango_max = cfg["rango_max"]

            # Horas excluidas para este equipo
            horas_excluidas = set(restricciones.get(equipo, []))
            horas_excluidas.update(HORAS_BLOQUEADAS_GLOBALES)
            horas_excluidas.update(cfg.get("horas_bloqueadas", []))
            # Agregar hora de almuerzo como exclusión automática
            horas_excluidas.add(cfg["hora_almuerzo"])

            for hora in horas_validas:
                if hora in horas_excluidas:
                    continue

                actuales = resumen.loc[
                    (resumen["nombre"] == nombre) & (resumen["hor"] == int(hora)),
                    "gestiones_actuales"
                ]
                gestiones_actuales = int(actuales.iloc[0]) if len(actuales) > 0 else 0

                if self.modo == "por_horas":
                    # Evaluar cada hora individualmente con variabilidad aleatoria.
                    # Si está por debajo de la meta, genera un objetivo aleatorio entre rango_min y rango_max.
                    if gestiones_actuales < cfg["meta"]:
                        objetivo = random.randint(rango_min, rango_max)
                        filas.append(self._fila_deficit(nombre, equipo, id_usuario, hora, gestiones_actuales, objetivo))
                elif self.modo == "meta_global":
                    # Se evaluará después de calcular el promedio
                    filas.append(self._fila_deficit(nombre, equipo, id_usuario, hora, gestiones_actuales, 0))

        df_deficit = pd.DataFrame(filas)
        if df_deficit.empty:
            return df_deficit

        if self.modo == "meta_global":
            df_deficit = self._filtrar_por_promedio_global(df_deficit, horas_validas, restricciones)

        # Eliminar filas sin déficit
        df_deficit = df_deficit[df_deficit["deficit"] > 0].copy()
        return df_deficit

    def _deficit_faltantes(
        self,
        asesores_faltantes: pd.DataFrame,
        dia: int,
        horas_validas: List[str],
        restricciones: Dict[str, List[str]],
    ) -> pd.DataFrame:
        """Genera déficit completo para asesores que no tienen gestiones."""
        filas = []
        for _, asesor in asesores_faltantes.iterrows():
            nombre = asesor["nombre"]
            equipo = asesor["EQUIPO"]
            id_usuario = asesor["IdUsuario"]
            cfg = get_equipo_config(equipo)

            horas_excluidas = set(restricciones.get(equipo, []))
            horas_excluidas.update(HORAS_BLOQUEADAS_GLOBALES)
            horas_excluidas.update(cfg.get("horas_bloqueadas", []))
            horas_excluidas.add(cfg["hora_almuerzo"])

            for hora in horas_validas:
                if hora in horas_excluidas:
                    continue
                objetivo = random.randint(cfg["rango_min"], cfg["rango_max"])
                filas.append(self._fila_deficit(nombre, equipo, id_usuario, hora, 0, objetivo))

        return pd.DataFrame(filas)

    def _filtrar_por_promedio_global(
        self,
        df_deficit: pd.DataFrame,
        horas_validas: List[str],
        restricciones: Dict[str, List[str]],
    ) -> pd.DataFrame:
        """Filtra solo asesores cuyo promedio global está bajo meta."""
        resultado = []
        for nombre, grupo in df_deficit.groupby("nombre"):
            equipo = grupo["EQUIPO"].iloc[0]
            cfg = get_equipo_config(equipo)

            horas_excluidas = set(restricciones.get(equipo, []))
            horas_excluidas.update(HORAS_BLOQUEADAS_GLOBALES)
            horas_excluidas.update(cfg.get("horas_bloqueadas", []))
            horas_excluidas.add(cfg["hora_almuerzo"])
            n_horas = sum(1 for h in horas_validas if h not in horas_excluidas)
            if n_horas == 0:
                continue

            total_actuales = grupo["gestiones_actuales"].sum()
            promedio = total_actuales / n_horas

            if promedio < cfg["meta"]:
                for _, fila in grupo.iterrows():
                    objetivo = random.randint(cfg["rango_min"], cfg["rango_max"])
                    actual = fila["gestiones_actuales"]
                    deficit = max(0, objetivo - actual)
                    resultado.append({
                        **fila.to_dict(),
                        "objetivo": objetivo,
                        "deficit": deficit,
                    })

        return pd.DataFrame(resultado) if resultado else df_deficit.iloc[0:0]

    @staticmethod
    def _fila_deficit(nombre, equipo, id_usuario, hora, actuales, objetivo):
        return {
            "nombre": nombre,
            "EQUIPO": equipo,
            "IdUsuario": id_usuario,
            "hora": hora,
            "gestiones_actuales": actuales,
            "objetivo": objetivo,
            "deficit": max(0, objetivo - actuales),
        }

    # ------------------------------------------------------------------ #
    #  4. GENERACIÓN DE GESTIONES                                         #
    # ------------------------------------------------------------------ #

    def generar_gestiones(
        self,
        df_deficit: pd.DataFrame,
        dia: int,
        mes: int,
        anio: int,
        max_gestiones_totales: Optional[int] = None,
    ) -> pd.DataFrame:
        """
        Genera las gestiones NOC a partir del DataFrame de déficit.

        Args:
            df_deficit: Resultado de calcular_deficit().
            dia: Día del mes.
            mes: Mes.
            anio: Año.
            max_gestiones_totales: Límite máximo de gestiones a generar.

        Returns:
            DataFrame con las nuevas gestiones generadas.
        """
        if df_deficit.empty:
            return pd.DataFrame()

        nuevas = []
        horas_usadas = set()  # claves: "{id_usuario}_{dia}_{hora}_{minuto}_{segundo}"
        total_generadas = 0
        limite = max_gestiones_totales or float("inf")

        for _, fila in df_deficit.iterrows():
            nombre = fila["nombre"]
            equipo = fila["EQUIPO"]
            id_usuario = fila["IdUsuario"]
            hora_str = fila["hora"]
            deficit = int(fila["deficit"])

            for _ in range(deficit):
                if total_generadas >= limite:
                    break

                gestion = self._crear_gestion(
                    nombre, id_usuario, equipo, dia, mes, anio, hora_str, horas_usadas
                )
                if gestion:
                    nuevas.append(gestion)
                    total_generadas += 1

            if total_generadas >= limite:
                break

        df_nuevas = pd.DataFrame(nuevas)
        return self._aplicar_hora_limite(df_nuevas)

    @staticmethod
    def _aplicar_hora_limite(df_gestiones: pd.DataFrame) -> pd.DataFrame:
        if df_gestiones.empty or not HORA_LIMITE_GENERACION:
            return df_gestiones

        hora_limite = datetime.strptime(HORA_LIMITE_GENERACION, "%H:%M:%S").time()

        def extraer_hora(valor: str) -> Optional[time]:
            if not valor or not isinstance(valor, str):
                return None

            valor = valor.strip().lower()
            partes = valor.split(" ")
            if len(partes) < 3:
                return None

            hora_base = partes[0]
            periodo = f"{partes[1]} {partes[2]}"

            try:
                hora_dt = datetime.strptime(hora_base, "%H:%M:%S")
            except ValueError:
                try:
                    hora_dt = datetime.strptime(hora_base, "%I:%M:%S")
                except ValueError:
                    return None

            hora = hora_dt.hour
            minuto = hora_dt.minute
            segundo = hora_dt.second

            if periodo == "p. m." and hora != 12:
                hora += 12
            elif periodo == "a. m." and hora == 12:
                hora = 0

            return time(hora, minuto, segundo)

        horas_parseadas = df_gestiones["hora"].apply(extraer_hora)
        mascara = horas_parseadas.apply(lambda x: x is not None and x <= hora_limite)
        return df_gestiones[mascara].copy()

    def _crear_gestion(
        self,
        nombre: str,
        id_usuario,
        equipo: str,
        dia: int,
        mes: int,
        anio: int,
        hora_str: str,
        horas_usadas: set,
        max_intentos: int = 120,
    ) -> Optional[Dict]:
        """Crea una gestión NOC en la hora indicada, evitando duplicados exactos por asesor y timestamp."""
        hora_int = int(hora_str)

        for _ in range(max_intentos):
            minuto = random.randint(0, 59)
            segundo = random.randint(0, 59)
            clave = f"{id_usuario}_{dia}_{hora_int:02d}_{minuto:02d}_{segundo:02d}"

            if clave in horas_usadas:
                continue

            horas_usadas.add(clave)

            hora_formateada = self._formatear_hora(hora_int, minuto, segundo)

            return {
                "documento": "",
                "Fecha": f"{dia:02d}/{mes:02d}/{anio}",
                "hora": hora_formateada,
                "nombre": nombre,
                "usuario": "",
                "IdCliente": "",
                "IdGestion": "",
                "IdUsuario": id_usuario,
                "EQUIPO": equipo,
                "CodIndicador": "",
                "tipocontacto": "NOC",
                "Gestion": random.choice(MENSAJES_NOC),
                "telefono": "",
                "dia": dia,
                "hor": hora_int,
                "jefetura": "",
                "supervisor": "",
            }

        return None

    @staticmethod
    def _formatear_hora(hora: int, minuto: int, segundo: int) -> str:
        if hora < 12:
            return f"{hora:02d}:{minuto:02d}:{segundo:02d} a. m."
        else:
            hora_12 = hora if hora <= 12 else hora - 12
            if hora_12 == 0:
                hora_12 = 12
            return f"{hora_12:02d}:{minuto:02d}:{segundo:02d} p. m."

    # ------------------------------------------------------------------ #
    #  5. FLUJO COMPLETO                                                  #
    # ------------------------------------------------------------------ #

    def ejecutar(
        self,
        df_gestiones: pd.DataFrame,
        dia: int,
        mes: int,
        anio: int,
        restricciones_hora: Optional[Dict[str, List[str]]] = None,
        asesores_faltantes: Optional[pd.DataFrame] = None,
        max_gestiones_totales: Optional[int] = None,
    ) -> Tuple[pd.DataFrame, pd.DataFrame, Dict]:
        """
        Flujo completo: analiza, calcula déficit y genera gestiones.

        Args:
            df_gestiones: DataFrame con gestiones actuales del día.
            dia: Día del mes a procesar.
            mes: Mes.
            anio: Año.
            restricciones_hora: Dict {equipo: [horas_excluidas]}.
            asesores_faltantes: DataFrame para modo "faltantes".
            max_gestiones_totales: Límite máximo de gestiones a generar.

        Returns:
            Tuple de (df_nuevas_gestiones, df_deficit, estadisticas)
        """
        print(f"{'='*60}")
        print(f"MOTOR NOC - Modo: {self.modo} | Día: {dia}/{mes}/{anio}")
        print(f"{'='*60}")

        # 1. Cargar distribución desde los datos reales
        distribucion = self.cargar_distribucion_desde_excel(df_gestiones, dia)
        horas_validas = self.obtener_horas_validas(distribucion)
        print(f"Horas válidas detectadas: {', '.join(horas_validas)}")
        print(f"Distribución: { {h: f'{p:.2%}' for h, p in distribucion.items()} }")

        # 2. Calcular déficit
        df_deficit = self.calcular_deficit(
            df_gestiones, dia, distribucion,
            asesores_faltantes=asesores_faltantes,
            restricciones_hora=restricciones_hora,
        )

        if df_deficit.empty:
            print("Sin déficit detectado. Todos los asesores cumplen la meta.")
            return pd.DataFrame(), df_deficit, {"total_generadas": 0, "asesores_afectados": 0}

        # Resumen del déficit
        deficit_por_asesor = df_deficit.groupby("nombre")["deficit"].sum()
        asesores_afectados = len(deficit_por_asesor)
        total_deficit = int(deficit_por_asesor.sum())
        print(f"\nAsesores con déficit: {asesores_afectados}")
        print(f"Total gestiones a generar: {total_deficit}")

        for nombre, deficit in deficit_por_asesor.items():
            equipo = df_deficit.loc[df_deficit["nombre"] == nombre, "EQUIPO"].iloc[0]
            print(f"  - {nombre} ({equipo}): {int(deficit)} gestiones")

        # 3. Generar gestiones
        print(f"\nGenerando gestiones NOC...")
        df_nuevas = self.generar_gestiones(
            df_deficit, dia, mes, anio,
            max_gestiones_totales=max_gestiones_totales,
        )

        total_generadas = len(df_nuevas)
        print(f"\nTotal generadas: {total_generadas} de {total_deficit}")

        # 4. Estadísticas
        estadisticas = {
            "modo": self.modo,
            "dia": dia,
            "horas_validas": horas_validas,
            "asesores_afectados": asesores_afectados,
            "total_deficit": total_deficit,
            "total_generadas": total_generadas,
        }

        if not df_nuevas.empty:
            resumen_hora = df_nuevas.groupby("hor").size()
            print(f"\nDistribución de nuevas gestiones por hora:")
            for hora, cantidad in resumen_hora.sort_index().items():
                print(f"  {hora:02d}h: {cantidad}")

        print(f"{'='*60}")
        return df_nuevas, df_deficit, estadisticas
