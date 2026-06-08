DROP TABLE IF EXISTS #Telf
;WITH CTE_Telf_Castigo AS (
	SELECT 
		t.documento, 
		t.telefono, 
		t.f_actualizacion,
		ROW_NUMBER() OVER(PARTITION BY t.documento ORDER BY t.f_actualizacion DESC) AS rn
	FROM Reportes_Excel_Cobranza.dbo.telefonos_bcp_castigo t WITH(NOLOCK)
	INNER JOIN (
		SELECT DISTINCT IDC
		FROM bcp.dbo.asignacion WITH(NOLOCK)
		WHERE MES_ASIGNACION = '202603'
	) a ON a.IDC = t.documento
	WHERE t.telefono IS NOT NULL
	  AND LEN(t.telefono) > 4
	  AND estado = 'A'
	  AND 
)
SELECT 
	documento, 
	telefono, 
	f_actualizacion
INTO #Telf
FROM CTE_Telf_Castigo
WHERE rn = 1;

SELECT 
	fe.IDC,
	fe.CARTERA, 
	fe.SUB_CARTERA, 
	fe.cobertura_asesor,
	t.telefono
FROM bcp.fuente.asignacion_gestion_resultado fe WITH(NOLOCK)
LEFT JOIN #Telf t
	ON t.documento = fe.IDC