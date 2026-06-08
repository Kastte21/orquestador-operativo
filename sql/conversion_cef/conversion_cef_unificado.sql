-- =====================================================
-- Conversion CEF unificado
-- Salidas:
--   1) sgbpo.bii.conversion_porcliente
--   2) sgbpo.bi.conversion_porgestion
-- =====================================================

-- =====================================================
-- 0. Variables
-- =====================================================
DECLARE @fecha_act DATE = GETDATE();
DECLARE @fecha_inicio DATE = DATEFROMPARTS(YEAR(@fecha_act), MONTH(@fecha_act), 1);
DECLARE @fecha_final DATE = EOMONTH(@fecha_act);

-- =====================================================
-- 1. Fuente base
-- =====================================================
DROP TABLE IF EXISTS #Base;
SELECT
    a.IDC AS documento,
    a.DEUDATOTAL AS Deuda_total_cliente,
    a.rango_deuda_cliente,
    a.DEUDATOTAL_C_DESC_CAMP,
    a.RANGO_DEUDATOTAL_C_DESC_CAMP,
    a.RANGO_MORA,
    a.rango_antiguedad,
    a.rango_edad,
    a.rcc,
    a.RANGO_ANIO_CASTIGO,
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

-- =====================================================
-- 2. Gestiones del mes
-- =====================================================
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
        WHEN COALESCE(hc.supervisor, s.supervisor) LIKE '%SOFIA%' THEN 'SOFIA PENA'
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
WHERE g.Fecha BETWEEN @fecha_inicio AND @fecha_final;

CREATE NONCLUSTERED INDEX IX_GestionMes_DocFecha ON #GestionMes(documento, FechaHora);

-- =====================================================
-- 3. PDPs del mes
-- =====================================================
DROP TABLE IF EXISTS #PdpsGenMes;
SELECT
    pdp.IdGestion,
    pdp.IdCompromiso,
    pdp.FechaGenero AS fechahora_pdp,
    pdp.FechaCompromiso,
    gest.documento
INTO #PdpsGenMes
FROM bcp.dbo.compromiso pdp WITH(NOLOCK)
INNER JOIN #GestionMes gest
    ON pdp.IdGestion = gest.IdGestion
WHERE CAST(pdp.FechaGenero AS date) BETWEEN @fecha_inicio AND @fecha_final;

CREATE NONCLUSTERED INDEX IX_PdpsGenMes_DocFecha ON #PdpsGenMes(documento, fechahora_pdp);

-- =====================================================
-- 4. Metricas por cliente (1 fila por documento)
-- =====================================================
DROP TABLE IF EXISTS #HitosCliente;
;WITH HitosBase AS (
    SELECT
        g.documento,
        MIN(CASE WHEN g.contacto = 'CEF' THEN g.FechaHora END) AS fecha_primer_cef
    FROM #GestionMes g
    GROUP BY g.documento
),
HitosPdp AS (
    SELECT
        h.documento,
        h.fecha_primer_cef,
        MIN(CASE WHEN p.fechahora_pdp >= h.fecha_primer_cef THEN p.fechahora_pdp END) AS fecha_primer_pdp,
        COUNT(DISTINCT p.IdCompromiso) AS total_pdps_generados
    FROM HitosBase h
    LEFT JOIN #PdpsGenMes p
        ON p.documento = h.documento
    GROUP BY h.documento, h.fecha_primer_cef
)
SELECT
    hp.documento,
    hp.fecha_primer_cef,
    hp.fecha_primer_pdp,
    hp.total_pdps_generados,
    SUM(
        CASE
            WHEN hp.fecha_primer_cef IS NOT NULL
                AND hp.fecha_primer_pdp IS NOT NULL
                AND gm.FechaHora > hp.fecha_primer_cef
                AND gm.FechaHora <= hp.fecha_primer_pdp
            THEN 1 ELSE 0
        END
    ) AS gestiones_cef_a_pdp,
    CASE
        WHEN hp.fecha_primer_cef IS NOT NULL AND hp.fecha_primer_pdp IS NOT NULL
        THEN DATEDIFF(HOUR, hp.fecha_primer_cef, hp.fecha_primer_pdp)
    END AS horas_cef_a_pdp,
    CASE
        WHEN hp.fecha_primer_cef IS NOT NULL AND hp.fecha_primer_pdp IS NOT NULL
        THEN DATEDIFF(DAY, hp.fecha_primer_cef, hp.fecha_primer_pdp)
    END AS dias_cef_a_pdp,
    CASE WHEN hp.total_pdps_generados > 0 THEN 1 ELSE 0 END AS es_promesa
INTO #HitosCliente
FROM HitosPdp hp
LEFT JOIN #GestionMes gm
    ON gm.documento = hp.documento
GROUP BY
    hp.documento,
    hp.fecha_primer_cef,
    hp.fecha_primer_pdp,
    hp.total_pdps_generados;

DROP TABLE IF EXISTS #ReporteCliente;
SELECT
    g.documento,
    COUNT(*) AS total_gestiones,
    COUNT(CASE WHEN g.contacto IN ('CEF', 'CNE') THEN 1 END) AS q_CefCne,
    COUNT(CASE WHEN g.contacto = 'CEF' THEN 1 END) AS q_Cef,
    h.fecha_primer_cef,
    h.fecha_primer_pdp,
    h.total_pdps_generados,
    h.gestiones_cef_a_pdp,
    h.horas_cef_a_pdp,
    h.dias_cef_a_pdp,
    h.es_promesa
