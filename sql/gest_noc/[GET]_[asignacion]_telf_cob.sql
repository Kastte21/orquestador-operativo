DECLARE @fecha_actual DATE = GETDATE();
DECLARE @fecha_inicio DATE = DATEFROMPARTS(YEAR(@fecha_actual), MONTH(@fecha_actual), 1);
DECLARE @fecha_fin DATE = EOMONTH(@fecha_actual);

-- =====================================================
-- 1. Asignacion
-- =====================================================
-- [A] Asignacion
DROP TABLE IF EXISTS #Asignacion;

SELECT 
    MES_ASIGNACION AS codmes,
    FECASIGNACION AS fec_asignacion,
    IDC AS documento,
    NOMBRE_TITULAR AS cliente,
    CANT_CUENTAS AS cant_cuentas,
    CANT_CUENTAS_RETIRO AS cant_cuentas_ret,
    ESTADO_RETIRO AS estado_retiro,
    ESTADO_ASIGNACION AS estado_asignacion,
	estado_cliente AS situacion_cliente,
    Segmentacion AS segmentacion,
    caja_medicion,
    CARTERA AS cartera,
    SUB_CARTERA AS subcartera,
    Deuda_total_cliente AS deudatotalsoles,
    rango_deuda_cliente
INTO #Asignacion 
FROM bcp.fuente.asignacion_gestion_resultado WITH(NOLOCK)
WHERE CARTERA <> 'BCP CORESAC' 
  AND SUB_CARTERA <> 'BCP MENORES DP'
  AND ESTADO_RETIRO = 'ACTIVO'
  AND estado_cliente = 'DISCADOR';

CREATE CLUSTERED INDEX CIX_Asignacion ON #Asignacion(documento);

-- =====================================================
-- 3. Gestiones
-- =====================================================
--[A] Gestiones Virtuales y Reales Mes
DROP TABLE IF EXISTS #GestionesLite;
SELECT
	g.documento,
	TRY_CAST(g.Fecha AS date) AS fecha,
	TRY_CAST(g.Hora AS time) AS hora,
	g.IdGestion,
	g.IdIndicador,
	g.CodIndicador AS codindicador,
	pg.CodTipoContacto AS tipocontacto,
	'REAL' AS origen
INTO #GestionesLite
FROM bcp.dbo.gestion g WITH(NOLOCK)
INNER JOIN #Asignacion a
	ON a.documento = g.documento
INNER JOIN bcp.dbo.paleta_gestion pg WITH(NOLOCK)
	ON pg.IdIndicador = g.IdIndicador
INNER JOIN bcp.dbo.tipificacion_peso tp
	ON tp.idtipificacion = g.IdIndicador
WHERE TRY_CAST(g.Fecha AS date) BETWEEN @fecha_inicio AND @fecha_fin

UNION ALL

SELECT 
    gv.documento,
    TRY_CAST(gv.Fecha AS DATE) AS fecha,
    TRY_CAST(gv.Hora AS TIME) AS hora,
	gv.IdGestion,
	gv.IdIndicador,
	gv.CodIndicador AS codindicador,
    pg.CodTipoContacto AS tipocontacto,
    'VIRTUAL' AS origen
FROM Reportes_Excel_Cobranza.dbo.management_virtuales gv WITH(NOLOCK)
INNER JOIN #Asignacion a 
	ON a.documento = gv.documento
INNER JOIN Reportes_Excel_Cobranza.dbo.palette_management pg WITH(NOLOCK) 
	ON pg.IdIndicador = gv.IdIndicador
WHERE TRY_CONVERT(date, gv.Fecha) BETWEEN @fecha_inicio AND @fecha_fin
  AND gv.IdUsuario <> '220';

CREATE CLUSTERED INDEX CIX_GestLite ON #GestionesLite(documento, fecha);

--[B] Cobertura, intensidad
--[B] Calculo Cobertura e Intensidad Mes
DROP TABLE IF EXISTS #Cobertura;
SELECT
	g.documento,
	1 AS cobertura_total,
	MAX(CASE WHEN g.origen = 'REAL' THEN 1 ELSE 0 END) AS cobertura_real,
	SUM(CASE WHEN g.origen = 'REAL' THEN 1 ELSE 0 END) AS intensidad_real,
	MAX(CASE WHEN g.origen = 'VIRTUAL' THEN 1 ELSE 0 END) AS tiene_virtual
INTO #Cobertura
FROM #GestionesLite g
GROUP BY g.documento;
CREATE CLUSTERED INDEX CIX_Cobertura ON #Cobertura(documento);


--[C] Mejor gestion historica
DROP TABLE IF EXISTS #MejorGestionHist;
SELECT 
	x.documento,
	x.telefono AS telf_mjgest_hist,
	x.contacto AS contacto_mjgest_hist,
	x.nombreresultadocontacto AS resultadocontacto_mjgest_hist,
	x.descripcion AS resultado_mjgest_hist,
	x.fecha AS fecha_mjgest_hist,
	x.hora AS hora_mjgest_hist
