DECLARE @codmes INT = :codmes;
DECLARE @dia INT = :dia;

DROP TABLE IF EXISTS #base_filtrada;

SELECT 
    h.dni,
    h.cajita_3,
    h.deudatotalacumulado,
    h.unicos,
    h.coberturas,
    h.acum_coberturahumana,
    h.int_totall,
    h.acum_int_totalhumana,
    h.acum_cef,
    h.int_directa_acumulada,
    h.acum_cd_money,
    h.acum_pdp,
    h.acum_nro_pdp,
    h.acum_com,
    h.acum_montopdpreal,
    h.acum_pagospdpreal,
    h.acum_nro_pagos,
    h.acum_pagos,
    CASE WHEN h.cajita_3 LIKE '%DP%' THEN 1 ELSE 0 END AS es_dp,
    CASE WHEN h.cajita_3 LIKE '%DG%' THEN 1 ELSE 0 END AS es_dg,
    CASE WHEN h.cajita_3 LIKE '%Pyme%' THEN 1 ELSE 0 END AS es_pyme
INTO #base_filtrada
FROM Reporteria.dbo.historial_IOOPERATIVOS h WITH (NOLOCK)
WHERE (@codmes IS NULL OR h.codmes = @codmes)
  AND (@dia IS NULL OR h.dia = @dia);

-- =====================================================
-- PASO 2: Crear índices en tabla temporal
-- =====================================================

CREATE CLUSTERED INDEX IX_Temp_Cajita3 
ON #base_filtrada (cajita_3);

CREATE NONCLUSTERED INDEX IX_Temp_Flags 
ON #base_filtrada (es_dp, es_dg, es_pyme)
INCLUDE (dni, deudatotalacumulado, unicos, coberturas);

-- =====================================================
-- PASO 3: Agregaciones con UN SOLO CTE
-- =====================================================

WITH agregados_unificados AS (
    -- Detalle por cajita_3
    SELECT
        cajita_3,
        COUNT(DISTINCT dni) AS q_clientes,
        SUM(deudatotalacumulado) AS dta_acumulado,
        SUM(unicos) AS total_unicos,
        SUM(coberturas) AS sum_coberturas,
        SUM(acum_coberturahumana) AS sum_cobertura_humana,
        SUM(int_totall) AS sum_int_total,
        SUM(acum_int_totalhumana) AS sum_int_asesor,
        SUM(acum_cef) AS sum_acum_cef,
        SUM(int_directa_acumulada) AS sum_int_directa_acumulada,
        SUM(acum_cd_money) AS cd_dinero,
        SUM(acum_pdp) AS sum_acum_pdp,
        SUM(acum_nro_pdp) AS q_pdp,
        SUM(acum_com) AS monto_compromiso,
        SUM(acum_montopdpreal) AS acum_montopdpreal,
        SUM(acum_pagospdpreal) AS acum_pagospdpreal,
        SUM(acum_nro_pagos) AS q_pagos,
        SUM(acum_pagos) AS pagos
    FROM #base_filtrada
    GROUP BY cajita_3
    
    UNION ALL
    
    -- Subtotal DP
    SELECT
        'DP' AS cajita_3,
        COUNT(DISTINCT dni),
        SUM(deudatotalacumulado),
        SUM(unicos),
        SUM(coberturas),
        SUM(acum_coberturahumana),
        SUM(int_totall),
        SUM(acum_int_totalhumana),
        SUM(acum_cef),
        SUM(int_directa_acumulada),
        SUM(acum_cd_money),
        SUM(acum_pdp),
        SUM(acum_nro_pdp),
        SUM(acum_com),
        SUM(acum_montopdpreal),
        SUM(acum_pagospdpreal),
        SUM(acum_nro_pagos),
        SUM(acum_pagos)
    FROM #base_filtrada
    WHERE es_dp = 1
    
    UNION ALL
    
    -- Subtotal DG
    SELECT
        'DG' AS cajita_3,
        COUNT(DISTINCT dni),
        SUM(deudatotalacumulado),
        SUM(unicos),
        SUM(coberturas),
        SUM(acum_coberturahumana),
        SUM(int_totall),
        SUM(acum_int_totalhumana),
        SUM(acum_cef),
        SUM(int_directa_acumulada),
        SUM(acum_cd_money),
        SUM(acum_pdp),
        SUM(acum_nro_pdp),
        SUM(acum_com),
        SUM(acum_montopdpreal),
        SUM(acum_pagospdpreal),
        SUM(acum_nro_pagos),
        SUM(acum_pagos)
    FROM #base_filtrada
    WHERE es_dg = 1
    
    UNION ALL
    
    -- Subtotal Pyme
    SELECT
        'Pyme' AS cajita_3,
        COUNT(DISTINCT dni),
        SUM(deudatotalacumulado),
        SUM(unicos),
        SUM(coberturas),
        SUM(acum_coberturahumana),
        SUM(int_totall),
        SUM(acum_int_totalhumana),
        SUM(acum_cef),
        SUM(int_directa_acumulada),
        SUM(acum_cd_money),
        SUM(acum_pdp),
        SUM(acum_nro_pdp),
        SUM(acum_com),
        SUM(acum_montopdpreal),
        SUM(acum_pagospdpreal),
        SUM(acum_nro_pagos),
        SUM(acum_pagos)
    FROM #base_filtrada
    WHERE es_pyme = 1
    
    UNION ALL
    
    -- Subtotal DG+Pyme
    SELECT
        'DG+Pyme' AS cajita_3,
        COUNT(DISTINCT dni),
        SUM(deudatotalacumulado),
        SUM(unicos),
        SUM(coberturas),
        SUM(acum_coberturahumana),
        SUM(int_totall),
        SUM(acum_int_totalhumana),
        SUM(acum_cef),
        SUM(int_directa_acumulada),
        SUM(acum_cd_money),
        SUM(acum_pdp),
        SUM(acum_nro_pdp),
        SUM(acum_com),
        SUM(acum_montopdpreal),
        SUM(acum_pagospdpreal),
        SUM(acum_nro_pagos),
        SUM(acum_pagos)
    FROM #base_filtrada
    WHERE (es_dg = 1 OR es_pyme = 1) AND es_dp = 0
    
    UNION ALL
    
    -- Total General
    SELECT
        'Total General' AS cajita_3,
        COUNT(DISTINCT dni),
        SUM(deudatotalacumulado),
        SUM(unicos),
        SUM(coberturas),
        SUM(acum_coberturahumana),
        SUM(int_totall),
        SUM(acum_int_totalhumana),
        SUM(acum_cef),
        SUM(int_directa_acumulada),
        SUM(acum_cd_money),
        SUM(acum_pdp),
        SUM(acum_nro_pdp),
        SUM(acum_com),
        SUM(acum_montopdpreal),
        SUM(acum_pagospdpreal),
        SUM(acum_nro_pagos),
        SUM(acum_pagos)
    FROM #base_filtrada
)

