SELECT
	e.MES_ASIGNACION AS codmes,
	e.IDC AS dni,
	RIGHT(e.IDC,8) AS doc, 
	e.NOMBRE_TITULAR AS cliente,
	e.ESTADO_RETIRO AS estado,
	e.CARTERA AS cartera,
	e.SUB_CARTERA AS subcartera,
	e.contacto_mjgestion_hist AS tipo_contacto,
	e.estado_cliente,
	e.ESTADO_ASIGNACION
FROM bcp.fuente.asignacion_gestion_resultado e
WHERE e.ESTADO_RETIRO = 'ACTIVO'
AND e.estado_cliente LIKE '%DISCADOR%'
AND e.SUB_CARTERA <> 'BCP CORESAC'
AND e.contacto_mjgestion_hist IN ('NOC', 'SG')
AND LEFT(e.IDC,1) = '1';