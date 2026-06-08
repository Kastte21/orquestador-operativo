USE [sgbpo]
GO
/****** Object:  StoredProcedure [dbo].[sp_Procesar_gestiones_asesor_mes]    Script Date: 13/05/2026 12:16:34 p. m. ******/
SET ANSI_NULLS ON
GO
SET QUOTED_IDENTIFIER ON
GO

ALTER PROCEDURE [dbo].[sp_Procesar_gestiones_asesor_mes]
AS
BEGIN
    SET NOCOUNT ON;

    -- =====================================================
    -- 0. Variables
    -- =====================================================
    DECLARE @fecha_act DATE = GETDATE();
	DECLARE @fecha_inicio DATE = DATEFROMPARTS(YEAR(@fecha_act), MONTH(@fecha_act), 1);
	DECLARE @fecha_final DATE = EOMONTH(@fecha_Act);

    -- ============================================================================
    -- 1. Fuente
    -- ============================================================================
    DROP TABLE IF EXISTS #Base;

    SELECT 
        IDC AS documento,
		-- Deuda
		Deuda_total_cliente,
		rango_deuda_cliente,
		DEUDATOTAL_C_DESC_CAMP,
		RANGO_DEUDATOTAL_C_DESC_CAMP,

		-- Info Adicional
		RANGO_MORA,
		rango_antiguedad,
		rango_edad,
		rcc,
		RANGO_ANIO_CASTIGO,

		-- Segmentos
		Segmentacion,
        CARTERA, 
        caja_medicion, 
        AGRUPAMIENTO_INTERNO, 
        SUB_CARTERA
    INTO #Base
    FROM bcp.fuente.asignacion_gestion_resultado WITH(NOLOCK)
    WHERE SUB_CARTERA NOT IN ('BCP CORESAC', 'BCP MENORES DP');

    CREATE CLUSTERED INDEX CIX_Base_Doc ON #Base(documento);

    -- ============================================================================
    -- 2. Gestiones Asesor
    -- ============================================================================
    DROP TABLE IF EXISTS #gestotales;

    SELECT 
        COALESCE(g.CodIndicador,cd.CodIndicador) AS CodIndicador, 
        g.Fecha, 
        g.Hora,
        TRY_CAST(g.Fecha + ' ' + g.Hora AS DATETIME2) AS FechaHora,
        g.IdGestion, 
        g.documento, 
        g.telefono, 
        g.IdIndicador,
        tp.contacto AS contacto_tp,
        tp.nombreresultadocontacto,
        tp.tipotipificacion,
        tp.resultado,
		g.respast,
		g.agente_registro,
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
		COALESCE(hc.jefatura, s.jefetura) AS jefatura
	INTO #gestotales
    FROM bcp.dbo.gestion g WITH(NOLOCK)
	INNER JOIN bcp.dbo.paleta_gestion pg WITH(NOLOCK)
		ON pg.IdIndicador = g.IdIndicador
    INNER JOIN bcp.dbo.tipificacion_peso tp WITH(NOLOCK)
        ON tp.idtipificacion = g.IdIndicador
	LEFT JOIN bcp.dbo.codindicadornew cd WITH(NOLOCK)
		ON cd.IdIndicador = g.IdIndicador
	INNER JOIN Reportes_Excel_Cobranza.dbo.users u WITH(NOLOCK)
		ON u.IdUsuario = g.IdUsuario
	LEFT JOIN Reportes_Excel_Cobranza.dbo.tb_asignacion_supervisor s WITH(NOLOCK)
		ON s.USUARIO_UCM = u.Usuario
	LEFT JOIN sgbpo.dbo.HC_hist hc
		ON hc.usuario_ucm = u.Usuario
		AND hc.fecha_hc = g.Fecha
    WHERE g.Fecha BETWEEN @fecha_inicio AND @fecha_final
		--AND hc.fecha_hc IS NOT NULL; 
    CREATE CLUSTERED INDEX CIX_GestTot_Telf_Doc ON #gestotales(telefono, documento, FechaHora);

    -- =====================================================
    -- 3. Telefonos
    -- =====================================================
	DROP TABLE IF EXISTS #Telf;

	;WITH Telf AS (
		SELECT 
			p.documento, 
			t.telefono,
			o.nombre AS origentelf,
			o.prioridad,
			ROW_NUMBER() OVER(PARTITION BY p.documento, t.telefono ORDER BY o.prioridad ASC) AS rn
		FROM score_telefonos.dbo.persona_telefono pt WITH(NOLOCK)
		INNER JOIN (
			SELECT p.idpersona, p.identificacion AS documento
			FROM score_telefonos.dbo.persona p WITH(NOLOCK)
			INNER JOIN bcp.fuente.asignacion a ON a.IDC = p.identificacion
		) p ON p.idpersona = pt.idpersona
		INNER JOIN (
			SELECT t.idtelefono, t.telefono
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
	SELECT *
	INTO #Telf
	FROM Telf
	WHERE rn = 1;

	CREATE CLUSTERED INDEX CIX_Telf_DocTelf ON #Telf(documento, telefono);

    -- =====================================================
    -- 4. Calificacion Telefonos
    -- =====================================================
    DROP TABLE IF EXISTS #CalfMarc;
    
    ;WITH CalfMarc AS (
        SELECT 
            telefono, 
            estado, 
            fechaactualizacion,
            ROW_NUMBER() OVER(PARTITION BY telefono ORDER BY fechaactualizacion ASC) AS rn
        FROM score_telefonos.dbo.calificacion_marcador WITH (NOLOCK)
    )
    SELECT telefono, estado, fechaactualizacion
    INTO #CalfMarc 
    FROM CalfMarc
    WHERE rn = 1;

    CREATE CLUSTERED INDEX CIX_CalfMarc_Telf_Fec ON #CalfMarc(telefono, fechaactualizacion);
	
    -- =====================================================
    -- 5. Promesas Generadas en el mes
    -- =====================================================
	DROP TABLE IF EXISTS #pdps;

	SELECT 
		p.FechaCompromiso, 
		p.FechaGenero,
		p.IdGestion,
		p.IdCompromiso,
		p.NumeroOperacion,
		CASE
			WHEN tp.moneda = 'D' THEN p.monto * tp.valor
			ELSE p.monto
		END AS monto_pdp_soles,
		g.documento
	INTO #pdps
	FROM bcp.dbo.compromiso p WITH (NOLOCK)
	INNER JOIN bcp.dbo.tipo_cambio tp WITH (NOLOCK)
		ON tp.periodo = FORMAT(GETDATE(), 'yyyyMM')
	INNER JOIN #gestotales g
		ON g.IdGestion = p.IdGestion
	WHERE CAST(p.FechaGenero AS date) BETWEEN @fecha_inicio AND @fecha_final;

    -- =====================================================
    -- 6. Pagos en el mes
    -- =====================================================
	DROP TABLE IF EXISTS #pagos;

	SELECT 
		pa.FechaPago,
		pa.IdCompromiso,
		pa.NumeroOperacion,
		a.IDC,
		g.IdGestion,
		CASE
			WHEN pa.moneda = 'D' THEN pa.monto * tp.valor
			ELSE pa.monto
		END AS monto_pago_soles
	INTO #pagos
	FROM bcp.dbo.pago pa
	INNER JOIN bcp.dbo.compromiso p
		ON p.IdCompromiso = pa.IdCompromiso
	INNER JOIN (
		SELECT IDC
		FROM bcp.fuente.asignacion
		) a ON a.IDC = pa.documento
	INNER JOIN bcp.dbo.gestion g
		ON g.IdGestion = p.IdGestion
	INNER JOIN bcp.dbo.tipo_cambio tp
		ON tp.periodo = FORMAT(GETDATE(), 'yyyyMM')
	WHERE FechaPago BETWEEN @fecha_inicio AND @fecha_final;

	-- =====================================================
	-- 7. Consolidado de Exitos (Promesas y Pagos)
	-- =====================================================

	DROP TABLE IF EXISTS #PdpsGestion;

	SELECT 
		p.IdGestion,
		COUNT(DISTINCT p.IdCompromiso) AS q_promesas,
		SUM(p.monto_pdp_soles) AS monto_pdp
	INTO #PdpsGestion
	FROM #pdps p
	GROUP BY p.IdGestion;

	DROP TABLE IF EXISTS #PagosGestion;

	SELECT 
		pa.IdGestion,
		COUNT(*) AS q_pagos,
		SUM(ISNULL(pa.monto_pago_soles, 0)) AS monto_pagado
	INTO #PagosGestion
	FROM #pagos pa 
	GROUP BY pa.IdGestion;

    -- =====================================================
    -- 8. Gestiones cruce con Calificacion
    -- =====================================================
    DROP TABLE IF EXISTS #calftelf;
    
    SELECT 
        CAST(gt.Fecha AS DATE) AS Fecha,
        CAST(gt.Hora AS TIME) AS Hora,
        gt.FechaHora AS fechahora_gestion,
        gt.documento,
        gt.telefono,
        gt.IdGestion,
        gt.CodIndicador AS codindicador_ucm,
        gt.contacto_tp AS tipo_contacto,
        gt.nombreresultadocontacto AS tipo_contacto_detalle,
        gt.tipotipificacion,
        gt.resultado AS tipificacion,
        cm.estado AS estado_telf,
        cm.fechaactualizacion AS fecestado_telf,
        COUNT(gt.telefono) OVER(PARTITION BY gt.telefono) AS cant_gest_telf,
		gt.respast AS tipo_marcacion,
		gt.agente_registro AS usuario_asesor,
		gt.nombres AS nombre_asesor,
		gt.supervisor,
		gt.jefatura,
		ROW_NUMBER() OVER(PARTITION BY gt.documento ORDER BY gt.FechaHora ASC) AS nro_intento_cliente
    INTO #calftelf
    FROM #gestotales gt
    LEFT JOIN #CalfMarc cm
        ON cm.telefono = gt.telefono
        AND cm.fechaactualizacion < gt.FechaHora;

    -- =====================================================
    -- 9. Final
    -- =====================================================
	DROP TABLE IF EXISTS sgbpo.dbo.reporte_gestiones_mes_asesor;

	SELECT
		ISNULL(t.origentelf, 'OTRO') AS origen_telefono,
		t.prioridad AS prioridad_origen_telf,
		b.Deuda_total_cliente,
		b.rango_deuda_cliente,
		b.DEUDATOTAL_C_DESC_CAMP AS deuda_con_dsct_campania,
		b.RANGO_DEUDATOTAL_C_DESC_CAMP AS rango_deuda_con_dsct_campania,
		ISNULL(b.rcc,0) AS rcc,
		b.RANGO_ANIO_CASTIGO,
		b.Segmentacion,
        b.CARTERA, 
        b.caja_medicion, 
        b.SUB_CARTERA,
		c.*,
		CASE WHEN c.cant_gest_telf > 0 THEN 1 ELSE 0 END AS tiene_gest_asesor,
		CASE WHEN c.estado_telf = 'Invalido' AND tipo_contacto = 'NOC' THEN 1 ELSE 0 END AS es_invalido,
		CASE WHEN c.tipo_contacto IN ('CEF', 'CNE') THEN 1 ELSE 0 END AS es_contacto,
		CASE WHEN c.tipo_contacto = 'CEF' THEN 1 ELSE 0 END AS es_efectivo,

		ISNULL(pdpg.q_promesas,0) AS q_promesas,
		ISNULL(pagg.q_pagos,0) AS q_pagos,
		-- Flags de Éxito
		CASE 
			WHEN pdpg.q_promesas > 0  THEN 1 
			ELSE 0 
		END AS es_promesa,

		CASE 
			WHEN pagg.q_pagos > 0 THEN 1 
			ELSE 0 
		END AS es_pago,

		CASE 
			WHEN pdpg.q_promesas > 0 OR pagg.q_pagos > 0  THEN 1 
			ELSE 0 
		END AS es_exito,

		ISNULL(
			DATEDIFF(HOUR, 
				LAG(c.fechahora_gestion) OVER(PARTITION BY b.documento ORDER BY c.fechahora_gestion ASC), 
				c.fechahora_gestion
			), 0
		) AS horas_desde_ult_gestion,
		CASE 
			WHEN c.tipo_contacto = 'CEF' 
			AND ROW_NUMBER() OVER(PARTITION BY c.documento, c.tipo_contacto ORDER BY c.fechahora_gestion ASC) = 1 
			THEN 1 ELSE 0 
		END AS es_primer_cef,
		--  no incluye la fila actual, solo las anteriores.
		COUNT(CASE WHEN c.tipo_contacto = 'CEF' THEN 1 END) 
			OVER(PARTITION BY c.documento ORDER BY c.fechahora_gestion ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS cant_cef_previos 
	INTO sgbpo.dbo.reporte_gestiones_mes_asesor
	FROM #calftelf c
	INNER JOIN #Base b
		ON b.documento = c.documento
	LEFT JOIN #Telf t
		ON t.telefono = c.telefono
		AND t.documento = c.documento
	LEFT JOIN #PdpsGestion pdpg
		ON pdpg.IdGestion = c.IdGestion
	LEFT JOIN #PagosGestion pagg 
		ON pagg.IdGestion = c.IdGestion;

END
