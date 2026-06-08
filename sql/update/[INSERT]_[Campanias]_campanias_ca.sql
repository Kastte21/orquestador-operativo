DECLARE @CodMesAsig varchar(6) = COALESCE(
     NULLIF(ISNULL(:codmes, ''), ''),
     (SELECT CONVERT(varchar(6), MAX(MES_ASIGNACION)) FROM bcp.dbo.asignacion WITH (NOLOCK))
 );
 DECLARE @CodMesAnt varchar(6) = COALESCE(
     NULLIF(ISNULL(:codmes_ant, ''), ''),
     FORMAT(DATEADD(MONTH, -1, TRY_CONVERT(date, @CodMesAsig + '01')), 'yyyyMM')
 );

-- =====================================================
-- 1. Asignacion pre-procesamiento
-- =====================================================
DROP TABLE IF EXISTS #BaseRaw
SELECT
	a.MES_ASIGNACION AS codmes,
	a.IDC AS documento,
	a.NOMBRE_TITULAR AS cliente,
	a.CUENTA AS cuenta,
	v.fecha_clean AS fecha_castigo,
	CASE
		WHEN TRY_CAST(a.FECHA_RETIRO AS date) IS NOT NULL THEN 'R'
		ELSE 'A'
	END AS estado_cuenta,
	a.MONEDA AS moneda,
	a.DEUDATOTAL AS deudatotal,
	CASE 
		WHEN a.MONEDA = 'SOL' THEN a.DEUDATOTAL
		WHEN a.MONEDA = 'USD' AND tc.valor IS NOT NULL THEN a.DEUDATOTAL * tc.valor
		ELSE a.DEUDATOTAL
	END AS deudatotalsoles,
    CASE 
        WHEN a.DESGRUPOFUNCIONAL IN ('Castigo Coresac','CARTERA CORESAC') THEN 'Coresac'
		WHEN a.DESGRUPOFUNCIONAL IN ('Castigo_Yape') THEN 'Castigo YAPE'
        WHEN a.DESGRUPOFUNCIONAL IN ('P1_Personas_DP','1. P1_Personas_DP') THEN 'P1_Personas_DP'
        WHEN a.DESGRUPOFUNCIONAL IN ('P1_Pyme','8. P1_Pyme') THEN 'P1_Pyme'
        WHEN a.DESGRUPOFUNCIONAL IN ('P2_Personas_DP','2. P2_Personas_DP') THEN 'P2_Personas_DP'
        WHEN a.DESGRUPOFUNCIONAL IN ('P2_Pyme','9. P2_Pyme') THEN 'P2_Pyme'
        WHEN a.DESGRUPOFUNCIONAL IN ('P3_Personas_DG_0_24m','5. P3_Personas_DG_Ant [0-24m]') THEN 'P3_Personas_DG_0-24m'--'P3_Personas_DG_Ant [0-24m]'
        WHEN a.DESGRUPOFUNCIONAL IN ('P3_Pyme','10. P3_Pyme') THEN 'P3_Pyme'
        WHEN a.DESGRUPOFUNCIONAL IN ('P4_Personas_DG_24-+','6. P4_Personas_DG_Ant [24m-+]') THEN 'P4_Personas_DG_24m-+' --'P4_Personas_DG_Ant [24m-+]'
        WHEN a.DESGRUPOFUNCIONAL IN ('P5_Personas_DG','7. P5_Personas_DG') THEN 'P5_Personas_DG'
        WHEN a.DESGRUPOFUNCIONAL IN ('P1_1_Personas_DG_HASTA_5K','13. P1_Personas_DG < S/5K DTP') THEN 'P1_1_Personas_DG_HASTA_5K' --'P1_Personas_DG < S/5K DTP'
        WHEN a.DESGRUPOFUNCIONAL IN ('P1_2_Personas_DG_MAYOR_5K','14. P1_Personas_DG > S/5K DTP') THEN 'P1_2_Personas_DG_MAYOR_5K' --'P1_Personas_DG > S/5K DTP'
        WHEN a.DESGRUPOFUNCIONAL IN ('P2_1_Personas_DG_HASTA_5K','15. P2_Personas_DG < S/5K DTP','P2_Personas_DG','4. P2_Personas_DG') THEN 'P2_1_Personas_DG_HASTA_5K'--'P2_Personas_DG < S/5K DTP'
        WHEN a.DESGRUPOFUNCIONAL IN ('P2_2_Personas_DG_MAYOR_5K','16. P2_Personas_DG > S/5K DTP') THEN 'P2_2_Personas_DG_MAYOR_5K'--'P2_Personas_DG > S/5K DTP'
        ELSE 'OTROS'
    END AS caja,
	CASE 
        WHEN a.DESGRUPOFUNCIONAL IN ('Castigo Coresac','CARTERA CORESAC') THEN 'CASTIGO Coresac'
		WHEN a.DESGRUPOFUNCIONAL IN ('Castigo_Yape') THEN 'CASTIGO YAPE'
        WHEN a.DESGRUPOFUNCIONAL IN ('P1_Personas_DP','1. P1_Personas_DP') THEN 'CASTIGO P1_Personas_DP'
        WHEN a.DESGRUPOFUNCIONAL IN ('P1_Pyme','8. P1_Pyme') THEN 'CASTIGO P1_Pyme'
        WHEN a.DESGRUPOFUNCIONAL IN ('P2_Personas_DP','2. P2_Personas_DP') THEN 'CASTIGO P2_Personas_DP'
        WHEN a.DESGRUPOFUNCIONAL IN ('P2_Pyme','9. P2_Pyme') THEN 'CASTIGO P2_Pyme'
        WHEN a.DESGRUPOFUNCIONAL IN ('P3_Personas_DG_0_24m','5. P3_Personas_DG_Ant [0-24m]') THEN 'CASTIGO P3_Personas_DG_Ant [0-24m]'
        WHEN a.DESGRUPOFUNCIONAL IN ('P3_Pyme','10. P3_Pyme') THEN 'CASTIGO P3_Pyme'
        WHEN a.DESGRUPOFUNCIONAL IN ('P4_Personas_DG_24-+','6. P4_Personas_DG_Ant [24m-+]') THEN 'CASTIGO P4_Personas_DG_Ant [24m-+]'
        WHEN a.DESGRUPOFUNCIONAL IN ('P5_Personas_DG','7. P5_Personas_DG') THEN 'CASTIGO P5_Personas_DG'
        WHEN a.DESGRUPOFUNCIONAL IN ('P1_1_Personas_DG_HASTA_5K','13. P1_Personas_DG < S/5K DTP') THEN 'CASTIGO P1_Personas_DG < S/5K DTP'
        WHEN a.DESGRUPOFUNCIONAL IN ('P1_2_Personas_DG_MAYOR_5K','14. P1_Personas_DG > S/5K DTP') THEN 'CASTIGO P1_Personas_DG > S/5K DTP'
        WHEN a.DESGRUPOFUNCIONAL IN ('P2_1_Personas_DG_HASTA_5K','15. P2_Personas_DG < S/5K DTP','P2_Personas_DG','4. P2_Personas_DG') THEN 'CASTIGO P2_Personas_DG < S/5K DTP'
        WHEN a.DESGRUPOFUNCIONAL IN ('P2_2_Personas_DG_MAYOR_5K','16. P2_Personas_DG > S/5K DTP') THEN 'CASTIGO P2_Personas_DG > S/5K DTP'
        ELSE 'OTROS'
    END AS caja_medicion
