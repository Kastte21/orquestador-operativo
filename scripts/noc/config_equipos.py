# config_equipos.py
#"EYMIE BEGAZO": {"meta": 30, "rango_min": 26, "rango_max": 32, "hora_almuerzo": "13", "horas_bloqueadas": ["08", "17"]},
HORAS_BLOQUEADAS_GLOBALES = ["08"] #["08", "19"]
HORA_LIMITE_GENERACION = "18:00:00"

USUARIOS_NO_SE_AGREGAN_GESTIONES = [
    'ARNICK STEFAN SALDAÑA LAQUI',
    'OSWALDO BLADIMIRO APAZA CHAVEZ',
    'DIANA DEMO',
    'LUIGUI DEMO',
    'ARTURO ANIBAL ARCE LOPEZ',
    'JUANJO',
    'KAJOL SOFIA ALQUEYHUAMAN PEÑA',
    'KARLA VANESSA MONTESINOS JARA',
    'BARBARA ISABEL MEJIAS ORAMAS',
    'MARIA JOSE MANSILLA BERNAL',
    'EDWARD JOEL VILLANUEVA CASTRO',
    'EYMIE JANICCE BEGAZO CONDORI',
    'GIANELA DEMO',
    'MICHELL DEMO',
    'FABIOLA MADELEINE ROJAS ANDIA',
    'CAMILA MILAGROS ROSADO COLQUE',
    'GIOVANNA DEMO',
    'DIANA ARIAS LOVON',
    'MICHEL MARGARET GROVAS INGALLA',
    # Usuarios NUEVOS
    # Part TIME
]

USUARIO_PARA_CEF = ['RNEYRA','KOXA','MHUANCAHUIRE','MYMENDOZA','VHUAYLLANI','SGONZALES','MTORO','KLZEBALLOS']
#RANGO_CEF  = {"rango_min": 8, "rango_max": 12}
#RANGO_CEF  = {"rango_min": 30, "rango_max": 39}
RANGO_CEF  = {"rango_min": 25, "rango_max": 35}
USUARIOS_NO_PRESENTES_SELECCIONADOS = ['RNEYRA','KOXA','MHUANCAHUIRE','MYMENDOZA','VHUAYLLANI','SGONZALES','MTORO','KLZEBALLOS']
PRIORIDAD_CONTACTO_ASIGNACION = ["NOC", "SG" "CNE", "CEF"]

EQUIPOS_NOC = {
    #"EYMIE BEGAZO":        {"meta": 30, "rango_min": 32, "rango_max": 38, "hora_almuerzo": "13", "horas_bloqueadas": []},
    "SOFIA PEÑA":          {"meta": 30, "rango_min": 28, "rango_max": 32, "hora_almuerzo": "12", "horas_bloqueadas": []},
    "MARIA JOSE MANSILLA": {"meta": 25, "rango_min": 23, "rango_max": 28, "hora_almuerzo": "13", "horas_bloqueadas": []},
    "EDWARD VILLANUEVA":   {"meta": 30, "rango_min": 28, "rango_max": 32, "hora_almuerzo": "12", "horas_bloqueadas": []},
    "FABIOLA ROJAS":       {"meta": 25, "rango_min": 23, "rango_max": 28, "hora_almuerzo": "13", "horas_bloqueadas": []},
    "BARBARA MEJIAS":      {"meta": 25, "rango_min": 23, "rango_max": 28, "hora_almuerzo": "13", "horas_bloqueadas": []},
    "KARLA MONTESINOS":    {"meta": 30, "rango_min": 28, "rango_max": 32, "hora_almuerzo": "12", "horas_bloqueadas": []},
    "ARTURO ARCE":         {"meta": 15, "rango_min": 12, "rango_max": 18, "hora_almuerzo": "12", "horas_bloqueadas": []},
    "CAMILA ROSADO":       {"meta": 15, "rango_min": 12, "rango_max": 18, "hora_almuerzo": "12", "horas_bloqueadas": []},
    "ARTURO Y CAMILA":     {"meta": 15, "rango_min": 12, "rango_max": 18, "hora_almuerzo": "12", "horas_bloqueadas": []},
}

