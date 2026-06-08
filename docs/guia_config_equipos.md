# Guía de Configuración - Generación de Gestiones NOC

## Propósito del Archivo

El archivo `scripts/noc/config_equipos.py` es el cerebro central que controla cómo se generan las gestiones NOC para cada asesor. Define:

- Meta diaria de gestiones por asesor
- Rangos horarios permitidos para generar
- Usuarios excluidos del proceso
- Equipos y carteras asignadas
- Prioridades de contacto

---

## Configuración Principal

### HORAS_BLOQUEADAS_GLOBALES
```python
HORAS_BLOQUEADAS_GLOBALES = ["08"]  #["07", "19"]
```
- Qué hace: Impide generar gestiones en estas horas
- Ejemplo: Si es `"08"`, no se generarán gestiones entre 08:00-08:59
- Por qué: Evita generar en horas de reuniones o inicio de jornada

### HORA_LIMITE_GENERACION
```python
HORA_LIMITE_GENERACION = "18:00:00"
```
- Qué hace: Después de esta hora, el sistema genera menos gestiones
- Comportamiento: Si una gestión cae después de las 18:00, se reasigna a otra hora

---

## Usuarios Excluidos

### USUARIOS_NO_SE_AGREGAN_GESTIONES
```python
USUARIOS_NO_SE_AGREGAN_GESTIONES = [
    'ARNICK STEFAN SALDAÑA LAQUI',
    'DIANA DEMO',
    'LUIGUI DEMO',
    # ... más usuarios
]
```
- Qué hace: Estos usuarios NO recibirán gestiones generadas
- Casos comunes:
  - Usuarios DEMO (pruebas)
  - Supervisores que no gestionan
  - Personal de apoyo
  - Usuarios en vacaciones o licencia

---

## Configuración CEF (Cierre de Eficacia)

### USUARIO_PARA_CEF
```python
USUARIO_PARA_CEF = ["SMEJIA","AVERA","MRETAMOZO","LCCRUZ","CAFLORES","DTICONA","VALCOCER","BTARQUI","DALVAREZ"]
```
- Qué hace: Define quiénes participan en proceso CEF
- Diferencia: Es una lista específica para CEF, independiente de NOC

### RANGO_CEF
```python
RANGO_CEF = {"rango_min": 8, "rango_max": 12}
```
- Qué hace: Para cada usuario CEF, asigna un límite aleatorio entre 8 y 12 gestiones
- Cómo funciona: Cada vez que ejecutas CEF, cada usuario recibe un número aleatorio en ese rango

---

## Configuración de Equipos

### EQUIPOS_NOC
```python
EQUIPOS_NOC = {
    "EYMIE BEGAZO": {
        "meta": 25,                    # Meta diaria de gestiones
        "rango_min": 22,              # Mínimo de gestiones aceptables
        "rango_max": 29,              # Máximo de gestiones aceptables
        "hora_almuerzo": "13",        # Hora de almuerzo (no genera)
        "horas_bloqueadas": []        # Horas específicas bloqueadas para este usuario
    },
    # ... más usuarios
}
```

### Explicación de cada campo:

| Campo | Función | Ejemplo |
|-------|---------|---------|
| `meta` | Objetivo ideal de gestiones diarias | 25 gestiones al día |
| `rango_min` | Mínimo aceptable para empezar a generar | Si tiene menos de 22, puede recibir gestiones |
| `rango_max` | Tope máximo de gestiones permitidas | Nunca más de 29 gestiones |
| `hora_almuerzo` | Hora libre (no genera) | 13 = 1:00 PM |
| `horas_bloqueadas` | Horas personalizadas bloqueadas | ["08", "17"] = no genera a 8 AM ni 5 PM |

### Lógica del Rango (rango_min y rango_max)

**¿Cómo funciona el sistema correctamente?**

El sistema genera gestiones si el usuario tiene MENOS gestiones que la `meta`. Cuando genera, el objetivo está entre `rango_min` y `rango_max`.

1. **Si el usuario tiene MENOS de `meta` gestiones**:
   - El sistema genera un objetivo aleatorio entre `rango_min` y `rango_max`
   - Ejemplo: Si tiene 18 (menos de 25), generará un objetivo entre 22-29 gestiones

2. **Si el usuario tiene IGUAL o MÁS de `meta` gestiones**:
   - NO recibe más gestiones
   - Ejemplo: Si tiene 25 o más, no recibe más gestiones

3. **¿Para qué sirve el rango entonces?**
   - `rango_min`: Mínimo que puede generar si está bajo meta
   - `rango_max`: Máximo que puede generar si está bajo meta
   - El objetivo final es aleatorio dentro de ese rango

**Ejemplo práctico con EYMIE BEGAZO:**
- `rango_min`: 22
- `meta`: 25  
- `rango_max`: 29

| Gestiones actuales | ¿Recibe más? | Objetivo aleatorio | ¿Por qué? |
|-------------------|-------------|-------------------|-----------|
| 18 | Sí | Entre 22-29 | Está bajo meta (25), genera objetivo aleatorio |
| 22 | Sí | Entre 22-29 | Está bajo meta (25), genera objetivo aleatorio |
| 24 | Sí | Entre 22-29 | Está bajo meta (25), genera objetivo aleatorio |
| 25 | No | - | Alcanzó meta, no genera más |
| 27 | No | - | Alcanzó meta, no genera más |
| 29 | No | - | Alcanzó meta, no genera más |

**En resumen:**
- **Condición principal**: Generar si tiene < meta
- **Rango min-max**: Define el objetivo aleatorio cuando genera
- **Meta**: Umbral para decidir si genera o no