INTO #BaseRaw
FROM bcp.dbo.asignacion a
LEFT JOIN bcp.dbo.tipo_cambio tc
	ON tc.periodo = (SELECT MAX(periodo) FROM bcp.dbo.tipo_cambio)-- SI NO HAY ASIGNACION COLOCAR EL CODMES DEL MES ANTERIOR
CROSS APPLY (
	SELECT COALESCE(
        TRY_CONVERT(date, a.FECBLOQUEO, 103),
        TRY_CONVERT(date, a.FECBLOQUEO, 121),
        TRY_CAST(a.FECBLOQUEO AS date)
	) AS fecha_clean
) v
WHERE a.MES_ASIGNACION = @CodMesAsig;

-- =====================================================
-- 2. Campañas
-- =====================================================
TRUNCATE TABLE sgbpo.dbo.Campanias;
;WITH CTE AS(
	SELECT
		cp.PERIODO AS codmes,
		cp.IDCCLIENTE AS documento,
		a.cliente AS CLIENTE,
		cp.CODCUENTACOBRANZA AS cuenta,
		a.deudatotalsoles,
		a.caja_medicion,
		cp.DCTO_REG AS dcto_reg,
		CASE
			WHEN cp.DCTO_REG = 0 THEN cp.DCTO_REG
			ELSE cp.DCTO_REG - 0.05
		END AS dcto_reg_m5,
		CASE 
			WHEN cp.DCTO_REG > cp2.DCTO_REG THEN cp2.DCTO_REG
			WHEN cp.DCTO_REG = cp2.DCTO_REG THEN cp.DCTO_REG - 0.05
			WHEN cp.DCTO_REG < cp2.DCTO_REG THEN cp.DCTO_REG - 0.05
			ELSE cp.DCTO_REG - 0.05
		END AS dct_ant, -- Si el DREG actual es mayor que el anterior se usa el DREG anterior de lo contrario -5%
		CASE
			WHEN cp.DCTO_REG > cp2.DCTO_REG THEN 'Mayor'
			WHEN cp.DCTO_REG = cp2.DCTO_REG THEN 'Igual'
			WHEN cp.DCTO_REG < cp2.DCTO_REG THEN 'Menor'
			ELSE 'No tenia mes ant'
		END AS comp_dreg_ant,
		cp.PLAZO_REG AS plazo_reg,
		cp.DCTO_SUB AS dcto_sub,
		cp.DCTO_REG AS dcto_sub_reg,
		cp.DCTO_GER AS dcto_ger,
		CASE
			WHEN cp.DCTO_GER = 0 THEN cp.DCTO_GER
			WHEN cp.DCTO_GER = cp.DCTO_SUB THEN cp.DCTO_GER
			ELSE cp.DCTO_GER - 0.05
		END AS dcto_ger_m5,
		ROW_NUMBER() OVER(PARTITION BY cp.CODCUENTACOBRANZA ORDER BY cp.DCTO_REG DESC) AS rn
	FROM bcp.dbo.campania cp
	INNER JOIN #BaseRaw a
		ON a.cuenta = cp.CODCUENTACOBRANZA
		AND a.codmes = cp.PERIODO
	LEFT JOIN (
		SELECT 
			c.PERIODO,
			c.CODCUENTACOBRANZA,
			c.DCTO_REG,
			c.PLAZO_REG,
			c.DCTO_SUB,
			c.DCTO_GER
		FROM bcp.dbo.campania c
		WHERE c.PERIODO = @CodMesAnt
	) cp2 ON cp2.CODCUENTACOBRANZA = cp.CODCUENTACOBRANZA
)
INSERT INTO sgbpo.dbo.Campanias (
    codmes, documento, cliente, cuenta, deudatotalsoles, caja_medicion,
    dcto_reg, dcto_reg_m5, dct_ant, comp_dreg_ant, plazo_reg, 
	dcto_sub, dcto_sub_reg, dcto_ger, dcto_ger_m5
)
SELECT 
    codmes, documento, cliente, cuenta, deudatotalsoles, caja_medicion,
    dcto_reg, dcto_reg_m5, dct_ant, comp_dreg_ant, plazo_reg,
    dcto_sub, dcto_sub_reg, dcto_ger, dcto_ger_m5
