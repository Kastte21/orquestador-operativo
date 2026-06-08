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
	-- [A] Primer CEF y Promesa (por cliente)
	DROP TABLE IF EXISTS #HitosCliente;

	;WITH HitosBase AS (
		SELECT
			g.documento,
			MIN(CASE WHEN g.contacto = 'CEF' THEN g.FechaHora END) AS fecha_primer_cef
		FROM #GestionMes g
		GROUP BY g.documento
	)
	SELECT
		h.documento,
		h.fecha_primer_cef,
		MIN(CASE WHEN p.fechahora_pdp >= h.fecha_primer_cef THEN p.fechahora_pdp END) AS fecha_primer_pdp,
		COUNT(DISTINCT p.IdCompromiso) AS total_pdps_generados
	INTO #HitosCliente
	FROM HitosBase h
	LEFT JOIN #PdpsGenMes p
		ON p.documento = h.documento
	GROUP BY h.documento, h.fecha_primer_cef;

	-- [B] Consolidado
	DROP TABLE IF EXISTS #ReporteGestPdp;
	SELECT 
		g.documento,
		COUNT(*) AS total_gestiones,
		COUNT(CASE WHEN g.contacto IN ('CEF', 'CNE') THEN 1 END) AS q_CefCne,
		COUNT(CASE WHEN g.contacto IN ('CEF') THEN 1 END) AS q_Cef,
		
		h.fecha_primer_cef,
		h.fecha_primer_pdp,
		h.total_pdps_generados,

		--  Cantidad de gestiones desde el primer CEF hasta una promesa
		COUNT(
			CASE 
				WHEN h.fecha_primer_cef IS NOT NULL 
					AND g.FechaHora > h.fecha_primer_cef
					AND g.FechaHora <= h.fecha_primer_pdp
				THEN 1 END
			) AS gestiones_cef_a_pdp,

		-- Horas del primer CEF hasta una promesa
		CASE 
			WHEN h.fecha_primer_cef IS NOT NULL AND h.fecha_primer_pdp IS NOT NULL 
			THEN DATEDIFF(HOUR, h.fecha_primer_cef, h.fecha_primer_pdp) 
			ELSE NULL 
		END AS horas_cef_a_pdp,

		-- Dias del primer CEF hasta una promesa
		CASE 
			WHEN h.fecha_primer_cef IS NOT NULL AND h.fecha_primer_pdp IS NOT NULL 
			THEN DATEDIFF(DAY, h.fecha_primer_cef, h.fecha_primer_pdp) 
			ELSE NULL 
		END AS dias_cef_a_pdp,

		CASE 
			WHEN h.total_pdps_generados > 0 THEN 1
			ELSE 0 
		END AS es_promesa
	INTO #ReporteGestPdp
	FROM #GestionMes g
	LEFT JOIN #HitosCliente h
		ON h.documento = g.documento
	GROUP BY g.documento,h.fecha_primer_cef, h.fecha_primer_pdp, h.total_pdps_generados;

	-- ============================================================================
    -- 3. Final
    -- ============================================================================
	DECLARE @fec_act DATETIME2 = (SELECT MAX(FechaHora) FROM #GestionMes); 

	DROP TABLE IF EXISTS sgbpo.bi.conversion_porcliente;
	SELECT
		@fec_act AS fecha_actualizacion,
		b.*,
		1 AS es_cliente,
		CASE WHEN r.total_gestiones > 0 THEN 1 ELSE 0 END AS tiene_gestion,
		ISNULL(r.total_gestiones, 0) AS total_gestiones,
		CASE WHEN r.q_CefCne > 0 THEN 1 ELSE 0 END AS es_contacto,
		ISNULL(r.q_CefCne, 0) AS total_contactos,
		-- CEF
		CASE WHEN r.q_Cef > 0 THEN 1 ELSE 0 END AS es_efectivo,
		ISNULL(r.q_Cef, 0) AS total_efectivos,
		r.fecha_primer_cef,
		-- PDPs
		ISNULL(r.es_promesa, 0) AS es_promesa,
		ISNULL(r.total_pdps_generados, 0) total_promesas,
		r.fecha_primer_pdp,
		-- METRICAS
		ISNULL(r.gestiones_cef_a_pdp, 0) AS gestiones_cef_a_pdp,
		ISNULL(r.horas_cef_a_pdp, 0) AS horas_cef_a_pdp,
		ISNULL(r.dias_cef_a_pdp, 0) AS dias_cef_a_pdp
	INTO sgbpo.bi.conversion_porcliente
	FROM #Base b
	LEFT JOIN #ReporteGestPdp r
		ON r.documento = b.documento
