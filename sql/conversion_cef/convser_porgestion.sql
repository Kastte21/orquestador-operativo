    -- =====================================================
    -- 0. Variables
    -- =====================================================
    DECLARE @fecha_act DATE = GETDATE();
	DECLARE @fecha_inicio DATE = DATEFROMPARTS(YEAR(@fecha_act), MONTH(@fecha_act), 1);
	DECLARE @fecha_final DATE = EOMONTH(@fecha_Act);

    -- ============================================================================
    -- 1. Fuente
    -- ============================================================================
    DROP TABLE IF EXISTS #Base
	SELECT 
        a.IDC AS documento,
		-- Deuda
		a.DEUDATOTAL AS Deuda_total_cliente,
		a.rango_deuda_cliente,
		a.DEUDATOTAL_C_DESC_CAMP,
		a.RANGO_DEUDATOTAL_C_DESC_CAMP,

		-- Info Adicional
		a.RANGO_MORA,
		a.rango_antiguedad,
		a.rango_edad,
		a.rcc,
		a.RANGO_ANIO_CASTIGO,

		-- Segmentos
		CASE
			WHEN a.DESGRUPOFUNCIONAL IS NULL THEN 'SIN GRUPO'
			WHEN a.DESGRUPOFUNCIONAL LIKE 'Castigo_Yape' THEN 'Yape'
			WHEN a.DESGRUPOFUNCIONAL LIKE '%Castigo Coresa%' THEN 'Co'
			ELSE SUBSTRING(a.DESGRUPOFUNCIONAL, CHARINDEX('P', a.DESGRUPOFUNCIONAL), 2)
		END AS Segmentacion,
        a.CARTERA, 
        a.caja_medicion, 
        a.AGRUPAMIENTO_INTERNO, 
        a.SUB_CARTERA
    INTO #Base
    FROM bcp.fuente.asignacion a WITH(NOLOCK)
    WHERE a.SUB_CARTERA NOT IN ('BCP CORESAC');

    CREATE CLUSTERED INDEX CIX_Base_Doc ON #Base(documento);

	-- ============================================================================
    -- 2. Gestiones
    -- ============================================================================
	-- [A] Gestiones mes
	DROP TABLE IF EXISTS #GestionMes;

	SELECT 
		g.CodIndicador,
		g.Fecha,
		g.Hora,
		TRY_CAST(g.Fecha + ' ' + g.Hora AS DATETIME2) AS FechaHora,
		g.IdGestion,
		g.IdUsuario,
		g.agente_registro AS usuario_ucm,
		g.documento,
		COALESCE(hc.nombre, u.nombres) AS nombres,
		CASE
			WHEN COALESCE(hc.supervisor, s.supervisor) LIKE '%EDWARD%' THEN 'EDWARD VILLANUEVA'
			WHEN COALESCE(hc.supervisor, s.supervisor) LIKE '%EYMIE%' THEN 'EYMIE BEGAZO'
			WHEN COALESCE(hc.supervisor, s.supervisor) LIKE '%MARIA%' THEN 'MARIA JOSE MANSILLA'
			WHEN COALESCE(hc.supervisor, s.supervisor) LIKE '%FABIOLA%' THEN 'FABIOLA ROJAS'
			WHEN COALESCE(hc.supervisor, s.supervisor) LIKE '%SOFIA%' THEN 'SOFIA PEÑA'
			WHEN COALESCE(hc.supervisor, s.supervisor) LIKE '%KARLA%' THEN 'KARLA MONTESINOS'
			WHEN COALESCE(hc.supervisor, s.supervisor) LIKE '%BARBARA%' THEN 'BARBARA MEJIAS'
			WHEN COALESCE(hc.supervisor, s.supervisor) LIKE '%ARTURO Y CAMILA%' THEN 'ARTURO Y CAMILA'
			ELSE 'SIN SUPER'
		END AS supervisor,
		COALESCE(hc.jefatura, s.jefetura) AS jefatura,
		tp.contacto,
		g.telefono,
		DATEPART(HOUR, CAST(g.Hora AS time)) AS hor
	INTO #GestionMes
	FROM bcp.dbo.gestion g WITH(NOLOCK)
	INNER JOIN bcp.dbo.paleta_gestion pg WITH(NOLOCK)
		ON pg.IdIndicador = g.IdIndicador
	INNER JOIN bcp.dbo.tipificacion_peso tp WITH(NOLOCK)
		ON tp.idtipificacion = g.IdIndicador
	INNER JOIN bcp.dbo.usuario u WITH(NOLOCK)
		ON u.IdUsuario = g.IdUsuario
	LEFT JOIN sgbpo.dbo.HC_hist hc WITH(NOLOCK)
		ON hc.usuario_ucm = u.Usuario
		AND hc.fecha_hc = g.Fecha
	LEFT JOIN Reportes_Excel_Cobranza.dbo.tb_asignacion_supervisor s WITH(NOLOCK)
		ON s.USUARIO_UCM = u.Usuario
	INNER JOIN #Base asig
		ON asig.documento = g.documento
	WHERE Fecha BETWEEN @fecha_inicio AND @fecha_final;
	
	-- [B] PDPs cantidad generados y compromisos mes
	DROP TABLE IF EXISTS #PdpsGenMes;
	SELECT 
		pdp.IdGestion,
		pdp.IdCompromiso,
		pdp.FechaGenero AS fechahora_pdp,
		pdp.FechaCompromiso,
		gest.documento
	INTO #PdpsGenMes
	FROM bcp.dbo.compromiso pdp WITH (NOLOCK)
	INNER JOIN #GestionMes gest
		ON pdp.IdGestion = gest.IdGestion
	WHERE CAST(pdp.FechaGenero AS date) BETWEEN @fecha_inicio AND @fecha_final;

	-- ============================================================================
    -- 2. Indicadores
    -- ============================================================================
	-- [A] Metricas cliente y PDPs
	DROP TABLE IF EXISTS #MetricasPdps;
	SELECT
		documento,
		MIN(fechahora_pdp) AS fecha_primer_pdp,
		COUNT(DISTINCT IdCompromiso) AS total_pdps_generados
	INTO #MetricasPdps
	FROM #PdpsGenMes
	GROUP BY documento;

	DROP TABLE IF EXISTS sgbpo.bi.conversion_porgestion;
	SELECT 
		-- Base
		a.documento,
		a.Deuda_total_cliente,
		a.rango_deuda_cliente,
		a.DEUDATOTAL_C_DESC_CAMP,
		a.RANGO_DEUDATOTAL_C_DESC_CAMP,
		a.RANGO_MORA,
		a.rango_antiguedad,
		a.rango_edad,
		a.rcc,
		a.RANGO_ANIO_CASTIGO,
		a.Segmentacion,
        a.CARTERA, 
        a.caja_medicion, 
        a.AGRUPAMIENTO_INTERNO, 
        a.SUB_CARTERA,
		-- Gestion
		g.CodIndicador,
		g.Fecha,
		g.Hora,
		g.FechaHora,
		g.IdGestion,
		g.IdUsuario,
		g.usuario_ucm,
		g.nombres,
		g.supervisor,
		g.jefatura,
		g.contacto,
		g.telefono,
		g.hor,

		-- Indicadores PDPs
		mp.fecha_primer_pdp,
		ISNULL(mp.total_pdps_generados, 0) AS total_pdps_generados,
		-- Indicadores Gestiones
		COUNT(*) OVER(PARTITION BY g.documento) AS total_gestiones_cliente,
		COUNT(CASE WHEN g.contacto IN ('CEF', 'CNE') THEN 1 END) OVER(PARTITION BY g.documento) AS total_contacto_cliente,
		COUNT(CASE WHEN g.contacto = 'CEF' THEN 1 END) OVER(PARTITION BY g.documento) AS total_efectivo_cliente,
		COUNT(CASE WHEN g.contacto IN ('CEF', 'CNE') THEN 1 END) OVER(PARTITION BY g.documento, CAST(g.FechaHora AS date)) AS total_contacto_dia,
		COUNT(CASE WHEN g.contacto = 'CEF' THEN 1 END) OVER(PARTITION BY g.documento, CAST(g.FechaHora AS date)) AS total_efectivo_dia,
		CASE WHEN g.contacto IN ('CEF', 'CNE') THEN 1 ELSE 0 END AS es_contacto,
		CASE WHEN g.contacto = 'CEF' THEN 1 ELSE 0 END AS es_efectivo,
		CASE WHEN ISNULL(mp.total_pdps_generados, 0) > 0 THEN 1 ELSE 0 END AS cliente_promesa
	INTO sgbpo.bi.conversion_porgestion
	FROM #GestionMes g
	INNER JOIN #Base a
		ON a.documento = g.documento
	LEFT JOIN #MetricasPdps mp
		ON mp.documento = g.documento
