SELECT 
	fe.MES_ASIGNACION, 
	fe.IDC,
	fe.NOMBRE_TITULAR,
	fe.ESTADO_RETIRO,
	fe.ESTADO_ASIGNACION,
	fe.FECASIGNACION,
	fe.FECBLOQUEO,
	fe.RANGO_ANIO_CASTIGO,
	fe.caja_medicion,
	fe.Segmentacion,
	fe.CARTERA,
	fe.SUB_CARTERA,
	ISNULL(c.correo1, '') AS correo1,
	ISNULL(c.correo2, '') AS correo2
FROM bcp.fuente.asignacion_gestion_resultado fe
LEFT JOIN (
	SELECT 
		codmes,
		idccliente,
		MAX(CASE WHEN ranking = 1 THEN correo END) AS correo1,
		MAX(CASE WHEN ranking = 2 THEN correo END) AS correo2
	FROM bcp.dbo.infor_adicional_correo WITH(NOLOCK)
	GROUP BY codmes, idccliente
) c ON c.idccliente = fe.IDC 
	AND c.codmes = fe.MES_ASIGNACION
WHERE CARTERA <> 'BCP CORESAC'