INTO #MejorGestionHist
FROM (
	SELECT 
		g.documento,
		g.telefono,
		pg.tipocontacto,
		tp.contacto,
		rc.ordenvista + ' - ' + tp.nombreresultadocontacto AS nombreresultadocontacto,
		TRY_CAST(g.Fecha AS date) AS fecha,
		TRy_CAST(g.Hora AS time) AS hora,
		rc.descripcion,
		ROW_NUMBER() OVER(PARTITION BY g.documento ORDER BY tp.peso DESC, TRY_CAST(g.Fecha AS date) DESC, TRY_CAST(g.Hora AS time) DESC) AS rn
	FROM bcp.dbo.gestion g WITH(NOLOCK)
	INNER JOIN #Asignacion a
		ON a.documento = g.documento
	INNER JOIN bcp.dbo.paleta_gestion pg WITH(NOLOCK)
		ON pg.IdIndicador = g.IdIndicador
	INNER JOIN bcp.dbo.tipificacion_peso tp WITH(NOLOCK)
		ON tp.idtipificacion = g.IdIndicador
	INNER JOIN score_telefonos.dbo.resultado_contacto rc WITH(NOLOCK)
		ON rc.nombre = tp.nombreresultadocontacto
) x WHERE rn = 1;
CREATE CLUSTERED INDEX CIX_MejorHist ON #MejorGestionHist(documento);

-- [D] Telefonos
DROP TABLE IF EXISTS #Telf;

;WITH CTE_telf AS (
	SELECT 
		p.documento, 
		t.telefono,
		o.nombre AS origen, 
		ROW_NUMBER() OVER(PARTITION BY p.documento ORDER BY o.prioridad DESC) AS rn
	FROM score_telefonos.dbo.persona_telefono pt WITH(NOLOCK)
    INNER JOIN (
        SELECT p.idpersona, p.identificacion AS documento
        FROM score_telefonos.dbo.persona p WITH(NOLOCK)
        INNER JOIN #Asignacion a ON a.documento = p.identificacion
    ) p ON p.idpersona = pt.idpersona
	INNER JOIN (
		SELECT 
			t.idtelefono,
			t.telefono
		FROM score_telefonos.dbo.telefono t WITH(NOLOCK)
		WHERE t.estado = 'A' 
			AND LEN(t.telefono) = 9 
			AND LEFT(t.telefono,1) = '9'
			AND t.telefono NOT IN ('900000000', '999999999') 
			AND t.telefono IS NOT NULL
	) t ON t.idtelefono = pt.idtelefono
	INNER JOIN score_telefonos.dbo.origen o WITH(NOLOCK)
		ON o.idorigen = pt.idorigen
)
SELECT 
    documento, 
    telefono, 
    origen
INTO #Telf
FROM CTE_telf
WHERE rn = 1;

CREATE CLUSTERED INDEX CIX_Telf ON #Telf(documento);
-- =====================================================
-- 4. Consulta Final
-- =====================================================
;WITH CTE AS (
	SELECT
		a.codmes,
		a.fec_asignacion,
		a.documento,
		a.cliente,
		a.cant_cuentas,
		a.cant_cuentas_ret,
		a.estado_retiro,
		a.situacion_cliente,
		a.estado_asignacion,
		CASE 
			WHEN a.segmentacion NOT LIKE 'P%' AND a.cartera = 'BCP YAPE' THEN 'Yape'
			ELSE a.segmentacion 
		END AS segmentacion,
		a.caja_medicion,
		a.deudatotalsoles AS deudatotalacumulado,
		CASE
			WHEN a.cartera LIKE '%MAYORES%' THEN 'MAYORES'
			WHEN a.cartera LIKE '%PYME%' THEN 'PYME'
			WHEN a.cartera LIKE '%MENORES%' THEN 'MENORES'
			WHEN a.cartera LIKE '%YAPE%' THEN 'YAPE'
			ELSE 'OTROS'
		END AS cartera,
		a.subcartera,
		ISNULL(cob.cobertura_total, 0) AS cobertura_asesor,
		mjh.telf_mjgest_hist,
		ISNULL(mjh.contacto_mjgest_hist,'SG') AS contacto_mjgest_hist,
		ISNULL(mjh.resultadocontacto_mjgest_hist,'SG') AS resultadocontacto_mjgest_hist,
		ISNULL(mjh.resultado_mjgest_hist,'Sin Gestion') AS resultado_mjgest_hist,
		mjh.fecha_mjgest_hist,
		t.telefono,
		t.origen
	FROM #Asignacion a
	INNER JOIN #Telf t 
		ON a.documento = t.documento
	LEFT JOIN #Cobertura cob 
		ON a.documento = cob.documento
	LEFT JOIN #MejorGestionHist mjh 
		ON a.documento = mjh.documento
)
SELECT * FROM CTE
WHERE cobertura_asesor = 0
AND deudatotalacumulado >= 200;