---

## Prioridades de Contacto

### PRIORIDAD_CONTACTO_ASIGNACION
```python
PRIORIDAD_CONTACTO_ASIGNACION = ["NOC", "SG", "CNE", "CEF"]
```
- Qué hace: Orden de prioridad al asignar contactos
- Cómo funciona: 
  1. Primero intenta asignar contactos NOC
  2. Si no hay, intenta con SG
  3. Luego CNE
  4. Finalmente CEF

---

## Carteras por Equipo

### EQUIPO_CARTERAS
```python
EQUIPO_CARTERAS = {
    "EYMIE BEGAZO": ["MAYORES", "PYME"],
    "SOFIA PEÑA": ["MENORES", "YAPE"],
    # ...
}
```
- Qué hace: Define qué carteras maneja cada equipo
- Uso: Para asignar clientes del tipo correcto a cada asesor

---

## Flujo de Generación

### 1. Filtrado de Usuarios
```python
# Se excluyen usuarios de USUARIOS_NO_SE_AGREGAN_GESTIONES
usuarios_validos = [u for u in todos_usuarios if u not in USUARIOS_NO_SE_AGREGAN_GESTIONES]
```

### 2. Verificación de Metas
```python
# Para cada usuario, verifica cuántas gestiones ya tiene
gestiones_actuales = contar_gestiones(usuario, fecha)
if gestiones_actuales < meta:
    # Puede recibir más gestiones
```

### 3. Asignación Horaria
```python
# Evita horas bloqueadas (globales y personales)
if hora_actual in HORAS_BLOQUEADAS_GLOBALES:
    continue  # Saltar esta hora
if hora_actual in usuario["horas_bloqueadas"]:
    continue  # Saltar esta hora
```

### 4. Generación Final
```python
# Asigna gestiones respetando todos los filtros
asignar_gestion(usuario, cliente, hora, tipo_contacto)
```

---

## Casos de Uso Comunes

### Agregar nuevo usuario
```python
# 1. Agregar a EQUIPOS_NOC
"JUAN PEREZ": {
    "meta": 20,
    "rango_min": 18,
    "rango_max": 25,
    "hora_almuerzo": "13",
    "horas_bloqueadas": ["08"]
},

# 2. Agregar a EQUIPO_CARTERAS
"JUAN PEREZ": ["MENORES", "YAPE"],
```

### Usuario de vacaciones
```python
# Agregar a lista de excluidos temporalmente
USUARIOS_NO_SE_AGREGAN_GESTIONES.append("JUAN PEREZ")
```

### Cambiar meta temporalmente
```python
# Reducir meta para temporada baja
"EYMIE BEGAZO": {"meta": 15, ...}  # Era 25
```

### Bloquear hora específica
```python
# Reunión los lunes a las 10 AM
"EYMIE BEGAZO": {"horas_bloqueadas": ["10"], ...}
```

---

## Tips de Configuración

### Metas realistas
- Revisa historial de gestiones reales
- Considera capacidad del equipo
- Ajusta según temporada

### Horas bloqueadas inteligentes
- Reuniones de equipo
- Capacitaciones
- Horas pico de llamadas entrantes

### Exclusiones temporales
- Vacaciones: agregar a `USUARIOS_NO_SE_AGREGAN_GESTIONES`
- Capacitación: bloquear horas específicas
- Baja performance: reducir `meta` temporalmente

### Prioridades flexibles
- Cambia `PRIORIDAD_CONTACTO_ASIGNACION` según estrategia
- Ejemplo: enfocar en CEF en fin de mes

---

## Debug y Monitoreo

### Logs clave a observar:
```
INFO - Usuario EYMIE BEGAZO: meta=25, actuales=18, necesita=7
INFO - Hora 10:00 bloqueada para usuario EYMIE BEGAZO
INFO - Asignando gestión NOC a EYMIE BEGAZO
```

### Métricas importantes:
- Cumplimiento de metas: ¿Cuántos usuarios alcanzan su meta?
- Distribución horaria: ¿Se están usando todas las horas?
- Tipos de contacto: ¿Se respetan las prioridades?

---

## Problemas Comunes

### "No genera gestiones para un usuario"
**Verificar:**
1. ¿Está en `USUARIOS_NO_SE_AGREGAN_GESTIONES`?
2. ¿Ya alcanzó su `meta`?
3. ¿Están todas sus horas bloqueadas?

### "Genera muy pocas gestiones"
**Verificar:**
1. ¿La `meta` es muy alta?
2. ¿Hay muchas `HORAS_BLOQUEADAS_GLOBALES`?
3. ¿Los usuarios tienen `horas_bloqueadas` personales?

### "Genera a horas incorrectas"
**Verificar:**
1. ¿`HORA_LIMITE_GENERACION` está configurada?
2. ¿Hay conflictos entre horas globales y personales?

---

## Mejores Prácticas

1. **Documentar cambios**: Anota en comentarios el motivo de cada cambio
2. **Pruebas incrementales**: Cambia un usuario a la vez, no todos
3. **Monitoreo diario**: Revisa los logs después de cada cambio
4. **Backup**: Guarda una copia antes de cambios grandes
5. **Comunicación**: Avisa al equipo sobre cambios en metas

---

## Resumen

`config_equipos.py` es como el director de orquesta de la generación NOC:
- Define quién toca (usuarios)
- Define cuándo tocan (horarios)
- Define qué tocan (metas y carteras)
- Asegura que todo suene en armonía (prioridades y filtros)

Configúralo bien y tu generación NOC funcionará perfectamente.