EQUIPO_CARTERA_SEGMENTACIONES = {
    #"EYMIE BEGAZO": {
        #"MAYORES": ["P1", "P2", "P3", "P4", "P5"],
        #"MENORES": ["P1", "P2", "P3", "P4"],
        #"PYME": ["P1", "P2", "P3"],
        #"YAPE": ["Yape"],
    #},
    "SOFIA PEÑA": {
        #"MAYORES": ["P4", "P5"], #"MAYORES": ["P1", "P2", "P3", "P4", "P5"],
        "MENORES": ["P1", "P2", "P3", "P4"],
        #"PYME": ["P2"],
        "YAPE": ["Yape"],
    },
    "MARIA JOSE MANSILLA": {
        "MAYORES": ["P4", "P5"], #"MAYORES": ["P1", "P2", "P3", "P4", "P5"],
        #"MENORES": ["P1", "P2", "P3", "P4"],
        #"PYME": ["P1", "P2", "P3"],
        #"YAPE": ["Yape"],
    },
    "EDWARD VILLANUEVA": {
        #"MAYORES": ["P4", "P5"], #"MAYORES": ["P1", "P2", "P3", "P4", "P5"],
        "MENORES": ["P1", "P2", "P3", "P4"],
        #"PYME": ["P1", "P2", "P3"],
        "YAPE": ["Yape"],
    },
    "BARBARA MEJIAS": {
        "MAYORES": ["P4", "P5"],
        #"MENORES": ["P1", "P2", "P3", "P4"], # P1, P2
        #"PYME": ["P1", "P2", "P3"],
        #"YAPE": ["Yape"],
    },
    "KARLA MONTESINOS": {
        #"MAYORES": ["P1", "P2", "P3", "P4", "P5"],
        "MENORES": ["P1", "P2", "P3", "P4"], # P1, P2
        #"PYME": ["P1", "P2", "P3"],
        "YAPE": ["Yape"],
    },
    "FABIOLA ROJAS": {
        "MAYORES": [ "P4", "P5"],
        #"MENORES": ["P1", "P2", "P3", "P4"], # P1, P2
        #"PYME": ["P1", "P2", "P3"],
        #"YAPE": ["Yape"],
    },
    "ARTURO ARCE": {
        #"MAYORES": ["P1", "P2", "P3", "P4", "P5"],
        "MENORES": ["P1", "P2", "P3", "P4"], # P1, P2
        #"PYME": ["P1", "P2", "P3"],
        "YAPE": ["Yape"],
    },
    "CAMILA ROSADO": {
        #"MAYORES": ["P1", "P2", "P3", "P4", "P5"],
        "MENORES": ["P1", "P2", "P3", "P4"], # P1, P2
        #"PYME": ["P1", "P2", "P3"],
        "YAPE": ["Yape"],
    },
    "ARTURO Y CAMILA": {
        #"MAYORES": ["P1", "P2", "P3", "P4", "P5"],
        "MENORES": ["P1", "P2", "P3", "P4"], # P1, P2
        #"PYME": ["P1", "P2", "P3"],
        "YAPE": ["Yape"],
    },
}

MENSAJES_NOC = [
    "CONTESTA Y CORTA LA LLAMADA",
    "CONTESTA Y CORTA LA LLAMDA",
    "CONTESTA Y CORTA",
    "CONTESTA Y NO RESPONDE",
    "CONTESTA Y NO RESPONDE LA LLAMADA",
    "DEJA CORRER LA LLAMADA (SILENCIO)",
    "DEJA CORRER LA LLAMADA SILENCIO",
    "DEJA CORRER LA LLAMADA",
    "SE HACE EL QUE NO ESCUCHA",
    "SE HACE EL QUE NO OYE",

    "NO CONTESTA - BUZÓN DE VOZ",
    "NO CONTESTA - BUZON DE VOZ",
    "NO CONTESTA BUZON DE VOZ",
    "CASILLA DE VOZ DIRECTA",
    "CASILLA DE VOZ",
    "LÍNEA OCUPADA",
    "LINEA OCUPADA",
    "TELÉFONO APAGADO",
    "TELEFONO APAGADO",
    "FUERA DE SERVICIO",
    "FUERA DE SERVICIO / SUSPENDIDO",

    "NÚMERO NO EXISTE",
    "NUMERO NO EXISTE",
    "NÚMERO NO EXISTE / SUSPENDIDO",
    "NÚMERO NO EXISTE SUSPENDIDO",
    "NUMERO NO EXISTE / SUSPENDIDO",
    "NUMERO NO EXISTE SUSPENDIDO"
]


def get_equipo_config(equipo: str) -> dict:
    """Obtiene la configuración de un equipo. Si no existe, retorna config por defecto."""
    return EQUIPOS_NOC.get(equipo, {"meta": 30, "rango_min": 26, "rango_max": 32, "hora_almuerzo": "12", "horas_bloqueadas": []})


def get_equipos_validos() -> list:
    """Retorna la lista de equipos válidos."""
    return list(EQUIPOS_NOC.keys())


def get_carteras_equipo(equipo: str) -> list:
    """Retorna las carteras permitidas por equipo."""
    equipo_key = str(equipo or "").strip().upper()
    carteras = EQUIPO_CARTERA_SEGMENTACIONES.get(equipo_key)
    if isinstance(carteras, dict):
        return list(carteras.keys())
    return []


def get_segmentaciones_equipo_cartera(equipo: str, cartera: str) -> list:
    equipo_key = str(equipo or "").strip().upper()
    cartera_key = str(cartera or "").strip().upper()
    return EQUIPO_CARTERA_SEGMENTACIONES.get(equipo_key, {}).get(cartera_key, [])
