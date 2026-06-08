SELECT DISTINCT
	fe.IDC AS dni,
	fe.NOMBRE_TITULAR AS cliente,
	'S' AS moneda,
	CAST(a.DEUDATOTAL AS decimal(38,2)) AS deudatotal,
	CAST(fe.Deuda_total_cliente AS decimal(38,2)) AS deudatotalsoles,
	CAST(fe.Deuda_total_cliente AS decimal(38,2)) AS deudatotalacumulado,
	fe.campania AS campaña,
	CASE
		WHEN fe.ESTADO_RETIRO = 'RETIRADO' THEN 'R'
		ELSE 'A'
	END	AS estado,
	CASE
		WHEN fe.SUB_CARTERA LIKE '%PYME%' THEN 'BCP PYME'
		ELSE fe.SUB_CARTERA
	END	AS subcartera,
	fe.contacto_mjgestion_hist AS tipo_contacto,
	COALESCE(fe.contacto_ultimagestion_mes, 'SG') AS contacto_dinamico,
	fe.rango_antiguedad,
	fe.Segmentacion AS SEGMENTACION,
	CAST(ISNULL(fe.DEUDATOTAL_C_DESC_CAMP, 0) AS decimal(38,2)) AS deudacampania,
	CASE
		WHEN fe.ESTADO_ASIGNACION= 'NUEVO' THEN 1
		ELSE 0
	END	AS clientesnuevos,
	CASE 
		WHEN fe.cobertura_asesor = 'SI' THEN 1
		ELSE 0
	END	AS COBERTURADOHUMANO,
	fe.caja_medicion AS CAJAS_MEDICION,
	fe.estado_cliente AS estado_cliente,
	ISNULL(fe.situacion_essalud,'NaN') AS situacion_laboral,
	fe.rango_deuda_cliente,
	fe.RANGO_ANIO_CASTIGO AS rango_añocastigo,
	fe.FECBLOQUEO AS añocastigo
FROM bcp.fuente.asignacion_gestion_resultado fe
INNER JOIN (
	SELECT a.IDC, a.DEUDATOTAL, a.MES_ASIGNACION,
		ROW_NUMBER() OVER(
			PARTITION BY a.IDC
			ORDER BY a.DEUDATOTAL DESC) AS rn
	FROM bcp.dbo.asignacion a
	WHERE a.MES_ASIGNACION = (SELECT MAX(MES_ASIGNACION) FROM bcp.dbo.asignacion  WITH(NOLOCK))
) a ON a.IDC = fe.IDC
WHERE a.rn = 1
AND fe.caja_medicion IS NOT NULL