INTO #ReporteCliente
FROM #GestionMes g
LEFT JOIN #HitosCliente h
    ON h.documento = g.documento
GROUP BY
    g.documento,
    h.fecha_primer_cef,
    h.fecha_primer_pdp,
    h.total_pdps_generados,
    h.gestiones_cef_a_pdp,
    h.horas_cef_a_pdp,
    h.dias_cef_a_pdp,
    h.es_promesa;

-- =====================================================
-- 5. Salida por cliente
-- =====================================================
DECLARE @fec_act DATETIME2 = (SELECT MAX(FechaHora) FROM #GestionMes);

DROP TABLE IF EXISTS sgbpo.bi.conversion_porcliente;
SELECT
    @fec_act AS fecha_actualizacion,
    b.*,
    1 AS es_cliente,
    CASE WHEN rc.total_gestiones > 0 THEN 1 ELSE 0 END AS tiene_gestion,
    ISNULL(rc.total_gestiones, 0) AS total_gestiones,
    CASE WHEN rc.q_CefCne > 0 THEN 1 ELSE 0 END AS es_contacto,
    ISNULL(rc.q_CefCne, 0) AS total_contactos,
    CASE WHEN rc.q_Cef > 0 THEN 1 ELSE 0 END AS es_efectivo,
    ISNULL(rc.q_Cef, 0) AS total_efectivos,
    rc.fecha_primer_cef,
    ISNULL(rc.es_promesa, 0) AS es_promesa,
    ISNULL(rc.total_pdps_generados, 0) AS total_promesas,
    rc.fecha_primer_pdp,
    ISNULL(rc.gestiones_cef_a_pdp, 0) AS gestiones_cef_a_pdp,
    ISNULL(rc.horas_cef_a_pdp, 0) AS horas_cef_a_pdp,
    ISNULL(rc.dias_cef_a_pdp, 0) AS dias_cef_a_pdp
INTO sgbpo.bi.conversion_porcliente
FROM #Base b
LEFT JOIN #ReporteCliente rc
    ON rc.documento = b.documento;

-- =====================================================
-- 6. Salida por gestion
-- =====================================================
DROP TABLE IF EXISTS #PdpsDia;
SELECT
    p.documento,
    CAST(p.fechahora_pdp AS date) AS fecha_pdp,
    COUNT(DISTINCT p.IdCompromiso) AS total_promesas_dia
INTO #PdpsDia
FROM #PdpsGenMes p
GROUP BY p.documento, CAST(p.fechahora_pdp AS date);

DROP TABLE IF EXISTS sgbpo.bi.conversion_porgestion;
SELECT
    @fec_act AS fecha_actualizacion,
    b.documento,
    b.Deuda_total_cliente,
    b.rango_deuda_cliente,
    b.DEUDATOTAL_C_DESC_CAMP,
    b.RANGO_DEUDATOTAL_C_DESC_CAMP,
    b.RANGO_MORA,
    b.rango_antiguedad,
    b.rango_edad,
    b.rcc,
    b.RANGO_ANIO_CASTIGO,
    b.Segmentacion,
    b.CARTERA,
    b.caja_medicion,
    b.AGRUPAMIENTO_INTERNO,
    b.SUB_CARTERA,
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
    hc.fecha_primer_cef,
    hc.fecha_primer_pdp,
    ISNULL(hc.total_pdps_generados, 0) AS total_pdps_generados,
    ISNULL(pd.total_promesas_dia, 0) AS total_promesas_dia,
    ISNULL(hc.gestiones_cef_a_pdp, 0) AS gestiones_cef_a_pdp,
    ISNULL(hc.horas_cef_a_pdp, 0) AS horas_cef_a_pdp,
    ISNULL(hc.dias_cef_a_pdp, 0) AS dias_cef_a_pdp,
    CASE WHEN ISNULL(hc.total_pdps_generados, 0) > 0 THEN 1 ELSE 0 END AS cliente_promesa,
    CASE WHEN g.contacto IN ('CEF', 'CNE') THEN 1 ELSE 0 END AS es_contacto,
    CASE WHEN g.contacto = 'CEF' THEN 1 ELSE 0 END AS es_efectivo,
    COUNT(*) OVER(PARTITION BY g.documento) AS total_gestiones_cliente,
    COUNT(CASE WHEN g.contacto IN ('CEF', 'CNE') THEN 1 END) OVER(PARTITION BY g.documento) AS total_contacto_cliente,
    COUNT(CASE WHEN g.contacto = 'CEF' THEN 1 END) OVER(PARTITION BY g.documento) AS total_efectivo_cliente,
    COUNT(CASE WHEN g.contacto IN ('CEF', 'CNE') THEN 1 END) OVER(PARTITION BY g.documento, CAST(g.FechaHora AS date)) AS total_contacto_dia,
    COUNT(CASE WHEN g.contacto = 'CEF' THEN 1 END) OVER(PARTITION BY g.documento, CAST(g.FechaHora AS date)) AS total_efectivo_dia
INTO sgbpo.bi.conversion_porgestion
FROM #GestionMes g
INNER JOIN #Base b
    ON b.documento = g.documento
LEFT JOIN #HitosCliente hc
    ON hc.documento = g.documento
LEFT JOIN #PdpsDia pd
    ON pd.documento = g.documento
    AND pd.fecha_pdp = CAST(g.FechaHora AS date);