-- =====================================================
-- PASO 4: Selección final con métricas derivadas
-- =====================================================
SELECT
    cajita_3,
    q_clientes AS Q_Clientes,
    dta_acumulado AS DTA_Acumulado,
    dta_acumulado * 1.0 / NULLIF(total_unicos, 0) AS Ticket_Deuda,
    sum_coberturas * 1.0 / NULLIF(total_unicos, 0) AS Porcentaje_Cobertura_Total,
    sum_cobertura_humana * 1.0 / NULLIF(total_unicos, 0) AS Porcentaje_Cobertura_Asesor,
    sum_int_total * 1.0 / NULLIF(total_unicos, 0) AS Int_Total,
    sum_int_total AS Intensidad_Total,
    sum_int_asesor * 1.0 / NULLIF(total_unicos, 0) AS Int_Asesor,
    sum_int_asesor AS Intensidad_Asesor,
    sum_int_directa_acumulada * 1.0 / NULLIF(sum_acum_cef, 0) AS Int_Directa,
    sum_int_directa_acumulada AS Gestiones_Directa,
    sum_acum_cef * 1.0 / NULLIF(total_unicos, 0) AS Porcentaje_CD,
    sum_acum_cef AS Q_Clientes_CD,
    cd_dinero AS CD_Dinero,
    sum_acum_pdp * 1.0 / NULLIF(sum_acum_cef, 0) AS Porcentaje_TC,
    q_pdp AS Q_pdp,
    monto_compromiso AS monto_compromiso,
    monto_compromiso * 1.0 / NULLIF(sum_acum_pdp, 0) AS Ticket_pdp,
    acum_pagospdpreal * 1.0 / NULLIF(acum_montopdpreal, 0) AS Porcentaje_Calidad,
    q_pagos AS Q_Pagos,
    pagos AS Pagos,
    pagos * 1.0 / NULLIF(q_pagos, 0) AS Ticket_pagos,
    pagos * 1.0 / NULLIF(dta_acumulado, 0) AS efectividad
    --total_unicos AS unicos,
    --sum_int_total
FROM agregados_unificados
ORDER BY 
    CASE 
        WHEN cajita_3 = 'CASTIGO P1_Personas_DP' THEN 1
        WHEN cajita_3 = 'CASTIGO P2_Personas_DP' THEN 2
        WHEN cajita_3 = 'CASTIGO P1_Personas_DG < S/5K DTP' THEN 3
        WHEN cajita_3 = 'CASTIGO P1_Personas_DG > S/5K DTP' THEN 4
        WHEN cajita_3 = 'CASTIGO P2_Personas_DG < S/5K DTP' THEN 5
        WHEN cajita_3 = 'CASTIGO P2_Personas_DG > S/5K DTP' THEN 6
        WHEN cajita_3 = 'CASTIGO P3_Personas_DG_Ant [0-24m]' THEN 7
        WHEN cajita_3 = 'CASTIGO P4_Personas_DG_Ant [24m-+]' THEN 8
        WHEN cajita_3 = 'CASTIGO P5_Personas_DG' THEN 9
        WHEN cajita_3 = 'CASTIGO P1_Pyme' THEN 10
        WHEN cajita_3 = 'CASTIGO P2_Pyme' THEN 11
        WHEN cajita_3 = 'CASTIGO P3_Pyme' THEN 12
        WHEN cajita_3 = 'Total General' THEN 13
        WHEN cajita_3 = 'DP' THEN 14
        WHEN cajita_3 = 'DG' THEN 15
        WHEN cajita_3 = 'Pyme' THEN 16
        WHEN cajita_3 = 'DG+Pyme' THEN 999
        ELSE 100
    END,
    cajita_3;