FROM CTE
WHERE rn = 1;

-- =====================================================
-- 3. SELECT FINAL PARA DEVOLVER RESULTSET
-- =====================================================
--SELECT *
--FROM sgbpo.dbo.Campanias;



/*
CREATE TABLE sgbpo.dbo.Campanias (
    codmes CHAR(8),              
    documento VARCHAR(50),      
    cliente VARCHAR(200),            
    cuenta VARCHAR(50),          
    deudatotalsoles DECIMAL(18,2),   
    caja_medicion VARCHAR(100),               

    dcto_reg DECIMAL(10,4),          -- Descuento regular
    dcto_reg_m5 DECIMAL(10,4),       -- Descuento regular ajustado (-0.05)
    dct_ant DECIMAL(10,4),           -- Descuento regular ajustado con mes anterior los que tienen mayor con respeto al mes anterior
    comp_dreg_ant VARCHAR(20),       -- Comparativo mes anterior(Mayor, Igual, Menor)
    plazo_reg INT,                   -- Coutas

    dcto_sub DECIMAL(10,4),          -- Descuento subgerencia
    dcto_sub_reg DECIMAL(10,4),      -- descuento regular mes actual (Si se usa para comparativo)
    dcto_ger DECIMAL(10,4),          -- Descuento gerencia
    dcto_ger_m5 DECIMAL(10,4)        -- Ajuste gerencia (-0.05)
);
*/